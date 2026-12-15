"""Datapath detalhado do perfil PREEMPT_OS=1; SVG/PDF e lista de redes.

Os multiplexadores representam seleções observáveis no RTL, inclusive seleções
escritas como if/case. As redes são identificadas nos terminais e nos arquivos
JSON. Cliques no SVG destacam todos os segmentos da mesma rede.
"""
from pathlib import Path
from html import escape
import json
import math
import heapq
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor

BASE = Path(__file__).resolve().parent
SITE = BASE/'site-datapath'
FIG = BASE/'fonte/figuras'
W,H = 4400,3060
COLORS = {'data':'#263547','control':'#137c9b','context':'#b13d70','field':'#946700','clock':'#788694'}
svg=[]
c=None
pins={}
nets=[]
blocks={}
occupied=set()
used={}
heading_areas=[]
STEP=10
ARROW_LENGTH=8
ARROW_HALF_WIDTH=3


def text(x,y,value,size=19,bold=False,color='#172938',anchor='start'):
    c.setFont('Helvetica-Bold' if bold else 'Helvetica',size)
    c.setFillColor(HexColor(color))
    fn=c.drawCentredString if anchor=='middle' else c.drawRightString if anchor=='end' else c.drawString
    fn(x,H-y,value)
    svg.append(f'<text x="{x}" y="{y}" font-family="Arial,sans-serif" font-size="{size}" font-weight="{700 if bold else 400}" fill="{color}" text-anchor="{anchor}">{escape(value)}</text>')


def rect(x,y,w,h,fill='#ffffff',stroke='#526678',dash=False,radius=0):
    c.setFillColor(HexColor(fill));c.setStrokeColor(HexColor(stroke));c.setLineWidth(1.6)
    c.setDash(8,6) if dash else c.setDash()
    c.roundRect(x,H-y-h,w,h,radius,fill=1,stroke=1)
    c.setDash()
    svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}" stroke="{stroke}" stroke-width="1.6"'+(' stroke-dasharray="8 6"' if dash else '')+'/>')


def group(title,x,y,w,h,color='#f6f9fb',title_at_bottom=False):
    rect(x,y,w,h,color,'#a7b8c6',True,12)
    baseline=y+h-16 if title_at_bottom else y+30
    text(x+18,baseline,title,24,True)
    heading_areas.append((x+12,baseline-26,x+26+c.stringWidth(title,'Helvetica-Bold',24),baseline+5))


def block(key,title,x,y,w,h,lines=(),fill='#ffffff',shape='box'):
    blocks[key]={'title':title,'x':x,'y':y,'width':w,'height':h,'shape':shape}
    if shape=='mux':
        points=[(x,y),(x+w,y+24),(x+w,y+h-24),(x,y+h)]
        c.setFillColor(HexColor(fill));c.setStrokeColor(HexColor('#526678'))
        p=c.beginPath();p.moveTo(x,H-y)
        for a,b in points[1:]:p.lineTo(a,H-b)
        p.close();c.drawPath(p,fill=1,stroke=1)
        svg.append('<polygon points="'+' '.join(f'{a},{b}' for a,b in points)+'" fill="'+fill+'" stroke="#526678" stroke-width="1.6"/>')
    else:rect(x,y,w,h,fill,radius=4)
    text(x+w/2,y+34,title,23,True,anchor='middle')
    for i,line in enumerate(lines):text(x+w/2,y+(54 if h<=70 else 65)+i*27,line,18,anchor='middle')


def pin(key,side,offset,label,width=1,kind='data',name=None):
    b=blocks[key];x,y,w,h=(b[k] for k in ['x','y','width','height'])
    color=COLORS[kind]
    # Alinhar a coordenada tangencial à grade elimina cotovelos de 5 px.
    # Nos muxes, o terminal toca a aresta inclinada, não sua caixa envolvente.
    if side in ('l','r'):
        point=(x if side=='l' else x+w,round((y+offset)/STEP)*STEP)
    else:
        px=round((x+offset)/STEP)*STEP
        slope=24*(px-x)/w if b['shape']=='mux' else 0
        point=(px,y+slope if side=='t' else y+h-slope)
    pname=f'{key}.{name or label}'
    pins[pname]={'point':point,'label':label,'width':width,'kind':kind,'side':side}
    c.setFillColor(HexColor(color));c.circle(point[0],H-point[1],2.8,fill=1,stroke=0)
    svg.append(f'<circle cx="{point[0]}" cy="{point[1]}" r="2.8" fill="{color}"><title>{escape(pname)} [{width}]</title></circle>')
    return pname


def route(src,dst):
    """Manhattan A*: fora dos blocos, com custo para curvas e canais ocupados."""
    if not occupied:
        obstacles=[(b['x'],b['y'],b['x']+b['width'],b['y']+b['height'],b['shape']) for b in blocks.values()]
        obstacles += [(*area,'box') for area in heading_areas]
        for left,top,right,bottom,shape in obstacles:
            b={'x':left,'y':top,'width':right-left,'height':bottom-top}
            for gx in range(max(0,math.floor((b['x']-4)/STEP)),min(W//STEP,math.ceil((b['x']+b['width']+4)/STEP))+1):
                for gy in range(max(0,math.floor((b['y']-4)/STEP)),min(H//STEP,math.ceil((b['y']+b['height']+4)/STEP))+1):
                    slope=24*min(1,max(0,(gx*STEP-left)/(right-left))) if shape=='mux' else 0
                    if left-4<gx*STEP<right+4 and top+slope-4<gy*STEP<bottom-slope+4:occupied.add((gx,gy))
    def start(p,terminal=False):
        x,y=p['point'];side=p['side'];dx,dy={'l':(-1,0),'r':(1,0),'t':(0,-1),'b':(0,1)}[side]
        gx=math.floor((x-.01)/STEP) if dx<0 else math.ceil((x+.01)/STEP) if dx>0 else round(x/STEP)
        gy=math.floor((y-.01)/STEP) if dy<0 else math.ceil((y+.01)/STEP) if dy>0 else round(y/STEP)
        candidates=[]
        for i in range(5):
            cell=(gx+dx*i,gy+dy*i)
            distance=abs(cell[0]*STEP-x)+abs(cell[1]*STEP-y)
            if cell in occupied:
                if distance<=5:continue
                break
            if distance>32 and candidates:break
            candidates.append(cell)
        if not candidates:raise RuntimeError(f'Terminal sem corredor livre: {p}')
        cell=candidates[-1]
        if terminal and (cell[0]+dx,cell[1]+dy) in occupied and len(candidates)>1:
            cell=candidates[-2]
        return cell,[p['point'],(cell[0]*STEP,cell[1]*STEP)]
    s,pre=start(pins[src]);t,post=start(pins[dst],terminal=True)
    outward={'r':0,'l':1,'b':2,'t':3}
    reverse={0:1,1:0,2:3,3:2}
    initial_direction=outward[pins[src]['side']]
    final_direction=reverse[outward[pins[dst]['side']]]
    queue=[(0,0,s[0],s[1],initial_direction)];best={(s[0],s[1],initial_direction):0};parent={};last=None
    while queue:
        _,cost,x,y,d=heapq.heappop(queue)
        state=(x,y,d)
        if cost!=best.get(state):continue
        # Uma curva no início do trecho final é válida; voltar sobre ele não é.
        acceptable=d!=reverse[final_direction] or (x,y)==s
        if (x,y)==t and acceptable:last=state;break
        for nd,(dx,dy) in enumerate(((1,0),(-1,0),(0,1),(0,-1))):
            if nd==reverse[d]:continue
            nx,ny=x+dx,y+dy
            if not(1<=nx<W//STEP and 1<=ny<H//STEP) or (nx,ny) in occupied:continue
            edge=tuple(sorted(((x,y),(nx,ny))))
            val=cost+10+(9 if d!=-1 and d!=nd else 0)+used.get(edge,0)*18
            ns=(nx,ny,nd)
            if val<best.get(ns,1e12):
                best[ns]=val;parent[ns]=state
                heapq.heappush(queue,(val+10*(abs(nx-t[0])+abs(ny-t[1])),val,nx,ny,nd))
    if last is None:raise RuntimeError(f'Sem rota: {src} -> {dst}')
    cells=[]
    while last in parent:
        cells.append((last[0],last[1]));prev=parent[last]
        edge=tuple(sorted(((last[0],last[1]),(prev[0],prev[1]))));used[edge]=used.get(edge,0)+1
        last=prev
    cells.append(s);cells.reverse()
    pts=pre+[(x*STEP,y*STEP) for x,y in cells]+list(reversed(post))
    result=[]
    for point in pts:
        if result and point==result[-1]:continue
        aligned=len(result)>1 and ((result[-2][0]==result[-1][0]==point[0]) or (result[-2][1]==result[-1][1]==point[1]))
        forward=aligned and ((result[-1][0]-result[-2][0])*(point[0]-result[-1][0])+(result[-1][1]-result[-2][1])*(point[1]-result[-1][1])>=0)
        if forward:result[-1]=point
        else:result.append(point)
    return result


def wire(net,src,dst,via=(),kind='data',width=32,label=None,label_at=None):
    a=pins[src]['point'] if isinstance(src,str) else src
    b=pins[dst]['point'] if isinstance(dst,str) else dst
    pts=route(src,dst) if isinstance(src,str) and isinstance(dst,str) else [a,*via,b]
    color=COLORS[kind];lw=2.5 if width>1 else 1.6
    nets.append({'net':net,'from':src,'to':dst,'width':width,'kind':kind,'points':pts})
    c.setStrokeColor(HexColor(color));c.setFillColor(HexColor(color));c.setLineWidth(lw)
    c.setLineJoin(1);c.setLineCap(1)
    if kind in ('control','clock'):c.setDash(7,4)
    else:c.setDash()
    p=c.beginPath();p.moveTo(a[0],H-a[1])
    for x,y in pts[1:]:p.lineTo(x,H-y)
    c.drawPath(p);c.setDash()
    x0,y0=pts[-2];x1,y1=b;theta=math.atan2(y1-y0,x1-x0)
    p=c.beginPath();p.moveTo(x1,H-y1)
    for side in (-1,1):
        p.lineTo(x1-ARROW_LENGTH*math.cos(theta)+side*ARROW_HALF_WIDTH*math.sin(theta),
                 H-(y1-ARROW_LENGTH*math.sin(theta)-side*ARROW_HALF_WIDTH*math.cos(theta)))
    p.close();c.drawPath(p,fill=1,stroke=0)
    points=' '.join(f'{x},{y}' for x,y in pts)
    svg.append(f'<g class="net" data-net="{escape(net)}"><title>{escape(net)} [{width}]</title><polyline points="{points}" fill="none" stroke="{color}" stroke-width="{lw}" stroke-linejoin="round" stroke-linecap="round" marker-end="url(#{kind})"'+(' stroke-dasharray="7 4"' if kind in ('control','clock') else '')+'/></g>')


def net_labels():
    done=set();labels=[]
    # A posição é escolhida após todas as ramificações de uma rede serem roteadas.
    for net in nets:
        name=net['net']
        if name in done:continue
        done.add(name)
        siblings=[n for n in nets if n['net']==name]
        title=name+(f" [{net['width']}]" if net['width']>1 else '')
        candidates=[]
        for n in siblings:
            for (x,y),(a,b) in zip(n['points'],n['points'][1:]):
                if y==b:candidates.append((abs(a-x),min(a,x),y))
        candidates.sort(reverse=True)
        if not candidates:continue
        size=16;tw=c.stringWidth(title,'Helvetica',size)
        selected=None
        for length,x,y in candidates:
            if length<tw+20:continue
            xx=x+(length-tw)/2;yy=y-7
            area=(xx-5,yy-17,xx+tw+5,yy+4)
            if any(not(area[2]<q[0] or area[0]>q[2] or area[3]<q[1] or area[1]>q[3]) for q in labels):continue
            if any(not(area[2]<b['x']-3 or area[0]>b['x']+b['width']+3 or area[3]<b['y']-3 or area[1]>b['y']+b['height']+3) for b in blocks.values()):continue
            if any(not(area[2]<q[0] or area[0]>q[2] or area[3]<q[1] or area[1]>q[3]) for q in heading_areas):continue
            selected=(xx,yy,area);break
        if selected:
            xx,yy,area=selected;labels.append(area)
            rect(area[0],area[1],area[2]-area[0],area[3]-area[1],'#ffffff','#ffffff')
            text(xx,yy,title,size,color=COLORS[net['kind']])


def note(x,y,lines,size=17,color='#425567'):
    for i,line in enumerate(lines):text(x,y+i*(size+9),line,size,color=color)


def build():
    global c
    FIG.mkdir(parents=True,exist_ok=True);SITE.mkdir(exist_ok=True)
    c=canvas.Canvas(str(FIG/'datapath-completo.pdf'),pagesize=(W,H))
    c.setTitle('datapath microos Heitor Reis')
    svg.extend([f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-labelledby="title desc">',
                '<title id="title">datapath microos Heitor Reis</title>',
                '<desc id="desc">Datapath detalhado do perfil preemptivo. CPU, memórias, multiplexadores, flags, divisor, contexto, timer, proteção, SPI e sinais de controle.</desc>',
                '<style>.net{cursor:crosshair}.net polyline{transition:opacity .1s}.net:hover polyline,.net.selected polyline{stroke:#e74b17!important;stroke-width:5!important}.net.dimmed polyline{opacity:.12}text{user-select:none}</style>',
                '<defs>'])
    for kind,color in COLORS.items():svg.append(f'<marker id="{kind}" markerWidth="8" markerHeight="6" refX="8" refY="3" markerUnits="userSpaceOnUse" orient="auto"><path d="M0 0 L8 3 L0 6 Z" fill="{color}"/></marker>')
    svg.extend(['</defs>',f'<rect width="{W}" height="{H}" fill="white"/>'])
    # Os grupos são fronteiras de implementação; muxes internos têm seleção explícita.
    group('PreemptOS.v',40,70,490,440)
    block('clock','Clock / reset',65,125,440,315,[
        'CLOCK_50 = 50 MHz','CPU_HALF_PERIOD = 2500','cpu_clock = 10 kHz (default)',
        'RESET_N -> reset_sync[1:0]','reset = reset_sync[1]'], '#f5f7fa')
    pin('clock','b',80,'fast_clock',1,'clock');pin('clock','b',230,'clock',1,'clock');pin('clock','b',370,'reset',1,'clock')
    # Formato de instrução; os bits usados pelo circuito estão à vista.
    fields=[('Cond',4,'31:28'),('Type',2,'27:26'),('I',1,'25'),('S',1,'24'),('Funct',4,'23:20'),('Rd',5,'19:15'),('Rh',5,'14:10'),('Operand2 / Ro',10,'9:0 / 9:5')]
    xx=1450
    for name,bits,ran in fields:
        ww=100 if bits<=2 else 190 if bits==4 else 210 if bits==5 else 350
        rect(xx,20,ww,62,'#fff8e7','#bda774');text(xx+ww/2,46,name,20,True,anchor='middle');text(xx+ww/2,70,ran,16,anchor='middle');xx+=ww

    group('PC_main',40,560,520,710)
    block('pcadd','PC + 1',70,610,170,110)
    pin('pcadd','l',75,'PC',32);pin('pcadd','r',75,'PC+1',32)
    block('reladd','PC + offset',295,610,235,110)
    pin('reladd','t',60,'PC',32);pin('reladd','t',180,'imm',32);pin('reladd','r',82,'PC+imm',32)
    block('bt','Branch target',295,770,235,150,['I ? PC+imm : Ro','to_link ? link : target'],shape='mux')
    pin('bt','t',65,'relative',32);pin('bt','l',100,'Ro',32);pin('bt','r',100,'target',32);pin('bt','b',80,'link',32);pin('bt','b',190,'branch_to_link',1,'control')
    block('pcsel','Next PC',70,970,265,180,['resume > branch > PC+1','hold: conserva PC'],shape='mux')
    pin('pcsel','l',90,'PC+1',32);pin('pcsel','r',70,'branch target',32);pin('pcsel','r',140,'os_pc',32);pin('pcsel','t',70,'os_resume',1,'context');pin('pcsel','t',190,'hold / enable',1,'control');pin('pcsel','b',130,'next',32)
    pin('pcsel','l',150,'WC / should_branch',2,'control',name='branch_enable')
    block('pc','PC register',365,1020,165,125,['32 bits'])
    pin('pc','l',80,'next',32);pin('pc','r',80,'PC',32)
    pin('pc','b',70,'clock / reset',2,'clock',name='clock')
    note(68,1202,['commit: CPU falling edge em CLOCK_50','hold = halt_temporarily | os_hold | div_hold'],16)

    group('InstructionMemory',670,570,630,660,title_at_bottom=True)
    block('rom','Kernel ROM',700,620,250,180,['8192 x 32','addr = PC[12:0]'])
    pin('rom','l',110,'addr',13);pin('rom','b',125,'kernel_instruction',32)
    block('cache','User code cache',1000,620,270,180,['512 x 32','index = PC[8:0]'])
    pin('cache','t',80,'cache_write',1,'context');pin('cache','t',210,'addr',9,'context');pin('cache','r',110,'data',32,'context');pin('cache','l',110,'PC[8:0]',9);pin('cache','b',135,'user_instruction',32)
    block('imsel','Bank select',880,860,240,150,['8192 <= PC <= 8703','PC > 8703: instruction=0'],shape='mux')
    pin('imsel','l',85,'kernel',32);pin('imsel','r',85,'user',32);pin('imsel','b',120,'selected',32)
    pin('imsel','t',120,'full_pc',32)
    block('ireg','Instruction register',850,1060,300,110,['posedge CLOCK_50'])
    pin('ireg','t',150,'instruction',32);pin('ireg','r',80,'I[31:0]',32)

    block('uc','ControlUnit',700,105,600,410,[
        'TypeCode = I[27:26]     Load = I[20]',
        'should_store_link = I[27]&I[26]&I[23]',
        'Rd = I[19:15]   Rh = I[14:10]   Ro = I[9:5]',
        'extended_immediate = sign_extend(I[9:0])',
        'is_immediate = I[25]   OpCode = I[23:20]',
        'CondField = I[31:28]   set_cond_bit = I[24]',
        'should_branch = I[27]&I[26]',
        'branch_to_link = should_branch & I[22]',
        'IN legado: latch halt / peripheral_signal'], '#f0f8fc')
    pin('uc','l',60,'instruction',32);pin('uc','r',70,'Rd / Rh / Ro',15,'field',name='addresses')
    pin('uc','r',85,'Rd',5,'field');pin('uc','r',100,'Rh',5,'field');pin('uc','r',115,'Ro',5,'field')
    pin('uc','r',130,'TypeCode / OpCode',6,'control',name='alu_codes');pin('uc','r',190,'extended_immediate',32,'field')
    pin('uc','r',250,'is_immediate',1,'control');pin('uc','r',310,'CondField / S',5,'control',name='flags')
    pin('uc','b',100,'Load / Type / link',4,'control',name='writes');pin('uc','b',340,'branch / to_link / I',3,'control',name='branch')
    block('inmask','User IN decode guard',700,530,600,65,['user IN: OpCode 9 -> 8 somente na entrada da UC'])
    pin('inmask','l',45,'raw I',32);pin('inmask','r',45,'masked I',32)
    pin('inmask','t',300,'user_mode',1,'context')

    block('gates','Write / stall control',1490,130,620,355,[
        'os_block = os_busy | preempt_block',
        'reg_we = WC & (Type00 | Type01&Load)',
        '         & !os_block & div_write',
        'link_we = WC & should_store_link & !os_block',
        'store_we = WC & !Load & Type01 & !os_block',
        'flags_hold = os_block | Type10 | div_hold',
        'out_we = Type00 & Op10 & WC & !os_block',
        'complete = !div_hold & !halt',
        'PC hold = halt | os_hold | div_hold'], '#f0f8fc')
    pin('gates','l',70,'decode',4,'control');pin('gates','r',70,'WC',1,'control')
    pin('gates','b',90,'reg_we',1,'control');pin('gates','b',230,'link_we',1,'control');pin('gates','b',365,'store_we',1,'control');pin('gates','b',525,'flags_hold',1,'control')
    pin('gates','r',295,'out_we',1,'control');pin('gates','l',295,'os / div holds',4,'context',name='holds')
    pin('gates','l',320,'div status',3,'control',name='div');pin('gates','b',450,'instruction_complete',1,'control',name='complete');pin('gates','l',345,'PC hold',1,'control',name='pc_hold')
    pin('gates','r',320,'WC / should_branch',2,'control',name='pc_branch')

    group('registerBank',1490,570,620,810)
    block('rhmux','Read address',1520,620,230,140,['context_active ?','os_read_addr : Rh'],shape='mux')
    pin('rhmux','t',60,'Rh',5,'field');pin('rhmux','l',90,'os_read_addr',5,'context');pin('rhmux','b',100,'read_addr',5)
    pin('rhmux','t',190,'os_memory_active',1,'context',name='select')
    block('regs','32 x 32 registers',1520,840,560,220,['RhValue = regBank[read_addr]','RoValue = regBank[RoAddress]', 'SP = r29    FP = r31'])
    pin('regs','t',100,'Rh read',5);pin('regs','t',400,'RoAddress',5,'field');pin('regs','r',85,'RhValue',32);pin('regs','r',160,'RoValue',32)
    pin('regs','l',150,'write address / data',37);pin('regs','b',130,'context_read_data',32,'context')
    block('regmux','Write port',1520,1140,300,185,['context_write tem prioridade','addr = os_write_addr : Rd','data = os_write_data : WriteData'],shape='mux')
    pin('regmux','l',80,'WriteData',32);pin('regmux','t',90,'Rd',5,'field');pin('regmux','r',140,'os write addr/data',37,'context',name='ctx_write');pin('regmux','b',150,'reg_we',1,'control');pin('regmux','t',240,'selected addr/data',37)
    pin('regmux','b',250,'os_reg_write',1,'context',name='ctx_enable')
    block('link','Link register',1870,1140,210,185,['context_link_write > link_we','ctx ? ram_output : PC+1'])
    pin('link','t',90,'PC+1',32);pin('link','r',80,'ram_output',32,'context');pin('link','b',60,'link_we',1,'control');pin('link','l',140,'link',32)
    pin('link','b',155,'os_link_write',1,'context',name='ctx_enable')

    group('CPSR_module',2240,130,1040,355)
    block('verify','FlagVerifier',2260,225,270,180,['CondField: always, eq, neq,','gt, gteq, lt, lteq; outro=0'])
    pin('verify','l',85,'CondField',4,'control');pin('verify','r',85,'flags',4);pin('verify','b',160,'write_condition',1,'control')
    block('cpsr','CPSRegister',2590,225,270,180,['reset > restore > update','update: S & WC & !hold'])
    pin('cpsr','l',85,'current_flags',4);pin('cpsr','r',85,'new_states',4);pin('cpsr','b',80,'os_flags',4,'context');pin('cpsr','t',150,'hold / S / restore',3,'control',name='enable')
    pin('cpsr','t',70,'S',1,'control');pin('cpsr','t',180,'flags_hold',1,'control',name='hold');pin('cpsr','t',240,'os_restore_flags',1,'context',name='restore')
    pin('cpsr','b',150,'write_condition',1,'control',name='WC')
    block('fdecode','FlagDecoder',2920,225,330,180,['new_states = {0,0,N,Z}','Z = result==0    N = result<0'])
    pin('fdecode','l',85,'new_states',4);pin('fdecode','r',85,'ALUresult',32)
    pin('cpsr','b',220,'flags snapshot',4,'context')

    group('ALUControl',2340,570,620,610)
    block('opmux','Operand2',2370,635,210,170,['I=0: Ro','I=1: immediate'],shape='mux')
    pin('opmux','l',70,'Ro',32);pin('opmux','l',135,'imm',32,'field');pin('opmux','t',100,'I',1,'control');pin('opmux','r',105,'B',32)
    block('alu','alu',2670,850,260,230,['add sub mul div','and or xor -A mov','Type01: A; Type11: B','IN / OUT legados'])
    pin('alu','l',75,'A = Rh',32);pin('alu','l',160,'B',32);pin('alu','t',130,'Type / Op',6,'control');pin('alu','r',110,'result',32);pin('alu','b',80,'div_result',32);pin('alu','b',200,'peripheral=0',32)
    block('div','software_os_divider',2340,1270,620,215,['IDLE -> WAIT_RESULT -> READY -> COMMIT','start = CPU rise & div & WC & !preempt_block','busy: phase != IDLE; quantum aguarda done'])
    pin('div','l',90,'dividend Rh',32);pin('div','l',155,'divisor B',32);pin('div','t',390,'quotient',32);pin('div','b',460,'div_hold / div_write / busy',3,'control',name='status')

    block('map','Data address',3020,1210,310,170,['user & 64<=Ro<=159:','mapped_base + Ro - 64','kernel: Ro'])
    pin('map','l',95,'Ro',32);pin('map','b',140,'mapped_base',32,'context');pin('map','r',105,'address',32)
    pin('map','t',100,'user_mode',1,'context')
    group('DataMemory 3072 x 32',3380,1160,750,690)
    block('amux','Address',3400,1270,180,170,['ctx_active ?','ctx_addr : addr[11:0]'],shape='mux')
    pin('amux','l',65,'normal addr',12);pin('amux','l',130,'os_memory_addr',12,'context');pin('amux','b',90,'addr',12)
    pin('amux','t',90,'os_memory_active',1,'context',name='select')
    block('dmux','Write data',3630,1270,220,170,['ctx_active ?','ctx_data : Rh'],shape='mux')
    pin('dmux','t',60,'Rh',32);pin('dmux','l',130,'os_memory_data',32,'context');pin('dmux','b',100,'data',32)
    pin('dmux','t',160,'os_memory_active',1,'context',name='select')
    block('wemux','Write enable',3900,1270,205,170,['ctx_active ?','ctx_write : store_we'],shape='mux')
    pin('wemux','t',100,'store_we',1,'control');pin('wemux','l',130,'os_memory_write',1,'context');pin('wemux','b',100,'we',1,'control')
    pin('wemux','t',170,'os_memory_active',1,'context',name='select')
    block('ram','RAM array',3540,1570,480,190,['read: posedge CLOCK_50','write: ctx ou CPU rise & we'])
    pin('ram','t',60,'addr',12);pin('ram','t',240,'data',32);pin('ram','t',400,'we',1,'control');pin('ram','r',105,'ram_output',32)
    note(3410,1815,['context_active seleciona addr / data / we em conjunto'],17)

    block('wb','Writeback',3580,630,240,235,['0: alu_result','1: ram_output','sel = Type01 & Load'],shape='mux')
    pin('wb','l',85,'ALU',32);pin('wb','l',170,'RAM',32);pin('wb','b',125,'is_load_instruction',1,'control');pin('wb','r',125,'WriteData',32)
    block('out','output_manager',3470,955,590,145,['out_we: captura alu_result em output_reg','output_value acompanha em fast_clock'])
    pin('out','l',80,'alu_result',32);pin('out','t',290,'out_we',1,'control');pin('out','r',90,'output_value',32)
    block('display','software_os_hex_display',3470,2130,590,155,['number = output_value[15:0]','DIG[3:0] / SEG[7:0]'])
    pin('display','t',295,'number',16);pin('display','r',95,'DIG / SEG',12)

    block('fault','User protection',3020,1570,310,350,[
        'memory_fault: Type01 &', '!(64<=Ro<=159)',
        'pc_fault: PC fora 8192..8703',
        'division_zero: div & B==0',
        'forbidden: Type10 != trap',
        'ou IN/OUT em modo usuario',
        'mem/div/forbidden: WC',
        'PC / mapa invalido: fault'], '#fff4eb')
    pin('fault','t',80,'Ro / PC / B / I',128);pin('fault','b',150,'fault inputs',3,'context')
    pin('fault','l',75,'Ro',32);pin('fault','l',140,'PC',32);pin('fault','l',205,'B',32);pin('fault','l',270,'instruction',32)
    pin('fault','r',75,'user_mode',1,'context');pin('fault','r',140,'WC',1,'control');pin('fault','r',205,'mapped_valid',1,'context')

    # Extensões: mecanismos que compartilham portas do datapath, sem scheduler RTL.
    group('software_os_extensions',680,2070,2670,900,'#fff9fc')
    block('osdecode','Type10 decoder',710,2160,480,340,[
        'type = I[27:26]==10; I[25:24]==00',
        'funct1 CTX     funct2 RX',
        'funct3 TX      funct4 AVAIL',
        'funct5 ARM     funct6 MAP',
        'funct7 INSTALL funct8 TRAP',
        'funct9 CAUSE   funct10 LIT',
        'campos reservados validados'], '#fff0f6')
    pin('osdecode','t',100,'raw I',32);pin('osdecode','r',120,'decoded / privilege',10,'context',name='decoded')
    block('timer','Quantum counter',710,2600,480,260,[
        'user_boundaries >= 1000',
        'increment: CPU fall & user & complete',
        'complete = !div_hold & !halt',
        'DIV stall nao conta; cond. falsa conta',
        'reset do contador ao trocar contexto'], '#fff0f6')
    pin('timer','r',90,'expired',1,'context');pin('timer','t',100,'instruction_complete',1,'control');pin('timer','b',300,'user_mode',1,'context')
    block('exception','Exception / cause',1280,2160,450,340,[
        'user & !division_busy &',
        '(fault | syscall | expired)',
        'prioridade: fault > syscall > quantum',
        'cause: 2 / 1 / 0',
        'syscall: saved_pc=PC+1',
        'fault/quantum: saved_pc=PC',
        'TRAP: r1=op; r2=arg; r0=ret'], '#fff0f6')
    pin('exception','l',120,'decoded',10,'context');pin('exception','l',240,'expired',1,'context');pin('exception','t',100,'fault / div_busy',4,'context',name='faults');pin('exception','r',160,'automatic_context',1,'context')
    pin('exception','t',290,'division_busy',1,'control',name='div')
    block('fsm','Context / IO FSM',1840,2160,620,680,[
        'IDLE -> SAVE [index 0..34]',
        '-> LOAD_ISSUE -> LOAD_WAIT',
        '-> LOAD_APPLY [index 0..34] -> DONE',
        '',
        'IO -> IO_WRITE -> DONE',
        'LIT_ISSUE -> LIT_WAIT -> LIT_APPLY',
        '',
        'ARM: armed_save / armed_kernel',
        'CTX: Rh=save_base; Ro=load_base',
        'save/load: bases e faixas validadas',
        'RAM addr = base + index',
        'LIT addr = I[14:0] (<3072)',
        '',
        'DONE consumido na CPU fall',
        'contexto automatico -> kernel',
        'resume_pc>=8192 -> user_mode'], '#fff0f6')
    pin('fsm','l',145,'exception',1,'context');pin('fsm','t',100,'pc / link / flags',68,'context',name='snapshot');pin('fsm','t',330,'ram_output',32,'context');pin('fsm','t',520,'reg_read_data',32,'context')
    pin('fsm','l',220,'PC',32,'context',name='pc');pin('fsm','l',290,'link',32,'context');pin('fsm','l',360,'flags',4,'context')
    pin('fsm','r',110,'read addr / writes',44,'context',name='regs');pin('fsm','r',220,'RAM active / we / addr / data',46,'context',name='memory');pin('fsm','r',350,'resume_pc / flags / hold',40,'context',name='resume')
    pin('fsm','r',430,'os_memory_active',1,'context',name='mem_active');pin('fsm','r',480,'os_reg_write',1,'context',name='reg_enable');pin('fsm','r',530,'os_link_write',1,'context',name='link_enable')
    pin('fsm','r',580,'os_restore_flags',1,'context',name='flags_enable');pin('fsm','b',160,'user_mode',1,'context');pin('fsm','b',430,'os_busy / preempt_block / os_hold',3,'context',name='holds')
    pin('fsm','l',70,'decoded control',10,'context',name='decoded');pin('fsm','l',620,'Rh',32);pin('fsm','l',650,'Ro',32)
    pin('fsm','r',645,'IO register result',37,'context',name='io_result')
    block('savemux','Snapshot word',1280,2600,450,260,[
        'index 0..31: register_read_data',
        'index 32: saved_pc',
        'index 33: saved_link',
        'index 34: {28b0, saved_flags}',
        '35 palavras x 32 bits'],shape='mux')
    pin('savemux','r',120,'os_memory_data',32,'context')
    for off,name,bits in [(50,'saved_pc',32),(160,'saved_link',32),(270,'saved_flags',4),(390,'register_read_data',32)]:pin('savemux','t',off,name,bits,'context')
    for off,name,bits in [(440,'saved_pc',32),(500,'saved_link',32),(560,'saved_flags',4)]:pin('fsm','l',off,name,bits,'context')
    block('osio','RX / TX / status',2540,2160,760,230,[
        'RX: valid ? rx_data : -1; AVAIL: valid ? 1 : 0',
        'TX: tx_ready ? 1 : 0; tx_data = Rh',
        'IO_WRITE / LIT_APPLY -> register_write_data'], '#fff0f6')
    pin('osio','l',110,'FIFO RX/TX handshake',68,'context',name='fifo');pin('osio','b',500,'result_value / result_register',37,'context',name='result')
    pin('osio','t',200,'Rh',32);pin('osio','t',400,'decoded op / Rd',15,'context',name='decoded')
    block('mapreg','MAP / INSTALL / privilege',2540,2490,760,350,[
        'MAP: base = 1536 + 96*k, k=0..9',
        'INSTALL: Rh<=511; offset=Rh[8:0]; word=Ro',
        'cache_write: kernel & IDLE & CPU rise & WC',
        'ARM/CTX: RAM bases <= RAM_WORDS-35; sem overlap',
        'LIT: somente kernel; address15 < RAM_WORDS',
        'user: so TRAP; sem map/ctx/rx/tx/cause/lit',
        'bad encoding / bad range -> r0=-22 / -14'], '#fff0f6')
    pin('mapreg','t',170,'Rh / Ro',64);pin('mapreg','r',100,'mapped_base',32,'context');pin('mapreg','r',220,'cache_we / addr / data',42,'context',name='install')
    pin('mapreg','r',280,'mapped_valid',1,'context')
    pin('mapreg','l',100,'Rh',32);pin('mapreg','l',170,'Ro',32);pin('mapreg','t',400,'decoded op',10,'context',name='decoded');pin('mapreg','b',380,'user_mode',1,'context')

    group('software_os_spi / PreemptOS',40,2070,530,520)
    block('spi','SPI bridge',65,2160,480,300,[
        'mode0; 125 kHz; MSB first',
        'A5 5A | flags | word32 | CRC8',
        'word bytes: low -> high',
        'flags: own_seq / rx_ack / valid',
        'stop-and-wait; FIFO 1 palavra',
        'SCK/MOSI/CS: synchronizers',
        'MISO output_enable = !SPI_CS_N'], '#f4f8fc')
    pin('spi','r',90,'rx_valid/data; rx_ready',34,'context',name='rx');pin('spi','r',210,'tx_valid/data; tx_ready',34,'context',name='tx');pin('spi','b',240,'SCK / MOSI / CS_N / MISO',4)
    for k,label in enumerate(['SCK','MOSI','CS_N','MISO']):pin('spi','b',100+k*80,label,1)
    block('uno','Arduino UNO',65,2680,480,235,[
        'USB serial 115200 -> terminal',
        'EEPROM: 2 bancos de 512 bytes',
        'Flash: 20 imagens nativas'], '#f7f8fa')
    pin('uno','t',240,'SPI',4)
    for k,label in enumerate(['SCK','MOSI','CS_N','MISO']):pin('uno','t',100+k*80,label,1)
    block('probe','Outputs / probes',3470,2490,590,350,[
        'output0 = r31_value',
        'output1 = peripheral_value (=0 no wrapper)',
        'output2 = output_value',
        'output3 / pc = current_instr_addr',
        'test0 = WriteData',
        'test1 = alu_result',
        'test2 = ram_output',
        'test3 = {32{is_load_instruction}}',
        'LED = ~write_condition'], '#f7f8fa')

    # Dataflow base.
    wire('PC','pc.PC','pcadd.PC',[(590,1100),(590,550),(45,550),(45,685)])
    wire('PC','pc.PC','reladd.PC',[(610,1100),(610,540),(355,540)])
    wire('PC','pc.PC','rom.addr',[(620,1100),(620,730)],width=13)
    wire('PC','pc.PC','cache.PC[8:0]',[(640,1100),(640,830),(980,830),(980,730)],width=9)
    wire('PC+1','pcadd.PC+1','pcsel.PC+1',[(270,685),(270,940),(45,940),(45,1060)])
    wire('PC+1','pcadd.PC+1','link.PC+1',[(280,685),(280,1500),(1960,1500)])
    wire('branch relative','reladd.PC+imm','bt.relative',[(550,692),(550,745),(360,745)])
    wire('branch target','bt.target','pcsel.branch target',[(550,870),(550,950),(360,950),(360,1040)])
    wire('next PC','pcsel.next','pc.next',[(200,1170),(345,1170),(345,1100)])
    wire('kernel_instruction','rom.kernel_instruction','imsel.kernel',[(825,825),(855,825),(855,945)])
    wire('user_instruction','cache.user_instruction','imsel.user',[(1135,825),(1140,825),(1140,945)])
    wire('selected instruction','imsel.selected','ireg.instruction')
    wire('current_instr_code','ireg.I[31:0]','inmask.raw I',[(1360,1140),(1360,545),(660,545),(660,575)])
    wire('masked decoder instruction','inmask.masked I','uc.instruction',[(1320,575),(1320,95),(660,95),(660,165)])
    wire('RhAddress','uc.Rh','rhmux.Rh',[(1390,175),(1390,540),(1580,540)],kind='field',width=5)
    wire('RoAddress','uc.Ro','regs.RoAddress',[(1405,175),(1405,555),(1920,555)],kind='field',width=5)
    wire('RdAddress','uc.Rd','regmux.Rd',[(1420,175),(1420,1115),(1610,1115)],kind='field',width=5)
    wire('Rh read address','rhmux.read_addr','regs.Rh read')
    wire('selected register write','regmux.selected addr/data','regs.write address / data',[(1760,1110),(1460,1110),(1460,990)],width=37)
    wire('RhValue','regs.RhValue','alu.A = Rh',[(2180,925)],label='RhValue [31:0]',label_at=(2140,904))
    wire('RoValue','regs.RoValue','opmux.Ro',[(2180,1000),(2180,705)])
    wire('extended_immediate','uc.extended_immediate','opmux.imm',[(2160,295),(2160,770)],kind='field')
    wire('extended_immediate','uc.extended_immediate','reladd.imm',[(1340,295),(1340,525),(475,525)],kind='field')
    wire('is_immediate','uc.is_immediate','opmux.I',[(2190,355),(2190,530),(2470,530)],kind='control',width=1)
    wire('ALU B','opmux.B','alu.B',[(2610,740),(2610,1010)])
    wire('TypeCode/OpCode','uc.alu_codes','alu.Type / Op',[(2220,235),(2220,510),(2800,510)],kind='control',width=6)
    wire('RoValue','regs.RoValue','bt.Ro',[(2200,1000),(2200,1540),(15,1540),(15,870)])
    wire('link','link.link','bt.link',[(1840,1280),(1840,1520),(375,1520)])
    wire('UC branch controls','uc.branch','bt.branch_to_link',[(1040,515),(1040,550),(575,550),(575,960),(485,960)],kind='control',width=3)
    wire('UC write controls','uc.writes','gates.decode',[(800,515),(800,520),(1445,520),(1445,200)],kind='control',width=4)
    wire('write_condition','verify.write_condition','gates.WC',[(2420,460),(2150,460),(2150,200)],kind='control',width=1)
    wire('CondField/S','uc.flags','verify.CondField',[(2140,415),(2140,310)],kind='control',width=4)
    wire('current_flags','cpsr.current_flags','verify.flags',width=4)
    wire('new_states','fdecode.new_states','cpsr.new_states',width=4)
    wire('flags_hold','gates.flags_hold','cpsr.hold',[(2015,505),(2770,505),(2770,180),(2740,180)],kind='control',width=1)
    wire('set_cond_bit','uc.flags','cpsr.S',[(2130,415),(2130,180),(2740,180)],kind='control',width=1)
    wire('alu_result','alu.result','wb.ALU',[(3150,960),(3150,715)],label='alu_result [31:0]',label_at=(3070,936))
    wire('alu_result','alu.result','fdecode.ALUresult',[(4210,960),(4210,310)])
    wire('alu_result','alu.result','out.alu_result',[(3210,960),(3210,1035)])
    wire('is_load_instruction','uc.writes','wb.is_load_instruction',[(1380,515),(1380,550),(3300,550),(3300,905),(3705,905)],kind='control',width=1)
    wire('WriteData','wb.WriteData','regmux.WriteData',[(4350,755),(4350,2000),(1440,2000),(1440,1220)],label='WriteData [31:0]',label_at=(3940,1987))
    wire('reg_we','gates.reg_we','regmux.reg_we',[(1580,540),(1340,540),(1340,1350),(1670,1350)],kind='control',width=1)
    wire('link_we','gates.link_we','link.link_we',[(1720,540),(1325,540),(1325,1365),(1930,1365)],kind='control',width=1)
    wire('RoValue','regs.RoValue','map.Ro',[(2220,1000),(2220,1560),(2980,1560),(2980,1305)])
    wire('data_address','map.address','amux.normal addr',[(3360,1315),(3360,1335)],width=12)
    wire('RhValue','regs.RhValue','dmux.Rh',[(2240,925),(2240,1510),(3690,1510),(3690,1210)])
    wire('store_we','gates.store_we','wemux.store_we',[(1855,525),(4180,525),(4180,1220),(4000,1220)],kind='control',width=1)
    wire('RAM addr','amux.addr','ram.addr',[(3490,1490),(3600,1490)],width=12)
    wire('RAM write data','dmux.data','ram.data',[(3730,1510),(3780,1510)])
    wire('RAM write enable','wemux.we','ram.we',[(4000,1510),(3940,1510)],kind='control',width=1)
    wire('ram_output','ram.ram_output','wb.RAM',[(4270,1675),(4270,575),(3535,575),(3535,800)])
    wire('ram_output','ram.ram_output','link.ram_output',[(4240,1675),(4240,1950),(2140,1950),(2140,1220)])
    wire('RhValue','regs.RhValue','div.dividend Rh',[(2260,925),(2260,1360)])
    wire('ALU B','opmux.B','div.divisor B',[(2615,740),(2615,1190),(2310,1190),(2310,1425)])
    wire('div_result','div.quotient','alu.div_result',[(2730,1230),(2750,1230)])
    wire('division status','div.status','gates.div',[(2800,1550),(1380,1550),(1380,425)],kind='control',width=3)
    wire('out_we','gates.out_we','out.out_we',[(2165,425),(2165,495),(3760,495)],kind='control',width=1)
    wire('output_value','out.output_value','display.number',[(4290,1045),(4290,2060),(3765,2060)],width=16)
    # Context and privilege paths, with their exact named buses.
    wire('current_instr_code','ireg.I[31:0]','osdecode.raw I',[(1350,1140),(1350,1940),(810,1940)])
    wire('os decoded','osdecode.decoded','exception.decoded',kind='context',width=10)
    wire('expired','timer.expired','exception.expired',[(1230,2690),(1230,2400)],kind='context',width=1)
    wire('automatic_context','exception.automatic_context','fsm.exception',[(1780,2320),(1780,2305)],kind='context',width=1)
    wire('PC snapshot','pc.PC','fsm.pc',[(600,1100),(600,1880),(1940,1880)],kind='context')
    wire('link','link.link','fsm.link',[(1840,1280),(1840,1895),(1940,1895)],kind='context')
    wire('current_flags','cpsr.flags snapshot','fsm.flags',[(2810,450),(2165,450),(2165,1910),(1940,1910)],kind='context',width=4)
    wire('reg_read_data','regs.context_read_data','fsm.reg_read_data',[(1650,1430),(2330,1430),(2330,1980),(2360,1980)],kind='context')
    wire('ram_output','ram.ram_output','fsm.ram_output',[(4310,1675),(4310,2030),(2170,2030)],kind='context')
    for name,bits in [('saved_pc',32),('saved_link',32),('saved_flags',4)]:wire(name,'fsm.'+name,'savemux.'+name,kind='context',width=bits)
    wire('reg_read_data','regs.context_read_data','savemux.register_read_data',kind='context')
    wire('os_memory_data','savemux.os_memory_data','dmux.os_memory_data',[(1770,2720),(1770,2920),(3370,2920),(3370,1460),(3600,1460),(3600,1400)],kind='context')
    wire('os_memory controls','fsm.memory','amux.os_memory_addr',[(2490,2380),(2490,2900),(3345,2900),(3345,1400)],kind='context',width=12)
    wire('os_memory controls','fsm.memory','wemux.os_memory_write',[(2505,2380),(2505,2880),(4160,2880),(4160,1460),(3870,1460),(3870,1400)],kind='context',width=1)
    wire('os register controls','fsm.regs','rhmux.os_read_addr',[(2480,2270),(2480,2020),(1400,2020),(1400,710)],kind='context',width=5)
    wire('os register controls','fsm.regs','regmux.ctx_write',[(2495,2270),(2495,2010),(2120,2010),(2120,1280)],kind='context',width=37)
    wire('os resume','fsm.resume','pcsel.os_pc',[(2470,2510),(2470,2940),(580,2940),(580,1110)],kind='context')
    wire('os resume','fsm.resume','pcsel.os_resume',[(2485,2510),(2485,2955),(30,2955),(30,950),(140,950)],kind='context',width=1)
    wire('os_flags','fsm.resume','cpsr.os_flags',[(2515,2510),(2515,1965),(3370,1965),(3370,455),(2670,455)],kind='context',width=4)
    wire('os hold/block','fsm.resume','gates.holds',[(2530,2510),(2530,2045),(1365,2045),(1365,425)],kind='context',width=4)
    wire('faults','fault.fault inputs','exception.faults',[(3170,1970),(1380,1970)],kind='context',width=3)
    wire('fault operands','regs.RoValue','fault.Ro',[(2205,1000),(2205,1568),(3100,1568)],width=32)
    wire('mapped_base','mapreg.mapped_base','map.mapped_base',[(3375,2590),(3375,1945),(3160,1945)],kind='context')
    wire('INSTALL','mapreg.install','cache.cache_write',[(3395,2710),(3395,1900),(665,1900),(665,600),(1080,600)],kind='context',width=1)
    wire('INSTALL','mapreg.install','cache.addr',[(3410,2710),(3410,1885),(650,1885),(650,585),(1210,585)],kind='context',width=9)
    wire('INSTALL','mapreg.install','cache.data',[(3425,2710),(3425,1870),(1320,1870),(1320,730)],kind='context')
    wire('RX FIFO','spi.rx','osio.fifo',[(620,2250),(620,2050),(2500,2050),(2500,2270)],kind='context',width=34)
    wire('TX FIFO','osio.fifo','spi.tx',[(2520,2270),(2520,2060),(590,2060),(590,2370)],kind='context',width=34)
    for signal in ['SCK','MOSI','CS_N']:wire(signal,'uno.'+signal,'spi.'+signal,width=1)
    wire('MISO','spi.MISO','uno.MISO',width=1)
    wire('os_memory_active','fsm.mem_active','rhmux.select',kind='context',width=1)
    for dst in ['amux.select','dmux.select','wemux.select']:wire('os_memory_active','fsm.mem_active',dst,kind='context',width=1)
    wire('os_reg_write','fsm.reg_enable','regmux.ctx_enable',kind='context',width=1)
    wire('os_link_write','fsm.link_enable','link.ctx_enable',kind='context',width=1)
    wire('os_restore_flags','fsm.flags_enable','cpsr.restore',kind='context',width=1)
    wire('user_mode','fsm.user_mode','map.user_mode',kind='context',width=1)
    wire('user_mode','fsm.user_mode','timer.user_mode',kind='context',width=1)
    wire('user_mode','fsm.user_mode','fault.user_mode',kind='context',width=1)
    wire('mapped_valid','mapreg.mapped_valid','fault.mapped_valid',kind='context',width=1)
    wire('PC','pc.PC','fault.PC')
    wire('ALU B','opmux.B','fault.B')
    wire('current_instr_code','ireg.I[31:0]','fault.instruction')
    wire('write_condition','verify.write_condition','fault.WC',kind='control',width=1)
    wire('division_busy','div.status','exception.div',kind='control',width=1)
    wire('instruction_complete','gates.complete','timer.instruction_complete',kind='control',width=1)
    wire('PC hold','gates.pc_hold','pcsel.hold / enable',kind='control',width=1)
    wire('branch enable','gates.pc_branch','pcsel.branch_enable',kind='control',width=2)
    wire('clock','clock.clock','pc.clock',kind='clock',width=1)
    wire('PC','pc.PC','imsel.full_pc')
    wire('user_mode','fsm.user_mode','inmask.user_mode',kind='context',width=1)
    wire('user_mode','fsm.user_mode','mapreg.user_mode',kind='context',width=1)
    wire('write_condition','verify.write_condition','cpsr.WC',kind='control',width=1)
    wire('RhValue','regs.RhValue','mapreg.Rh')
    wire('RoValue','regs.RoValue','mapreg.Ro')
    wire('RhValue','regs.RhValue','fsm.Rh')
    wire('RoValue','regs.RoValue','fsm.Ro')
    wire('RhValue','regs.RhValue','osio.Rh')
    wire('os decoded','osdecode.decoded','fsm.decoded',kind='context',width=10)
    wire('os decoded','osdecode.decoded','mapreg.decoded',kind='context',width=10)
    wire('os decoded','osdecode.decoded','osio.decoded',kind='context',width=10)
    wire('IO result','osio.result','fsm.io_result',kind='context',width=37)
    net_labels()
    # Distribuição comum explícita por nome evita um feixe ilegível de clocks.
    note(70,2975,['CLOCK_50 -> instruction/RAM/registerBank/context/SPI/divider; clock -> CPU phase; reset -> estados e registradores.'],18)
    note(1470,2975,['Top-level PREEMPT_OS=1; SOFTWARE_OS=1; ROM_ADDR_WIDTH=13; RAM_ADDR_WIDTH=12; RAM_WORDS=3072.'],18)
    legend=[('data','Dados / endereços'),('field','Campos da instrução'),('control','Controle'),('context','Contexto / privilégio / E/S'),('clock','Clock / reset')]
    for i,(kind,label) in enumerate(legend):text(70+i*800,3032,label,21,True,COLORS[kind])
    c.showPage();c.save()
    data='\n'.join(svg+['</svg>'])+'\n'
    (SITE/'datapath-completo.svg').write_text(data,encoding='utf-8')
    (FIG/'datapath-completo.svg').write_text(data,encoding='utf-8')
    (SITE/'datapath-completo.pdf').write_bytes((FIG/'datapath-completo.pdf').read_bytes())
    record={'profile':'PREEMPT_OS=1','blocks':blocks,'ports':pins,'nets':nets,
            'source':'processor/Processor_home_testing/integrated.v e módulos instanciados',
            'note':'Conexões ramificadas compartilham nome de rede; grupos de portas relacionados preservam nomes e larguras nos terminais.'}
    (SITE/'datapath-redes.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'{len(blocks)} blocos; {len(pins)} terminais; {len(nets)} segmentos de rede; SVG/PDF completos gerados.')


if __name__=='__main__':build()
