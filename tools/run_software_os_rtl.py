"""Exercise the original home datapath with the opt-in software OS extensions.

ModelSim products and the optional real EP4CE6 fit stay in software_os_build.
The SPI pins are virtual: a passing fit never qualifies this SOF for a board.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
HOME = ROOT / "processor" / "Processor_home_testing"
BUILD = HOME / "software_os_build"
MODELSIM = Path("D:/intelFPGA/20.1/modelsim_ase/win32aloem")
QUARTUS = Path("D:/intelFPGA/20.1/quartus/bin64/quartus_sh.exe")
MODULES = ("registerBank", "PC_main", "output_module", "output_manager",
           "InstructionMemory", "FlagVerifier", "FlagDecoder", "DataMemory",
           "CPSRegister", "CPSR_module", "ControlUnit", "ALUControl", "alu",
           "home_display", "freqDiv", "software_os_extensions", "software_os_spi", "software_os_divider")


def run(command, label, timeout=300, cwd=None):
    directory = BUILD if cwd is None else cwd
    result = subprocess.run([str(x) for x in command], cwd=directory, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
    (directory / f"{label}.log").write_text(result.stdout, encoding="utf-8")
    print(result.stdout[-4500:])
    if result.returncode or any(s in result.stdout for s in (
            "** Error:", "** Fatal:", "Failed to open readmem file")):
        raise RuntimeError(f"{label} failed; see {directory / (label + '.log')}")
    return result.stdout


def encode(op, rd=0, rh=0, operand=0, *, kind=0, immediate=False, flags=False, cond=0):
    return ((cond << 28) | (kind << 26) | (int(immediate) << 25) |
            (int(flags) << 24) | (op << 20) | (rd << 15) | (rh << 10) | (operand & 1023))


def images():
    program = []
    ram = [0] * 2048

    def mov(reg, value, cond=0):
        first = min(value, 511)
        program.append(encode(8, reg, operand=first, immediate=True, cond=cond))
        rest = value - first
        while rest:
            part = min(rest, 511)
            program.append(encode(0, reg, reg, part, immediate=True, cond=cond))
            rest -= part

    mov(1, -23); mov(2, 4)
    program.append(encode(3, 3, 1, 2 << 5))
    program.append(encode(2, 4, 3, 2 << 5))
    # In-place destination/source plus flags catches operand rereads during CPU high.
    program.append(encode(1, 2, 2, 4, immediate=True, flags=True))
    mov(6, 77, cond=1); mov(6, 99, cond=2)
    mov(5, 0)
    program.append(encode(1, 5, 5, 1, immediate=True, flags=True))
    mov(7, 88, cond=5); mov(7, 99, cond=3)
    mov(8, 100)
    program.append(encode(0, rh=4, operand=8 << 5, kind=1))
    program.append(encode(1, 9, operand=8 << 5, kind=1))
    mov(10, 2047)
    program.append(encode(0, rh=7, operand=10 << 5, kind=1))
    program.append(encode(1, 11, operand=10 << 5, kind=1))
    program += [encode(4, 21, kind=2), encode(2, 12, kind=2),
                encode(4, 22, kind=2), encode(2, 15, kind=2),
                encode(4, 23, kind=2), encode(2, 16, kind=2),
                encode(4, 24, kind=2), encode(2, 25, kind=2),
                encode(3, 13, 7, kind=2), encode(3, 14, 6, kind=2)]
    program += [encode(8, 29, operand=10 << 5), encode(8, 31, operand=29 << 5)]
    mov(28, 99)
    link_pc = len(program) + 1
    program.append(encode(8, operand=1, kind=3, immediate=True))
    mov(17, 300)
    for base in (400, 500, 600):
        mov(18, base)
        program.append(encode(1, rh=17, operand=18 << 5, kind=2))
    # Exact overlap is legal, including the last possible 35-word RAM frame.
    program.append(encode(1, rh=17, operand=17 << 5, kind=2))
    mov(17, 2013)
    program.append(encode(1, rh=17, operand=17 << 5, kind=2))
    for save, load in ((-1, 400), (300, -1), (2014, 400), (300, 2014), (300, 301)):
        mov(0, 0); mov(17, save); mov(18, load)
        program.append(encode(1, rh=17, operand=18 << 5, kind=2))
    # False predicates must not consume FIFO entries or start a context transfer.
    program += [encode(2, 12, kind=2, cond=1), encode(3, 13, 7, kind=2, cond=1),
                encode(1, rh=17, operand=18 << 5, kind=2, cond=1),
                encode(4, 22, kind=2, cond=1)]
    mov(19, 110)
    program.append(encode(0, rh=29, operand=19 << 5, kind=1))
    program.append(encode(10, operand=7 << 5))
    finish_pc = len(program)
    program.append(encode(0, kind=3, immediate=True))
    rom = [encode(0, kind=3, immediate=True)] * 4096
    rom[:len(program)] = program
    for number, (base, entry, sp) in enumerate(((400, 3000, 1279),
                                                (500, 3100, 1535), (600, 3200, 1791))):
        registers = [0x1000 * (number + 1) + i for i in range(32)]
        registers[17:20] = [base, 300, 120 + number]
        registers[29], registers[31] = sp, sp - 1
        ram[base:base + 35] = registers + [entry, 0x76543210 + number, 1]
        rom[entry:entry + 3] = [encode(8, 20, operand=321, immediate=True, cond=1),
                               encode(0, rh=29, operand=19 << 5, kind=1),
                               encode(1, rh=17, operand=18 << 5, kind=2)]
    for name, words in (("rom", rom), ("ram", ram)):
        (BUILD / f"{name}.hex").write_text("".join(f"{w:08x}\n" for w in words), encoding="ascii")
        lines = [f"DEPTH={len(words)};", "WIDTH=32;", "ADDRESS_RADIX=DEC;",
                 "DATA_RADIX=HEX;", "CONTENT BEGIN"]
        lines += [f"{i} : {word:08X};" for i, word in enumerate(words)]
        (BUILD / f"{name}.mif").write_text("\n".join(lines + ["END;", ""]), encoding="ascii")
    config = [f'`define SOFTWARE_OS_ROM "{(BUILD / "rom.hex").as_posix()}"',
              f'`define SOFTWARE_OS_RAM "{(BUILD / "ram.hex").as_posix()}"',
              f"`define SOFTWARE_OS_FINISH {finish_pc}", f"`define SOFTWARE_OS_LINK {link_pc}"]
    (BUILD / "software_os_config.vh").write_text("\n".join(config) + "\n", encoding="ascii")


def simulate():
    work = BUILD / "work"
    if not work.exists():
        run([MODELSIM / "vlib.exe", work], "vlib")
    sources = [HOME / "modules" / f"{name}.v" for name in MODULES]
    sources += [HOME / "mux_write_in_reg.v", HOME / "integrated.v", HOME / "Processor.v",
                HOME / "SoftwareOS.v", HOME / "tests" / "software_os_core_tb.v",
                HOME / "tests" / "home_input_contract_tb.v",
                HOME / "tests" / "software_os_div_handshake_tb.v"]
    run([MODELSIM / "vlog.exe", "-sv", "-work", work, f"+incdir+{BUILD}", *sources], "vlog")
    cases = (("software_os_divider_tb", [], "divider", "PASS: iterative DIV"),
             ("software_os_core_tb", [], "core", "PASS: software OS original datapath"),
             ("software_os_core_tb", ["-gCPU_HALF_PERIOD_NS=1000"], "core_holds",
              "PASS: software OS original datapath"),
             ("software_os_top_tb", [], "top", "PASS: software OS top original core"),
             ("home_input_contract_tb", [], "legacy", "PASS: home IN contract"))
    cases += tuple(("software_os_div_handshake_tb", [f"-gHALF_NS={half}"],
                    f"division_handshake_{half}", "PASS REVIEW DIV handshake")
                   for half in (120, 400, 1000, 5000, 50000))
    for bench, generics, label, marker in cases:
        output = run([MODELSIM / "vsim.exe", "-c", "-onfinish", "stop", "-lib", work,
                      bench, *generics, "-do", "onerror {quit -code 1}; run -all; quit -code 0"], label)
        if marker not in output:
            raise RuntimeError(f"{bench} did not reach its PASS marker")


def audit_clock_reports(checks, ignored, unconstrained):
    no_clock = re.search(r";\s*no_clock\s*;\s*(\d+)", checks)
    if no_clock is None or int(no_clock[1]):
        raise RuntimeError("check_timing did not prove that all register clocks are constrained")
    if re.search(r"\bcreate_(?:generated_)?clock\b", ignored):
        raise RuntimeError("ignored clock command in report_sdc")
    # report_ucp also lists properly constrained clocks in its status table.
    # Audit the numeric summary instead of rejecting their names in that table.
    rows = [tuple(field.strip() for field in line.split(';')[1:-1])
            for line in unconstrained.splitlines() if line.lstrip().startswith(';')]
    summary = {row[0]: row[1:] for row in rows if len(row) == 3}
    properties = ('Illegal Clocks', 'Unconstrained Clocks', 'Unconstrained Input Ports',
                  'Unconstrained Input Port Paths', 'Unconstrained Output Ports',
                  'Unconstrained Output Port Paths')
    for name in properties:
        if summary.get(name) != ('0', '0'):
            raise RuntimeError(f"unconstrained or missing TimeQuest summary: {name}")


def validate_fit(fit_build):
    script = fit_build / "check_clocks.tcl"
    script.write_text("\n".join([
        "project_open SoftwareOSFit", "create_timing_netlist", "read_sdc", "update_timing_netlist",
        "if {[get_collection_size [get_clocks CPU]] != 1} {error {CPU clock missing}}",
        "if {[get_collection_size [get_clocks CLOCK_50]] != 1} {error {base clock missing}}",
        "report_clocks -file clocks.txt", "report_sdc -ignored -file ignored_sdc.txt",
        "check_timing -file timing_checks.txt", "report_ucp -file unconstrained_paths.txt",
        "delete_timing_netlist", "project_close", "",
    ]), encoding="ascii")
    output = run([QUARTUS.with_name("quartus_sta.exe"), "-t", script], "clock_checks", cwd=fit_build)
    checks = (fit_build / "timing_checks.txt").read_text()
    ignored = (fit_build / "ignored_sdc.txt").read_text()
    unconstrained = (fit_build / "unconstrained_paths.txt").read_text()
    audit_clock_reports(checks, ignored, unconstrained)
    if "without an associated clock assignment" in output:
        raise RuntimeError("TimeQuest reported a register without a clock assignment")
    print("PASS: explicit CPU/base clocks, no unclocked registers or unconstrained CPU endpoints")


def fit(image_dir=None):
    image_dir = (ROOT / "operating_system/target/build" if image_dir is None else image_dir).resolve()
    # Each Quartus run owns its database, even when another agent runs a fit.
    fit_build = BUILD / f"fit_kernel_{os.getpid()}"
    fit_build.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((image_dir / "manifest.json").read_text(encoding="utf-8"))
    if (manifest.get("profile"), manifest.get("word_width"), manifest.get("rom_depth"),
            manifest.get("ram_depth")) != ("software-os", 32, 4096, 2048):
        raise ValueError("fit requires a software-os kernel manifest with ROM4096/RAM2048 x32")
    # Freeze this run's image so a concurrent compiler rebuild cannot change it.
    for name, depth in (("rom", 4096), ("ram", 2048)):
        mif = (image_dir / f"{name}.mif").read_bytes()
        header = mif.decode("ascii")
        if not re.search(rf"\bDEPTH\s*=\s*{depth}\s*;", header, re.I) or not re.search(
                r"\bWIDTH\s*=\s*32\s*;", header, re.I):
            raise ValueError(f"{name}.mif has an incompatible depth/width")
        (fit_build / f"kernel_{name}.mif").write_bytes(mif)
    (fit_build / "fit_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Fitting real kernel: {manifest['rom_words_used']} ROM words, "
          f"{manifest['data_words_used']} data words; depths 4096/2048, from {image_dir}; reports {fit_build}")
    qsf = (HOME / "SoftwareOS.qsf").read_text()
    source_hashes = {}
    for name in re.findall(r"set_global_assignment -name (?:VERILOG_FILE|SDC_FILE) (.+)", qsf):
        relative = name.strip().strip('"')
        content = (HOME / relative).read_bytes()
        frozen = fit_build / "source" / relative
        frozen.parent.mkdir(parents=True, exist_ok=True)
        frozen.write_bytes(content)
        source_hashes[relative] = hashlib.sha256(content).hexdigest()
        qsf = qsf.replace(f" {name}\n", f' "{frozen.as_posix()}"\n')
    (fit_build / "source_sha256.json").write_text(json.dumps(source_hashes, indent=2) + "\n", encoding="ascii")
    qsf = qsf.replace("software_os_output", "quartus_output")
    for parameter, filename in (("ROM_MIF", "kernel_rom.mif"), ("DATA_MIF", "kernel_ram.mif")):
        qsf += f'\nset_parameter -name {parameter} "{(fit_build / filename).as_posix()}"\n'
    (fit_build / "SoftwareOSFit.qsf").write_text(qsf, encoding="ascii")
    (fit_build / "SoftwareOSFit.qpf").write_text('PROJECT_REVISION = "SoftwareOSFit"\n', encoding="ascii")
    output = run([QUARTUS, "--flow", "compile", "SoftwareOSFit"], "quartus", timeout=900, cwd=fit_build)
    summary = (fit_build / "quartus_output" / "SoftwareOSFit.fit.summary").read_text()
    timing = (fit_build / "quartus_output" / "SoftwareOSFit.sta.summary").read_text()
    print(summary); print(timing)
    slacks = [float(x) for x in re.findall(r"Slack\s*:\s*(-?[\d.]+)", timing)]
    if "Fitter Status : Successful" not in summary or not slacks or min(slacks) < 0:
        raise RuntimeError("EP4CE6 fit or timing failed; inspect the saved Quartus reports")
    for clock_name in ("CLOCK_50", "CPU"):
        for check in ("Setup", "Hold"):
            if not re.search(rf"Type\s*:[^\r\n]*\b{check}\s+['\"]?{clock_name}['\"]?(?:\s|$)", timing):
                raise RuntimeError(f"missing {check} timing for {clock_name}; clock may be unconstrained")
    if re.search(r"(?:ignored[^\n]*(?:create_generated_clock|clock constraint)|"
                 r"(?:create_generated_clock|clock constraint)[^\n]*ignored|"
                 r"without an associated clock assignment)", output, re.I):
        raise RuntimeError("Quartus ignored a clock constraint or found an unconstrained clock")
    validate_fit(fit_build)
    print("PASS: original datapath EP4CE6 fit/timing, virtual SPI only; SOF NOT FOR BOARD")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fit", action="store_true")
    parser.add_argument("--fit-only", action="store_true", help="fit the kernel without repeating ModelSim")
    parser.add_argument("--check-fit", type=Path, help="audit clocks of an existing isolated fit directory")
    parser.add_argument("--image-dir", type=Path, default=ROOT / "operating_system/target/build",
                        help="compiled C-minus kernel images used for --fit")
    args = parser.parse_args()
    if args.check_fit is not None:
        validate_fit(args.check_fit.resolve())
        return
    BUILD.mkdir(exist_ok=True)
    if not args.fit_only:
        images()
        simulate()
    if args.fit or args.fit_only:
        fit(args.image_dir)


if __name__ == "__main__":
    main()
