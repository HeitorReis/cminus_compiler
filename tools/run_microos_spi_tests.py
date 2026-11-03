"""Run SPI RTL regressions with ModelSim and the current four-program image.

All generated vectors, simulator libraries and logs live in an isolated output
directory (default: operating_system/build/spi-test). A PASS marker is mandatory; fatal
diagnostics are failures even when the simulator returns zero.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from operating_system.transport import Frame, crc16

OUTPUT = ROOT / "operating_system/build/spi-test"
MODULES = ROOT / "processor/Processor_home_testing/modules"
BENCH = ROOT / "processor/Processor_home_testing/tests/microos_spi_tb.v"
DEFAULT_MODELSIM = Path("D:/intelFPGA/20.1/modelsim_ase/win32aloem")
FAILURE = re.compile(r"\*\*\s+(?:Fatal|Error):|\bFATAL\b|Error loading design|license checkout failed", re.I)


def run(command, log_name, *, pass_marker=None, quiet=False):
    try:
        result = subprocess.run(
            [str(value) for value in command], cwd=OUTPUT,
            text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180,
        )
    except subprocess.TimeoutExpired as error:
        output = error.stdout or b""
        if isinstance(output, bytes):
            output = output.decode(errors="replace")
        (OUTPUT / log_name).write_text(output, encoding="utf-8")
        raise RuntimeError(f"Simulator timeout; see {OUTPUT / log_name}") from error
    (OUTPUT / log_name).write_text(result.stdout, encoding="utf-8")
    if not quiet:
        print(result.stdout, end="", flush=True)
    if result.returncode or FAILURE.search(result.stdout):
        if quiet:
            print("\n".join(result.stdout.splitlines()[-40:]), flush=True)
        raise RuntimeError(f"Command failed (exit {result.returncode}): {command[0]}; log {OUTPUT / log_name}")
    if pass_marker and pass_marker not in result.stdout:
        raise RuntimeError(f"Missing {pass_marker!r}; log {OUTPUT / log_name}")


def golden_vectors():
    if crc16(b"123456789") != 0x29B1:
        raise RuntimeError("Transport CRC golden vector failed")
    frames = [
        Frame(0, 0), Frame(2, 0x31, b"\x01"),
        Frame(5, 0x32, bytes.fromhex("0102000178563412")),
        Frame(2, 0x31, b"\x02"), Frame(2, 0x32, b"\x01"),
        Frame(0x7E, 0xFE), Frame(1, 0x44), Frame(0x55, 0x55, bytes(range(48))),
        Frame(0x82, 0x31, bytes(4)), Frame(0x85, 0x32, bytes(4)),
        Frame(0x82, 0x31, bytes(4)), Frame(0x82, 0x32, bytes(4)),
        Frame(0xFF, 0xFE, struct.pack("<i", -38)),
        Frame(0xD5, 0x55, bytes(range(48))),
    ]
    if frames[0].encode().hex() != "a55a0100000074f2":
        raise RuntimeError("Empty POLL CRC changed")
    (OUTPUT / "golden.mem").write_text(
        "".join(frame.encode().ljust(64, b"\0")[::-1].hex() + "\n" for frame in frames),
        encoding="ascii",
    )


def core_image(directory):
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    programs = manifest["programs"]
    if manifest.get("profile") != "microos" or len(programs) != 4:
        raise RuntimeError("Core integration requires a microOS manifest with four installed programs")
    if [program.get("name") for program in programs] != ["counter1", "counter2", "inputworker", "filedemo"]:
        raise RuntimeError("SPI E2E requires the default counter1/counter2/inputworker/filedemo programs")
    parameters = []
    for index, program in enumerate(programs):
        if program["pid"] != index:
            raise RuntimeError("Manifest PIDs must be ordered 0..3")
        base, length = program["base"], program["length"]
        if not isinstance(base, int) or not isinstance(length, int) or base < 0 or length < 1 or base + length > 4096:
            raise RuntimeError("Invalid program ROM range")
        parameters.extend((f"-gBASE{index}={base}", f"-gLENGTH{index}={length}"))
    for source, destination in (("rom.hex", "core_rom.hex"), ("ram.hex", "core_ram.hex")):
        shutil.copyfile(directory / source, OUTPUT / destination)
    expected_rom = [0] * 4096
    expected_ram = [0] * 1024
    for program in programs:
        base, length = program["base"], program["length"]
        expected_rom[base:base + length] = program["words"]
        ram_base = program["ram_base"]
        expected_ram[ram_base:ram_base + 224] = program["data"]
    for filename, expected in (("core_rom.hex", expected_rom), ("core_ram.hex", expected_ram)):
        actual = [int(word, 16) for word in (OUTPUT / filename).read_text(encoding="ascii").splitlines()]
        if actual != expected:
            raise RuntimeError(f"{filename} does not match the manifest; retry after the image build finishes")
    (OUTPUT / "core_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return parameters


def snapshot_sources(sources):
    directory = OUTPUT / "rtl"
    directory.mkdir(parents=True, exist_ok=True)
    snapshot = []
    hashes = {}
    for source in sources:
        destination = directory / source.name
        shutil.copyfile(source, destination)
        hashes[source.relative_to(ROOT).as_posix()] = hashlib.sha256(destination.read_bytes()).hexdigest()
        snapshot.append(destination)
    (OUTPUT / "source_sha256.json").write_text(json.dumps(hashes, indent=2) + "\n", encoding="utf-8")
    return snapshot


def synthesize(directory):
    executable = directory / "quartus_sh.exe"
    if not executable.is_file():
        executable = directory / "quartus_sh"
    if not executable.is_file():
        raise RuntimeError(f"Quartus executable not found: {executable}")
    # The Quartus API creates settings only inside the test output directory.
    # Virtual ports permit an isolated resource measurement without
    # selecting any physical pins or changing the home project's assignments.
    script = [
        "package require ::quartus::project", "package require ::quartus::flow",
        "project_new microos_spi_resources -overwrite",
        'set_global_assignment -name FAMILY "Cyclone IV E"',
        "set_global_assignment -name DEVICE EP4CE6E22C8",
        "set_global_assignment -name TOP_LEVEL_ENTITY microos_frame_bridge",
        "set_global_assignment -name PROJECT_OUTPUT_DIRECTORY quartus_resources",
        "set_global_assignment -name NUM_PARALLEL_PROCESSORS 2",
    ]
    ports = ["clock", "reset", "spi_sck", "spi_mosi", "spi_cs_n", "spi_miso",
             "spi_miso_oe", "cmd_valid", "cmd_ready", "rsp_valid", "rsp_ready", "rsp_error"]
    for name, width in (("cmd_opcode", 8), ("cmd_length", 8), ("cmd_payload", 384),
                        ("rsp_length", 8), ("rsp_payload", 384)):
        ports.extend(f"{name}[{index}]" for index in range(width))
    script.extend("set_instance_assignment -name VIRTUAL_PIN ON -to {" + port + "}" for port in ports)
    script.extend(
        "set_global_assignment -name VERILOG_FILE {" + (MODULES / name).as_posix() + "}"
        for name in ("microos_spi.v", "microos_frame_bridge.v")
    )
    script.extend(("export_assignments", "execute_module -tool map", "project_close",
                   'puts "PASS: SPI resource synthesis"'))
    (OUTPUT / "resources.tcl").write_text("\n".join(script) + "\n", encoding="ascii")
    run([executable.resolve(), "-t", "resources.tcl"], "quartus_resources.log",
        pass_marker="PASS: SPI resource synthesis", quiet=True)
    report = OUTPUT / "quartus_resources/microos_spi_resources.map.rpt"
    lines = report.read_text(encoding="utf-8", errors="replace").splitlines()
    for index, line in enumerate(lines):
        if re.search(r"; Total (?:logic elements|combinational functions|registers)\s*;", line):
            print(line)
        if "; Compilation Hierarchy Node" in line:
            print("\n".join(lines[index:index+7]))
    print(f"Resource report: {report}")


def main():
    global OUTPUT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--modelsim-dir", type=Path, default=DEFAULT_MODELSIM)
    parser.add_argument("--image-dir", type=Path, default=ROOT / "operating_system/build")
    parser.add_argument("--output-dir", type=Path, default=OUTPUT, help="isolated vectors, RTL snapshot, library and logs")
    parser.add_argument("--phy-only", action="store_true", help="skip actual-core integration")
    parser.add_argument("--synth", action="store_true", help="measure isolated SPI resources after tests pass")
    parser.add_argument("--quartus-dir", type=Path, default=Path("D:/intelFPGA/20.1/quartus/bin64"))
    args = parser.parse_args()
    OUTPUT = args.output_dir.resolve()
    try:
        OUTPUT.mkdir(parents=True, exist_ok=True)
        executables = {}
        for name in ("vlib", "vlog", "vsim"):
            candidate = args.modelsim_dir / (name + ".exe")
            if not candidate.is_file():
                candidate = args.modelsim_dir / name
            if not candidate.is_file():
                raise RuntimeError(f"ModelSim executable not found: {candidate}")
            executables[name] = candidate.resolve()
        golden_vectors()
        parameters = [] if args.phy_only else core_image(args.image_dir.resolve())
        run([executables["vlib"], "work"], "vlib.log")
        sources = [MODULES / "microos_spi.v", MODULES / "microos_frame_bridge.v", BENCH]
        if not args.phy_only:
            sources.extend(MODULES / name for name in ("microos_memory.v", "microos_divider.v", "microos_core.v"))
        sources = snapshot_sources(sources)
        run([executables["vlog"], "-sv", "-work", "work", *sources], "vlog.log")
        script = "onerror {quit -code 1}; onbreak {quit -code 1}; run -all; quit -code 0"
        benches = [("microos_spi_tb", [])]
        if not args.phy_only:
            benches.extend((bench, parameters) for bench in ("microos_spi_core_tb", "microos_spi_e2e_tb"))
        for bench, generics in benches:
            run([executables["vsim"], "-c", "-onfinish", "stop", *generics,
                 "work." + bench, "-do", script, "-l", bench + ".transcript"],
                bench + ".log", pass_marker="PASS: " + bench)
        print("PASS: microOS SPI regression" + (" (PHY/mock core)" if args.phy_only else
              " (PHY/mock + core diagnostics + four compiled demos TERMINATED, deterministic bench provider)"))
        if args.synth:
            synthesize(args.quartus_dir.resolve())
        return 0
    except (OSError, ValueError, KeyError, RuntimeError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
