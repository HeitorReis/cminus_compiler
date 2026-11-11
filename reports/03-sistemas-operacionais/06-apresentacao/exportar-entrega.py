"""Copia os HTMLs atuais e exporta apenas os 24 slides principais."""
from pathlib import Path
import hashlib
import json
import shutil
import pymupdf
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'entrega'
QA=ROOT/'qa-pdf'
OUT.mkdir(exist_ok=True)
QA.mkdir(exist_ok=True)
files=['microos-pc2-pc3.html','apoio-apresentador-retrato.html']
for filename in files:
    shutil.copy2(ROOT/filename,OUT/filename)
    assert (ROOT/filename).read_bytes()==(OUT/filename).read_bytes()
pdf=OUT/'microos-pc2-pc3-24-slides.pdf'
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=r'C:\Program Files\Google\Chrome\Application\chrome.exe',headless=True)
    page=browser.new_page(viewport={'width':1600,'height':900})
    page.goto((OUT/files[0]).as_uri())
    page.emulate_media(media='print',reduced_motion='reduce')
    assert page.locator('.main-slide').count()==24
    titles=page.locator('.main-slide h1').all_text_contents()
    page.evaluate('''() => {
        document.querySelectorAll('.slide:not(.main-slide),#hud,#help,#pointer,#spot,#progress').forEach(e=>e.remove());
        document.querySelectorAll('.main-slide').forEach(e=>{e.inert=false;e.removeAttribute('aria-hidden')});
        document.querySelectorAll('a').forEach(e=>{e.removeAttribute('href');e.removeAttribute('target')});
    }''')
    page.add_style_tag(content='''
      @page{size:1600px 900px;margin:0}
      html,body{margin:0!important;padding:0!important;width:1600px!important;height:auto!important;overflow:visible!important;background:#080e18!important;-webkit-print-color-adjust:exact;print-color-adjust:exact}
      #stage{position:static!important;transform:none!important;width:1600px!important;height:auto!important;overflow:visible!important}
      .main-slide{display:block!important;position:relative!important;inset:auto!important;width:1600px!important;height:900px!important;visibility:visible!important;opacity:1!important;transform:none!important;break-inside:avoid;break-after:page;page-break-after:always}
      .main-slide:last-child{break-after:auto;page-break-after:auto}
      .node{opacity:1!important;transform:none!important}
      *,*::before,*::after{animation:none!important;transition:none!important}
      .flow .visual::after,.quantum .visual::after{display:none!important}
      a{border-bottom:none!important;text-decoration:none!important}
    ''')
    page.evaluate('document.fonts.ready')
    page.pdf(path=str(pdf),width='1600px',height='900px',print_background=True,
             prefer_css_page_size=True,display_header_footer=False,margin={'top':'0','bottom':'0','left':'0','right':'0'})
    browser.close()
doc=pymupdf.open(pdf)
assert len(doc)==24,len(doc)
sheet=Image.new('RGB',(1280,6*200),'#dfe5e8')
draw=ImageDraw.Draw(sheet)
normalize=lambda s:''.join(s.split()).casefold()
for i,page in enumerate(doc):
    assert abs(page.rect.width/page.rect.height-16/9)<.001
    assert normalize(titles[i]) in normalize(page.get_text()),(i+1,titles[i])
    assert f'{i+1:02d} / 24' in page.get_text(),i+1
    assert not page.get_links(),f'Link de consulta indevido na página {i+1}'
    pix=page.get_pixmap(matrix=pymupdf.Matrix(320/page.rect.width,320/page.rect.width),alpha=False)
    thumb=Image.frombytes('RGB',[pix.width,pix.height],pix.samples)
    x=(i%4)*320;y=(i//4)*200
    sheet.paste(thumb,(x,y));draw.text((x+8,y+182),f'{i+1:02d} - {titles[i]}',fill='#142b31')
    if i in (0,10,11,23):page.get_pixmap(matrix=pymupdf.Matrix(1,1),alpha=False).save(str(QA/f'pagina-{i+1:02d}.png'))
sheet.save(QA/'contato-24-slides.png')
manifest={name:hashlib.sha256((OUT/name).read_bytes()).hexdigest() for name in files+[pdf.name]}
(OUT/'sha256.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
print(json.dumps({'pdf':str(pdf),'paginas':len(doc),'proporcao':'16:9','titulos_e_contadores':'24/24 conferidos','htmls':'cópias idênticas aos finais','links_no_pdf':0},ensure_ascii=False))
