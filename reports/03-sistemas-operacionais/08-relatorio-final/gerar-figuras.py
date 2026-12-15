"""Gera diagramas vetoriais para o LaTeX e o pacote estático do datapath.

Uso: python reports/03-sistemas-operacionais/08-relatorio-final/gerar-figuras.py
Requer reportlab. As dimensões são conceituais, não representam escala física.
"""
from pathlib import Path
from html import escape
import math
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor

BASE = Path(__file__).resolve().parent
FIG = BASE / 'fonte/figuras'
SITE = BASE / 'site-datapath'
INK = '#17334d'
LINE = '#516a7c'
BLUE = '#eaf2fa'
GREEN = '#e8f4ed'
GOLD = '#fff2d8'


class Diagram:
    def __init__(self, name, width, height):
        FIG.mkdir(parents=True, exist_ok=True)
        self.name, self.w, self.h = name, width, height
        self.c = canvas.Canvas(str(FIG / (name + '.pdf')), pagesize=(width, height))
        self.c.setTitle(name + ' - microOS')
        self.svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-labelledby="titulo desc">',
                    f'<title id="titulo">{escape(name)}: microOS</title>',
                    '<desc id="desc">Diagrama funcional da implementação. Os blocos do datapath levam às respectivas descrições na página.</desc>',
                    '<defs><marker id="ponta" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0 0 L8 4 L0 8" fill="#516a7c"/></marker></defs>',
                    f'<rect width="{width}" height="{height}" fill="white"/>']

    def text(self, x, y, value, size=16, bold=False, center=False, color=INK):
        self.c.setFillColor(HexColor(color))
        self.c.setFont('Helvetica-Bold' if bold else 'Helvetica', size)
        if center:
            self.c.drawCentredString(x, self.h-y, value)
        else:
            self.c.drawString(x, self.h-y, value)
        anchor = 'middle' if center else 'start'
        weight = '700' if bold else '400'
        self.svg.append(f'<text x="{x}" y="{y}" font-family="Arial, sans-serif" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{color}">{escape(value)}</text>')

    def box(self, key, x, y, w, h, title, lines=(), fill=BLUE):
        self.c.setFillColor(HexColor(fill))
        self.c.setStrokeColor(HexColor(LINE))
        self.c.setLineWidth(1.3)
        self.c.roundRect(x, self.h-y-h, w, h, 9, fill=1, stroke=1)
        self.svg.append(f'<a href="#{key}" class="bloco" data-node="{key}" aria-label="{escape(title)}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="{fill}" stroke="{LINE}" stroke-width="1.3"/>')
        self.text(x+w/2, y+27, title, 19, True, True)
        for i, value in enumerate(lines):
            self.text(x+w/2, y+51+i*22, value, 15.5, center=True)
        self.svg.append('</a>')

    def arrow(self, points, dashed=False):
        self.c.setStrokeColor(HexColor(LINE))
        self.c.setFillColor(HexColor(LINE))
        self.c.setLineWidth(1.8)
        self.c.setDash(6, 4) if dashed else self.c.setDash()
        p = self.c.beginPath()
        p.moveTo(points[0][0], self.h-points[0][1])
        for x,y in points[1:]:
            p.lineTo(x,self.h-y)
        self.c.drawPath(p)
        self.c.setDash()
        (x0,y0),(x1,y1) = points[-2:]
        a = math.atan2(y1-y0,x1-x0)
        p = self.c.beginPath()
        p.moveTo(x1,self.h-y1)
        for delta in (-0.45,0.45):
            p.lineTo(x1-9*math.cos(a+delta), self.h-(y1-9*math.sin(a+delta)))
        p.close()
        self.c.drawPath(p, fill=1, stroke=0)
        path = 'M' + ' L'.join(f'{x} {y}' for x,y in points)
        dash = ' stroke-dasharray="6 4"' if dashed else ''
        self.svg.append(f'<path d="{path}" fill="none" stroke="{LINE}" stroke-width="1.8" marker-end="url(#ponta)"{dash}/>')

    def save(self):
        self.c.showPage()
        self.c.save()
        (FIG/(self.name+'.svg')).write_text('\n'.join(self.svg+['</svg>']), encoding='utf-8')


def datapath():
    d = Diagram('datapath', 1040, 680)
    # Desenhar interfaces primeiro mantém os blocos à frente das setas.
    d.arrow([(179,197),(228,197)])
    d.arrow([(438,197),(490,197)])
    d.arrow([(720,197),(800,197)])
    d.arrow([(333,160),(333,80),(490,80)], True)
    d.arrow([(605,115),(605,160)], True)
    d.arrow([(905,160),(905,115)])
    d.arrow([(800,76),(100,76),(100,160)], True)
    d.arrow([(720,215),(760,215),(760,335),(800,335)])
    d.arrow([(905,370),(905,435)])
    d.arrow([(800,470),(720,470)])
    d.arrow([(605,435),(605,235)])
    d.arrow([(1010,200),(1025,200),(1025,530),(690,530),(690,510)])
    d.arrow([(438,360),(465,360),(465,222),(490,222)], True)
    d.arrow([(438,410),(775,410),(775,450),(800,450)], True)
    d.arrow([(230,300),(230,260),(333,260),(333,235)], True)
    d.arrow([(100,300),(100,235)], True)
    d.arrow([(230,510),(230,430)])
    d.text(200,184,'PC',14,center=True)
    d.text(462,184,'instr.',14,center=True)
    d.text(760,183,'operandos',13,center=True)
    d.text(349,66,'controle / desvios',14)
    d.text(774,281,'Ro / endereço',14)
    d.text(918,406,'traduzido',14)
    d.text(626,397,'retorno',14)
    d.text(470,430,'acesso ao contexto em RAM',14)
    d.text(750,548,'resultado ULA / DIV',14)
    d.text(248,280,'install',14)
    d.text(245,482,'palavras RX / TX',15)
    d.box('pc',24,160,155,75,'PC',('índice de palavra',))
    d.box('instrucao',228,160,210,75,'Instruções',('ROM 8192 + cache 512',))
    d.box('controle',490,40,230,75,'Controle',('decodificação / condição',))
    d.box('registradores',490,160,230,75,'Registradores',('32 x 32 bits + link',))
    d.box('ula',800,160,210,75,'ULA / divisor',('operações e conclusão',))
    d.box('flags',800,40,210,75,'Condições',('flags preservadas',))
    d.box('mapa',800,300,210,70,'Tradução',('base + (virtual - 64)',),GREEN)
    d.box('ram',800,435,210,75,'RAM',('3072 x 32 bits',))
    d.box('retorno',490,435,230,75,'Retorno de dados',('RAM / ULA / extensões',))
    d.box('extensoes',24,300,414,130,'Extensões do SO',('contexto: 35 palavras', 'quantum / trap / falhas', 'arm, map, install, cause, lit'),GREEN)
    d.box('spi',24,510,414,75,'Transporte SPI',('FIFO / sequência / CRC-8',),GOLD)
    d.text(490,587,'Política: kernel C-minus executado pela CPU.',18,True)
    d.text(490,613,'O hardware salva estado; o software escolhe o PID.',16)
    d.text(24,655,'Visão funcional. Setas tracejadas: controle e contexto. Muxes e fios individuais omitidos.',16)
    d.save()
    SITE.mkdir(parents=True, exist_ok=True)
    (SITE/'datapath.svg').write_bytes((FIG/'datapath.svg').read_bytes())


def responsabilidades():
    d = Diagram('responsabilidades',1040,350)
    d.arrow([(230,107),(310,107)])
    d.arrow([(310,141),(230,141)])
    d.arrow([(610,107),(710,107)])
    d.arrow([(710,141),(610,141)])
    d.arrow([(390,240),(390,180)])
    d.arrow([(530,180),(530,240)])
    d.box('pc-terminal',20,65,210,115,'Computador',('terminal', 'teclado e tela'),GOLD)
    d.box('uno',310,65,300,115,'Arduino UNO',('USB serial / SPI', 'serviços de dispositivo'),GOLD)
    d.box('fpga',710,65,310,115,'CPU na FPGA',('kernel / shell / programas', 'política em C-minus'),GREEN)
    d.text(270,53,'USB',16,center=True)
    d.text(660,53,'SPI',16,center=True)
    d.box('flash',255,240,245,75,'Flash',('20 imagens nativas',))
    d.box('eeprom',530,240,245,75,'EEPROM',('blocos dos arquivos',))
    d.save()


def memoria():
    d = Diagram('memoria',1040,440)
    d.text(25,28,'RAM física: endereços em palavras',22,True)
    rows = [('0 a 63','faixa baixa / reservada',BLUE),
            ('64 a 1535','estáticos, mensagens e contextos',BLUE),
            ('1536 a 2495','10 posições de usuário x 96',GREEN),
            ('2496 a 2783','pilha da shell: 288 palavras',GOLD),
            ('2784 a 3071','pilha do núcleo: 288 palavras',GOLD)]
    for i,(ran,desc,color) in enumerate(rows):
        d.box('m'+str(i),25,50+i*66,490,59,ran,(),color)
        d.text(270,91+i*66,desc,15,center=True)
    d.text(655,68,'Dados virtuais por usuário',21,True)
    d.box('globais',655,95,350,90,'64 a 127',('globais / literais: 64 palavras',),GREEN)
    d.box('pilha',655,200,350,90,'128 a 159',('pilha: 32 palavras; SP/FP = 159',),GOLD)
    d.arrow([(655,328),(570,328),(570,212),(515,212)])
    d.text(650,324,'base = 1536 + 96 x (PID - 1)',17)
    d.text(650,352,'físico = base + (virtual - 64)',17)
    d.text(25,422,'Regiões desenhadas sem proporção de tamanho. Código: ROM 0..8191; cache 8192..8703.',16)
    d.save()


def eeprom():
    d = Diagram('eeprom',1040,345)
    d.box('banco-a',20,35,480,105,'Banco A: bytes 0 a 511',('8 bytes de cabeçalho + 448 de carga útil', 'marcador, assinatura, versão, sequência e CRC-16'),BLUE)
    d.box('banco-b',540,35,480,105,'Banco B: bytes 512 a 1023',('8 bytes de cabeçalho + 448 de carga útil', 'publicação alternada da imagem de blocos'),GREEN)
    d.text(520,177,'Carga útil: 7 blocos x 64 bytes; bloco 0 contém os metadados.',18,center=True)
    titles=['Preparar','Invalidar','Gravar','Verificar','Publicar']
    for i,t in enumerate(titles):
        x=20+i*208
        if i<4:d.arrow([(x+180,249),(x+208,249)])
        d.box('fase'+str(i),x,215,180,68,t,(),GOLD)
    d.text(520,322,'Proteção da publicação no dispositivo; uma operação de arquivo pode exigir mais de uma atualização.',16,center=True)
    d.save()


if __name__ == '__main__':
    datapath()
    responsabilidades()
    memoria()
    eeprom()
    print('4 figuras PDF/SVG geradas; datapath.svg copiado para o site.')
