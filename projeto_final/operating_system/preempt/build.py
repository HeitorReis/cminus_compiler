"""Build native kernel and initialized message data for the opt-in profile."""
import argparse
import contextlib
import io
import json
from pathlib import Path
import tempfile

from operating_system.target import build as old

HERE = Path(__file__).resolve().parent


def build_image(output_dir=None):
    from codegen import generate_assembly
    from assembler import FullCode
    output_dir = Path(output_dir or HERE / 'build')
    pool = json.loads((HERE / 'messages.json').read_text(encoding='utf-8'))['words']
    sources = [HERE / name for name in ('kernel.cm','process.cm','shell.cm')]
    text = sources[0].read_text(encoding='utf-8')
    text = f'int sh_messages[{len(pool)}];\n' + text
    text += '\n'.join(p.read_text(encoding='utf-8') for p in sources[1:])
    frontend = old.build_frontend()
    with tempfile.TemporaryDirectory(prefix='cminus-preempt-') as directory:
        combined = Path(directory) / 'combined.cm'
        combined.write_text(text,encoding='utf-8')
        ir = old.compile_source(combined,frontend=frontend)
    with contextlib.redirect_stdout(io.StringIO()):
        assembly = generate_assembly(ir,software_os=True,static_words=1536,initial_sp=3071)
    machine = FullCode(assembly.splitlines(),software_os=True,data_limit=1536,compact_literals=True)
    if machine.response != '-> Success':
        raise ValueError(machine.response)
    if len(machine.text_words)>8192 or len(machine.data_image)>1536:
        raise ValueError(f'preempt kernel needs ROM{len(machine.text_words)}/8192 '
                         f'RAMstatic{len(machine.data_image)}/1536')
    data = list(machine.data_image)+[0]*(3072-len(machine.data_image))
    addr = machine.data_labels['var_sh_messages']
    data[addr:addr+len(pool)] = pool
    manifest = {'schema_version':1,'profile':'preempt-os','word_width':32,
                'rom_depth':8192,'ram_depth':3072,'rom_words_used':len(machine.text_words),
                'data_words_used':len(machine.data_image),'static_limit':1536,
                'context_words':35,'initial_sp':3071,'kernel_stack_range':[2784,3071],
                'text_labels':machine.text_labels,'data_labels':machine.data_labels,
                'sources':[str(p) for p in sources],
                'words':machine.text_words+[0]*(8192-len(machine.text_words)), 'data':data}
    old.write_images(manifest,output_dir,assembly)
    return manifest


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir',type=Path,default=HERE/'build')
    args=parser.parse_args()
    manifest=build_image(args.output_dir)
    print(f"ROM {manifest['rom_words_used']}/8192; data {manifest['data_words_used']}/1536")


if __name__=='__main__':
    main()
