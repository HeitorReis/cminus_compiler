# Relatórios do projeto

Os documentos atuais e os materiais históricos são mantidos separadamente.
Cada relatório atual divide a fonte LaTeX da entrega em PDF.

## Estrutura

- `sistema-operacional/relatorio-final/`: relatório técnico consolidado.
- `sistema-operacional/planejamento/resumido/`: entrega oficial e concisa do
  planejamento do microOS.
- `sistema-operacional/planejamento/detalhado/`: versão técnica ampliada do
  planejamento, preservada como documento independente.
- `compilador-cminus-2025/`: relatório e imagens do compilador usados
  como evidência histórica.
- `processador-arm-2024-2/`: relatório histórico do processador de 2024.

Dentro dos relatórios atuais, `fonte/` contém os arquivos editáveis e
`entrega/` contém somente o PDF correspondente. As versões resumida e detalhada
do planejamento não compartilham fontes nem bibliografias.

## Compilação

Relatório final:

```sh
cd reports/sistema-operacional/relatorio-final/fonte
latexmk -pdf -interaction=nonstopmode -halt-on-error -outdir=../entrega relatorio-final.tex
latexmk -c -outdir=../entrega relatorio-final.tex
```

Planejamento detalhado:

```sh
cd reports/sistema-operacional/planejamento/detalhado/fonte
latexmk -pdf -interaction=nonstopmode -halt-on-error -outdir=../entrega planejamento-detalhado.tex
latexmk -c -outdir=../entrega planejamento-detalhado.tex
```

Planejamento resumido:

```sh
cd reports/sistema-operacional/planejamento/resumido/fonte
latexmk -pdf -interaction=nonstopmode -halt-on-error -outdir=../entrega planejamento-resumido.tex
latexmk -c -outdir=../entrega planejamento-resumido.tex
```
