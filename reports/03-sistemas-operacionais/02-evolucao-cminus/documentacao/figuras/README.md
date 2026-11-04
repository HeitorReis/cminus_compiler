# Diagrama em raias: responsabilidades do microOS

As cinco raias separam responsabilidades, não cinco placas:

1. PC: terminal de texto durante a operação.
2. Arduino: mecanismos de transporte, entrada/saída e acesso ao dispositivo.
3. Armazenamento local ao Arduino: EEPROM e catálogo em flash.
4. FPGA, software C-minus: kernel, shell, política de arquivos, loader e programas.
5. FPGA, mecanismos RTL: CPU original, contexto, interrupções, memória e interfaces.

O SO decide o PID, o significado de nomes de arquivo e qual imagem carregar.
O Arduino executa os pedidos de texto, blocos e palavras do catálogo. O hardware
da FPGA oferece os mecanismos para executar instruções e devolver controle ao
kernel. Kernel e programas compartilham a mesma CPU, com alternância de contexto.

O canal SPI desenhado entre módulo E/S e kernel é uma interface lógica: na
implementação passa pelo bridge SPI e pelos mecanismos RX/TX/AVAIL da FPGA.
As linhas tracejadas indicam suporte/controle de hardware. O desenho não é
sequência temporal, esquema elétrico nem call graph completo.

Arquivos:

- [PNG](raias-responsabilidades.png): visualização e inclusão em documentos.
- [SVG](raias-responsabilidades.svg): imagem vetorial com texto editável.
- [Mermaid](raias-responsabilidades.mmd): versão textual equivalente em raias.
- [Gerador](gerar-raias-responsabilidades.py): recria SVG/PNG com Matplotlib.

Fontes conceituais: [contrato atual](../../../../../operating_system/preempt/CONTRACT.md)
e [visão geral](../01-visao-geral.md). Preparação por compilador/Quartus ocorre
no PC antes do ensaio e foi omitida do fluxo de operação para manter a figura legível.
