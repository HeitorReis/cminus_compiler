"""Checked cooperative microOS model; no transport framing or service backend.

Machine(programs, auto_start=True, data_images=None) installs up to four static
programs. data_images contains one local RAM image per program (up to 224 u32
words, zero padded). Boot/START restore that image and a cleared CPU context.
Trace entries and pending events are dictionaries; event args are an r1/r2/r3
tuple of u32 words. Registers and RAM hold u32 values, exit_code is signed.

Tokens are per-task 8-bit generations: they reject stale completions only until
wrap. A host must drain/reset its transport session before reusing generations.
handle_command handles payloads, raises OSError with positive errno on errors,
and leaves framing, sequence deduplication and opcode FF errors to the host codec.
"""

from __future__ import annotations

import errno
import struct
from dataclasses import dataclass, field
from errno import EINVAL

from tools.run_machine_code import (
    CONDITION_NAMES,
    OPCODE_NAMES,
    compute_alu_result,
    decode_instruction,
    evaluate_condition,
    mask32,
    sign_extend,
    to_signed32,
)


UNUSED, READY, RUNNING, BLOCKED, TERMINATED = range(5)
POLL, STATUS, START, REG_READ, MEM_READ, MEM_WRITE, COMPLETE, EVENT = range(8)
TASK_COUNT = 4
LOCAL_WORDS = 224
RAM_WORDS = 1024
ROM_WORDS = 4096
STACK_TOP = 63


def _registers() -> list[int]:
    registers = [0] * 32
    registers[29] = STACK_TOP
    return registers


@dataclass
class Task:
    registers: list[int] = field(default_factory=_registers)
    pc: int = 0
    link_register: int = 0
    flags: list[int] = field(default_factory=lambda: [0] * 4)
    state: int = UNUSED
    exit_code: int = 0
    rom_base: int = 0
    rom_length: int = 0
    _at_end: bool = field(default=False, repr=False)


class Machine:
    def __init__(
        self,
        programs: list[list[int]],
        auto_start: bool = True,
        data_images: list[list[int]] | None = None,
    ):
        if len(programs) > TASK_COUNT or sum(map(len, programs)) > ROM_WORDS:
            raise ValueError("at most four programs and 4096 ROM words")
        if any(type(word) is not int or not 0 <= word <= 0xFFFFFFFF
               for program in programs for word in program):
            raise ValueError("programs must contain u32 words")
        if data_images is None:
            data_images = [[] for _ in programs]
        if len(data_images) != len(programs):
            raise ValueError("one data image per program is required")
        if any(len(image) > LOCAL_WORDS or any(
            type(word) is not int or not 0 <= word <= 0xFFFFFFFF for word in image
        ) for image in data_images):
            raise ValueError("data images must contain at most 224 u32 words")
        # Copies protect executable ROM and restart images from caller mutation.
        self.programs = tuple(tuple(program) for program in programs)
        self.data_images = tuple(tuple(image) for image in data_images)
        self.tasks = [Task() for _ in range(TASK_COUNT)]
        base = 0
        for pid, program in enumerate(self.programs):
            self.tasks[pid].rom_base = base
            self.tasks[pid].rom_length = len(program)
            base += len(program)
        self.memory = [0] * RAM_WORDS
        self.current_pid: int | None = None
        self._last_pid = TASK_COUNT - 1
        self._event_cursor = TASK_COUNT - 1
        self._tokens = [0] * TASK_COUNT
        self._pending: dict[int, dict] = {}
        self._io_destinations: dict[int, int | None] = {}
        self.cycles = 0
        if auto_start:
            for pid, program in enumerate(self.programs):
                if program:
                    self.start(pid)
            self._schedule()

    @staticmethod
    def _error(number: int, message: str):
        raise OSError(number, message)

    def _task(self, pid: int) -> Task:
        if type(pid) is not int or not 0 <= pid < TASK_COUNT:
            self._error(errno.EINVAL, "invalid PID")
        return self.tasks[pid]

    def _range(self, pid: int, address: int, count: int) -> int:
        self._task(pid)
        if not 1 <= count <= 10:
            self._error(errno.EINVAL, "count must be 1..10")
        if not 0 <= address < LOCAL_WORDS or address + count > LOCAL_WORDS:
            self._error(errno.EFAULT, "local memory range outside partition")
        return 128 + pid * LOCAL_WORDS + address

    def start(self, pid: int) -> int:
        task = self._task(pid)
        if task.state not in (UNUSED, TERMINATED):
            self._error(errno.EBUSY, "task is active")
        if pid >= len(self.programs) or not self.programs[pid]:
            self._error(errno.EINVAL, "no installed program")
        self._tokens[pid] = (self._tokens[pid] + 1) & 0xFF
        self._pending.pop(pid, None)
        self._io_destinations.pop(pid, None)
        task.registers[:] = _registers()
        task.flags[:] = [0] * 4
        task.pc = task.link_register = task.exit_code = 0
        task._at_end = False
        task.state = READY
        base = 128 + pid * LOCAL_WORDS
        image = self.data_images[pid]
        self.memory[base:base + LOCAL_WORDS] = list(image) + [0] * (LOCAL_WORDS - len(image))
        return 0

    def _schedule(self):
        if self.current_pid is not None:
            if self.tasks[self.current_pid].state == RUNNING:
                return
            self._last_pid = self.current_pid
        self.current_pid = None
        for offset in range(1, TASK_COUNT + 1):
            pid = (self._last_pid + offset) % TASK_COUNT
            if self.tasks[pid].state == READY:
                self.tasks[pid].state = RUNNING
                self.current_pid = pid
                return

    def _terminate(self, pid: int, code: int):
        task = self.tasks[pid]
        task.state = TERMINATED
        task.exit_code = to_signed32(code)
        self._pending.pop(pid, None)
        self._io_destinations.pop(pid, None)

    def _block(self, pid: int, service: int, args: tuple[int, int, int],
               destination: int | None = 0):
        self._tokens[pid] = (self._tokens[pid] + 1) & 0xFF
        self._pending[pid] = {
            "pid": pid, "token": self._tokens[pid], "service": service,
            "args": tuple(mask32(value) for value in args),
        }
        self._io_destinations[pid] = destination
        self.tasks[pid].state = BLOCKED

    def pending_events(self) -> list[dict]:
        """Return snapshots; querying never consumes a request."""
        return [self._pending[pid].copy() for pid in sorted(self._pending)]

    def _query_event(self) -> bytes:
        for offset in range(1, TASK_COUNT + 1):
            pid = (self._event_cursor + offset) % TASK_COUNT
            if pid in self._pending:
                event = self._pending[pid]
                self._event_cursor = pid
                return struct.pack("<BBHIII", pid, event["token"],
                                   event["service"], *event["args"])
        return b""

    def _complete(self, pid: int, token: int, result: int) -> int:
        task = self._task(pid)
        event = self._pending.get(pid)
        if type(token) is not int or not 0 <= token <= 255 or event is None or (
            task.state != BLOCKED or event["token"] != token
        ):
            self._error(errno.EINVAL, "no matching pending I/O token")
        if type(result) is not int or not -(1 << 31) <= result < (1 << 31):
            self._error(errno.EINVAL, "return value must be i32")
        destination = self._io_destinations.pop(pid)
        if destination is not None:
            task.registers[destination] = mask32(result)
        del self._pending[pid]
        task.state = READY
        return 0

    def expire_io(self, pid: int, token: int, errno: int = -110) -> int:
        """Complete an outstanding request with a signed negative timeout/error."""
        if type(errno) is not int or not -(1 << 31) <= errno < 0:
            self._error(EINVAL, "expiry must be a negative i32")
        return self._complete(pid, token, errno)

    def handle_command(self, opcode: int, payload: bytes) -> bytes:
        if type(opcode) is not int or opcode not in range(8) or not isinstance(payload, bytes):
            self._error(errno.EINVAL, "unsupported opcode or payload")
        sizes = {POLL: 0, STATUS: 0, START: 1, REG_READ: 2,
                 MEM_READ: 4, COMPLETE: 6, EVENT: 0}
        if opcode != MEM_WRITE and len(payload) != sizes[opcode]:
            self._error(errno.EINVAL, "malformed command payload")
        if opcode == POLL:
            # Response queuing belongs to the framed transport, not this model.
            return b""
        if opcode == STATUS:
            return b"".join(struct.pack("<BIi", task.state, mask32(task.pc), task.exit_code)
                            for task in self.tasks)
        if opcode == START:
            return struct.pack("<i", self.start(payload[0]))
        if opcode == REG_READ:
            pid, register = payload
            task = self._task(pid)
            if register < 32:
                value = task.registers[register]
            elif register == 32:
                value = task.pc
            elif register == 33:
                value = task.link_register
            elif register == 34:
                value = sum((flag & 1) << bit for bit, flag in enumerate(task.flags))
            else:
                self._error(errno.EINVAL, "invalid register")
            return struct.pack("<I", mask32(value))
        if opcode in (MEM_READ, MEM_WRITE):
            if len(payload) < 4:
                self._error(errno.EINVAL, "malformed memory payload")
            pid, address, count = struct.unpack("<BHB", payload[:4])
            expected = 4 if opcode == MEM_READ else 4 + count * 4
            if len(payload) != expected:
                self._error(errno.EINVAL, "malformed memory payload")
            base = self._range(pid, address, count)
            if opcode == MEM_READ:
                return struct.pack("<" + "I" * count,
                                   *(mask32(word) for word in self.memory[base:base + count]))
            if self.tasks[pid].state not in (BLOCKED, UNUSED, TERMINATED):
                self._error(errno.EBUSY, "task memory is active")
            words = struct.unpack("<" + "I" * count, payload[4:])
            self.memory[base:base + count] = words
            return struct.pack("<i", 0)
        if opcode == COMPLETE:
            return struct.pack("<i", self._complete(*struct.unpack("<BBi", payload)))
        return self._query_event()

    @staticmethod
    def _valid_instruction(decoded) -> bool:
        if decoded.type_code == 0b10:
            return (decoded.cond, decoded.supp, decoded.funct, decoded.rd, decoded.rh) == (0, 0, 0, 0, 0)
        if decoded.cond not in CONDITION_NAMES or (decoded.type_code, decoded.funct) not in OPCODE_NAMES:
            return False
        if not decoded.is_immediate and decoded.operand2 & 0x1F:
            return False
        # Immediate load/store disagree with existing RTL; only register addresses
        # are supported by the checked profile, as by the current code generator.
        return not (decoded.type_code == 0b01 and decoded.is_immediate)

    def step(self) -> dict | None:
        self._schedule()
        if self.current_pid is None:
            return None
        pid = self.current_pid
        task = self.tasks[pid]
        pc_before = task.pc
        trace = {"cycle": self.cycles, "pid": pid, "pc_before": pc_before,
                 "instruction": None, "event": "instruction", "errno": 0}
        self.cycles += 1

        def fault(number: int):
            self._terminate(pid, -number)
            trace.update(event="fault", errno=-number)

        if not 0 <= task.registers[29] <= STACK_TOP:
            fault(errno.EFAULT)
        elif task.pc == task.rom_length and task._at_end:
            self._terminate(pid, 0)
            trace["event"] = "exit"
        elif not 0 <= task.pc < task.rom_length:
            fault(errno.EFAULT)
        else:
            word = self.programs[pid][task.pc]
            trace["instruction"] = word
            decoded = decode_instruction(word)
            if not self._valid_instruction(decoded):
                fault(errno.EINVAL)
            elif not evaluate_condition(decoded.cond, task.flags):
                trace["write_condition"] = False
                task.pc += 1
                task._at_end = task.pc == task.rom_length
            else:
                trace["write_condition"] = True
                if decoded.type_code == 0b10:
                    service = decoded.operand2  # Unsigned, despite the legacy immediate decoder.
                    trace["service"] = service
                    task.pc += 1
                    task._at_end = task.pc == task.rom_length
                    if service == 0:
                        task.registers[0] = 0
                        task.state = READY
                        trace["event"] = "yield"
                    elif service == 1:
                        self._terminate(pid, task.registers[1])
                        trace["event"] = "exit"
                    elif service == 2:
                        task.registers[0] = pid
                    elif 3 <= service <= 10:
                        self._block(pid, service, tuple(task.registers[1:4]))
                        trace["event"] = "block"
                    else:
                        fault(38)  # Contract errno is POSIX ENOSYS, including on Windows.
                else:
                    self._execute(pid, decoded, trace, fault)

        if task.state in (RUNNING, READY) and task._at_end:
            self._terminate(pid, 0)
            trace["event"] = "exit"
        self._schedule()
        trace.update(pc_after=task.pc, state=task.state,
                     exit_code=task.exit_code, next_pid=self.current_pid)
        return trace

    def _execute(self, pid, decoded, trace, fault):
        task = self.tasks[pid]
        rh = task.registers[decoded.rh]
        ro = task.registers[decoded.ro]
        try:
            result, zero, negative = compute_alu_result(decoded, rh, ro, 0)
        except ZeroDivisionError:
            fault(errno.EDOM)
            return
        next_pc = task.pc + 1
        if decoded.should_branch:
            if decoded.should_branch_to_link:
                next_pc = task.link_register
            elif decoded.is_immediate:
                next_pc = task.pc + sign_extend(decoded.operand2, 10)
            else:
                next_pc = result
            if not 0 <= next_pc < task.rom_length:
                fault(errno.EFAULT)
                return
        address = None
        if decoded.type_code == 0b01:
            if not 0 <= ro < LOCAL_WORDS:
                fault(errno.EFAULT)
                return
            address = 128 + pid * LOCAL_WORDS + ro
            if decoded.load_bit:
                result = mask32(self.memory[address])
        writes_register = (decoded.type_code == 0b00 and decoded.funct < 9) or (
            decoded.type_code == 0b01 and decoded.load_bit
        )
        if writes_register and decoded.rd == 29 and not 0 <= result <= STACK_TOP:
            fault(errno.EFAULT)
            return
        if writes_register:
            task.registers[decoded.rd] = result
        elif address is not None:
            self.memory[address] = result
        if decoded.should_store_link:
            task.link_register = task.pc + 1
        task.pc = next_pc
        task._at_end = not decoded.should_branch and next_pc == task.rom_length
        if decoded.type_code == 0b00 and decoded.funct in (9, 10):
            if decoded.funct == 9:
                self._block(pid, 3, tuple(task.registers[1:4]), decoded.rd)
            else:
                self._block(pid, 4, (result, task.registers[2], task.registers[3]), None)
            trace.update(event="block", service=3 if decoded.funct == 9 else 4)
        elif decoded.set_cond_bit:
            task.flags[:] = [zero, negative, 0, 0]

    def run(self, max_steps: int) -> list[dict]:
        if type(max_steps) is not int or max_steps < 0:
            raise ValueError("max_steps must be a nonnegative integer")
        trace = []
        for _ in range(max_steps):
            event = self.step()
            if event is None:
                break
            trace.append(event)
        return trace
