"""Run from repository root: python -B -m unittest discover -s operating_system/tests -p test_kernel.py."""

import errno
import struct
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "compiler" / "codegen"))
from assembler import FullCode
from operating_system.kernel import (
    BLOCKED, COMPLETE, EVENT, MEM_READ, MEM_WRITE, POLL, READY, REG_READ,
    RUNNING, START, STATUS, TERMINATED, UNUSED, Machine,
)
from tools.run_machine_code import compute_alu_result, decode_instruction, to_signed32


def asm(*lines):
    code = FullCode(list(lines))
    if "Error" in code.response:
        raise AssertionError(code.response)
    return [int(word, 2) for word in code.full_code.splitlines()]


def service(number):
    # The existing assembler does not yet expose SYS. Only its new encoding is
    # constructed here; all ordinary instruction words come from FullCode.
    return (0b10 << 26) | number


def complete(machine, event, result=0):
    return machine.handle_command(COMPLETE, struct.pack(
        "<BBi", event["pid"], event["token"], result))


def memory_payload(pid, address, count, words=None):
    payload = struct.pack("<BHB", pid, address, count)
    if words is not None:
        payload += struct.pack("<" + "I" * len(words), *words)
    return payload


class KernelTests(unittest.TestCase):
    def assert_errno(self, number, function, *args):
        with self.assertRaises(OSError) as caught:
            function(*args)
        self.assertEqual(caught.exception.errno, number)

    def test_boot_and_constructor_limits(self):
        machine = Machine([asm("ret:"), [], asm("ret:")])
        self.assertEqual(len(machine.tasks), 4)
        self.assertEqual(len(machine.memory), 1024)
        self.assertEqual([task.state for task in machine.tasks], [RUNNING, UNUSED, READY, UNUSED])
        self.assertEqual([task.registers[29] for task in machine.tasks], [63] * 4)
        self.assertEqual([task.rom_base for task in machine.tasks[:3]], [0, 1, 1])
        for programs, images in [([[]] * 5, None), ([[0] * 4097], None),
                                 ([[-1]], None), ([[1 << 32]], None),
                                 ([[0]], []), ([[0]], [[0] * 225]),
                                 ([[0]], [[-1]])]:
            with self.subTest(programs=len(programs), images=images is not None):
                with self.assertRaises(ValueError):
                    Machine(programs, data_images=images)
        self.assertIsNone(Machine([]).step())

    def test_budget_does_not_preempt_or_interpret_legacy_ret_as_exit(self):
        machine = Machine([asm("addi: r4 = r4, 1", "ret:"), asm("ret:")])
        trace = machine.run(30)
        self.assertEqual(len(trace), 30)
        self.assertEqual({entry["pid"] for entry in trace}, {0})
        self.assertEqual(machine.tasks[0].registers[4], 1)
        self.assertEqual(machine.tasks[1].pc, 0)
        self.assertEqual(machine.tasks[0].state, RUNNING)
        with self.assertRaises(ValueError):
            machine.run(-1)

    def test_yield_preserves_every_register_link_flags_and_local_pc(self):
        program = [service(0)] + asm("ret:")
        machine = Machine([program] * 4)
        snapshots = []
        for pid, task in enumerate(machine.tasks):
            task.registers[:] = [100 * pid + register for register in range(32)]
            task.registers[29] = 63 - pid
            task.link_register = 700 + pid
            task.flags[:] = [pid & 1, (pid >> 1) & 1, 1, 1]
            snapshots.append((task.registers.copy(), task.link_register, task.flags.copy()))
        self.assertEqual([entry["pid"] for entry in machine.run(4)], [0, 1, 2, 3])
        self.assertEqual(machine.current_pid, 0)
        for pid, task in enumerate(machine.tasks):
            registers, link, flags = snapshots[pid]
            registers[0] = 0
            self.assertEqual(task.registers, registers)
            self.assertEqual(task.link_register, link)
            self.assertEqual(task.flags, flags)
            self.assertEqual(task.pc, 1)

    def test_round_robin_skips_unused_blocked_and_terminated(self):
        machine = Machine([[service(3)], [], [service(1)], [service(0), service(1)]])
        trace = machine.run(5)
        self.assertEqual([entry["pid"] for entry in trace], [0, 2, 3, 3])
        self.assertEqual([task.state for task in machine.tasks],
                         [BLOCKED, UNUSED, TERMINATED, TERMINATED])
        self.assertIsNone(machine.step())

    def test_all_external_services_capture_arguments_and_complete_only_r0(self):
        for number in range(3, 11):
            with self.subTest(service=number):
                machine = Machine([[service(number)] + asm("ret:")])
                task = machine.tasks[0]
                task.registers[:] = list(range(32))
                task.registers[29] = 63
                task.registers[1] = 0xFFFFFFFF
                task.link_register = 91
                task.flags[:] = [1, 1, 1, 1]
                before = task.registers.copy()
                self.assertEqual(machine.step()["event"], "block")
                event = machine.pending_events()[0]
                self.assertEqual(event["service"], number)
                self.assertEqual(event["args"], tuple(before[1:4]))
                self.assertEqual(task.registers, before)
                self.assertIsNone(machine.step())
                self.assertEqual(complete(machine, event, -7), bytes(4))
                before[0] = 0xFFFFFFF9
                self.assertEqual(task.registers, before)
                self.assertEqual(task.link_register, 91)
                self.assertEqual(task.flags, [1, 1, 1, 1])
                self.assertEqual(task.pc, 1)
                self.assertEqual(task.state, READY)
                self.assertEqual(machine.pending_events(), [])
                self.assertEqual(machine.step()["pid"], 0)

    def test_blocked_task_does_not_stop_peer_and_completion_does_not_preempt(self):
        machine = Machine([[service(3)] + asm("ret:"), asm("addi: r7 = r7, 1", "bi: -1")])
        machine.step()
        event = machine.pending_events()[0]
        self.assertEqual(machine.current_pid, 1)
        self.assertEqual([entry["pid"] for entry in machine.run(6)], [1] * 6)
        self.assertEqual(machine.tasks[1].registers[7], 3)
        complete(machine, event, 42)
        self.assertEqual(machine.tasks[0].state, READY)
        self.assertEqual(machine.step()["pid"], 1)

    def test_getpid_and_signed_exit(self):
        machine = Machine([[service(1)], [service(2)] + asm("movi: r1 = -5") + [service(1)]])
        machine.run(4)
        self.assertEqual(machine.tasks[1].registers[0], 1)
        self.assertEqual(machine.tasks[1].exit_code, -5)
        self.assertEqual(machine.tasks[1].state, TERMINATED)

    def test_legacy_in_out_correct_destinations_and_condition(self):
        machine = Machine([asm("in: r8", "out: r8", "ret:")])
        task = machine.tasks[0]
        task.registers[0] = 99
        task.flags[:] = [1, 0, 1, 0]
        task.link_register = 17
        machine.step()
        complete(machine, machine.pending_events()[0], -123)
        self.assertEqual(task.registers[8], 0xFFFFFF85)
        self.assertEqual(task.registers[0], 99)
        machine.step()
        event = machine.pending_events()[0]
        self.assertEqual((event["service"], event["args"][0]), (4, 0xFFFFFF85))
        complete(machine, event)
        self.assertEqual(task.registers[0], 99)
        self.assertEqual(task.registers[8], 0xFFFFFF85)
        self.assertEqual(task.flags, [1, 0, 1, 0])
        self.assertEqual(task.link_register, 17)
        for instruction in ("outeq: r8", "inseq: r8"):
            machine = Machine([asm(instruction, "ret:")])
            machine.tasks[0].registers[0] = 99
            self.assertFalse(machine.step()["write_condition"])
            self.assertEqual(machine.pending_events(), [])
            self.assertEqual(machine.tasks[0].registers[0], 99)
        machine = Machine([asm("outi: -9", "ret:")])
        machine.step()
        self.assertEqual(to_signed32(machine.pending_events()[0]["args"][0]), -9)
        machine = Machine([asm("outneq: r8", "ret:")])
        machine.tasks[0].registers[8] = 7
        self.assertTrue(machine.step()["write_condition"])
        self.assertEqual(machine.pending_events()[0]["args"][0], 7)

    def test_event_queries_are_persistent_fair_and_return_copies(self):
        machine = Machine([[service(3), service(1)]] * 4)
        machine.run(4)
        events = machine.pending_events()
        events[0]["service"] = 999
        self.assertEqual(machine.pending_events()[0]["service"], 3)
        queries = [struct.unpack("<BBHIII", machine.handle_command(EVENT, b"")) for _ in range(8)]
        self.assertEqual([query[0] for query in queries], [0, 1, 2, 3] * 2)
        self.assertEqual(queries[:4], queries[4:])
        complete(machine, machine.pending_events()[1])
        self.assertEqual([machine.handle_command(EVENT, b"")[0] for _ in range(3)], [0, 2, 3])

    def test_timeout_and_stale_tokens_across_requests_and_restart(self):
        machine = Machine([[service(3), service(3), service(1)]])
        machine.step()
        first = machine.pending_events()[0]
        self.assert_errno(errno.EINVAL, machine.expire_io, 0, first["token"] ^ 1)
        self.assert_errno(errno.EINVAL, machine.expire_io, 0, first["token"], 0)
        self.assertEqual(machine.expire_io(0, first["token"]), 0)
        self.assertEqual(to_signed32(machine.tasks[0].registers[0]), -110)
        self.assertEqual(machine.tasks[0].state, READY)
        self.assert_errno(errno.EINVAL, complete, machine, first)
        machine.step()
        second = machine.pending_events()[0]
        self.assertNotEqual(first["token"], second["token"])
        self.assert_errno(errno.EINVAL, complete, machine, first)
        complete(machine, second)
        machine.step()
        machine.handle_command(START, b"\x00")
        machine.step()
        third = machine.pending_events()[0]
        self.assertNotEqual(second["token"], third["token"])
        self.assert_errno(errno.EINVAL, complete, machine, second)
        complete(machine, third)

    def test_token_is_u8_and_wrap_is_bounded_not_permanent_protection(self):
        machine = Machine([[service(3)] + asm("bi: -1")])
        tokens = []
        for _ in range(257):
            machine.step()
            event = machine.pending_events()[0]
            tokens.append(event["token"])
            complete(machine, event)
            machine.step()
        self.assertEqual(len(set(tokens[:256])), 256)
        self.assertEqual(tokens[0], tokens[256])

    def test_partition_translation_and_restart_data_image(self):
        program = asm("movi: r6 = 223", "movi: r7 = -9", "store: [r6] = r7",
                      "load: r8 = [r6]") + [service(0), service(1)]
        programs = [program, program]
        images = [[5] * 224, [6] * 224]
        machine = Machine(programs, data_images=images)
        programs[0][0] = 0
        images[0][0] = 999
        machine.run(10)
        self.assertEqual(machine.tasks[0].registers[8], 0xFFFFFFF7)
        self.assertEqual(machine.tasks[1].registers[8], 0xFFFFFFF7)
        self.assertEqual(machine.memory[351], 0xFFFFFFF7)
        self.assertEqual(machine.memory[575], 0xFFFFFFF7)
        self.assertEqual(machine.memory[:128], [0] * 128)
        self.assertEqual(machine.memory[128], 5)
        self.assertEqual(machine.memory[352], 6)
        machine.run(2)
        task = machine.tasks[0]
        task.flags[:] = [1] * 4
        task.link_register = 88
        machine.memory[128:352] = [999] * 224
        self.assertEqual(machine.handle_command(START, b"\x00"), bytes(4))
        self.assertEqual(task.state, READY)
        self.assertEqual(task.registers, [0] * 29 + [63, 0, 0])
        self.assertEqual((task.pc, task.link_register, task.exit_code), (0, 0, 0))
        self.assertEqual(task.flags, [0] * 4)
        self.assertEqual(machine.memory[128:352], [5] * 224)
        self.assertEqual(machine.memory[575], 0xFFFFFFF7)

    def test_data_boot_without_autostart_and_sparse_image_padding(self):
        machine = Machine([asm("ret:")], auto_start=False, data_images=[[1, 2]])
        self.assertEqual(machine.memory[128:352], [0] * 224)
        self.assertIsNone(machine.step())
        machine.handle_command(START, b"\x00")
        self.assertEqual(machine.memory[128:352], [1, 2] + [0] * 222)
        self.assertEqual(machine.tasks[0].registers[29], 63)

    def test_cpu_loads_globals_from_each_boot_image(self):
        program = asm("movi: r6 = 64", "load: r7 = [r6]") + [service(0), service(1)]
        machine = Machine([program, program], data_images=[
            [0] * 64 + [0xFFFFFFFF], [0] * 64 + [1234]])
        machine.run(6)
        self.assertEqual(machine.tasks[0].registers[7], 0xFFFFFFFF)
        self.assertEqual(machine.tasks[1].registers[7], 1234)

    def test_local_branch_link_software_return_and_flags(self):
        program = asm("bli: 2", "bi: 4", "movi: r28 = 4", "b: r28", "b: r10", "ret:")
        machine = Machine([[service(1)], program])
        machine.tasks[1].registers[10] = 1
        self.assertEqual([entry["pc_after"] for entry in machine.run(5)][1:], [2, 3, 4, 1])
        self.assertEqual(machine.tasks[1].link_register, 1)
        self.assertEqual(machine.tasks[1].registers[28], 4)
        machine = Machine([asm("subis: r5 = r0, 1", "addeqi: r6 = r0, 9", "addlti: r7 = r0, 8")])
        machine.run(3)
        self.assertEqual(machine.tasks[0].flags, [0, 1, 0, 0])
        self.assertEqual(machine.tasks[0].registers[6:8], [0, 8])

    def test_dedicated_link_return_uses_old_link_for_ll(self):
        # L/LL are hardware instructions absent from the assembler interface.
        for funct in (4, 12):
            with self.subTest(funct=funct):
                machine = Machine([[(3 << 26) | (funct << 20)] + asm("ret:", "ret:", "ret:")])
                machine.tasks[0].link_register = 3
                self.assertEqual(machine.step()["pc_after"], 3)
                self.assertEqual(machine.tasks[0].link_register, 1 if funct == 12 else 3)

    def test_alu_matches_existing_signed_wrapping_and_flags(self):
        for line in ("addis: r5 = r1, 3", "subis: r5 = r1, 3", "mulis: r5 = r1, 3",
                     "divis: r5 = r1, 3", "andis: r5 = r1, 3", "oris: r5 = r1, 3",
                     "xoris: r5 = r1, 3", "nots: r5 = r1", "mov: r5 = r1"):
            with self.subTest(line=line):
                words = asm(line, "ret:")
                machine = Machine([words])
                machine.tasks[0].registers[1] = 0x80000001
                decoded = decode_instruction(words[0])
                expected, zero, negative = compute_alu_result(
                    decoded, machine.tasks[0].registers[decoded.rh],
                    machine.tasks[0].registers[decoded.ro], 0)
                machine.step()
                self.assertEqual(machine.tasks[0].registers[5], expected)
                if decoded.set_cond_bit:
                    self.assertEqual(machine.tasks[0].flags, [zero, negative, 0, 0])

    def test_faults_are_observable_and_schedule_peer(self):
        cases = [(asm("divi: r5 = r0, 0"), -33),
                 (asm("movi: r6 = 224", "load: r7 = [r6]"), -14),
                 (asm("movi: r6 = -1", "store: [r6] = r0"), -14),
                 (asm("bi: -1"), -14), (asm("bi: 1"), -14),
                 (asm("movi: r29 = -1"), -14), (asm("movi: r29 = 64"), -14),
                 ([0x00F00000], -22), ([0xF0000000], -22),
                 ([service(1023)], -38)]
        for program, code in cases:
            with self.subTest(program=program):
                machine = Machine([program, asm("ret:")])
                trace = machine.run(len(program))
                self.assertEqual(trace[-1]["event"], "fault")
                self.assertEqual(trace[-1]["errno"], code)
                self.assertEqual(machine.tasks[0].exit_code, code)
                self.assertEqual(machine.tasks[0].state, TERMINATED)
                self.assertEqual(machine.current_pid, 1)
                self.assertEqual(machine.memory, [0] * 1024)
        machine = Machine([asm("ret:")])
        machine.tasks[0].pc = 1
        self.assertEqual(machine.step()["errno"], -14)

    def test_faults_do_not_partially_commit_register_link_flags_or_memory(self):
        for line in ("divis: r5 = r1, 0", "bli: -1", "subis: r29 = r29, 64",
                     "loads: r29 = [r6]", "store: [r6] = r1"):
            with self.subTest(line=line):
                machine = Machine([asm(line, "ret:")])
                task = machine.tasks[0]
                task.registers[1] = 71
                task.registers[5] = 83
                task.registers[6] = 224 if line.startswith("store") else 64
                machine.memory[192] = 100
                task.link_register = 23
                task.flags[:] = [1, 1, 1, 1]
                before = (task.registers.copy(), task.flags.copy(), task.link_register,
                          task.pc, machine.memory.copy())
                self.assertEqual(machine.step()["event"], "fault")
                self.assertEqual((task.registers, task.flags, task.link_register,
                                  task.pc, machine.memory), before)

    def test_sys_reserved_bits_invalid_and_unsigned_id(self):
        for bit in (10, 15, 20, 24, 25, 28):
            with self.subTest(bit=bit):
                machine = Machine([[service(0) | (1 << bit)]])
                self.assertEqual(machine.step()["errno"], -22)
        machine = Machine([[service(512)]])
        self.assertEqual(machine.step()["service"], 512)
        self.assertEqual(machine.tasks[0].exit_code, -38)

    def test_condition_false_division_and_memory_do_not_fault_or_update_flags(self):
        machine = Machine([asm("diveqi: r5 = r0, 0", "loadeq: r7 = [r6]", "ret:")])
        machine.tasks[0].registers[6] = 999
        machine.tasks[0].flags[:] = [0, 1, 1, 1]
        self.assertEqual([entry["errno"] for entry in machine.run(2)], [0, 0])
        self.assertEqual(machine.tasks[0].flags, [0, 1, 1, 1])

    def test_stack_boundary_and_fallthrough_after_idle_completion(self):
        machine = Machine([asm("movi: r29 = 0", "movi: r29 = 63")])
        machine.run(2)
        self.assertEqual(machine.tasks[0].state, TERMINATED)
        self.assertEqual(machine.tasks[0].exit_code, 0)
        machine = Machine([[service(3)]])
        machine.step()
        complete(machine, machine.pending_events()[0], 4)
        self.assertEqual(machine.tasks[0].state, READY)
        self.assertEqual(machine.step()["event"], "exit")
        self.assertEqual(machine.tasks[0].exit_code, 0)
        self.assertIsNone(machine.step())

    def test_status_register_read_layout(self):
        machine = Machine([[service(1)]])
        task = machine.tasks[0]
        task.registers[1] = 0xFFFFFFFF
        task.registers[31] = 0x12345678
        task.link_register = 123
        task.flags[:] = [1, 0, 1, 1]
        machine.step()
        payload = machine.handle_command(STATUS, b"")
        self.assertEqual(len(payload), 36)
        self.assertEqual(struct.unpack("<BIi", payload[:9]), (TERMINATED, 1, -1))
        self.assertEqual(payload[9:], bytes(27))
        for register, value in ((31, 0x12345678), (32, 1), (33, 123), (34, 13)):
            self.assertEqual(machine.handle_command(REG_READ, bytes([0, register])), struct.pack("<I", value))
        self.assert_errno(errno.EINVAL, machine.handle_command, REG_READ, b"\x00\x23")
        self.assert_errno(errno.EINVAL, machine.handle_command, REG_READ, b"\x04\x00")

    def test_start_busy_and_missing_program(self):
        machine = Machine([[service(3), service(1)], asm("ret:")])
        for pid in (0, 1):
            self.assert_errno(errno.EBUSY, machine.handle_command, START, bytes([pid]))
        machine.step()
        event = machine.pending_events()[0]
        self.assert_errno(errno.EBUSY, machine.handle_command, START, b"\x00")
        self.assertEqual(machine.pending_events(), [event])
        self.assert_errno(errno.EINVAL, machine.handle_command, START, b"\x03")

    def test_mem_read_write_ranges_permissions_and_atomicity(self):
        machine = Machine([[service(3), service(1)], asm("ret:")])
        for pid in (0, 1):
            self.assert_errno(errno.EBUSY, machine.handle_command, MEM_WRITE,
                              memory_payload(pid, 0, 1, [7]))
        machine.step()
        for pid in (0, 2, 3):
            words = [0xFFFFFFFF, pid]
            self.assertEqual(machine.handle_command(MEM_WRITE, memory_payload(pid, 222, 2, words)), bytes(4))
            self.assertEqual(machine.handle_command(MEM_READ, memory_payload(pid, 222, 2)),
                             struct.pack("<II", *words))
        complete(machine, machine.pending_events()[0])
        machine.tasks[1].state = TERMINATED
        machine.handle_command(MEM_WRITE, memory_payload(1, 214, 10, list(range(10))))
        self.assertEqual(machine.handle_command(MEM_READ, memory_payload(1, 214, 10)),
                         struct.pack("<10I", *range(10)))
        for opcode in (MEM_READ, MEM_WRITE):
            for pid, address, count, code in ((4, 0, 1, errno.EINVAL), (0, 0, 0, errno.EINVAL),
                                              (0, 0, 11, errno.EINVAL), (0, 224, 1, errno.EFAULT),
                                              (0, 223, 2, errno.EFAULT), (0, 65535, 1, errno.EFAULT)):
                before = machine.memory.copy()
                payload = memory_payload(pid, address, count, [1] * count if opcode == MEM_WRITE else None)
                self.assert_errno(code, machine.handle_command, opcode, payload)
                self.assertEqual(machine.memory, before)
        self.assertEqual(machine.memory[:128], [0] * 128)

    def test_malformed_commands_never_mutate_state(self):
        machine = Machine([[service(3), service(1)]])
        machine.step()
        before = (machine.memory.copy(), machine.tasks[0].registers.copy(), machine.pending_events())
        for opcode, payload in ((99, b""), (STATUS, b"x"), (START, b""), (START, b"\x00\x01"),
                                (REG_READ, b"\x00"), (MEM_READ, b"\x00\x00\x00"),
                                (MEM_WRITE, memory_payload(0, 0, 2, [1])), (COMPLETE, bytes(5)),
                                (COMPLETE, struct.pack("<BBi", 4, 0, 0)), (EVENT, b"x")):
            with self.subTest(opcode=opcode, payload=payload):
                self.assert_errno(errno.EINVAL, machine.handle_command, opcode, payload)
                self.assertEqual((machine.memory, machine.tasks[0].registers, machine.pending_events()), before)
        self.assertEqual(machine.handle_command(POLL, b""), b"")
        self.assertEqual(Machine([]).handle_command(EVENT, b""), b"")


if __name__ == "__main__":
    unittest.main()
