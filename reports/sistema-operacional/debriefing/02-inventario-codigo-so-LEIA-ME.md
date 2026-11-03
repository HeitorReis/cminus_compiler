# Como ler o inventário do código do SO

Data de captura: 2026-11-03. Arquivo principal:
[02-inventario-codigo-so.csv](02-inventario-codigo-so.csv).

## Formato e ordem de leitura

CSV em UTF-8 com BOM, separador vírgula e campos entre aspas. Trechos de código
podem ocupar várias linhas dentro de uma célula. Importar no Excel por Dados,
De Texto/CSV, usando UTF-8 e vírgula, caso o duplo clique não separe as colunas.
Não há fórmulas ou macros. O arquivo pode ser filtrado no Excel/LibreOffice.

As linhas estão ordenadas pela relevância para entender o funcionamento atual:
kernel/processos, mecanismos da CPU, compilador/ABI, console/Arduino, programas,
testes, baseline cooperativo, protótipo histórico e documentação. A pontuação
é uma prioridade editorial de leitura, não uma métrica de qualidade do código.

Um mesmo arquivo aparece mais de uma vez: há uma visão geral e, conforme o
tipo, funções, métodos, módulos Verilog, constantes/harness ou blocos de diff.
Essas linhas se sobrepõem de propósito. Não somar seus intervalos como se
fossem quantidade de código adicionada. Para contar arquivos, filtrar a
granularidade Arquivo ou Binario sem linhas.

## Colunas para começar

| Colunas | Uso |
|---|---|
| ordem, relevancia, pontuacao_relevancia | Escolher por onde começar |
| tema_funcional, modulo, parte, granularidade | Identificar a responsabilidade e o nível de detalhe |
| motivo, antes, depois | Entender a mudança e seu propósito |
| estado_uso, executa_onde, ferramenta_auxiliar | Separar SO na FPGA, firmware, ferramenta no PC e histórico |
| comunicacao_outro_modulo, tipo_conexao, conexoes_caminhos, interfaces | Seguir relações entre arquivos e contratos |
| caminho_relativo, caminho_absoluto, linha_inicio, linha_fim, citacao | Localizar a fonte atual |
| trecho_codigo | Citação literal numerada, limitada a algumas linhas |
| origem_arquivo, origem_git, tipo_alteracao | Comparar com a base Git, sem inventar autoria |
| checkpoint_cooperativo, alteracoes_linhas_checkpoint | Distinguir o que já existia e o que mudou depois do checkpoint |
| alteracoes_linhas_git, trecho_antes_git, trecho_antes_checkpoint | Consultar diferenças e exemplos reais do código anterior |
| evidencia_documental, origem_do_motivo | Identificar a base da explicação e suas limitações |
| validacao_relacionada, limites_pendencias | Encontrar o teste e o que ainda não foi comprovado |
| sha256_arquivo, observacoes | Conferir a versão capturada e as ressalvas |

As citações usam linhas atuais, começando em 1. A linha final é inclusiva.
As linhas de trechos antigos pertencem à versão indicada, não ao arquivo atual.
Uma inserção ou remoção pode ter apenas uma âncora em uma das versões.
SOF é binário: não possui números de linha; o hash e os fontes relacionados
identificam sua origem. Os trechos são excertos, não a função inteira.

## O que foi comparado

1. Estado atual do workspace.
2. Git HEAD `7211b112cedca31e4120a182dcdc1946f34ff155`, de antes do SO.
3. Checkpoint cooperativo completo
   `2026-11-02_205147_shell-cooperativa-validada`, com manifesto e conteúdo ZIP.
4. Relatórios funcionais e memória do desenvolvimento.

Não houve commits por iteração do SO. O worktree já estava modificado antes
do desenvolvimento. Portanto diff contra HEAD comprova uma diferença, mas não
comprova sozinho quando ela foi feita, por quem ou se foi causada pelo SO.
Motivos e relações de antes/depois são sínteses técnicas do código e dos
relatórios, não mensagens históricas de commit. A coluna de origem explicita
essa limitação. Não foram inventadas datas ou autores por função.

Um arquivo igual ao checkpoint pode ter mudado bastante antes dele. Um arquivo
ausente do checkpoint pode ter sido criado ou incluído depois; isso não prova
autoria. Diferença apenas de terminadores de linha é identificada separadamente.
Campos de trecho anterior vazios podem significar ausência naquela versão ou
que o excerto selecionado não substituiu linhas anteriores.

## Cobertura e exclusões

O inventário inclui fontes atuais e históricos de operating_system, extensões
do compilador e CPU doméstica, runners/benches do SO, programas canônicos
reutilizados, programas automáticos novos, configurações Quartus, imagens
selecionadas, documentação e governança relacionada. Fontes canônicos intactos
são marcados como reutilizados, não como escritos no desenvolvimento do SO.

O protótipo MicroOS com decisões em RTL/serviços no PC está identificado como
histórico que não atende à divisão final. Modelos Python atuais são ferramentas
de teste; não são o kernel executado no conjunto físico.

Não foram explorados reference/, bibliotecas de terceiros, toolchains baixadas,
caches, bancos temporários e intermediários de Quartus/LaTeX. Apenas imagens
geradas selecionadas e úteis à rastreabilidade entram na tabela. Migrações
preexistentes de relatórios e skills não são atribuídas ao trabalho de SO.
Trechos removidos aparecem nos diffs dos arquivos alterados; exclusões de
relatórios antigos no git status não são apresentadas como limpeza feita pelo SO.

As conexões são dependências verificadas por imports, includes, instanciações,
QSF e leitura técnica. São arquivos relacionados, não um call graph completo
ou prova de que todos participam de cada chamada. Quando uma relação não foi
identificada, isso é indicado. Teste relacionado significa onde verificar;
nesta auditoria documental não foram repetidos todos os testes ou ensaios físicos.

## Conferências desta entrega

Foi verificado que os caminhos e intervalos citados existem, os excertos
correspondem às linhas e os hashes correspondem aos arquivos capturados.
A cobertura foi confrontada com a lista selecionada de fontes e configurações,
e o CSV foi relido para conferir delimitadores, Unicode, quantidade de células,
ordenação e ausência de truncamento. O código de execução do SO não foi alterado.

Para a explicação conceitual, consultar [01-visao-geral.md](01-visao-geral.md).
Para a narrativa por função, consultar
[relatorio-correcao-arquitetura.md](../relatorio-correcao-arquitetura.md).
