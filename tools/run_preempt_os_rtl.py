"""Verify opt-in mechanisms on the original CPU; optionally freeze fit sources.

Does not build/change compiler sources, kernel images or existing profiles.
The parent integration owns the C-minus kernel/MIF and the physical fit.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
HOME = ROOT / "processor/Processor_home_testing"
BUILD = HOME / "preempt_os_build"
MODELSIM = Path("D:/intelFPGA/20.1/modelsim_ase/win32aloem")


def run(arguments, label, timeout=180):
    result = subprocess.run([str(x) for x in arguments], cwd=BUILD, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
    (BUILD / f"{label}.log").write_text(result.stdout, encoding="utf-8")
    if result.returncode or any(x in result.stdout for x in (
            "** Error:", "** Fatal:", "Failed to open readmem file")):
        print(result.stdout[-5000:])
        raise RuntimeError(f"{label} failed: {BUILD / (label + '.log')}")
    passes = re.findall(r"^# (PASS[^\r\n]*)", result.stdout, re.M)
    print("\n".join(passes) if passes else f"{label}: OK")
    return result.stdout


def simulate(quick=False, test=None):
    qsf = (HOME / "PreemptOS_EP4CE10.qsf").read_text()
    sources = [HOME / x for x in re.findall(
        r"set_global_assignment -name VERILOG_FILE (.+)", qsf)]
    sources += sorted((HOME / "tests").glob("preempt_os_*_tb.v"))
    work = BUILD / "work"
    if not work.exists():
        run([MODELSIM / "vlib.exe", work], "vlib")
    run([MODELSIM / "vlog.exe", "-sv", "-work", work, *sources], "compile")
    cases = [(test if test is not None else 0, 400, 7, 1)]
    if not quick and test is None:
        cases = [(i, 400, 7, 1) for i in range(28)]
        cases += [(0, half, quantum, slot) for half, quantum, slot in (
            (120, 1, 10), (1000, 3, 5), (5000, 17, 2))]
        cases += [(1, half, quantum, 10) for half, quantum in ((120, 1), (120, 3), (1000, 3))]
        cases += [(25, 400, 7, slot) for slot in range(2, 11)]
        cases += [(28, 400, 1000, 1), (24, 400, 1, 1)]
    for case, half, quantum, slot in cases:
        label = f"core_{case}_{half}_{quantum}_{slot}"
        output = run([MODELSIM / "vsim.exe", "-c", "-onfinish", "stop", "-lib", work,
                      "preempt_os_core_tb", f"-gTEST={case}", f"-gHALF_NS={half}",
                      f"-gQUANTUM={quantum}", f"-gSLOT={slot}", "-do",
                      "onerror {quit -code 1}; run -all; quit -code 0"], label)
        if "PASS PREEMPT core" not in output:
            raise RuntimeError(f"missing acceptance marker: {label}")
    if test is None:
        for bench, label, marker in (("preempt_os_control_tb", "controls", "PASS PREEMPT controls"),
                                     ("preempt_os_wrapper_tb", "wrapper", "PASS PREEMPT physical wrapper")):
            output = run([MODELSIM / "vsim.exe", "-c", "-onfinish", "stop", "-lib", work,
                          bench, "-do", "onerror {quit -code 1}; run -all; quit -code 0"], label)
            if marker not in output:
                raise RuntimeError(f"missing {label} acceptance marker")


def freeze(destination: Path, image_dir: Path | None):
    """Freeze exactly the QSF source set, clock constraints and optional images."""
    destination = destination.resolve()
    destination.mkdir(parents=True, exist_ok=False)
    project = "PreemptOS_EP4CE10"
    qsf = (HOME / f"{project}.qsf").read_text()
    hashes = {}
    for name in re.findall(r"set_global_assignment -name (?:VERILOG_FILE|SDC_FILE) (.+)", qsf):
        relative = name.strip().strip('"')
        content = (HOME / relative).read_bytes()
        target = destination / "source" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        hashes[relative] = hashlib.sha256(content).hexdigest()
        qsf = qsf.replace(f" {name}\n", f' "{target.as_posix()}"\n')
    if image_dir is not None:
        for name, depth in (("rom", 8192), ("ram", 3072)):
            content = (image_dir / f"{name}.mif").read_bytes()
            header = content.decode("ascii")
            if not re.search(rf"\bDEPTH\s*=\s*{depth}\s*;", header, re.I) or not re.search(
                    r"\bWIDTH\s*=\s*32\s*;", header, re.I):
                raise ValueError(f"{name}.mif must be {depth}x32")
            target = destination / f"{name}.mif"
            target.write_bytes(content)
            hashes[f"{name}.mif"] = hashlib.sha256(content).hexdigest()
            parameter = "ROM" if name == "rom" else "DATA"
            qsf = re.sub(rf'set_parameter -name {parameter}_MIF [^\n]+',
                         f'set_parameter -name {parameter}_MIF "{target.as_posix()}"', qsf)
    else:
        # Preserve absolute parent image paths: frozen RTL can be fitted later.
        for name in ("ROM", "DATA"):
            match = re.search(rf'set_parameter -name {name}_MIF "([^\"]+)"', qsf)
            if match:
                qsf = qsf.replace(match[0], f'set_parameter -name {name}_MIF "'
                                  f'{(HOME / match[1]).resolve().as_posix()}"')
    (destination / f"{project}.qsf").write_text(qsf, encoding="ascii")
    (destination / f"{project}.qpf").write_bytes((HOME / f"{project}.qpf").read_bytes())
    hashes[f"{project}.qsf"] = hashlib.sha256((destination / f"{project}.qsf").read_bytes()).hexdigest()
    hashes[f"{project}.qpf"] = hashlib.sha256((destination / f"{project}.qpf").read_bytes()).hexdigest()
    (destination / "source_sha256.json").write_text(json.dumps(hashes, indent=2) + "\n", encoding="ascii")
    print(f"FROZEN: {destination}; {len(hashes)} hashes; images={'frozen' if image_dir else 'parent paths'}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--test", type=int)
    parser.add_argument("--freeze", type=Path, help="new isolated directory for parent fit")
    parser.add_argument("--freeze-only", action="store_true")
    parser.add_argument("--image-dir", type=Path, help="optional complete8192/3072x32 MIF pair to freeze")
    args = parser.parse_args()
    BUILD.mkdir(exist_ok=True)
    if not args.freeze_only:
        simulate(args.quick, args.test)
    if args.freeze:
        freeze(args.freeze, args.image_dir)
    elif args.freeze_only:
        parser.error("--freeze-only requires --freeze")


if __name__ == "__main__":
    main()
