from pathlib import Path
from urllib.parse import urlparse,parse_qs
from playwright.sync_api import sync_playwright
import json
r=Path(__file__).resolve().parent
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=r'C:\Program Files\Google\Chrome\Application\chrome.exe',headless=True)
    context=b.new_context(viewport={'width':1600,'height':900})
    deck=context.new_page();errors=[]
    context.on('page',lambda page:page.on('pageerror',lambda e:errors.append(str(e))))
    deck.on('pageerror',lambda e:errors.append(str(e)))
    deck.emulate_media(reduced_motion='reduce')
    deck.goto((r/'microos-pc2-pc3.html').as_uri())
    deck.evaluate('go(10)')
    with context.expect_page() as event:
        deck.locator('.slide.active a[data-topic="header"]').click()
    material=event.value;material.wait_for_load_state()
    assert urlparse(material.url).fragment=='apoio-header'
    assert parse_qs(urlparse(material.url).query)['slide']==['11']
    assert material.locator('article:not([hidden]) h1').inner_text()=='Header da imagem'
    assert deck.locator('.slide.active').get_attribute('id')=='apoio-header'
    material.locator('#return').click()
    assert material.locator('#counter').inner_text()=='Slide 11 / 24'
    deck.evaluate('go(10)')
    deck.locator('.slide.active a[data-topic="cache"]').click()
    material.wait_for_url('**/*#apoio-cache')
    material.wait_for_function('document.querySelector("article:not([hidden])").id==="apoio-cache"')
    assert len(context.pages)==2,'Material deve reutilizar a mesma aba'
    assert deck.locator('.slide.active').get_attribute('id')=='apoio-cache'
    ids=material.locator('article.page').evaluate_all('(as)=>as.map(a=>a.id)')
    links=deck.locator('[data-topic]').evaluate_all('(as)=>as.map(a=>({id:a.dataset.topic,href:a.getAttribute("href"),target:a.target}))')
    assert all('apoio-'+a['id'] in ids for a in links)
    assert all(a['href']=='apoio-apresentador-retrato.html#apoio-'+a['id'] for a in links)
    assert all(a['target']=='microos-material-apoio' for a in links)
    # Touch on a different subject and preserve its originating main slide.
    deck.evaluate('go(8)');deck.locator('.slide.active a[data-topic="eeprom"]').click()
    material.wait_for_url('**/*#apoio-eeprom')
    material.wait_for_function('document.querySelector("article:not([hidden])").id==="apoio-eeprom"')
    material.locator('#return').click();assert material.locator('#counter').inner_text()=='Slide 9 / 24'
    assert deck.locator('.main-slide').count()==24
    assert material.locator('article.page').count()==63
    assert not errors,errors
    print(json.dumps({'links_conectados':len(links),'topicos':len(set(a['id'] for a in links)),'janela_reutilizada':True,'origem_header':11,'origem_eeprom':9,'erros_js':errors},ensure_ascii=False))
    b.close()
