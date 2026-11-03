"""Run the microOS core in ModelSim and fit the virtual-pin home profile.

Generated products stay in processor/Processor_home_testing/microos_build.
No legacy project is compiled or modified. The virtual-pin SOF is not a board image.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
HOME = ROOT / "processor" / "Processor_home_testing"
BUILD = HOME / "microos_build"
MODELSIM = Path("D:/intelFPGA/20.1/modelsim_ase/win32aloem")
QUARTUS = Path("D:/intelFPGA/20.1/quartus/bin64/quartus_sh.exe")


def run(command, cwd, log):
    result = subprocess.run([str(x) for x in command], cwd=cwd, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=900)
    log.write_text(result.stdout, encoding="utf-8")
    print(result.stdout[-5000:])
    if result.returncode or "** Error:" in result.stdout or "** Fatal:" in result.stdout:
        raise RuntimeError(f"failed: {command[0]}; diagnostics: {log}")
    if "Failed to open readmem file" in result.stdout:
        raise RuntimeError(f"missing simulation image; diagnostics: {log}")
    return result.stdout


def config(programs, rom, ram, log):
    lines = [f'`define TEST_ROM "{rom.as_posix()}"', f'`define TEST_RAM "{ram.as_posix()}"',
             f'`define TEST_LOG "{log.as_posix()}"']
    for pid in range(4):
        entry = next((p for p in programs if p["pid"] == pid), {"base": 0, "length": 0})
        for field in ("base", "length"):
            lines.append(f'`define {field.upper()}{pid} {entry[field]}')
    (BUILD / "microos_test_config.vh").write_text("\n".join(lines)+"\n", encoding="ascii")


def simulate(programs, rom, ram, label):
    work = BUILD / f"work_{label}"
    if not work.exists():
        run([MODELSIM / "vlib.exe", work], BUILD, BUILD / f"{label}_vlib.log")
    log = BUILD / f"{label}_trace.txt"
    config(programs, rom, ram, log)
    sources = [HOME / "modules" / f"microos_{name}.v" for name in ("memory", "divider", "core")]
    sources.append(HOME / "tests" / "microos_core_tb.v")
    run([MODELSIM / "vlog.exe", "-sv", "-work", work, f"+incdir+{BUILD}", *sources],
        BUILD, BUILD / f"{label}_vlog.log")
    script=BUILD/f"{label}.do"
    script.write_text("onerror {quit -code 1}\nrun -all\nquit -code 0\n",encoding="ascii")
    output = run([MODELSIM / "vsim.exe", "-c", "-onfinish", "stop", "-lib", work,
                  "microos_core_tb", "-do", script],
                 BUILD, BUILD / f"{label}_vsim.log")
    if "PASS: microOS core" not in output:
        raise RuntimeError("bench did not reach PASS")
    compare(programs, log)


def compare(programs, log):
    sys.path.insert(0, str(ROOT))
    from operating_system.kernel import Machine
    from tools.run_machine_code import decode_instruction
    import struct
    machine = Machine([p["words"] for p in programs], data_images=[p["data"] for p in programs])
    traces = [[] for _ in range(4)]
    actual_traces = [[] for _ in range(4)]
    expected_events=[[] for _ in range(4)]; actual_events=[[] for _ in range(4)]
    regs, memory, status = {}, {}, {}
    for line in log.read_text().splitlines():
        fields = line.split()
        if fields[0] == "TRACE":
            we=int(fields[4]); mwe=int(fields[8])
            actual_traces[int(fields[1])].append((int(fields[2],16),int(fields[3],16),
                int(fields[7]),we,int(fields[5]) if we else 0,int(fields[6],16) if we else 0,
                mwe,int(fields[9]) if mwe else 0,int(fields[10],16) if mwe else 0))
        elif fields[0] == "EVENT":
            actual_events[int(fields[1])].append(tuple(int(x) for x in fields[2:4])+tuple(int(x,16) for x in fields[4:7]))
        elif fields[0] == "REG": regs[int(fields[1]),int(fields[2])] = int(fields[3],16)
        elif fields[0] == "MEM": memory[int(fields[1]),int(fields[2])] = int(fields[3],16)
        elif fields[0] == "STATUS": status[int(fields[1])] = tuple(int(v,16) for v in fields[2:])
    for _ in range(20000):
        event = machine.step()
        if event is not None:
            pid=event["pid"]; task=machine.tasks[pid]; decoded=None
            if event["instruction"] is not None: decoded=decode_instruction(event["instruction"])
            executed=decoded is not None and event.get("write_condition",False) and event["event"]!="fault"
            we=executed and ((decoded.type_code==0 and decoded.funct<9) or
                (decoded.type_code==1 and decoded.load_bit) or (decoded.type_code==2 and decoded.operand2 in (0,2)))
            rd=(0 if decoded.type_code==2 else decoded.rd) if we else 0
            mwe=executed and decoded.type_code==1 and not decoded.load_bit
            addr=128+pid*224+task.registers[decoded.ro] if mwe else 0
            traces[pid].append((event["pc_before"],event["instruction"] or 0,
                sum(f<<i for i,f in enumerate(task.flags)),int(we),rd,task.registers[rd] if we else 0,
                int(mwe),addr,machine.memory[addr] if mwe else 0))
        for pending in machine.pending_events():
            pid, token, service = pending["pid"], pending["token"], pending["service"]
            r1,r2,r3 = pending["args"]
            # The agreed legacy I/O extension reserves the unused arguments as zero.
            instruction=decode_instruction(machine.programs[pid][machine.tasks[pid].pc-1])
            args=(r1,r2,r3)
            if instruction.type_code==0 and instruction.funct in (9,10):
                args=(0,0,0) if instruction.funct==9 else (r1,0,0)
            expected_events[pid].append((token,service,*args))
            result = 0
            if service==3: result=-17
            elif service==5: result=2
            elif service==6:
                machine.handle_command(5,struct.pack("<BHBIII",pid,r2,3,65,66,10)); result=3
            elif service==7:
                data = machine.handle_command(4,struct.pack("<BHB",pid,r2,3))
                if struct.unpack("<III",data)!=(65,66,10): raise AssertionError("golden file buffer mismatch")
                result=3
            machine.handle_command(6,struct.pack("<BBi",pid,token,result))
        if all(task.state==4 for task in machine.tasks): break
    else: raise AssertionError("golden tasks did not finish")
    for pid, task in enumerate(machine.tasks):
        expected_regs=task.registers+[task.pc,task.link_register,sum(f<<i for i,f in enumerate(task.flags))]
        for index,value in enumerate(expected_regs):
            if regs[pid,index]!=value:
                raise AssertionError(f"PID {pid} reg {index}: RTL {regs[pid,index]:08x}, Python {value:08x}")
        for address in range(224):
            if memory[pid,address]!=machine.memory[128+pid*224+address]:
                raise AssertionError(f"PID {pid} memory {address} mismatch")
        expected_status=(4,task.pc,task.exit_code & 0xffffffff)
        if status[pid]!=expected_status:
            raise AssertionError(f"PID {pid} status {status[pid]} != {expected_status}")
        if actual_traces[pid]!=traces[pid]:
            for index,(actual,expected) in enumerate(zip(actual_traces[pid],traces[pid])):
                if actual!=expected: raise AssertionError(f"PID {pid} trace {index}: RTL {actual}, Python {expected}")
            raise AssertionError(f"PID {pid} instruction trace length mismatch")
        if actual_events[pid]!=expected_events[pid]:
            raise AssertionError(f"PID {pid} service event mismatch: RTL {actual_events[pid]}, expected {expected_events[pid]}")
    print(f"PASS: Python parity, {sum(map(len,traces))} instruction effects and flags; all 140 context words, 896 RAM words and service events")


def encode(op, rd=0, rh=0, operand=0, immediate=True, flags=False, kind=0, cond=0):
    return (cond<<28)|(kind<<26)|(int(immediate)<<25)|(int(flags)<<24)|(op<<20)|(rd<<15)|(rh<<10)|(operand&1023)


def directed_image():
    common=[encode(8,r,operand=100+r) for r in range(32) if r!=29]
    common += [encode(8,24,operand=64),encode(1,5,5,105,flags=True),
               encode(0,operand=0,immediate=False,kind=2)]*1
    common += [encode(8,operand=2,kind=3),encode(0,operand=2,kind=3),
               encode(4,operand=0,immediate=False,kind=3)]
    common += [encode(0,operand=0,immediate=False,kind=2)]*2
    common += [encode(0,rh=21,operand=20<<5,immediate=False,kind=1),
               encode(1,22,operand=20<<5,immediate=False,kind=1),
               encode(1,23,operand=24<<5,immediate=False,kind=1),
               encode(8,25,operand=-23),encode(3,25,25,4),encode(2,26,12,13<<5,immediate=False),
               encode(10,operand=7<<5,immediate=False),encode(9,10,immediate=False)]
    faults=[encode(8,1,operand=23),encode(3,2,1,0)]
    stack=[encode(8,29,operand=64)]
    data_images=[]
    for pid in range(4):
        data=[0]*224; data[64]=300+pid; data_images.append(data)
    return save_fixture((common,common,faults,stack),data_images,"directed")


def save_fixture(code, data_images, label):
    programs=[]; rom=[0]*4096; ram=[0]*1024; base=0
    for pid,(words,data) in enumerate(zip(code,data_images)):
        programs.append(dict(pid=pid,base=base,length=len(words),words=words,data=data))
        rom[base:base+len(words)]=words; ram[128+pid*224:128+(pid+1)*224]=data; base+=len(words)
    if base>4096: raise ValueError("fixture exceeds ROM")
    rom_path=BUILD/f"{label}_rom.hex"; ram_path=BUILD/f"{label}_ram.hex"
    for path,words in ((rom_path,rom),(ram_path,ram)):
        path.write_text("".join(f"{word:08x}\n" for word in words),encoding="ascii")
    return programs,rom_path,ram_path


def edge_images():
    empty=[[0]*224 for _ in range(4)]
    invalid=(
        [encode(8,1,operand=1,immediate=False)],
        [encode(0,operand=1023,immediate=False,kind=2)],
        [encode(0,operand=1,kind=3)],
        [encode(8,1,operand=224),encode(1,2,operand=1<<5,immediate=False,kind=1)],
    )
    yield "faults",save_fixture(invalid,empty,"faults")
    divisions=[]; images=[]
    for dividend,divisor in ((-2147483648,-1),(-7,3),(7,-3),(-2147483648,1)):
        data=[0]*224; data[64]=dividend&0xffffffff; data[65]=divisor&0xffffffff; images.append(data)
        divisions.append([encode(8,1,operand=64),encode(1,2,operand=1<<5,immediate=False,kind=1),
            encode(0,1,1,1),encode(1,3,operand=1<<5,immediate=False,kind=1),
            encode(3,4,2,3<<5,immediate=False,flags=True),
            encode(8,5,operand=123,cond=5),encode(0,operand=0,kind=3,cond=1)])
    yield "division",save_fixture(divisions,images,"division")
    far=[0]*4000
    far[:4]=[encode(8,1,operand=64),encode(1,2,operand=1<<5,immediate=False,kind=1),
             encode(8,operand=2<<5,immediate=False,kind=3),encode(0,operand=1,immediate=False,kind=2)]
    far[3999]=encode(4,immediate=False,kind=3)
    data=[0]*224; data[64]=3999
    yield "local_pc",save_fixture((far,[encode(8,1,operand=42)],
        [encode(8,1,operand=64),encode(1,2,operand=1<<5,immediate=False,kind=1),
         encode(0,operand=2<<5,immediate=False,kind=3)],
        [encode(8,1,operand=0)]),[data,empty[1],[0]*64+[0xffffffff]+[0]*159,empty[3]],"local_pc")


def fit(manifest, image_dir):
    entries=manifest["programs"]
    qsf=(HOME/"MicroOS.qsf").read_text()
    for pid in range(4):
        entry=next((p for p in entries if p["pid"]==pid),{"base":0,"length":0})
        for field in ("base","length"):
            qsf+=f'\nset_parameter -name {field.upper()}{pid} {entry[field]}\n'
    # Keep all generated Quartus databases separate from the legacy project.
    qsf=qsf.replace("microos_output",BUILD.as_posix()+"/quartus_output")
    for name in ("MicroOS.v","MicroOS.sdc"):
        qsf=qsf.replace(name,(HOME/name).as_posix())
    qsf=qsf.replace("modules/",(HOME/"modules").as_posix()+"/")
    qsf+=f'\nset_parameter -name ROM_MIF "{(image_dir / "rom.mif").as_posix()}"\n'
    qsf+=f'\nset_parameter -name DATA_MIF "{(image_dir / "ram.mif").as_posix()}"\n'
    (BUILD/"MicroOSFit.qsf").write_text(qsf,encoding="ascii")
    (BUILD/"MicroOSFit.qpf").write_text('PROJECT_REVISION = "MicroOSFit"\n',encoding="ascii")
    output=run([QUARTUS,"--flow","compile","MicroOSFit"],BUILD,BUILD/"quartus.log")
    summary=BUILD/"quartus_output/MicroOSFit.fit.summary"
    if not summary.exists(): raise RuntimeError("missing fitter summary")
    print(summary.read_text())
    sta=BUILD/"quartus_output/MicroOSFit.sta.summary"
    print(sta.read_text())
    if "Fitter Status : Successful" not in summary.read_text(): raise RuntimeError("fit failed")
    import re
    slacks=[float(x) for x in re.findall(r"Slack\s*:\s*(-?[\d.]+)",sta.read_text())]
    if not slacks or min(slacks)<0: raise RuntimeError("timing did not meet 50 MHz")
    print("PASS: virtual-pin EP4CE6 fit and 50 MHz timing; SOF NOT FOR BOARD PROGRAMMING")


def simulate_wrapper():
    work = BUILD / "work_wrapper"
    if not work.exists():
        run([MODELSIM / "vlib.exe", work], BUILD, BUILD / "wrapper_vlib.log")
    sources = [HOME / "modules" / f"microos_{name}.v"
               for name in ("memory", "divider", "core", "spi", "frame_bridge")]
    sources += [HOME / "MicroOS.v", HOME / "tests/microos_wrapper_tb.v"]
    run([MODELSIM / "vlog.exe", "-sv", "-work", work, *sources],
        BUILD, BUILD / "wrapper_vlog.log")
    output = run([MODELSIM / "vsim.exe", "-c", "-onfinish", "stop", "-lib", work,
                  "microos_wrapper_tb", "-do", "run -all; quit -code 0"],
                 BUILD, BUILD / "wrapper_vsim.log")
    if "PASS: microOS physical-mode wrapper" not in output:
        raise RuntimeError("wrapper tristate/reset test did not pass")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fit",action="store_true")
    parser.add_argument("--fit-only",action="store_true")
    parser.add_argument("--directed-only",action="store_true")
    parser.add_argument("--manifest",type=Path,default=ROOT/"operating_system/build/manifest.json")
    args=parser.parse_args(); args.manifest=args.manifest.resolve(); BUILD.mkdir(exist_ok=True)
    manifest=json.loads(args.manifest.read_text())
    if not args.fit_only:
        simulate(*directed_image(),"directed")
        for label,image in edge_images(): simulate(*image,label)
        if not args.directed_only:
            simulate(manifest["programs"],args.manifest.parent/"rom.hex",args.manifest.parent/"ram.hex","demos")
        simulate_wrapper()
    if args.fit or args.fit_only: fit(manifest,args.manifest.resolve().parent)


if __name__=="__main__":
    main()
