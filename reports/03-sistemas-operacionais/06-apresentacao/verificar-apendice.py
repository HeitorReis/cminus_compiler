from pathlib import Path
import json, re
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parent
document=(root/'microos-pc2-pc3.html').read_text(encoding='utf-8')
assert not re.search(r'notes|noteBody|speech|\bcue\b|Notas do apresentador|N notas',document,re.I)
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=r'C:\Program Files\Google\Chrome\Application\chrome.exe',headless=True)
    page=browser.new_page(viewport={'width':1600,'height':900},device_scale_factor=1)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.emulate_media(reduced_motion='reduce')
    page.goto((root/'microos-pc2-pc3.html').as_uri())
    assert page.locator('.main-slide').count()==24
    count=page.locator('.slide').count()
    assert count>24
    assert page.locator('#notes').count()==0
    assert page.locator('.main-slide .node:not(:has(a[data-topic]))').count()==0
    out=root/'qa-apendice';out.mkdir(exist_ok=True)
    bad=[]
    for i in range(count):
        page.evaluate('n=>go(n)',i);page.wait_for_timeout(20)
        overflow=page.locator('.slide.active').evaluate('s=>[...s.querySelectorAll("h1,.node,.code-panel,pre,.support-summary,.topic-index")].filter(e=>{let r=e.getBoundingClientRect(),p=s.getBoundingClientRect();return r.right>p.right+1||r.bottom>p.bottom-65||r.left<p.left||r.top<p.top}).map(e=>({text:e.textContent.slice(0,60),bottom:e.getBoundingClientRect().bottom}))')
        if overflow:bad.append({'slide':i,'issues':overflow})
        expected=f'{i+1} / 24' if i<24 else '24 / 24 · Apoio'
        assert page.locator('#count').inner_text()==expected
        slideid=page.locator('.slide.active').get_attribute('id')
        if slideid in ['slide-11','apoio-indice','apoio-header','apoio-eeprom','apoio-microfs','apoio-cache','apoio-frontend','apoio-context']:
            page.screenshot(path=str(out/(slideid+'.png')))
    assert not bad,json.dumps(bad,ensure_ascii=False)
    links=page.locator('[data-topic]').evaluate_all('(as)=>as.map(a=>a.dataset.topic)')
    ids=page.locator('.support').evaluate_all('(ss)=>ss.map(s=>s.id)')
    assert all('apoio-'+x in ids for x in links)
    page.evaluate('go(10)')
    page.locator('.slide.active a[data-topic="header"]').click()
    assert page.locator('.slide.active').get_attribute('id')=='apoio-header'
    assert page.locator('.slide.active .code-panel').count()==2
    assert page.locator('#apoio-header pre a[data-topic="header"]').count()>0
    page.keyboard.press('b');assert page.locator('#count').inner_text()=='11 / 24'
    page.keyboard.press('a');assert page.locator('.slide.active').get_attribute('id')=='apoio-indice'
    page.locator('.slide.active a[data-topic="eeprom"]').click()
    page.keyboard.press('b');assert page.locator('.slide.active').get_attribute('id')=='apoio-indice'
    page.locator('.slide.active [data-back]').click();assert page.locator('#count').inner_text()=='11 / 24'
    page.keyboard.press('End');assert page.locator('#count').inner_text()=='24 / 24'
    page.keyboard.press('ArrowRight');assert page.locator('.slide.active').get_attribute('id')=='apoio-indice'
    page.keyboard.press('Escape');assert page.locator('#count').inner_text()=='24 / 24'
    page.keyboard.press('Home');page.keyboard.press('ArrowRight');assert page.locator('#count').inner_text()=='2 / 24'
    page.keyboard.press('l');assert page.locator('#pointer').is_visible()
    page.keyboard.press('f');assert page.locator('#spot').is_visible()
    page.keyboard.press('Escape');page.keyboard.press('t');page.wait_for_timeout(1200)
    assert '00:01' in page.locator('#clock').inner_text()
    page.keyboard.press('r');assert page.locator('#count').inner_text()=='1 / 24'
    page.set_viewport_size({'width':800,'height':600});page.wait_for_timeout(50)
    rect=page.locator('#stage').bounding_box();assert rect['width']<=801 and rect['height']<=601
    page.goto((root/'microos-pc2-pc3.html').as_uri()+'#apoio-header')
    assert page.locator('.slide.active').get_attribute('id')=='apoio-header'
    assert page.locator('#apoio-frontend .lang').first.text_content().startswith('C ·')
    page.emulate_media(media='print')
    assert not page.locator('#hud').is_visible()
    assert not errors,errors
    print(json.dumps({'principais':24,'apoios':count-25,'links':len(links),'overflow':bad,'erros_js':errors,'navegacao_retorno_contador_limpeza':'PASS'},ensure_ascii=False))
    browser.close()
