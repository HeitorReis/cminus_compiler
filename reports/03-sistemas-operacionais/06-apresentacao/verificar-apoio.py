from pathlib import Path
import json
from playwright.sync_api import sync_playwright
r=Path(__file__).resolve().parent
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=r'C:\Program Files\Google\Chrome\Application\chrome.exe',headless=True)
    context=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,device_scale_factor=1)
    page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto((r/'apoio-apresentador-retrato.html').as_uri())
    page.emulate_media(reduced_motion='reduce')
    expected=json.loads((r/'slides-principais.json').read_text(encoding='utf-8'))
    assert page.locator('article.page').count()==63
    assert page.locator('article.page p').count()==0
    for i,d in enumerate(expected):
        assert page.locator('article.page').nth(i).locator('h1').inner_text()==d['title']
        assert page.locator('article.page').nth(i).locator('.summary h2').text_content()=='Resumo da fala'
    for width in (360,390,768):
        page.set_viewport_size({'width':width,'height':844})
        for i in range(63):
            page.evaluate('i=>go(i)',i)
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,i)
        buttons=page.locator('header button').evaluate_all('(bs)=>bs.map(b=>({w:b.getBoundingClientRect().width,h:b.getBoundingClientRect().height}))')
        assert all(b['w']>=48 and b['h']>=48 for b in buttons),buttons
    page.set_viewport_size({'width':390,'height':844});page.evaluate('go(0)')
    page.locator('#next').tap();assert page.locator('#counter').inner_text()=='Slide 2 / 24'
    page.locator('#prev').tap();assert page.locator('#counter').inner_text()=='Slide 1 / 24'
    page.locator('#menu').tap();page.locator('#search').fill('Carregador')
    assert page.locator('.index-item').count()>0
    page.locator('.index-item').filter(has_text='11. Carregador').tap()
    assert page.locator('#counter').inner_text()=='Slide 11 / 24'
    page.locator('#slide-11 [data-topic="header"]').tap()
    assert page.locator('article:not([hidden])').get_attribute('id')=='apoio-header'
    page.locator('#return').tap();assert page.locator('#counter').inner_text()=='Slide 11 / 24'
    page.reload();assert page.locator('#counter').inner_text()=='Slide 11 / 24'
    page.locator('#larger').tap();assert page.evaluate('getComputedStyle(document.body).fontSize')=='22px'
    page.locator('#theme').tap();assert page.locator('body').evaluate('b=>b.classList.contains("light")')
    page.locator('#theme').tap()
    out=r/'qa-apoio';out.mkdir(exist_ok=True)
    page.screenshot(path=str(out/'celular-carregador.png'))
    page.evaluate('go(18)');page.screenshot(path=str(out/'celular-arquivos.png'))
    page.locator('#slide-19 details summary').tap();assert page.locator('#slide-19 details').get_attribute('open') is not None
    page.locator('#menu').tap();page.locator('#search').fill('inexistente-abc-123');assert page.locator('#empty').is_visible()
    page.locator('#search').fill('');assert page.locator('.index-item').count()==63
    page.screenshot(path=str(out/'celular-indice.png'))
    page.locator('#close').tap()
    assert not errors,errors
    print(json.dumps({'paginas_principais':24,'apoios':39,'telas_sem_overflow':[360,390,768],'toque_busca_retorno_fontes_tema':'PASS','erros_js':errors},ensure_ascii=False))
    browser.close()
