"""HTML autônomo: apresentação principal + consulta técnica por assunto."""
from pathlib import Path
import html, json, re

ROOT=Path(__file__).resolve().parent
REPO=ROOT.parents[2]
E=html.escape

def render(slides,css):
    topics=[]
    for name in ['kernel','hardware','ferramentas']:
        topics.extend(json.loads((ROOT/f'apendice-{name}.json').read_text(encoding='utf-8')))
    byid={t['id']:t for t in topics}
    assert len(topics)==len(byid)
    # Preserve the original typography and animations; remove the former overlay styles.
    css=re.sub(r'#notes[^{}]*\{[^{}]*\}','',css).replace(',#notes','')
    css+='''
    a{color:inherit;text-decoration:none}a:focus-visible{outline:3px solid var(--accent);outline-offset:8px}
    .topic-link{border-bottom:1px solid transparent;cursor:pointer;transition:color .2s,border-color .2s}
    .topic-link:hover{color:var(--accent);border-bottom-color:var(--accent)}
    .support h1{font-size:62px;letter-spacing:-2px;margin:5px 0 24px}
    .support{padding:72px 90px 75px}.code-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:32px}
    .code-grid.single{grid-template-columns:1fr}.code-grid.single article{max-width:1180px}
    .code-panel{border-top:2px solid var(--accent);padding-top:16px;min-width:0}
    .code-panel h2{font-size:27px;font-weight:500;margin:0 0 8px}.lang{color:var(--accent);font:19px Consolas,monospace}
    .location{font-size:17px;line-height:1.3;color:#a8bdc9;overflow-wrap:anywhere;margin:5px 0 12px}
    pre{margin:0;padding:16px 18px;background:#101e2b;color:#eff8f6;font:22px/1.3 Consolas,monospace;white-space:pre-wrap;overflow-wrap:anywhere;tab-size:2}
    .code-grid.single pre{font-size:25px;line-height:1.3}.kw{color:#7de5d1}.comment{color:#91a5b3}
    .support-summary{font-size:22px;line-height:1.4;color:#c0d1d7;margin:22px 0 0;max-width:1390px}
    .support-footer{display:flex;align-items:center;gap:22px;position:absolute;bottom:30px;left:90px;right:90px;font-size:19px;color:var(--muted)}
    .support-footer a{color:var(--accent)}.support-footer span{margin-left:auto}
    .topic-index{display:grid;grid-template-columns:repeat(4,1fr);gap:14px 30px;margin-top:30px}
    .topic-index a{font-size:25px;line-height:1.4;padding:6px 0;border-bottom:1px solid #29434c}
    #back{display:none}.support .code-panel{animation:enter .55s ease both}
    @media print{.support-footer,#hud,#help,#pointer,#spot,#progress{display:none!important}.topic-link{border:0}}
    '''
    targets=[
        ['compiler','cpu','terminal'],['cpu','boot','memory','io'],['pcb','memory','microfs','io'],
        ['architecture','cooperative','timer'],['terminal','spi','architecture'],['compiler','frontend','backend','assembler'],
        ['images','flash','quartus'],['boot','boot','boot'],['flash','eeprom','microfs'],
        ['terminal','terminal','terminal','spi','cpu'],['header','loader','checksum','cache'],
        ['memory','memory','stack'],['stack','stack','stack','stack'],['context','context','context','context'],
        ['timer','syscalls','interrupts','architecture'],['timer','timer','timer'],
        ['scheduler','scheduler','io','ps'],['syscalls','syscalls','fork'],['editor','filechange','ps'],
        ['batch','batch','send'],['validation','programs','timer','ps'],['validation','validation','quartus'],
        ['validation','spi','ps'],['architecture','boot','validation']]
    title_targets=['architecture','cpu','architecture','cooperative','architecture','compiler','images','boot',
                   'microfs','spi','loader','memory','stack','context','interrupts','timer','scheduler','syscalls',
                   'shell','programs','validation','validation','validation','architecture']
    def link(text,id):
        split_targets={'nano / cat':[('nano','editor'),('cat','fileio')],
                       'cp / mv / rm':[('cp','editor'),('mv','filechange'),('rm','filechange')],
                       'ls / ps':[('ls','microfs'),('ps','ps')]}
        if text in split_targets:return ' / '.join(link(label,dest) for label,dest in split_targets[text])
        assert id in byid,id
        return f'<a class="topic-link" href="apoio-apresentador-retrato.html#apoio-{id}" target="microos-material-apoio" data-topic="{id}" title="Abrir código e material de apoio: {E(byid[id]["title"])}">{E(text)}</a>'
    sections=[]
    for i,s in enumerate(slides):
        assert len(s['labels'])==len(targets[i])
        nodes=''.join(f'<div class="node" style="--n:{j}">{link(x,targets[i][j])}</div>' for j,x in enumerate(s['labels']))
        sections.append(f'<section id="slide-{i+1}" class="slide main-slide {s["kind"]} {"cover" if i==0 else ""}" aria-hidden="true" aria-label="Slide {i+1}: {E(s["title"])}"><h1>{link(s["title"],title_targets[i])}</h1><div class="visual">{nodes}</div><span class="slide-number">{i+1:02d} / 24</span></section>')
    index_links=''.join(link(t['title'],t['id']) for t in topics)
    footer='<footer class="support-footer"><a href="#voltar" data-back>← Voltar à apresentação</a><a href="#apoio-indice" data-index>Índice técnico · A</a><span>24 / 24 · Apoio técnico</span></footer>'
    sections.append('<section id="apoio-indice" class="slide support" aria-hidden="true" aria-label="Índice técnico"><h1>Índice técnico</h1><div class="topic-index">'+index_links+'</div>'+footer+'</section>')
    source_records=[]
    def highlight(code):
        out=[]
        for line in code.splitlines():
            safe=E(line)
            if line.lstrip().startswith(('//','#','/*','*')):safe=f'<span class="comment">{safe}</span>'
            else:safe=re.sub(r'\b(if|else|while|return|int|void|wire|reg|always|begin|end|def|for|case|assign|const|bool)\b',r'<span class="kw">\1</span>',safe)
            out.append(safe)
        return '\n'.join(out)
    short_summaries={
      'header':'32 palavras: assinatura, versão, tamanho, entrada, dados, checksum e índice. O consumidor valida os campos antes de preparar o processo.',
      'flash':'PROGMEM guarda as imagens somente para leitura. Arrays iguais compartilham armazenamento; cada processo mantém seus próprios dados na FPGA.',
      'eeprom':'Dois bancos: gravar, verificar e publicar o marcador. CRC16 e sequência validam snapshots. Ensaio físico de desligamento ainda pendente.',
      'spi':'SPI modo 0 a 125 kHz: CRC8 e bit alternado verificam o quadro e evitam duplicação. PID/token pertencem à camada de serviço.',
      'terminal':'UNO coleta caracteres e entrega respostas. A interpretação dos comandos continua na shell C-minus da FPGA; serial a 115200 baud.',
      'compiler':'O compilador prepara instruções no PC. Na bancada, kernel e programas executam na CPU da FPGA; Python não executa o SO.',
      'images':'Kernel, catálogo e RTL são preparados offline. MIF inicializa memórias; SOF configura a FPGA. Não editar produtos gerados para corrigir fontes.',
      'programs':'Dez originais e dez automáticos; os presets são código C-minus. O Arduino não fornece entradas artificiais para simular os cálculos.',
      'validation':'Código de verificação, não log de nova execução. Software/modelo/RTL não substituem o ensaio físico da revisão atual.',
      'frontend':'C/Flex/Bison reconhecem e verificam a linguagem; AST representa a estrutura e IR transmite o resultado ao back-end.',
      'backend':'Python converte IR em assembly respeitando registradores, frames e chamadas. Ferramenta de preparação executada no PC.',
      'assembler':'O assembler codifica instruções em palavras de 32 bits; sua saída precisa concordar com a ISA implementada no RTL.'}
    for t in topics:
        panels=[]
        for p in t['panels']:
            path=REPO/p['file']
            src=path.read_text(encoding='utf-8')
            assert p['anchor'] in src,(t['id'],p['anchor'])
            line=src[:src.index(p['anchor'])].count('\n')+1
            lang={'python':'Python','cpp':'C++ · Arduino','c':'C'}.get(p['language'],p['language'])
            location=f'{p["file"]}:{line}'
            source_records.append(dict(topic=t['id'],file=p['file'],line=line,anchor=p['anchor']))
            panels.append(f'<article class="code-panel"><h2>{E(p["label"])}</h2><div class="lang">{E(lang)} · {E(p["module"])}</div><p class="location">{E(location)}</p><pre><code>{highlight(p["code"])}</code></pre></article>')
        summary=short_summaries.get(t['id'],t['summary'])
        sections.append(f'<section id="apoio-{t["id"]}" class="slide support" aria-hidden="true" aria-label="Apoio: {E(t["title"])}"><h1>{E(t["title"])}</h1><div class="code-grid {"single" if len(panels)==1 else ""}">{"".join(panels)}</div><p class="support-summary"><strong>Recorte simplificado.</strong> {E(summary)}</p>{footer}</section>')
    js=r'''
    const slides=[...document.querySelectorAll('.slide')], $=s=>document.querySelector(s);
    const terms={header:'header',flash:'flash',EEPROM:'eeprom',MicroFS:'microfs',SPI:'spi',checksum:'checksum',
      load_step:'loader',start_image:'loader',hw_install:'cache',processctx:'context',kernelctx:'context',
      fork_user:'fork',queue_io:'io',sh_parse:'shell',sh_run:'batch',sh_send:'send',commit:'microfs',
      file_open:'fileio',file_io:'fileio',file_change:'filechange',PREEMPT_QUANTUM:'timer'};
    const matcher=/\b(header|flash|EEPROM|MicroFS|SPI|checksum|load_step|start_image|hw_install|processctx|kernelctx|fork_user|queue_io|sh_parse|sh_run|sh_send|commit|file_open|file_io|file_change|PREEMPT_QUANTUM)\b/gi;
    const keys=Object.fromEntries(Object.entries(terms).map(([k,v])=>[k.toLowerCase(),v]));
    const walker=document.createTreeWalker($('#stage'),NodeFilter.SHOW_TEXT),textNodes=[];
    while(walker.nextNode())if(!walker.currentNode.parentElement.closest('a,.location,.lang,.slide-number'))textNodes.push(walker.currentNode);
    for(const node of textNodes){const text=node.textContent;matcher.lastIndex=0;if(!matcher.test(text))continue;matcher.lastIndex=0;
      const fragment=document.createDocumentFragment();let last=0;for(const match of text.matchAll(matcher)){
        fragment.append(document.createTextNode(text.slice(last,match.index)));const a=document.createElement('a');
        a.className='topic-link';a.dataset.topic=keys[match[0].toLowerCase()];a.href='apoio-apresentador-retrato.html#apoio-'+a.dataset.topic;a.target='microos-material-apoio';a.textContent=match[0];fragment.append(a);last=match.index+match[0].length;
      }fragment.append(document.createTextNode(text.slice(last)));node.replaceWith(fragment);}
    let index=0,origin=0,trail=[],start=null,elapsed=0,playing=false,laser=false,spot=false,hideTimer;
    const fmt=s=>`${Math.floor(s/60).toString().padStart(2,'0')}:${Math.floor(s%60).toString().padStart(2,'0')}`;
    function resize(){document.documentElement.style.setProperty('--scale',Math.min(innerWidth/1600,innerHeight/900))}addEventListener('resize',resize);resize();
    function render(){slides.forEach((s,i)=>{s.classList.toggle('active',i===index);s.setAttribute('aria-hidden',i!==index);s.inert=i!==index});
      $('#progress').style.width=(Math.min(index+1,24)/24*100)+'%';$('#count').textContent=index<24?`${index+1} / 24`:'24 / 24 · Apoio';
      $('#prev').disabled=index===0;$('#next').disabled=index===slides.length-1;$('#back').style.display=index>=24?'block':'none';
      history.replaceState(null,'',index<24?'#'+(index+1):'#'+slides[index].id);}
    function go(n){index=Math.max(0,Math.min(slides.length-1,n));if(index<24){origin=index;trail=[]}render()}
    function topic(id){if(index<24){origin=index;trail=[]}else trail.push(index);const n=slides.findIndex(s=>s.id==='apoio-'+id);if(n>=24){index=n;render()}}
    function companion(id,from){const url=new URL('apoio-apresentador-retrato.html',location.href);url.searchParams.set('slide',from);url.hash='apoio-'+id;window.open(url.href,'microos-material-apoio')}
    function back(){index=trail.length?trail.pop():origin;render()}
    function hud(){document.body.classList.add('controls');clearTimeout(hideTimer);hideTimer=setTimeout(()=>document.body.classList.remove('controls'),3500)}
    function toggleClock(){if(playing){elapsed+=(performance.now()-start)/1000;playing=false}else{start=performance.now();playing=true}$('#timer').textContent=playing?'Pausar':'Iniciar'}
    function reset(){elapsed=0;playing=false;start=null;$('#timer').textContent='Iniciar';go(0)}
    async function full(){try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen()}catch(e){hud()}}
    $('#prev').onclick=()=>go(index-1);$('#next').onclick=()=>go(index+1);$('#timer').onclick=toggleClock;$('#full').onclick=full;$('#back').onclick=back;$('#technical').onclick=()=>topic('indice');
    document.addEventListener('click',e=>{const a=e.target.closest('a');if(!a)return;if(a.dataset.topic){e.preventDefault();const from=index<24?index+1:origin+1;topic(a.dataset.topic);companion(a.dataset.topic,from)}else if(a.hasAttribute('data-back')){e.preventDefault();index=origin;trail=[];render()}else if(a.hasAttribute('data-index')){e.preventDefault();topic('indice')}});
    addEventListener('keydown',e=>{if(e.target.closest('button,a')&&[' ','Enter'].includes(e.key))return;if(['ArrowRight','ArrowLeft','PageDown','PageUp',' ','Home','End'].includes(e.key))e.preventDefault();switch(e.key.toLowerCase()){
    case 'arrowright':case 'pagedown':case ' ':go(index+1);break;case 'arrowleft':case 'pageup':go(index-1);break;case 'home':go(0);break;case 'end':go(23);break;
    case 'a':topic('indice');break;case 'b':if(index>=24)back();break;case 'h':document.body.classList.toggle('controls');break;
    case 'l':laser=!laser;$('#pointer').style.display=laser?'block':'none';break;case 'f':spot=!spot;$('#spot').style.display=spot?'block':'none';break;
    case 'enter':full();break;case 't':toggleClock();break;case 'r':reset();break;case 'escape':if(index>=24)back();spot=false;laser=false;$('#spot').style.display='none';$('#pointer').style.display='none';break}});
    addEventListener('pointermove',e=>{$('#pointer').style.left=(e.clientX-7)+'px';$('#pointer').style.top=(e.clientY-7)+'px';$('#spot').style.setProperty('--x',e.clientX+'px');$('#spot').style.setProperty('--y',e.clientY+'px');if(e.clientY>innerHeight-90)hud()});
    let wheelTotal=0,wheelDirection=0,wheelLast=0,wheelLockedUntil=0;
    addEventListener('wheel',e=>{
      if(e.ctrlKey||e.metaKey||Math.abs(e.deltaX)>Math.abs(e.deltaY))return;
      e.preventDefault();const now=performance.now(),direction=Math.sign(e.deltaY);
      if(!direction)return;
      const gap=now-wheelLast;wheelLast=now;
      if(now<wheelLockedUntil){wheelTotal=0;wheelDirection=0;return}
      if(gap>220||direction!==wheelDirection)wheelTotal=0;
      wheelDirection=direction;
      const unit=e.deltaMode===1?16:e.deltaMode===2?innerHeight:1;
      wheelTotal+=Math.abs(e.deltaY)*unit;
      if(wheelTotal>=45){go(index+direction);wheelTotal=0;wheelLockedUntil=now+900}
    },{passive:false});
    let touchX;addEventListener('touchstart',e=>{touchX=e.changedTouches[0].clientX},{passive:true});addEventListener('touchend',e=>{const dx=e.changedTouches[0].clientX-touchX;if(Math.abs(dx)>60)go(index+(dx<0?1:-1))},{passive:true});
    setInterval(()=>{$('#clock').textContent=fmt(elapsed+(playing?(performance.now()-start)/1000:0))+' / 20:00'},250);
    function fromHash(){const hash=location.hash.slice(1),initial=Number(hash);if(initial>=1&&initial<=24){index=initial-1;origin=index;trail=[]}else{const n=slides.findIndex(s=>s.id===hash);if(n>=24)index=n}render()}
    addEventListener('hashchange',fromHash);fromHash();hud();
    '''
    doc='<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>microOS · PC2 e PC3</title><style>'+css+'</style><body><main id="stage">'+''.join(sections)+'<div id="progress"></div></main><div id="help">H controles · A índice técnico · B voltar · T cronômetro · Enter tela cheia · L laser · F foco · R reiniciar</div><nav id="hud" aria-label="Controles de apresentação"><button id="prev" aria-label="Slide anterior">←</button><span id="count"></span><button id="next" aria-label="Próximo slide">→</button><button id="back">Voltar</button><button id="technical">Apoio</button><span id="clock">00:00 / 20:00</span><button id="timer">Iniciar</button><button id="full">Tela cheia</button></nav><div id="pointer"></div><div id="spot"></div><script>'+js+'</script></body></html>'
    assert not re.search(r'notes|noteBody|speech|\bcue\b|Notas do apresentador|N notas',doc,re.I)
    (ROOT/'microos-pc2-pc3.html').write_text(doc,encoding='utf-8')
    (ROOT/'fontes-apendice.json').write_text(json.dumps(source_records,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'24 slides principais + índice + {len(topics)} apoios técnicos; nenhum conteúdo de fala no HTML')
