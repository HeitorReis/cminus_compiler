"""Run the standalone software-OS word FIFO SPI regression in ModelSim.

Only software_os_spi.v and its testbench are compiled. No CPU, kernel, ROM or
other SPI implementation is required. Simulator products stay in --output-dir.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
HOME = ROOT / "processor/Processor_home_testing"
DEFAULT_MODELSIM = Path("D:/intelFPGA/20.1/modelsim_ase/win32aloem")
FAILURE = re.compile(
    r"\*\*\s+(?:Fatal|Error):|\bFATAL\b|Error loading design|license checkout failed", re.I
)


def crc8(body: bytes) -> int:
    value = 0
    for byte in body:
        value ^= byte
        for _ in range(8):
            value = ((value << 1) ^ (0x07 if value & 0x80 else 0)) & 0xFF
    return value


def run(command, output: Path, log_name: str, *, pass_marker=None):
    try:
        result = subprocess.run(
            [str(arg) for arg in command], cwd=output, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180,
        )
    except subprocess.TimeoutExpired as error:
        transcript = error.stdout or b""
        if isinstance(transcript, bytes):
            transcript = transcript.decode(errors="replace")
        (output / log_name).write_text(transcript, encoding="utf-8")
        raise RuntimeError(f"Simulator timeout; see {output / log_name}") from error
    (output / log_name).write_text(result.stdout, encoding="utf-8")
    print(result.stdout, end="", flush=True)
    if result.returncode or FAILURE.search(result.stdout):
        raise RuntimeError(f"Command failed (exit {result.returncode}); see {output / log_name}")
    if pass_marker and pass_marker not in result.stdout:
        raise RuntimeError(f"Missing {pass_marker!r}; see {output / log_name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--modelsim-dir", type=Path, default=DEFAULT_MODELSIM)
    parser.add_argument("--output-dir", type=Path, default=HOME / "build/software_os_spi")
    args = parser.parse_args()
    output = args.output_dir.resolve()
    try:
        executables = {}
        for name in ("vlib", "vlog", "vsim"):
            candidate = args.modelsim_dir / (name + ".exe")
            if not candidate.is_file():
                candidate = args.modelsim_dir / name
            if not candidate.is_file():
                raise RuntimeError(f"ModelSim executable not found: {candidate}")
            executables[name] = candidate.resolve()
        output.mkdir(parents=True, exist_ok=True)
        if crc8(b"123456789") != 0xF4:
            raise RuntimeError("CRC8 check vector failed")
        vectors = []
        for flags, word in ((0, 0), (5, 0x89ABCDEF), (7, 0x89ABCDEF), (2, 0)):
            body = bytes((0xA5, 0x5A, flags)) + word.to_bytes(4, "little")
            vectors.append((body + bytes((crc8(body),))).hex())
        (output / "golden.mem").write_text("\n".join(vectors) + "\n", encoding="ascii")

        snapshot = output / "rtl"
        snapshot.mkdir(exist_ok=True)
        sources = [HOME / "modules/software_os_spi.v", HOME / "tests/software_os_spi_tb.v"]
        hashes = {}
        copies = []
        for source in sources:
            destination = snapshot / source.name
            shutil.copyfile(source, destination)
            hashes[source.relative_to(ROOT).as_posix()] = hashlib.sha256(destination.read_bytes()).hexdigest()
            copies.append(destination)
        (output / "source_sha256.json").write_text(json.dumps(hashes, indent=2) + "\n", encoding="ascii")
        run([executables["vlib"], "work"], output, "vlib.log")
        run([executables["vlog"], "-sv", "-work", "work", *copies], output, "vlog.log")
        script = "onerror {quit -code 1}; onbreak {quit -code 1}; run -all; quit -code 0"
        # 125 kHz contract, minimum supported half-period, non-clock-aligned SCK.
        for half_period in (4000, 80, 137):
            name = f"software_os_spi_{half_period}ns"
            run([executables["vsim"], "-c", "-onfinish", "stop",
                 f"-gHALF_PERIOD_NS={half_period}", "work.software_os_spi_tb",
                 "-do", script, "-l", name + ".transcript"], output, name + ".log",
                pass_marker="PASS: software_os_spi_tb")
        print(f"PASS: software OS SPI regression; logs: {output}")
        return 0
    except (OSError, ValueError, RuntimeError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
