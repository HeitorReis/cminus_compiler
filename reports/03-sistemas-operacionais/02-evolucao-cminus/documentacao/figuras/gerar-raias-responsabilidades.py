"""Generate the responsibility swimlane diagram as vector SVG and PNG."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from matplotlib.path import Path as MplPath

HERE=Path(__file__).resolve().parent
plt.rcParams.update({'font.family':'DejaVu Sans','svg.fonttype':'none'})
fig,ax=plt.subplots(figsize=(18.4,10.5),dpi=140)
fig.subplots_adjust(left=0,right=1,bottom=0,top=1)
ax.set_xlim(0,1840);ax.set_ylim(1050,0);ax.axis('off')
INK='#172D42';MUTED='#506477';LINE='#CAD5DF'
BLUE='#255EAC';GREEN='#17766C';PURPLE='#7951A8';AMBER='#A56517'

def text(x,y,value,size=11,color=INK,weight='normal',ha='center',va='center',spacing=1.5):
    return ax.text(x,y,value,fontsize=size,color=color,weight=weight,ha=ha,
                   va=va,linespacing=spacing,zorder=5)

def lane(x,w,title,accent,tint):
    ax.add_patch(FancyBboxPatch((x,145),w,755,boxstyle='round,pad=0,rounding_size=12',
                              linewidth=1.1,edgecolor=LINE,facecolor=tint,zorder=0))
    ax.add_patch(FancyBboxPatch((x,145),w,62,boxstyle='round,pad=0,rounding_size=12',
                              linewidth=0,facecolor=accent,zorder=1))
    text(x+w/2,176,title,11.6,'white','bold',spacing=1.35)

def box(x,y,w,h,title,body,color=INK):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0,rounding_size=10',
                              linewidth=1.35,edgecolor=color,facecolor='white',zorder=2))
    text(x+w/2,y+29,title,12,color,'bold')
    ax.plot([x+16,x+w-16],[y+53,y+53],color=color,alpha=.22,lw=1,zorder=3)
    text(x+w/2,y+58+(h-58)/2,body,10.4,INK,spacing=1.6)

def arrow(points,color=INK,both=False,dashed=False):
    path=MplPath(points,[MplPath.MOVETO]+[MplPath.LINETO]*(len(points)-1))
    ax.add_patch(FancyArrowPatch(path=path,arrowstyle='<->' if both else '-|>',
                                mutation_scale=14,linewidth=1.7,color=color,
                                linestyle='--' if dashed else '-',zorder=4))

def label(x,y,value,color=MUTED,size=9.3):
    return ax.text(x,y,value,fontsize=size,color=color,ha='center',va='center',zorder=6,
                   bbox={'facecolor':'white','edgecolor':'none','alpha':.95,'pad':1.5})

text(32,38,'microOS: responsabilidades por módulo',23,INK,'bold',ha='left')
text(32,78,'A política do SO executa em C− na FPGA. Os dispositivos realizam as operações solicitadas.',12,MUTED,ha='left')
text(580,120,'ARDUINO UNO: E/S e armazenamento no mesmo dispositivo',10.5,GREEN,'bold')
text(1360,120,'FPGA: software e mecanismos no mesmo dispositivo',10.5,BLUE,'bold')

lane(30,220,'PC\nTerminal','#4D6074','#F1F4F7')
lane(270,300,'ARDUINO\nMecanismos de E/S',GREEN,'#EEF7F4')
lane(590,300,'ARMAZENAMENTO\nLocal ao Arduino',PURPLE,'#F5F0FA')
lane(910,480,'FPGA / C−\nKernel e programas',BLUE,'#EFF5FC')
lane(1410,400,'FPGA / RTL\nMecanismos',AMBER,'#FCF5E9')

box(50,230,180,170,'Terminal','Captura texto\ndo usuário\nExibe respostas','#4D6074')
box(295,230,250,170,'Console e transporte','Encaminha linhas e saídas\nEnquadra palavras SPI\nConfere CRC / ACK / sequência',GREEN)
box(295,490,250,150,'Serviços do dispositivo','Lê e grava blocos\nLê palavras do catálogo\nResponde a pedidos',GREEN)
box(615,490,250,150,'EEPROM','Blocos persistentes\nDados e metadados de arquivos\nLógica de nomes fica no SO',PURPLE)
box(615,710,250,140,'Flash / PROGMEM','Imagens nativas compiladas\nCódigo e dados iniciais\nSomente leitura na operação',PURPLE)

box(935,230,430,300,'Kernel e shell em C−','Shell: interpreta comandos\nEscalonador: escolhe o próximo PID\nMicroFS: decide nomes e operações de arquivo\nLoader: solicita e valida a carga de código\nServiços: controlam bloqueio e retomada',BLUE)
box(935,670,430,180,'Programas em C−','Executam cálculos no processador da FPGA\nSolicitam serviços ao kernel por syscall\nCada processo mantém contexto e dados próprios',BLUE)

box(1435,230,350,170,'CPU original','Executa instruções do kernel e programas\nULA, registradores, PC e flags\nUma CPU compartilhada entre processos',AMBER)
box(1435,490,350,150,'Contexto e interrupções','Salva e restaura o estado indicado\nSinaliza quantum, syscall ou falha\nO kernel decide qual PID retomar',AMBER)
box(1435,710,350,140,'Memória e interfaces','RAM, ROM e cache de instruções\nLimites de acesso do usuário\nMecanismos RX / TX / AVAIL',AMBER)

# Logical request/response channel; its physical implementation is the RTL SPI bridge.
arrow([(230,305),(295,305)],both=True);label(262,285,'USB')
arrow([(545,305),(935,305)],both=True,color=GREEN)
label(740,282,'SPI: pedidos e respostas',GREEN,10)
arrow([(420,400),(420,490)],both=True,color=GREEN);label(420,445,'operações',GREEN)
arrow([(545,565),(615,565)],both=True,color=PURPLE);label(580,545,'blocos',PURPLE)
arrow([(615,780),(420,780),(420,640)],color=PURPLE)
label(516,758,'leitura de imagens',PURPLE)

arrow([(1070,530),(1070,670)],color=BLUE)
label(1066,588,'escalona / retoma',BLUE,10)
arrow([(1230,670),(1230,530)],color=BLUE)
label(1230,622,'syscalls',BLUE,10)

# Support/control links are dashed, distinct from the request/response transport.
arrow([(1435,305),(1365,305)],color=AMBER,dashed=True);label(1400,283,'executa',AMBER)
arrow([(1365,477),(1400,477),(1400,565),(1435,565)],color=AMBER,both=True,dashed=True)
arrow([(1365,780),(1435,780)],color=AMBER,both=True,dashed=True);label(1400,758,'acesso',AMBER)
arrow([(1610,400),(1610,490)],color=AMBER,both=True,dashed=True);label(1610,445,'estado',AMBER)
arrow([(1610,640),(1610,710)],color=AMBER,both=True,dashed=True);label(1610,675,'memória',AMBER)

text(140,870,'Apresentação',10,MUTED)
text(420,870,'Execução das operações de E/S',9.6,GREEN)
text(740,870,'Guarda bytes e instruções',9.6,PURPLE)
text(1150,870,'Decisões e organização do sistema',10,BLUE)
text(1610,870,'Suporte à execução e à proteção',10,AMBER)

ax.plot([32,1808],[930,930],color=LINE,lw=1)
text(35,955,'Linhas contínuas: interfaces lógicas de dados e serviços.',10.5,INK,ha='left')
text(995,955,'Linhas tracejadas: execução e controle de hardware.',10.5,AMBER,ha='left')
text(35,987,'Raias representam responsabilidades, não uma sequência temporal nem o mapa dos fios.',10.4,MUTED,ha='left')
text(35,1019,'Durante a operação, o PC é terminal. Compilação e programação das placas acontecem antes do ensaio.',10.4,MUTED,ha='left')

for extension in ('svg','png'):
    fig.savefig(HERE/f'raias-responsabilidades.{extension}',dpi=140,facecolor='white')
plt.close(fig)
print('Generated SVG and PNG responsibility diagram')
