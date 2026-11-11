# Apresentação PC2 e PC3

## Versões finais

Entrega consolidada em 2026-11-06, em [entrega/](entrega/):

- [Apresentação HTML](entrega/microos-pc2-pc3.html): 24 slides principais e apêndice técnico.
- [Apoio do apresentador](entrega/apoio-apresentador-retrato.html): formato retrato, 24 páginas de fala e 39 consultas técnicas.
- [PDF dos 24 slides](entrega/microos-pc2-pc3-24-slides.pdf): somente os slides principais, em 16:9, um por página.
- [Hashes SHA256](entrega/sha256.json): integridade dos três arquivos entregues.

Mantenha os dois HTMLs com os nomes originais na mesma pasta. Os links entre
eles abrem o material correspondente no navegador do clique; não sincronizam
automaticamente dispositivos diferentes.

## Fontes e reprodução

As fontes de edição, os geradores e os arquivos HTML de trabalho continuam
nesta pasta. O arquivo `microos-pc2-pc3 - comNotas.html` é uma variante anterior,
preservada fora da entrega final.

Para atualizar as cópias finais e o PDF a partir dos HTMLs de trabalho:

```powershell
python reports/03-sistemas-operacionais/06-apresentacao/exportar-entrega.py
```

O exportador usa Chromium/Chrome via Playwright, mantendo texto e formas no PDF.
Exclui o índice e o apêndice somente na página de exportação em memória; os HTMLs
originais permanecem completos. O PDF não contém notas, controles ou links locais.

Verificação da entrega: 24 páginas; proporção 16:9; títulos e contadores
conferidos; HTMLs copiados sem alteração de conteúdo. Prévia visual em `qa-pdf/`.
