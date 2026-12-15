# Rastreabilidade do relatório final

Consulta: 14/12/2026. Código atual e evidências locais prevalecem sobre os
exemplos. `manifesto-evidencias.json` identifica 37 fontes e os sete insumos
fornecidos por tamanho e SHA256. HEAD tem alterações locais anteriores;
os hashes por arquivo identificam o estado consultado.

## Uso dos anexos

| Material fornecido | Uso na redação | Limite |
| --- | --- | --- |
| Relatório de Thiago Hideki Sato, 86 páginas | Organização em teoria, alterações de hardware/compilador, quatro gerenciadores, shell e resultados | BIOS/HD e implementação de 2018 não descrevem este projeto |
| Relatório de Victor Reno Poglioni, 82 páginas | Referência de encadeamento entre mecanismos e serviços | Arquitetura MIPS e código apresentados não foram reaproveitados |
| Relatório de Igor Luppi de Oliveira, 141 páginas | Referência de abrangência entre hardware, compilador e SO | Sem importar dimensionamento, medições ou diagramas |
| Ficha de avaliação PC4, 5 páginas | Mapeamento dos 27 critérios e das cinco demonstrações operacionais | Critério não atendido literalmente fica declarado, não presumido |
| `Latex (1).zip` | Inventário do modelo e seus recursos | Auxiliares gerados e código de exemplo não incorporados |
| Modelo `.tex` fornecido e relatório-base local | Classe abnTeX2, organização e tipografia | Metadados antigos e comandos de exemplo não são instruções do usuário |
| Bibliografia `.bib` fornecida | Conferência de formato | Entradas não citadas não são incluídas; literatura de SO adicionada e conferida |

Os PDFs foram extraídos integralmente para consulta local, com leitura seletiva
dos trechos pertinentes à organização. Não foram copiados para a entrega nem
utilizados como especificação técnica. A pasta `reference/` não foi consultada.

## Afirmações e fontes técnicas

| Tema no relatório | Fontes principais | Decisão |
| --- | --- | --- |
| Execução C-minus na FPGA; UNO como E/S | `operating_system/preempt/{kernel,process,shell}.cm`, `PreemptOS.v`, firmware | Não confundir ferramentas Python com núcleo em operação |
| Contexto de 35 palavras e timer | `modules/software_os_extensions.v`, `process.cm` | Quantum em fronteiras de instrução; kernel não preemptado |
| Round-robin e loader por etapas | `process.cm`: `main`, `load_step`, `start_image` | Hardware não escolhe PID; cache único pode ser recarregado |
| Syscalls e fork | `process.cm`: `user_return`, `fork_user` | Fork é limitado ao contrato; sem alegar wait/exec ou ensaio físico |
| RAM 3072; virtual 64..159; dez slots96 | `integrated.v`, `software_os_extensions.v`, `process.cm` | Partições fixas e tradução, sem paginação/swap |
| 8192 instruções e 1489 estáticos | `preempt/build/manifest.json`, `build.py` | Números do artefato atual, não nova compilação do núcleo |
| Quatro arquivos64; nomes7; metadados10 | `kernel.cm`: `fs_mount`, `file_open`, `file_io`, `file_change` | Arquivos de texto separados dos executáveis |
| Sete blocos; dois bancos512 | Firmware `Disk`, `PAYLOAD_SIZE` | Atomicidade de publicação de banco não vira transação de arquivo |
| SPI64, modo0, CRC8, ACK | `modules/software_os_spi.v`, firmware | Transporte e PID/token são níveis distintos |
| Dezoito comandos e limites do editor | `shell.cm`, `COMMANDS.md` | Sem shell Unix, subdiretórios ou compilador interativo |
| 60 testes; CPU45/controle55; firmware | `VALIDATION.md` | Resultado histórico datado, não reexecução nesta redação |
| Dezesseis saídas físicas | `2026-11-02-preemptiva-fisica-primeiro-lote.md` | Ordem antiga de PIDs; falta ps final |
| Edição/cópia e recuperação após reset | Evidências físicas da shell e persistência | São versões anteriores; reset não prova power-off |
| Fit e timing | `*.fit.summary`, `*.sta.summary`, `VALIDATION.md` | Fitter consultado é de 25/11; resumo numérico concordante com registro anterior |

## Correspondência com a ficha PC4

| Critérios | Localização | Observação |
| --- | --- | --- |
| 1–2: título e resumo | Capa e resumo | Delimitam sistema, método, resultados e pendências |
| 3: contextualização | Cap.1 | Integração entre os três laboratórios |
| 4–5: objetivos | Cap.2 | Geral, específicos, avaliação em FPGA |
| 6–7: plataforma e compilador | 3.1 e 4.2–4.3 | ISA própria ARM-like, pipeline e extensões |
| 8: fundamentação dos quatro gerenciamentos | 3.2–3.5 | Livro OSTEP e capítulos específicos; compilador apoiado em Louden |
| 9: mudanças hardware/BIOS/HD/interrupções | 4.2 e 4.6–4.7 | Inicialização sem BIOS separada; EEPROM em lugar de HD |
| 10: processos | 4.4 | Estados, contexto, seleção, bloqueio, fork e carga |
| 11: memória | 4.5 | Regiões, tradução, isolamento e limite da pilha |
| 12: arquivos | 4.6 | Formato, operações, bancos e consistência |
| 13: E/S | 4.7 | Enlace, protocolo de aplicação e associação de respostas |
| 14: programa específico sem preempção | 4.8 e 5.3 | Um usuário não desliga timer; baseline cooperativo separado; roteiro físico específico pendente |
| 15: lote com preempção | 5.2–5.3 | Evidências modelo/RTL e lote físico antigo; limites descritos |
| 16–18: renomear/criar/deletar programa | 4.6.3 e 5.3–5.4 | Implementado para texto, não catálogo de executáveis; não alegar atendimento literal |
| 19–20: considerações e melhorias | 5.6 e cap.6 | Sustentadas pelo desenvolvimento e pelas evidências |
| 21–22: bibliografia e citações | Cap.3 e referências | Livro de SO, capítulos específicos, livro de compiladores e fonte do projeto |
| 23: figuras/tabelas | Caps.4–5 | Quatro desenhos autorais atuais, legendas, fontes e referências no texto |
| 24–26: originalidade, clareza, distribuição | Todo o texto | Redação própria, sem colagem dos exemplos; caminhos e reprodução ficam apenas na documentação externa |
| 27: padrão LaTeX | `fonte/relatorio-so.tex` | abnTeX2 e componentes do modelo fornecido/local; listas opcionais omitidas |

## Fontes bibliográficas verificadas

- [OSTEP, página dos autores](https://pages.cs.wisc.edu/~remzi/OSTEP/) e capítulos 6, 7, 15, 36 e 40, versão1.10 (copyright até2023 nos capítulos).
- [Louden, página do autor](https://www.cs.sjsu.edu/faculty/louden/cmptext/): título, editora e ano1997 conferidos.
- [Documentação de origem do GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site), usada no README do site, não como teoria de SO.

## Verificações da entrega

Na revisão de redação, o Apêndice A foi removido integralmente. As
responsabilidades passaram a ser apresentadas na abertura do desenvolvimento e
os componentes são citados por suas funções. Foram retiradas as instruções de
compilação do PDF, as observações dirigidas à revisão do próprio texto e a
tabela de correspondência PC4 do corpo; o mapeamento permanece neste documento.
A declaração de IA foi preservada integralmente, com comparação dos bytes.

O datapath detalhado foi acrescentado após conferir a Figura14 (página24 do
PDF) do relatório AOC e o desenho `new_datapath_full.png.png` preservado no
relatório de compiladores. O desenho novo deriva do RTL atual, incluindo os
caminhos Ro->endereço da RAM e Rh->dado de STORE, PC+1 e extensões preemptivas.
Não reproduz o roteamento de memória ou o dimensionamento dos desenhos antigos.
O site foi reduzido ao título solicitado, desenho, zoom e downloads; a figura
resumida permanece no relatório. O detalhamento está em SVG/PDF e lista de redes.

LaTeX/BibTeX, inspeção visual do PDF e verificação de links do pacote são
registrados em `verificacao.json`. As imagens de revisão e logs transitórios
ficam em `.local/relatorio-so/`, não no pacote. A infraestrutura de testes do
SO não foi alterada. As pendências físicas permanecem abertas na documentação
do perfil e não são encerradas por este relatório.
