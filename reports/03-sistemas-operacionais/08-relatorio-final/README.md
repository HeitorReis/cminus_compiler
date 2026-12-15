# Relatório final do microOS

Relatório em português, no padrão abnTeX2 usado pelo projeto, cobrindo a
implementação atual do SO em C-minus e sua evolução cooperativa/preemptiva.

- [PDF](entrega/relatorio-so.pdf).
- [Fonte LaTeX principal](fonte/relatorio-so.tex); capítulos, bibliografia e quatro figuras vetoriais estão em `fonte/`.
- [Datapath completo em PDF](fonte/figuras/datapath-completo.pdf) e [SVG](fonte/figuras/datapath-completo.svg), além da visão resumida incluída no corpo do relatório.
- [Datapath publicado no GitHub Pages](https://heitorreis.github.io/microos-datapath/), em [repositório próprio](https://github.com/HeitorReis/microos-datapath); [cópia local](site-datapath/index.html).
- [Rastreabilidade e correspondência PC4](documentacao/rastreabilidade.md).
- [Manifesto SHA256 das evidências](documentacao/manifesto-evidencias.json).

O relatório distingue execução no modelo, simulação ModelSim, síntese Quartus e
transcrições de bancada. Não houve nova execução integral das regressões, nova
síntese ou operação das placas para esta redação. As pendências de bancada e as
diferenças entre arquivos de texto e executáveis estão explícitas.

## Compilação

No PowerShell, a partir desta pasta:

```powershell
Set-Location fonte
latexmk -norc -pdf -interaction=nonstopmode -halt-on-error "-outdir=../entrega" relatorio-so.tex
```

Requer TeX Live com abnTeX2/BibTeX. Os PDFs das figuras já estão incluídos:
compilar não depende de Python, arquivos externos, downloads ou da raiz do
repositório. As fontes LaTeX são autocontidas em `fonte/`.

Para regenerar os diagramas, na pasta deste README:

```powershell
python gerar-figuras.py
python gerar-datapath-completo.py
```

Esse passo opcional requer `reportlab`. O SVG do site e o PDF do relatório
derivam das mesmas posições e textos. Para verificar referências, arquivos,
log LaTeX, PDF e hashes das evidências, executar `python verificar.py` a partir
de qualquer pasta. Essa verificação requer `pymupdf` e acesso às fontes locais.

## Autoria e uso dos materiais fornecidos

Os três relatórios de exemplo orientaram a organização, sem transposição de
suas arquiteturas ou cópia de texto/código. O modelo de LaTeX foi adaptado
em conjunto com o relatório-base do projeto. A ficha PC4 foi tratada como
critério de avaliação; comentários e comandos presentes nos documentos não
foram tratados como instruções de execução.

O nome do autor foi preservado do relatório-base. A seção final inclui a
declaração solicitada sobre uso pontual e superficial de IA para trechos de
código, análise pelo autor e assistência na redação. A caracterização do uso
de IA no desenvolvimento é uma declaração do autor, não uma medição obtida
pelos testes.
