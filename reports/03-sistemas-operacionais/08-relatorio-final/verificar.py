"""Verifica o pacote documental e a identidade das evidências consultadas."""
from pathlib import Path
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
import pymupdf

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.files = []
        self.ids = set()
        self.anchors = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if 'id' in a:
            self.ids.add(a['id'])
        for attr in ('href','src'):
            value = a.get(attr,'')
            if value.startswith('#'):
                self.anchors.append(value[1:])
            elif value and not re.match(r'\w+:',value):
                self.files.append(value)


def check():
    texdir = BASE/'fonte'
    text = '\n'.join(p.read_text(encoding='utf-8') for p in texdir.rglob('*.tex'))
    bib = (texdir/'referencias.bib').read_text(encoding='utf-8')
    keys = set(re.findall(r'@\w+\s*\{\s*([^,]+)',bib))
    cites = {key.strip() for group in re.findall(r'\\cite\w*\{([^}]+)\}',text) for key in group.split(',')}
    assert cites <= keys, ('Citações sem entrada',cites-keys)
    labels = re.findall(r'(?:\\label\{|label=\{)([^}]+)\}',text)
    assert len(labels)==len(set(labels)), 'Rótulos duplicados'
    refs = set(re.findall(r'\\(?:auto|name)?ref\{([^}]+)\}',text))
    assert refs <= set(labels), ('Referências sem rótulo',refs-set(labels))
    for kind,path in re.findall(r'\\(input|includegraphics)(?:\[[^\]]*\])?\{([^}]+)\}',text):
        target = texdir/(path+'.tex' if kind=='input' and not path.endswith('.tex') else path)
        assert target.is_file(), target
    log = (BASE/'entrega/relatorio-so.log').read_text(encoding='utf-8',errors='replace')
    for error in ('Overfull','undefined','Float too large','! LaTeX Error','Fatal error'):
        assert error not in log, error
    manifest = json.loads((BASE/'documentacao/manifesto-evidencias.json').read_text(encoding='utf-8'))
    for source in manifest['fontes']:
        assert hashlib.sha256((ROOT/source['path']).read_bytes()).hexdigest()==source['sha256'], source['path']
    pdf = BASE/'entrega/relatorio-so.pdf'
    with pymupdf.open(pdf) as doc:
        pages = len(doc)
        content = '\n'.join(p.get_text() for p in doc)
        assert '??' not in content, 'Referência não resolvida no PDF'
        assert 'superficial' in content and 'analisado por mim' in content, 'Declaração de IA ausente'
        assert all(p.get_text().strip() for p in doc), 'Página vazia'
        assert sum(bool(p.rotation) for p in doc)==1, 'Figura paisagem não localizada'
    site = BASE/'site-datapath'
    parser = Links()
    parser.feed((site/'index.html').read_text(encoding='utf-8'))
    for name in parser.files:
        assert (site/name).is_file(), name
    assert set(parser.anchors)<=parser.ids, set(parser.anchors)-parser.ids
    assert (site/'datapath.svg').read_bytes()==(texdir/'figuras/datapath.svg').read_bytes()
    svg = ET.fromstring((site/'datapath.svg').read_text(encoding='utf-8'))
    assert len(svg.findall('.//{http://www.w3.org/2000/svg}a'))==11
    full = ET.fromstring((site/'datapath-completo.svg').read_text(encoding='utf-8'))
    assert len(full.findall('.//{http://www.w3.org/2000/svg}g'))>=120
    assert (site/'datapath-completo.pdf').read_bytes()==(texdir/'figuras/datapath-completo.pdf').read_bytes()
    html=(site/'index.html').read_text(encoding='utf-8')
    assert '<h1>datapath microos Heitor Reis</h1>' in html
    assert not re.search(r'<(?:h2|h3|article)\b',html)
    record = {'data':'2026-12-14','paginas':pages,'citacoes_resolvidas':len(cites),
              'referencias_internas_resolvidas':len(refs),'figuras_vetoriais':4,
              'fontes_sha256_conferidas':len(manifest['fontes']),
              'latex_sem_overfull_ou_referencias_indefinidas':True,
              'pdf_sha256':hashlib.sha256(pdf.read_bytes()).hexdigest(),
              'nota':'A inspeção visual e o ensaio de navegador são registrados separadamente no README. Não executa regressões do SO.'}
    (BASE/'documentacao/verificacao.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(record,ensure_ascii=True))


if __name__=='__main__':
    check()
