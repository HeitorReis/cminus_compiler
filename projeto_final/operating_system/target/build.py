"""Build one C-minus kernel/task image for the software OS profile."""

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

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "compiler" / "codegen"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from assembler import FullCode
from codegen import generate_assembly
from constants import (
    DATA_SECTION_BASE, SOFTWARE_OS_CONTEXT_WORDS, SOFTWARE_OS_INITIAL_SP,
    SOFTWARE_OS_KERNEL_STACK, SOFTWARE_OS_RAM_WORDS, SOFTWARE_OS_ROM_WORDS,
    SOFTWARE_OS_STATIC_WORDS, SOFTWARE_OS_TASK_STACKS,
)

IR_PATH = Path("docs/generated/intermediate/semantic/ir/generated_IR.txt")


def _run(command, **kwargs):
    result = subprocess.run(command, text=True, capture_output=True, **kwargs)
    if result.returncode:
        raise ValueError(f"command failed ({result.returncode}): {' '.join(map(str, command))}\n"
                         f"{result.stdout[-2000:]}{result.stderr[-4000:]}")
    return result.stdout


def _linux_path(path, distro):
    return _run(["wsl", "-d", distro, "--", "wslpath", "-a",
                 Path(path).resolve().as_posix()]).strip()


def build_frontend(distro="Ubuntu"):
    compiler = ROOT / "compiler"
    if os.name == "nt":
        _run(["wsl", "-d", distro, "--", "make", "-C",
              _linux_path(compiler, distro), "bin/c-c"])
    else:
        _run(["make", "-C", str(compiler), "bin/c-c"])
    return compiler / "bin" / "c-c"


def resolve_sources(sources, console="numeric"):
    sources = [Path(source).resolve() for source in sources]
    canonical = ROOT / "operating_system/target/kernel.cm"
    if sources == [canonical.resolve()]:
        sources += [canonical.with_name("shell.cm" if console == "shell" else "demo.cm"),
                    canonical.with_name("scheduler.cm")]
    elif console != "numeric":
        raise ValueError("--console shell requires the canonical kernel.cm as its only source")
    return sources


def compose_sources(sources):
    """Keep declaration order: this language has no linker or prototypes."""
    sources = resolve_sources(sources)
    if not sources or any(source.suffix != ".cm" for source in sources):
        raise ValueError("expected one or more .cm sources in declaration order")
    return "\n\n".join(source.read_text(encoding="utf-8") for source in sources) + "\n"


def compile_source(source, *, frontend=None, distro="Ubuntu"):
    source = Path(source).resolve()
    if source.suffix == ".ir":
        return source.read_text(encoding="utf-8").splitlines()
    if source.suffix != ".cm":
        raise ValueError(f"expected a .cm or .ir source: {source}")
    frontend = Path(frontend or ROOT / "compiler/bin/c-c").resolve()
    with tempfile.TemporaryDirectory(prefix="cminus-software-os-") as directory:
        if os.name == "nt":
            _run(["wsl", "-d", distro, "--cd", _linux_path(directory, distro),
                  "--", "env", "-u", "CMINUS_MICROOS", "CMINUS_SOFTWARE_OS=1",
                  _linux_path(frontend, distro), _linux_path(source, distro)])
        else:
            environment = dict(os.environ)
            environment.pop("CMINUS_MICROOS", None)
            environment["CMINUS_SOFTWARE_OS"] = "1"
            _run([str(frontend), str(source)], cwd=directory, env=environment)
        ir_file = Path(directory) / IR_PATH
        if not ir_file.is_file():
            raise ValueError(f"front-end did not produce IR for {source}")
        return ir_file.read_text(encoding="utf-8").splitlines()


def _validate_rom_depth(rom_depth):
    if (not isinstance(rom_depth, int) or isinstance(rom_depth, bool) or
            rom_depth < 1 or rom_depth > 8192 or rom_depth & (rom_depth - 1)):
        raise ValueError("ROM depth must be a power of two between 1 and 8192 words")


def _assemble(ir, rom_depth):
    _validate_rom_depth(rom_depth)
    with contextlib.redirect_stdout(io.StringIO()):
        assembly = generate_assembly(list(ir), software_os=True)
    machine = FullCode(assembly.splitlines(), software_os=True,
                       data_limit=SOFTWARE_OS_STATIC_WORDS)
    if machine.response != "-> Success":
        raise ValueError(f"software OS assembly failed: {machine.response}")
    if len(machine.text_words) > rom_depth:
        raise ValueError(f"software OS code needs {len(machine.text_words)} ROM words; "
                         f"limit is {rom_depth}")
    if len(machine.data_image) > SOFTWARE_OS_STATIC_WORDS:
        raise ValueError(f"software OS data/literals need {len(machine.data_image)} words; "
                         f"limit is {SOFTWARE_OS_STATIC_WORDS}")
    return assembly, machine


def assemble_program(ir, *, rom_depth=SOFTWARE_OS_ROM_WORDS):
    assembly, machine = _assemble(ir, rom_depth)
    data = machine.data_image + [0] * (SOFTWARE_OS_RAM_WORDS - len(machine.data_image))
    return assembly, machine.text_words, data


def _mif(words):
    lines = [f"DEPTH = {len(words)};", "WIDTH = 32;", "ADDRESS_RADIX = DEC;",
             "DATA_RADIX = HEX;", "CONTENT BEGIN"]
    lines.extend(f"  {index} : {word:08X};" for index, word in enumerate(words))
    return "\n".join([*lines, "END;", ""])


def write_images(manifest, output_dir, assembly):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, words in (("rom", manifest["words"]), ("ram", manifest["data"])):
        (output_dir / f"{name}.hex").write_text(
            "".join(f"{word:08x}\n" for word in words), encoding="ascii")
        (output_dir / f"{name}.mif").write_text(_mif(words), encoding="ascii")
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (output_dir / "image.asm").write_text(assembly, encoding="utf-8")


def build_image(sources, output_dir, *, frontend=None, distro="Ubuntu",
                rom_depth=None, console="numeric"):
    if console not in ("numeric", "shell"):
        raise ValueError("console must be numeric or shell")
    if rom_depth is None:
        rom_depth = 8192 if console == "shell" else SOFTWARE_OS_ROM_WORDS
    _validate_rom_depth(rom_depth)
    sources = resolve_sources(sources, console)
    if len(sources) == 1 and sources[0].suffix == ".ir":
        ir = compile_source(sources[0])
    else:
        combined = compose_sources(sources)
        frontend = frontend or build_frontend(distro)
        with tempfile.TemporaryDirectory(prefix="cminus-software-os-source-") as directory:
            source = Path(directory) / "combined.cm"
            source.write_text(combined, encoding="utf-8")
            ir = compile_source(source, frontend=frontend, distro=distro)
    assembly, machine = _assemble(ir, rom_depth)
    code_size, data_size = len(machine.text_words), len(machine.data_image)
    tasks = [
        {"name": f"task{index}", "entry_pc": machine.text_labels[f"task{index}"],
         "stack_range": list(stack)}
        for index, stack in enumerate(SOFTWARE_OS_TASK_STACKS)
        if f"task{index}" in machine.text_labels
    ]
    manifest = {
        "schema_version": 1, "profile": "software-os", "console": console, "word_width": 32,
        "rom_depth": rom_depth, "ram_depth": SOFTWARE_OS_RAM_WORDS,
        "rom_words_used": code_size, "data_words_used": data_size,
        "entry_pc": 0, "initial_sp": SOFTWARE_OS_INITIAL_SP,
        "context_words": SOFTWARE_OS_CONTEXT_WORDS,
        "globals_base": DATA_SECTION_BASE, "static_limit": SOFTWARE_OS_STATIC_WORDS,
        "kernel_stack_range": list(SOFTWARE_OS_KERNEL_STACK), "tasks": tasks,
        "sources": [str(source) for source in sources],
        "text_labels": machine.text_labels, "data_labels": machine.data_labels,
        "words": machine.text_words + [0] * (rom_depth - code_size),
        "data": machine.data_image + [0] * (SOFTWARE_OS_RAM_WORDS - data_size),
    }
    write_images(manifest, output_dir, assembly)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", nargs="+", type=Path,
                        help=".cm sources in declaration order, or one .ir file")
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--wsl-distro", default="Ubuntu")
    parser.add_argument("--rom-depth", type=int)
    parser.add_argument("--console", choices=("numeric", "shell"), default="numeric")
    args = parser.parse_args()
    if args.output_dir is None:
        args.output_dir = ROOT / ('operating_system/target/build-shell' if args.console == 'shell'
                                 else 'operating_system/target/build')
    try:
        manifest = build_image(args.sources, args.output_dir, distro=args.wsl_distro,
                               rom_depth=args.rom_depth, console=args.console)
    except (ValueError, OSError) as error:
        parser.exit(1, f"software OS build failed: {error}\n")
    print(f"ROM: {manifest['rom_words_used']}/{manifest['rom_depth']} words; "
          f"static data/literals: {manifest['data_words_used']}/{manifest['static_limit']} words")
    print(f"Images: {args.output_dir.resolve()}")


if __name__ == "__main__":
    main()
