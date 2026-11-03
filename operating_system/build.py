"""Build independent C-minus programs for the microOS ROM and RAM images."""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "compiler" / "codegen"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from assembler import FullCode
from codegen import generate_assembly
from constants import MICROOS_DATA_WORDS, MICROOS_ROM_WORDS

DEFAULT_SOURCES = tuple(
    ROOT / "operating_system" / "programs" / f"{name}.cm"
    for name in ("counter1", "counter2", "inputworker", "filedemo")
)
IR_PATH = Path("docs/generated/intermediate/semantic/ir/generated_IR.txt")


def _run(command, **kwargs):
    result = subprocess.run(command, text=True, capture_output=True, **kwargs)
    if result.returncode:
        raise ValueError(f"command failed ({result.returncode}): {' '.join(map(str, command))}\n"
                         f"{result.stdout[-2000:]}{result.stderr[-4000:]}")
    return result.stdout


def _linux_path(path, distro):
    return _run(["wsl", "-d", distro, "--", "wslpath", "-a", path.resolve().as_posix()]).strip()


def build_frontend(distro="Ubuntu"):
    compiler = ROOT / "compiler"
    if os.name == "nt":
        _run(["wsl", "-d", distro, "--", "make", "-C",
              _linux_path(compiler, distro), "bin/c-c"])
    else:
        _run(["make", "-C", str(compiler), "bin/c-c"])
    return compiler / "bin" / "c-c"


def compile_source(source, *, frontend=None, distro="Ubuntu"):
    source = Path(source).resolve()
    if source.suffix == ".ir":
        return source.read_text(encoding="utf-8").splitlines()
    if source.suffix != ".cm":
        raise ValueError(f"expected a .cm or .ir source: {source}")
    frontend = Path(frontend or ROOT / "compiler/bin/c-c").resolve()
    if os.name == "nt":
        directory = _run(["wsl", "-d", distro, "--", "mktemp", "-d",
                          "/tmp/cminus-microos-XXXXXXXX"]).strip()
        if not directory.startswith("/tmp/cminus-microos-") or "/" in directory[5:]:
            raise ValueError("unexpected WSL temporary directory")
        try:
            _run(["wsl", "-d", distro, "--cd", directory, "--", "env",
                  "CMINUS_MICROOS=1", _linux_path(frontend, distro),
                  _linux_path(source, distro)])
            return _run(["wsl", "-d", distro, "--", "cat",
                         f"{directory}/{IR_PATH.as_posix()}"]).splitlines()
        finally:
            _run(["wsl", "-d", distro, "--cd", "/", "--", "rm", "-r", "--", directory])
    with tempfile.TemporaryDirectory(prefix="cminus-microos-") as directory:
        _run([str(frontend), str(source)], cwd=directory,
             env={**os.environ, "CMINUS_MICROOS": "1"})
        ir_file = Path(directory) / IR_PATH
        if not ir_file.is_file():
            raise ValueError(f"front-end did not produce IR for {source}")
        return ir_file.read_text(encoding="utf-8").splitlines()


def assemble_program(ir):
    with contextlib.redirect_stdout(io.StringIO()):
        assembly = generate_assembly(list(ir), microos=True)
    machine = FullCode(assembly.splitlines(), microos=True, data_limit=MICROOS_DATA_WORDS)
    if machine.response != "-> Success":
        raise ValueError(machine.response)
    data = machine.data_image + [0] * (MICROOS_DATA_WORDS - len(machine.data_image))
    return assembly, machine.text_words, data


def make_manifest(programs):
    if not 1 <= len(programs) <= 4:
        raise ValueError("microOS requires one to four static programs")
    base = 0
    records = []
    for pid, (name, words, data) in enumerate(programs):
        if not words or len(data) != MICROOS_DATA_WORDS:
            raise ValueError(f"invalid code/data image for {name}")
        if any(not isinstance(word, int) or not 0 <= word <= 0xFFFFFFFF
               for word in [*words, *data]):
            raise ValueError(f"invalid 32-bit word in {name}")
        records.append({"pid": pid, "name": name, "base": base, "length": len(words),
                        "entry_pc": 0, "ram_base": 128 + pid * MICROOS_DATA_WORDS,
                        "words": words, "data": data})
        base += len(words)
    if base > MICROOS_ROM_WORDS:
        raise ValueError(f"programs need {base} ROM words; limit is {MICROOS_ROM_WORDS}")
    return {"schema_version": 1, "profile": "microos", "rom_depth": MICROOS_ROM_WORDS,
            "ram_depth": 1024, "word_width": 32, "programs": records}


def _mif(words):
    lines = [f"DEPTH = {len(words)};", "WIDTH = 32;", "ADDRESS_RADIX = DEC;",
             "DATA_RADIX = HEX;", "CONTENT BEGIN"]
    lines.extend(f"  {index} : {word:08X};" for index, word in enumerate(words))
    return "\n".join([*lines, "END;", ""])


def write_images(manifest, output_dir):
    output_dir = Path(output_dir)
    rom = [word for program in manifest["programs"] for word in program["words"]]
    rom += [0] * (MICROOS_ROM_WORDS - len(rom))
    ram = [0] * 1024
    for program in manifest["programs"]:
        base = program["ram_base"]
        ram[base:base + MICROOS_DATA_WORDS] = program["data"]
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, words in (("rom", rom), ("ram", ram)):
        (output_dir / f"{name}.hex").write_text(
            "".join(f"{word:08x}\n" for word in words), encoding="ascii")
        (output_dir / f"{name}.mif").write_text(_mif(words), encoding="ascii")
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def build_image(sources, output_dir, *, distro="Ubuntu"):
    sources = [Path(source).resolve() for source in sources]
    if not 1 <= len(sources) <= 4:
        raise ValueError("microOS requires one to four static programs")
    frontend = build_frontend(distro) if any(source.suffix == ".cm" for source in sources) else None
    programs = []
    assemblies = []
    for source in sources:
        assembly, words, data = assemble_program(compile_source(source, frontend=frontend, distro=distro))
        programs.append((source.stem, words, data))
        assemblies.append(assembly)
    manifest = make_manifest(programs)
    write_images(manifest, output_dir)
    for pid, assembly in enumerate(assemblies):
        (Path(output_dir) / f"program{pid}.asm").write_text(assembly, encoding="ascii")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", nargs="*", type=Path, help="one to four .cm/.ir programs")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "operating_system/build")
    parser.add_argument("--wsl-distro", default="Ubuntu")
    args = parser.parse_args()
    try:
        manifest = build_image(args.sources or DEFAULT_SOURCES, args.output_dir, distro=args.wsl_distro)
    except (ValueError, OSError) as error:
        parser.exit(1, f"microOS build failed: {error}\n")
    for program in manifest["programs"]:
        print(f"PID {program['pid']} {program['name']}: ROM {program['base']}+{program['length']}, "
              f"RAM {program['ram_base']}+224, local entry 0")
    print(f"Images: {args.output_dir.resolve()}")


if __name__ == "__main__":
    main()
