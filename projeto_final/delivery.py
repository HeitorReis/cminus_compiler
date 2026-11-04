from pathlib import Path
import subprocess
import sys
import os
import shutil

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)

def run(*args):
    subprocess.run(args, check=True)

command = sys.argv[1] if len(sys.argv) > 1 else 'help'
if command == 'help':
    print('make help compile images firmware quartus clean\nEnvironment: ARDUINO_CLI, QUARTUS_SH. Programming is explicit; see README.')
elif command == 'compile':
    run('make', '-C', 'compiler', 'bin/c-c')
elif command == 'images':
    run(sys.executable, '-B', '-m', 'operating_system.preempt.build')
    run(sys.executable, '-B', '-m', 'operating_system.preempt.programs')
elif command == 'firmware':
    run(os.environ.get('ARDUINO_CLI', 'arduino-cli'), 'compile', '--fqbn', 'arduino:avr:uno', '--build-path', str(ROOT / 'build/arduino'), 'operating_system/io_module/preempt_os_io')
elif command == 'quartus':
    os.chdir(ROOT / 'processor/Processor_home_testing')
    run(os.environ.get('QUARTUS_SH', 'quartus_sh'), '--flow', 'compile', 'PreemptOS_EP4CE10')
elif command == 'clean':
    for relative in ['build', 'compiler/build', 'compiler/bin', 'compiler/docs/generated', 'operating_system/preempt/build', 'processor/Processor_home_testing/db', 'processor/Processor_home_testing/incremental_db', 'processor/Processor_home_testing/preempt_os_ep4ce10_output']:
        target = (ROOT / relative).resolve()
        assert target.is_relative_to(ROOT) and target != ROOT
        if target.exists():
            shutil.rmtree(target)
    for cache in ROOT.rglob('__pycache__'):
        shutil.rmtree(cache)
else:
    raise SystemExit('Unknown command: ' + command)
