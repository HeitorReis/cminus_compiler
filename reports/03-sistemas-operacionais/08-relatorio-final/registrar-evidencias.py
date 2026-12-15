"""Registra hashes das fontes consultadas, sem copiar relatórios de terceiros."""
from pathlib import Path
import hashlib
import json
import subprocess

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
PATHS = [
    'operating_system/preempt/kernel.cm',
    'operating_system/preempt/process.cm',
    'operating_system/preempt/shell.cm',
    'operating_system/preempt/build.py',
    'operating_system/preempt/programs.py',
    'operating_system/preempt/README.md',
    'operating_system/preempt/CONTRACT.md',
    'operating_system/preempt/COMMANDS.md',
    'operating_system/preempt/VALIDATION.md',
    'operating_system/preempt/test_kernel.py',
    'operating_system/preempt/build/manifest.json',
    'operating_system/io_module/preempt_os_io/preempt_os_io.ino',
    'operating_system/io_module/preempt_os_io/manifest.json',
    'compiler/codegen/codegen.py',
    'processor/Processor_home_testing/PreemptOS.v',
    'processor/Processor_home_testing/integrated.v',
    'processor/Processor_home_testing/mux_write_in_reg.v',
    'processor/Processor_home_testing/PreemptOS_EP4CE10.qsf',
    'processor/Processor_home_testing/SoftwareOS.sdc',
    'processor/Processor_home_testing/modules/PC_main.v',
    'processor/Processor_home_testing/modules/InstructionMemory.v',
    'processor/Processor_home_testing/modules/registerBank.v',
    'processor/Processor_home_testing/modules/ControlUnit.v',
    'processor/Processor_home_testing/modules/CPSR_module.v',
    'processor/Processor_home_testing/modules/FlagVerifier.v',
    'processor/Processor_home_testing/modules/alu.v',
    'processor/Processor_home_testing/modules/DataMemory.v',
    'processor/Processor_home_testing/modules/software_os_divider.v',
    'processor/Processor_home_testing/modules/software_os_extensions.v',
    'processor/Processor_home_testing/modules/software_os_spi.v',
    'processor/Processor_home_testing/preempt_os_ep4ce10_output/PreemptOS_EP4CE10.fit.summary',
    'processor/Processor_home_testing/preempt_os_ep4ce10_output/PreemptOS_EP4CE10.sta.summary',
    'tools/run_preempt_kernel.py',
]
EVID = 'reports/03-sistemas-operacionais/02-evolucao-cminus/evidencias/'
PATHS += [EVID+name for name in [
    '2026-11-02-preemptiva-fisica-primeiro-lote.md',
    '2026-11-02-persistencia-fisica.md',
    '2026-11-02-shell-fisica-leitura.md',
    '2026-11-02-shell-fisica-edicao-copia.md',
]]
INPUTS = [
    'relatorio_Thiago_Hideki_Sato.pdf',
    'relatorio_Victor_Reno_Poglioni.pdf',
    'relatorio_Igor_Luppi_de_Oliveira.pdf',
    'ficha_avaliacao_relatorio_PC4 (1).pdf',
    'Latex (1).zip',
    'referencias (1).bib',
    'modelo-relatorio-LabAOC.tex',
]


def item(path, label):
    data = path.read_bytes()
    return {'path': label, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


if __name__ == '__main__':
    sources = [item(ROOT/p, p) for p in PATHS]
    commit = subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    record = {'schema_version': 1, 'consultado_em': '2026-12-14',
              'git_head': commit, 'worktree_modificado': True,
              'nota': 'Hashes do estado local consultado; HEAD sozinho não identifica esse estado. Resultados históricos não foram reexecutados na redação.',
              'fontes': sources,
              'insumos_fornecidos': [item(Path('D:/Downloads')/p,p) for p in INPUTS]}
    doc = BASE/'documentacao'
    doc.mkdir(exist_ok=True)
    (doc/'manifesto-evidencias.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    site = {'consultado_em': record['consultado_em'], 'git_head': commit,
            'worktree_modificado': True,
            'nota': 'Visão funcional do RTL local; links do histórico podem diferir deste estado.',
            'fontes': [s for s in sources if s['path'].endswith('.v')]}
    (BASE/'site-datapath/fontes.json').write_text(json.dumps(site,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'{len(sources)} fontes e {len(INPUTS)} insumos identificados por SHA256.')
