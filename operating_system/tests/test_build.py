import contextlib
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest

from operating_system import build
from assembler import FullCode
from codegen import generate_assembly
from operating_system.kernel import Machine, BLOCKED, TERMINATED, COMPLETE
from tools.run_machine_code import run_machine_code, SELECTED_TEN_PRESET_VECTORS


def machine_for(manifest):
    programs = manifest["programs"]
    return Machine([program["words"] for program in programs],
                   data_images=[program["data"] for program in programs])


def complete(machine, event, result):
    machine.handle_command(COMPLETE, struct.pack("<BBi", event["pid"], event["token"], result))


def run_services(machine, handler, budget=5000):
    for _ in range(budget):
        machine.step()
        for event in machine.pending_events():
            result = handler(machine, event)
            if result is not None:
                complete(machine, event, result)
        if all(task.state == TERMINATED for task in machine.tasks[:len(machine.programs)]):
            return
    raise AssertionError("programs did not finish within the test budget")


class EncodingTests(unittest.TestCase):
    def test_legacy_runner_rejects_microos_sys_image(self):
        with self.assertRaisesRegex(ValueError, "microOS profile"):
            run_machine_code([0x08000000], max_cycles=1)

    def test_sys_unsigned_and_reserved_bits(self):
        for service in (0, 1, 511, 512, 1023):
            with self.subTest(service=service):
                machine = FullCode([f"sys: {service}"], microos=True)
                self.assertEqual(machine.response, "-> Success")
                self.assertEqual(machine.text_words, [0x08000000 | service])
        for instruction in ("sys: -1", "sys: 1024", "sys: r1", "sys: 1, 2",
                            "sysi: 0", "syseq: 0", "syss: 0", "sys: +1", "sys: label"):
            with self.subTest(instruction=instruction):
                self.assertIn("Error", FullCode([instruction], microos=True).response)

    def test_assembler_enforces_profile_capabilities(self):
        self.assertIn("Error", FullCode(["sys: 0"]).response)
        for source in ("loadi: r1 = [64]", "storei: [64] = r1"):
            with self.subTest(source=source):
                self.assertIn("Error", FullCode([source], microos=True).response)

    def test_many_live_temporaries_do_not_spill_current_operand(self):
        ir = ["main:", "x := 1"]
        ir += [f"t{i} := call getpid, 0" for i in range(22)]
        ir += ["t22 := x + 700"]
        for i in reversed(range(22)):
            ir += [f"t{44-i} := t{i} + t{43-i}"]
        ir += ["arg t44", "call output, 1", "return"]
        _, words, data = build.assemble_program(ir)
        machine = Machine([words], data_images=[data])
        outputs = []

        def handler(machine, event):
            self.assertEqual(event["service"], 4)
            outputs.append(event["args"][0])
            return 0

        run_services(machine, handler)
        self.assertEqual(outputs, [701])

    def test_globals_and_literal_pool_boot_and_restart(self):
        ir = (build.ROOT / "operating_system/programs/initialized.ir").read_text().splitlines()
        _, words, data = build.assemble_program(ir)
        self.assertEqual(data[64], 123)
        self.assertIn(700, data[65:])
        self.assertEqual(len(data), 224)
        outputs = []
        machine = Machine([words], data_images=[data])

        def handler(machine, event):
            self.assertEqual(event["service"], 4)
            outputs.append(event["args"][0])
            return 0

        run_services(machine, handler)
        self.assertEqual(outputs, [123, 700])
        self.assertEqual(machine.tasks[0].exit_code, 0)
        machine.memory[128 + 64] = 999
        machine.start(0)
        run_services(machine, handler)
        self.assertEqual(outputs, [123, 700, 123, 700])

    def test_local_pc_long_branches_need_no_relocation(self):
        source = [".text", "bi: far"] + ["addi: r4 = r4, 1"] * 620
        source += ["far:", "movi: r1 = 0", "sys: 1", ".data", "stack: .space 64"]
        assembled = FullCode(source, microos=True, data_limit=224)
        self.assertEqual(assembled.response, "-> Success")
        self.assertIn(assembled.text_labels["far"], assembled.data_image)
        data = assembled.data_image + [0] * (224 - len(assembled.data_image))
        manifest = build.make_manifest([("first", assembled.text_words, data),
                                        ("second", assembled.text_words, data)])
        machine = machine_for(manifest)
        machine.run(20)
        self.assertEqual([task.exit_code for task in machine.tasks[:2]], [0, 0])
        self.assertEqual([task.state for task in machine.tasks[:2]], [TERMINATED] * 2)
        self.assertEqual([task.registers[4] for task in machine.tasks[:2]], [0, 0])

    def test_data_stack_rom_and_task_limits(self):
        for ir in (["huge := .space , 161", "main:", "return"],
                   ["main:", "huge := .space , 64", "return"]):
            with self.assertRaisesRegex(ValueError, "globals|stack frame"):
                build.assemble_program(ir)
        for size, constant, expected in ((159, 700, True), (160, 7, True), (160, 700, False)):
            assembly = ["movi: r4 = " + str(constant), "sys: 1", ".data", "stack: .space 64",
                        f"globals: .space {size}"]
            assembled = FullCode(assembly, microos=True, data_limit=224)
            self.assertEqual(assembled.response == "-> Success", expected)
        data = [0] * 224
        for programs in ([], [("task", [0], data)] * 5, [("task", [0] * 4097, data)]):
            with self.assertRaises(ValueError):
                build.make_manifest(programs)
        self.assertEqual(build.make_manifest([("task", [0] * 4096, data)])["programs"][0]["length"], 4096)
        for assembly in (["movi: r4 = 4294967296"], [".data", "bad: .word 4294967296"],
                         [".data", "bad: .space -1"]):
            self.assertIn("Error", FullCode(assembly, microos=True, data_limit=224).response)

    def test_legacy_output_is_unchanged_by_default(self):
        ir = ["main:", "t0 := call input, 0", "arg t0", "call output, 1", "return"]
        with contextlib.redirect_stdout(io.StringIO()):
            legacy = generate_assembly(ir)
            explicit = generate_assembly(ir, microos=False)
        self.assertEqual(legacy, explicit)
        self.assertIn("\tin:", legacy)
        self.assertIn("\tout:", legacy)
        self.assertIn("\tret:", legacy)
        self.assertNotIn("\tsys:", legacy)
        assembled = FullCode(legacy.splitlines())
        self.assertEqual(assembled.response, "-> Success")
        self.assertEqual(len(assembled.full_code.splitlines()), len(assembled.text_words) + len(assembled.data_image))


class FrontendBuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frontend = build.build_frontend()
        cls.defaults = []
        for source in build.DEFAULT_SOURCES:
            ir = build.compile_source(source, frontend=cls.frontend)
            _, words, data = build.assemble_program(ir)
            cls.defaults.append((source.stem, words, data))
        cls.manifest = build.make_manifest(cls.defaults)

    def compile_text(self, text):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "test.cm"
            source.write_text(text, encoding="ascii")
            return build.compile_source(source, frontend=self.frontend)

    def test_default_demos_run_with_blocking_and_file_buffers(self):
        machine = machine_for(self.manifest)
        outputs = {pid: [] for pid in range(4)}
        file_events = []
        file_data = []

        def handler(machine, event):
            pid, service = event["pid"], event["service"]
            first, address, count = event["args"]
            base = 128 + pid * 224
            if service == 3:
                return -7
            if service == 4:
                value = first if first < (1 << 31) else first - (1 << 32)
                outputs[pid].append(value)
                return 0
            file_events.append(service)
            if service == 5:
                self.assertEqual(machine.memory[base + first:base + first + 5], [100, 101, 109, 111, 0])
                return 2
            if service == 7:
                file_data[:] = machine.memory[base + address:base + address + count]
                self.assertEqual(file_data, [65, 66, 10])
                return count
            if service == 6:
                machine.memory[base + address:base + address + count] = file_data
                return count
            self.assertEqual(service, 8)
            return 0

        run_services(machine, handler)
        self.assertEqual(outputs, {0: [1, 2, 3, 4], 1: [101, 102, 103, 104], 2: [-7, 2], 3: [3, 3]})
        self.assertEqual(file_events, [5, 7, 8, 5, 6, 8])
        self.assertEqual([task.exit_code for task in machine.tasks], [0] * 4)

    def test_register_pressure_preserves_live_operands(self):
        declarations = "\n".join(f"int v{i};" for i in range(23))
        assignments = "\n".join(f"v{i} = {i + 1};" for i in range(23))
        ir = self.compile_text(f"void main(void) {{ {declarations} {assignments} "
                               "output((v0 + v1) + 700); }")
        _, words, data = build.assemble_program(ir)
        machine = Machine([words], data_images=[data])
        outputs = []

        def handler(machine, event):
            self.assertEqual(event["service"], 4)
            outputs.append(event["args"][0])
            return 0

        run_services(machine, handler)
        self.assertEqual(outputs, [703])
        self.assertEqual(machine.tasks[0].exit_code, 0)

    def test_nested_call_preserves_outer_arguments(self):
        ir = self.compile_text("""
int name[2];
void main(void) {
    int fd;
    name[0] = 65;
    name[1] = 0;
    fd = os_open(name, input());
    output(fd);
}
""")
        _, words, data = build.assemble_program(ir)
        machine = Machine([words], data_images=[data])
        seen = []

        def handler(machine, event):
            service = event["service"]
            if service == 3:
                return 1
            if service == 5:
                self.assertEqual(event["args"][:2], (64, 1))
                return 2
            self.assertEqual(service, 4)
            seen.append(event["args"][0])
            return 0

        run_services(machine, handler)
        self.assertEqual(seen, [2])

    def test_fresh_legacy_numbered_programs_keep_expected_outputs(self):
        for name, inputs, expected in SELECTED_TEN_PRESET_VECTORS:
            with self.subTest(program=name):
                source = build.ROOT / "compiler/docs/input/cminus" / f"{name}.txt"
                ir = self.compile_text(source.read_text())
                with contextlib.redirect_stdout(io.StringIO()):
                    assembly = generate_assembly(ir)
                encoded = FullCode(assembly.splitlines())
                self.assertEqual(encoded.response, "-> Success")
                words = [int(word, 2) for word in encoded.full_code.splitlines()]
                listing = [line.split(" -> ", 1)[1] for line in encoded.debug_output.splitlines()]
                result = run_machine_code(words, max_cycles=20000,
                                          peripheral_inputs=list(inputs), assembly_listing=listing)
                self.assertEqual(result.termination_reason, "ret")
                self.assertEqual(result.state.output_value, list(expected))

    def test_waiting_input_does_not_prevent_other_demos_exiting(self):
        machine = machine_for(build.make_manifest(self.defaults[:3]))
        outputs = []

        def handler(machine, event):
            if event["service"] == 3:
                return None
            outputs.append((event["pid"], event["args"][0]))
            return 0

        for _ in range(1000):
            machine.step()
            for event in machine.pending_events():
                result = handler(machine, event)
                if result is not None:
                    complete(machine, event, result)
        self.assertEqual([task.state for task in machine.tasks[:3]], [TERMINATED, TERMINATED, BLOCKED])
        self.assertEqual(len(outputs), 8)

    def test_local_arrays_forwarded_through_function_and_syscall(self):
        ir = self.compile_text("""
int send(int values[]) { return os_write(1, values, 2); }
void main(void) {
    int values[2];
    int sentinel;
    values[0] = 65;
    values[1] = 66;
    sentinel = 7;
    output(send(values));
    output(sentinel);
}
""")
        _, words, data = build.assemble_program(ir)
        machine = Machine([words], data_images=[data])
        outputs = []

        def handler(machine, event):
            first, address, count = event["args"]
            if event["service"] == 7:
                self.assertEqual(first, 1)
                self.assertEqual(count, 2)
                self.assertEqual(machine.memory[128 + address:128 + address + 2], [65, 66])
                return 2
            outputs.append(first)
            return 0

        run_services(machine, handler)
        self.assertEqual(outputs, [2, 7])
        self.assertEqual(machine.tasks[0].exit_code, 0)

    def test_builtin_types_arity_and_redeclaration_rejected(self):
        for call in ("os_open(5, 0)", "os_read(1, 2, 3)", "yield(1)", "os_close()"):
            with self.subTest(call=call), self.assertRaisesRegex(ValueError, "Semantic"):
                self.compile_text(f"void main(void) {{ {call}; }}")
        with self.assertRaisesRegex(ValueError, "redeclared"):
            self.compile_text("void yield(void) {} void main(void) {}")

    def test_remaining_builtins_large_arithmetic_and_signed_exit(self):
        ir = self.compile_text("""
int names[2];
void main(void) {
    int code;
    names[0] = 65;
    names[1] = 0;
    code = os_remove(names);
    os_rename(names, names);
    output(getpid() + 700);
    exit(code);
}
""")
        _, words, data = build.assemble_program(ir)
        machine = Machine([words], data_images=[data])
        seen = []

        def handler(machine, event):
            seen.append((event["service"], event["args"][0]))
            return -2 if event["service"] == 9 else 0

        run_services(machine, handler)
        self.assertEqual(seen, [(9, 64), (10, 64), (4, 700)])
        self.assertEqual(machine.tasks[0].exit_code, -2)

    def test_rom_ram_files_match_manifest_and_unused_partition_is_zero(self):
        manifest = build.make_manifest(self.defaults[:3])
        with tempfile.TemporaryDirectory() as directory:
            build.write_images(manifest, directory)
            path = Path(directory)
            self.assertEqual(json.loads((path / "manifest.json").read_text()), manifest)
            rom = [int(line, 16) for line in (path / "rom.hex").read_text().splitlines()]
            ram = [int(line, 16) for line in (path / "ram.hex").read_text().splitlines()]
            self.assertEqual((len(rom), len(ram)), (4096, 1024))
            for program in manifest["programs"]:
                self.assertEqual(rom[program["base"]:program["base"] + program["length"]], program["words"])
                self.assertEqual(ram[program["ram_base"]:program["ram_base"] + 224], program["data"])
                self.assertEqual(program["entry_pc"], 0)
            self.assertEqual(ram[:128], [0] * 128)
            self.assertEqual(ram[800:], [0] * 224)
            self.assertIn("DEPTH = 4096;", (path / "rom.mif").read_text())
            self.assertIn("DEPTH = 1024;", (path / "ram.mif").read_text())


if __name__ == "__main__":
    unittest.main()
