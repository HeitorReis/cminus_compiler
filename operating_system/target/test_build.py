import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from operating_system.target import build
from assembler import FullCode
from codegen import generate_assembly
from constants import SOFTWARE_OS_INTRINSICS
from tools import run_machine_code as runner


TASKS = ["task0:", "return", "task1:", "return", "task2:", "return"]


def assembly_for(ir, **profiles):
    with contextlib.redirect_stdout(io.StringIO()):
        return generate_assembly(ir, **profiles)


def run_plain_instructions(assembly):
    """Exercise ordinary ISA lowering with boot RAM; CTX/RX/TX need target tests."""
    machine = FullCode(assembly.splitlines(), software_os=True, data_limit=1024)
    if machine.response != "-> Success":
        raise AssertionError(machine.response)
    state_type = runner.ProcessorState

    def state_with_boot_data(**kwargs):
        if not kwargs:
            kwargs["data_memory"] = machine.data_image + [0] * (2048 - len(machine.data_image))
        return state_type(**kwargs)

    with mock.patch.object(runner, "DATA_MEMORY_WORDS", 2048), \
            mock.patch.object(runner, "INSTRUCTION_MEMORY_WORDS", 4096), \
            mock.patch.object(runner, "ProcessorState", side_effect=state_with_boot_data):
        result = runner.run_machine_code(machine.text_words, max_cycles=10000)
    return machine, result


class CodegenTests(unittest.TestCase):
    def test_available_is_the_fifth_software_intrinsic_and_spills_live_temps(self):
        self.assertEqual(SOFTWARE_OS_INTRINSICS,
                         {'hw_switch', 'hw_poll', 'hw_send', 'hw_entry', 'hw_available',
                          'hw_arm', 'hw_map', 'hw_install', 'hw_trap', 'hw_cause',
                          'hw_read', 'hw_write'})
        assembly = assembly_for(["main:", "t0 := 8 + 9",
                                 "t1 := call hw_available, 0", "t2 := t0 + t1",
                                 "return t2"], software_os=True)
        before, after = assembly.split("\tavail: r0")
        self.assertIn("store: [r30]", before)
        self.assertIn("load:", after)
        self.assertNotIn("\trx:", assembly)
        self.assertNotIn("\tsys:", assembly)
        with self.assertRaisesRegex(ValueError, "hw_available expects 0 arguments"):
            assembly_for(["main:", "arg 1", "t0 := call hw_available, 1", "return t0"],
                         software_os=True)
        ir = ["hw_available:", "return 1", "main:",
              "t0 := call hw_available, 0", "return t0"]
        for profile in ({}, {"microos": True}):
            assembly = assembly_for(ir, **profile)
            self.assertIn("\tbl: hw_available", assembly)
            self.assertNotIn("\tavail:", assembly)

    def test_profiles_are_explicit_and_exclusive(self):
        ir = ["main:", "t0 := call input, 0", "arg t0", "call output, 1", "return"]
        legacy = assembly_for(ir)
        self.assertEqual(legacy, assembly_for(ir, software_os=False, microos=False))
        self.assertIn("\tin:", legacy)
        self.assertIn("\tout:", legacy)
        self.assertIn("\tsys: 3", assembly_for(ir, microos=True))
        with self.assertRaisesRegex(ValueError, "mutually exclusive"):
            assembly_for(ir, microos=True, software_os=True)

    def test_kernel_io_and_yield_use_normal_calls(self):
        ir = ["input:", "return 7", "output:", "param v", "return",
              "yield:", "return", "main:", "t0 := call input, 0",
              "arg t0", "call output, 1", "call yield, 0", "return"]
        assembly = assembly_for(ir, software_os=True)
        for name in ("input", "output", "yield"):
            self.assertIn(f"\tbl: {name}", assembly)
        for opcode in ("sys:", "\tin:", "\tout:"):
            self.assertNotIn(opcode, assembly)
        self.assertIn("\tmovi: r29 = 2047", assembly)
        self.assertIn("\tmov: r31 = r29", assembly)

    def test_intrinsics_spill_temporaries_before_arguments_and_reload_after(self):
        ir = ["save := .space , 35", "next := .space , 35", "main:",
              "t0 := 8 + 9", "t1 := &save", "arg t1", "t2 := &next", "arg t2",
              "call hw_switch, 2", "t3 := call hw_poll, 0", "t4 := t0 + t3",
              "arg t4", "t5 := call hw_send, 1", "return t5"]
        assembly = assembly_for(ir, software_os=True)
        self.assertIn("\tctx: r1, r2", assembly)
        self.assertIn("\trx: r0", assembly)
        self.assertIn("\ttx: r0, r1", assembly)
        before, after = assembly.split("\tctx: r1, r2")
        self.assertIn("\tstore: [r30]", before)
        self.assertIn("\tload:", after)
        machine = FullCode(assembly.splitlines(), software_os=True, data_limit=1024)
        self.assertEqual(machine.response, "-> Success")

    def test_entry_lookup_runs_for_all_indices_and_points_to_task_prologue(self):
        for index in (-1, 0, 1, 2, 3, 700):
            with self.subTest(index=index):
                assembly = assembly_for([*TASKS, "main:", f"arg {index}",
                                         "t0 := call hw_entry, 1", "return t0"], software_os=True)
                machine, result = run_plain_instructions(assembly)
                expected = machine.text_labels[f"task{index}"] if 0 <= index < 3 else -22
                self.assertEqual(runner.to_signed32(result.state.registers[0]), expected)
                for task in ("task0", "task1", "task2"):
                    self.assertEqual(runner.decode_instruction(
                        machine.text_words[machine.text_labels[task]]).funct, 1)

    def test_local_arrays_calls_and_large_immediates_execute(self):
        ir = ["sum:", "param a", "t0 := a + 700", "return t0", "main:",
              "local := .space , 3", "t1 := &local", "t2 := t1 + 2", "*t2 := 11",
              "arg 7", "t3 := call sum, 1", "t4 := &local", "t5 := t4 + 2",
              "t6 := *t5", "t7 := t3 + t6", "return t7"]
        _, result = run_plain_instructions(assembly_for(ir, software_os=True))
        self.assertEqual(result.state.registers[0], 718)

    def test_frame_limits_count_header_and_actual_spills(self):
        assembly_for(["main:", "a := .space , 255", "return"], software_os=True)
        for ir in (["main:", "a := .space , 256", "return"],
                   ["f:", "a := .space , 254", "return", "main:", "return"]):
            with self.subTest(ir=ir):
                with self.assertRaisesRegex(ValueError, "stack frame.*256.*255"):
                    assembly_for(ir, software_os=True)

    def test_static_limit_and_large_global_literal_addresses(self):
        _, _, data = build.assemble_program(
            ["a := .space , 958", "main:", "return 700"])
        self.assertEqual(len(data), 2048)
        self.assertIn(700, data[:1024])
        self.assertIn(2047, data[:1024])
        self.assertEqual(data[1024:], [0] * 1024)
        with self.assertRaisesRegex(ValueError, "globals.*1025.*1024"):
            build.assemble_program(["a := .space , 961", "main:", "return"])
        with self.assertRaisesRegex(ValueError, "1024|limit"):
            build.assemble_program(["a := .space , 960", "main:", "return 700"])

    def test_boolean_guard_after_intrinsic_uses_a_fresh_comparison(self):
        assembly = assembly_for(["main:", "t0 := call hw_poll, 0",
                                 "if_false t0 goto L0", "L0:", "return"], software_os=True)
        self.assertIn("\tsubs: r0", assembly)
        self.assertIn("\tbieq: L0", assembly)

    def test_copying_a_global_keeps_both_assignments_in_memory(self):
        from operating_system.target.model import CPU

        ir = ["x := .word , 0", "y := .word , 0", "main:",
              "x := 7", "y := x", "return"]
        _, words, data = build.assemble_program(ir)
        cpu = CPU({"words": words, "data": data})
        cpu.run(100)
        self.assertEqual(cpu.memory[64:66], [7, 7])


class ImageTests(unittest.TestCase):
    def test_shell_and_numeric_resolve_explicit_sources_without_mixing(self):
        source = build.ROOT / 'operating_system/target/kernel.cm'
        numeric = build.resolve_sources([source])
        shell = build.resolve_sources([source], 'shell')
        self.assertEqual([p.name for p in numeric], ['kernel.cm', 'demo.cm', 'scheduler.cm'])
        self.assertEqual([p.name for p in shell], ['kernel.cm', 'shell.cm', 'scheduler.cm'])
        with self.assertRaisesRegex(ValueError, 'canonical kernel'):
            build.resolve_sources([source.with_name('other.cm')], 'shell')

    def test_one_image_has_padded_rom_ram_and_task_labels(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "image.ir"
            source.write_text("\n".join([*TASKS, "main:", "arg 1",
                                         "t0 := call hw_entry, 1", "return t0"]), encoding="ascii")
            output = Path(directory) / "output"
            manifest = build.build_image([source], output)
            self.assertEqual(manifest["profile"], "software-os")
            self.assertEqual(manifest["ram_depth"], 2048)
            self.assertEqual(len(manifest["words"]), 4096)
            self.assertEqual(len(manifest["data"]), 2048)
            self.assertEqual(manifest["context_words"], 35)
            self.assertEqual(manifest["tasks"][1]["stack_range"], [1280, 1535])
            self.assertEqual(manifest["tasks"][2]["entry_pc"], manifest["text_labels"]["task2"])
            self.assertEqual(json.loads((output / "manifest.json").read_text()), manifest)
            for name, depth in (("rom", 4096), ("ram", 2048)):
                self.assertEqual(len((output / f"{name}.hex").read_text().splitlines()), depth)
                self.assertIn(f"DEPTH = {depth};", (output / f"{name}.mif").read_text())

    def test_rom_limits_are_checked_after_assembler_expansion(self):
        ir = ["main:", "return"]
        _, words, _ = build.assemble_program(ir)
        with self.assertRaisesRegex(ValueError, rf"{len(words)} ROM words; limit is 1"):
            build.assemble_program(ir, rom_depth=1)
        for depth in (0, 1000, 8193, 16384):
            with self.subTest(depth=depth):
                with self.assertRaisesRegex(ValueError, "power of two"):
                    build.assemble_program(ir, rom_depth=depth)
        build.assemble_program(ir, rom_depth=8192)


class FrontendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frontend = build.build_frontend()

    def compile_text(self, source):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.cm"
            path.write_text(source, encoding="ascii")
            return build.compile_source(path, frontend=self.frontend)

    def test_only_hardware_builtins_are_predeclared(self):
        for source in (
            "void main(void) { yield(); }",
            "void main(void) { input(); }",
            "void main(void) { output(1); }",
            "void main(void) { os_close(1); }",
        ):
            with self.subTest(source=source):
                with self.assertRaisesRegex(ValueError, "undeclared function"):
                    self.compile_text(source)

    def test_kernel_defines_io_and_yield_and_calls_intrinsics(self):
        source = """
int saved[35];
int next[35];
int input(void) { if (hw_available() == 0) return 0 - 1; return hw_poll(); }
void output(int v) { hw_send(v); }
void yield(void) { hw_switch(saved, next); }
void task0(void) { return; }
void task1(void) { return; }
void task2(void) { return; }
void main(void) { int pc; pc = hw_entry(2); output(input()); yield(); }
"""
        ir = self.compile_text(source)
        assembly, _, data = build.assemble_program(ir)
        self.assertEqual(len(data), 2048)
        self.assertIn("ctx: r1, r2", assembly)
        self.assertIn("rx: r0", assembly)
        self.assertIn("avail: r0", assembly)
        self.assertIn("tx: r0, r1", assembly)
        self.assertNotIn("sys:", assembly)

    def test_intrinsic_types_arity_and_redefinition_fail(self):
        for source in (
            "void main(void) { hw_switch(1, 2); }",
            "void main(void) { hw_poll(1); }",
            "void main(void) { hw_available(1); }",
            "void main(void) { hw_send(); }",
            "void main(void) { int a[35]; hw_entry(a); }",
            "int hw_poll(void) { return 1; } void main(void) { return; }",
            "int hw_available(void) { return 1; } void main(void) { return; }",
            "void main(void) { int a[1]; hw_available(a); }",
        ):
            with self.subTest(source=source):
                with self.assertRaisesRegex(ValueError, "expects|expected|redeclared"):
                    self.compile_text(source)

    def test_available_does_not_consume_negative_one_rx_data(self):
        from operating_system.target.model import CPU, BenchPeripheral

        source = """
int ready[3];
int datum;
void main(void) {
    ready[0] = hw_available();
    ready[1] = hw_available();
    datum = hw_poll();
    ready[2] = hw_available();
}
"""
        assembly, words, data = build.assemble_program(self.compile_text(source))
        machine = FullCode(assembly.splitlines(), software_os=True, data_limit=1024)
        for pending in ([], [0xFFFFFFFF]):
            with self.subTest(pending=pending):
                peripheral = BenchPeripheral()
                peripheral.outgoing.extend(pending)
                cpu = CPU({"words": words, "data": data}, peripheral)
                cpu.run(500)
                ready = machine.data_labels["var_ready"]
                self.assertEqual(cpu.memory[ready:ready + 3], [int(bool(pending))] * 2 + [0])
                self.assertEqual(cpu.memory[machine.data_labels["var_datum"]], 0xFFFFFFFF)
                self.assertFalse(peripheral.outgoing)

    def test_compiled_context_switch_restores_nested_calls_and_local_array(self):
        from operating_system.target.model import CPU

        source = """
int saved[35];
int next[35];
int result;
int suspended(int value) {
    int local[3];
    local[2] = value;
    hw_switch(next, saved);
    return local[2] + 700;
}
void task0(void) {
    result = suspended(17);
    hw_switch(next, saved);
    while (1) { }
}
void task1(void) { while (1) { } }
void task2(void) { while (1) { } }
void main(void) {
    int local;
    local = 9;
    next[29] = 1279;
    next[31] = 1279;
    next[32] = hw_entry(0);
    hw_switch(saved, next);
    result = local;
    hw_switch(saved, next);
    result = result + local;
    return;
}
"""
        assembly, words, data = build.assemble_program(self.compile_text(source))
        machine = FullCode(assembly.splitlines(), software_os=True, data_limit=1024)
        cpu = CPU({"words": words, "data": data})
        cpu.run(2000)
        self.assertEqual(cpu.memory[machine.data_labels["var_result"]], 726)
        self.assertEqual(len(cpu.switches), 4)
        self.assertEqual(cpu.switches[0][3], machine.text_labels["task0"])
        self.assertTrue(1792 <= cpu.registers[29] <= 2047)

    def test_nested_io_calls_preserve_outer_arguments_and_live_values(self):
        from operating_system.target.model import CPU

        source = """
int result;
int add(int left, int right) { return left + right; }
int input(void) { return hw_poll(); }
int output(int value) { return hw_send(value); }
void main(void) {
    result = add(10, add(output(7), input()));
    return;
}
"""
        assembly, words, data = build.assemble_program(self.compile_text(source))
        machine = FullCode(assembly.splitlines(), software_os=True, data_limit=1024)
        cpu = CPU({"words": words, "data": data})
        cpu.run(1500)
        self.assertEqual(cpu.memory[machine.data_labels["var_result"]], 10)
        self.assertEqual(cpu.switches, [])

    def test_word_and_space_are_valid_parameter_and_local_names(self):
        source = """
int result;
int send_word(int word) { return hw_send(word); }
int combine(int space) { int word; word = space + 7; return word; }
void main(void) {
    int word;
    int space[2];
    word = combine(10);
    space[1] = word;
    result = send_word(space[1]);
}
"""
        from operating_system.target.model import CPU

        assembly, words, data = build.assemble_program(self.compile_text(source))
        machine = FullCode(assembly.splitlines(), software_os=True, data_limit=1024)
        cpu = CPU({"words": words, "data": data})
        cpu.run(1000)
        self.assertEqual(cpu.memory[machine.data_labels["var_result"]], 1)

    def test_globals_assigned_before_branch_are_visible_on_every_successor(self):
        from operating_system.target.model import CPU

        source = """
int current;
int last;
int result[3];
int observe(int base) { return base + current * 100 + last; }
void select(int candidate) {
    current = candidate;
    last = candidate;
    if (candidate == 0) result[candidate] = observe(100);
    else if (candidate == 1) result[candidate] = observe(200);
    else result[candidate] = observe(300);
}
void main(void) { select(0); select(1); select(2); }
"""
        assembly, words, data = build.assemble_program(self.compile_text(source))
        machine = FullCode(assembly.splitlines(), software_os=True, data_limit=1024)
        cpu = CPU({"words": words, "data": data})
        cpu.run(3000)
        result = machine.data_labels["var_result"]
        self.assertEqual(cpu.memory[result:result + 3], [100, 301, 502])

    def test_sources_are_combined_before_frontend(self):
        with tempfile.TemporaryDirectory() as directory:
            first, second = Path(directory) / "kernel.cm", Path(directory) / "tasks.cm"
            first.write_text("int twice(int n) { return n + n; }", encoding="ascii")
            second.write_text("void main(void) { int n; n = twice(7); }", encoding="ascii")
            manifest = build.build_image([first, second], Path(directory) / "output",
                                         frontend=self.frontend)
            self.assertIn("twice", manifest["text_labels"])
            self.assertIn("main", manifest["text_labels"])
            self.assertEqual(len(manifest["sources"]), 2)


if __name__ == "__main__":
    unittest.main()
