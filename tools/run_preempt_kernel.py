"""Compare compiled C-minus preemptive kernel on model and original RTL.

Only raw text, block and immutable program-ROM devices are simulated here.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
from operating_system.preempt.model import PreemptCPU,CatalogPeripheral
from operating_system.target.verify import advance,values
from tools.run_software_os_rtl import HOME,MODELSIM,MODULES
from tools.run_machine_code import SELECTED_TEN_PRESET_VECTORS

BATCH_ORDER=(9,0,1,2,3,4,5,6,7,8)
LINES=[('run all',0),('send 2 10',2),('send 3 5',3),('send 4 10',4),
       ('send 5 29',5),('send 7 15',7),('send 9 48',9),('send 9 18',9),('ps',11)]


def verify_results(cpu,manifest,peripheral):
    """Independent canonical oracle: model/RTL agreement alone is insufficient."""
    if values(cpu,manifest,'state',11)[1:] != [4]*10:
        raise AssertionError('ten users must terminate')
    if values(cpu,manifest,'exitcode',11)[1:] != [0]*10:
        raise AssertionError('all ten users must exit successfully')
    expected={pid:list(SELECTED_TEN_PRESET_VECTORS[index][2])
              for pid,index in enumerate(BATCH_ORDER,1)}
    actual={pid:[v for owner,v in peripheral.outputs if owner==pid] for pid in range(1,11)}
    if actual != expected:
        raise AssertionError(f'canonical outputs differ: {actual}')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--auto',action='store_true',help='run automatic ten-program batch without send/input')
    args=parser.parse_args()
    lines=[('run auto',0),('ps',11)] if args.auto else LINES
    image=ROOT/'operating_system/preempt/build'
    m=json.loads((image/'manifest.json').read_text(encoding='utf-8'))
    cat=json.loads((ROOT/'operating_system/io_module/preempt_os_io/manifest.json').read_text())
    peripheral=CatalogPeripheral(cat);cpu=PreemptCPU(m,peripheral,1000)
    for line,guard in lines:
        advance(cpu,lambda:0 in peripheral.waiting and values(cpu,m,'state',12)[0]==3,
                budget=2000000)
        if guard==11:
            advance(cpu,lambda:values(cpu,m,'state',11)[1:]==[4]*10,budget=5000000)
        elif guard:
            advance(cpu,lambda:values(cpu,m,'syscall',11)[guard]==1,budget=3000000)
        peripheral.feed_line(0,line)
    advance(cpu,lambda:0 in peripheral.waiting and values(cpu,m,'state',12)[0]==3,
            budget=2000000)
    verify_results(cpu,m,peripheral)
    expected=bytes(peripheral.text)
    out=HOME/('preempt_kernel_auto_build' if args.auto else 'preempt_kernel_build');out.mkdir(exist_ok=True)
    for name in ('rom.hex','ram.hex'):(out/name).write_bytes((image/name).read_bytes())
    arrays={'text':expected,'lines':b''.join(s.encode().ljust(64,b'\0') for s,_ in lines),
            'guards':bytes(g for _,g in lines)}
    for name,data in arrays.items():
        (out/(name+'.hex')).write_text(''.join(f'{v:02x}\n' for v in data),encoding='ascii')
    flat=[]
    for program in cat['programs']:
        flat+=program['words']+[0]*(512-len(program['words']))+program['data']+program['header']
    (out/'catalog.hex').write_text(''.join(f'{v&0xffffffff:08x}\n' for v in flat),encoding='ascii')
    outputs=[]
    for pid in range(11):
        words=[v for owner,v in peripheral.outputs if owner==pid]
        outputs += [len(words),*words,*([0]*(16-len(words)))]
    (out/'outputs.hex').write_text(''.join(f'{v&0xffffffff:08x}\n' for v in outputs),encoding='ascii')
    config=[f'`define TEST_STATE {m["data_labels"]["var_state"]}',
            f'`define TEST_SYSCALL {m["data_labels"]["var_syscall"]}',
            f'`define TEST_EXITCODE {m["data_labels"]["var_exitcode"]}',
            f'`define TEST_TEXT_N {len(expected)}',f'`define TEST_LINES_N {len(lines)}',
            f'`define TEST_CATALOG_COUNT {len(cat["programs"])}']
    for name in ('rom','ram','text','lines','guards','catalog','outputs'):
        config.append(f'`define TEST_{name.upper()} "{(out/(name+".hex")).as_posix()}"')
    (out/'preempt_kernel_config.vh').write_text('\n'.join(config)+'\n',encoding='ascii')
    def run(command,label,timeout=600):
        result=subprocess.run([str(x) for x in command],cwd=out,capture_output=True,text=True,timeout=timeout)
        text=result.stdout+result.stderr;(out/(label+'.log')).write_text(text,encoding='utf-8')
        print(text[-1800:],flush=True)
        if result.returncode or '** Error:' in text or '** Fatal:' in text:
            raise RuntimeError(label+' failed: '+str(out))
        return text
    if not (out/'work').exists():run([MODELSIM/'vlib.exe',out/'work'],'vlib')
    sources=[HOME/'modules'/(name+'.v') for name in MODULES]
    sources += [HOME/'mux_write_in_reg.v',HOME/'integrated.v',HOME/'tests/preempt_kernel_tb.v']
    run([MODELSIM/'vlog.exe','-work',out/'work','+incdir+'+str(out),*sources],'compile')
    text=run([MODELSIM/'vsim.exe','-c','-lib',out/'work','preempt_kernel_tb','-do',
              'onerror {quit -code 1}; run -all; quit -code 0'],'kernel')
    if 'PASS PREEMPT C_MINUS_KERNEL' not in text:raise RuntimeError('missing acceptance')
    mode='automatic without user inputs' if args.auto else 'interactive input blocking'
    print(f'PASS model/RTL:ten native programs, timer preemption, {mode}, PID/PPID console')


if __name__=='__main__':main()
