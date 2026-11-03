"""Instruction-level test bench, not a PC implementation of the kernel.

Scheduling and filesystem policy are executed from the compiled C-minus ROM.
The peripheral below stands in for the Arduino only during automated tests.
"""

from collections import deque

from tools.run_machine_code import (
    compute_alu_result, decode_instruction, evaluate_condition,
    mask32, sign_extend, to_signed32,
)


class BenchPeripheral:
    def __init__(self, blocks=None):
        self.blocks = [bytearray(block) for block in blocks] if blocks is not None else None
        self.outgoing = deque()
        self.inputs = {}
        self.waiting = {}
        self.lines = {}
        self.text = bytearray()
        self.outputs = []
        self.commands = []
        self.packet = []
        self.expected = 0

    def feed_input(self, pid, value):
        self.inputs.setdefault(pid, deque()).append(value)
        self._deliver_inputs()

    def _deliver_inputs(self):
        for pid, header in list(self.waiting.items()):
            line = ((header >> 16) & 255) in (6, 9)
            values = self.lines.get(pid) if line else self.inputs.get(pid)
            if values:
                datum = values.popleft()
                if line:
                    valid = len(datum) <= 63 and all(c == 9 or 32 <= c <= 126 for c in datum)
                    self._reply(header, 0 if valid else -22,
                                [*datum, *([0] * (64 - len(datum)))] if valid else ())
                else:
                    self._reply(header, 0, [datum])
                del self.waiting[pid]

    def feed_line(self, pid, line):
        datum = line.encode('ascii') if isinstance(line, str) else bytes(line)
        self.lines.setdefault(pid, deque()).append(datum)
        self._deliver_inputs()

    def _reply(self, header, status, values=()):
        self.outgoing.extend(mask32(word) for word in
                             [0xD0000000 | (header & 0xFFFFFF), status, *values])

    def receive(self):
        self._deliver_inputs()
        return self.outgoing.popleft() if self.outgoing else 0xFFFFFFFF

    def send(self, word):
        word = mask32(word)
        if not self.packet:
            if word & 0xFF000000 != 0xC0000000:
                return 1
            operation = (word >> 16) & 255
            self.expected = {1: 1, 2: 2, 3: 2, 4: 66, 5: 1, 6: 1, 7: 34, 8: 1, 9: 34}.get(operation, 1)
        self.packet.append(word)
        if len(self.packet) == self.expected:
            packet, self.packet = self.packet, []
            self._execute(packet)
        return 1

    def _execute(self, packet):
        header = packet[0]
        operation, pid = (header >> 16) & 255, (header >> 8) & 255
        self.commands.append(tuple(packet))
        if pid > 3:
            self._reply(header, -22)
        elif operation in (1, 6):
            self.waiting[pid] = header
            self._deliver_inputs()
        elif operation == 2:
            self.outputs.append((pid, to_signed32(packet[1])))
            self._reply(header, 0)
        elif operation in (7, 9):
            size = packet[1]
            if size > 32 or any(value > 255 for value in packet[2:]):
                self._reply(header, -22)
            elif operation == 9 and self.waiting:
                self._reply(header, -16)
            else:
                self.text.extend(packet[2:2 + size])
                if operation == 9:
                    self.waiting[pid] = header
                    self._deliver_inputs()
                else:
                    self._reply(header, 0)
        elif operation == 8:
            self._reply(header, 0, [2])
        elif operation == 5:
            self.blocks = [bytearray(64) for _ in range(7)]
            self._reply(header, 0)
        elif operation in (3, 4):
            block = packet[1]
            if self.blocks is None:
                self._reply(header, -5)
            elif block >= 7:
                self._reply(header, -22)
            elif operation == 3:
                self._reply(header, 0, self.blocks[block])
            elif any(value > 255 for value in packet[2:]):
                self._reply(header, -22)
            else:
                self.blocks[block][:] = bytes(packet[2:])
                self._reply(header, 0)
        else:
            self._reply(header, -38)


class CPU:
    """One original architectural context; no PID table or Python scheduler."""

    def __init__(self, manifest, peripheral=None):
        self.rom = list(manifest['words'])
        self.memory = list(manifest['data'])
        self.memory += [0] * (2048 - len(self.memory))
        self.registers = [0] * 32
        self.flags = [0] * 4
        self.link = 0
        self.pc = 0
        self.steps = 0
        self.switches = []
        self.peripheral = peripheral or BenchPeripheral()

    def _address(self, address):
        if not 0 <= address < len(self.memory):
            raise RuntimeError(f'RAM address {address} outside test target')
        return address

    def step(self):
        if not 0 <= self.pc < len(self.rom):
            raise RuntimeError(f'PC {self.pc} outside installed ROM')
        instruction = decode_instruction(self.rom[self.pc])
        next_pc = self.pc + 1
        if evaluate_condition(instruction.cond, self.flags):
            a = self.registers[instruction.rh]
            b = mask32(sign_extend(instruction.operand2, 10)) if instruction.is_immediate else self.registers[instruction.ro]
            if instruction.type_code == 2:
                if instruction.supp or instruction.cond:
                    raise RuntimeError('noncanonical software extension')
                if instruction.funct == 1:
                    save, load = a, self.registers[instruction.ro]
                    overlap = save != load and max(save, load) < min(save, load) + 35
                    if save + 34 >= 2048 or load + 34 >= 2048 or overlap:
                        self.registers[0] = mask32(-14)
                    else:
                        self.memory[save:save + 35] = [*self.registers, next_pc, self.link,
                                                      sum(bit << n for n, bit in enumerate(self.flags))]
                        context = self.memory[load:load + 35]
                        self.registers = context[:32]
                        next_pc, self.link = context[32:34]
                        self.flags = [(context[34] >> n) & 1 for n in range(4)]
                        self.switches.append((self.steps, save, load, next_pc))
                elif instruction.funct == 2:
                    self.registers[instruction.rd] = self.peripheral.receive()
                elif instruction.funct == 3:
                    self.registers[instruction.rd] = self.peripheral.send(a)
                elif instruction.funct == 4:
                    self.peripheral._deliver_inputs()
                    self.registers[instruction.rd] = int(bool(self.peripheral.outgoing))
                else:
                    raise RuntimeError('hardware-scheduled SYS is not software OS ISA')
            elif instruction.type_code == 0:
                if instruction.funct in (9, 10):
                    raise RuntimeError('blocking legacy IN/OUT must not occur in software kernel')
                result, zero, negative = compute_alu_result(
                    instruction, a, self.registers[instruction.ro], 0)
                self.registers[instruction.rd] = result
                if instruction.set_cond_bit:
                    self.flags = [zero, negative, 0, 0]
            elif instruction.type_code == 1:
                address = self._address(self.registers[instruction.ro])
                if instruction.load_bit:
                    self.registers[instruction.rd] = self.memory[address]
                else:
                    self.memory[address] = a
            elif instruction.type_code == 3:
                if instruction.should_store_link:
                    self.link = next_pc
                if instruction.should_branch_to_link:
                    next_pc = self.link
                elif instruction.is_immediate:
                    next_pc = self.pc + sign_extend(instruction.operand2, 10)
                else:
                    next_pc = self.registers[instruction.ro]
        self.pc = next_pc
        self.steps += 1

    def run(self, steps):
        for _ in range(steps):
            self.step()

