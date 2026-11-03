# ISA ARM-like atual

Esta referência resume o contrato observado entre
`compiler/codegen/assembler.py`, `tools/run_machine_code.py` e o RTL em
`processor/Processor/`. Em caso de divergência futura, esses arquivos são a
fonte de verdade e esta referência deve ser atualizada junto com eles.

## Palavra de instrução

Todas as instruções têm 32 bits:

```text
31       28 27    26 25    24 23       20 19       15 14       10 9         0
+-----------+--------+--------+-----------+-----------+-----------+-----------+
| Cond      | Type   | Supp   | Funct     | Rd        | Rh        | Operand2  |
+-----------+--------+--------+-----------+-----------+-----------+-----------+
    4 bits    2 bits   2 bits    4 bits      5 bits      5 bits      10 bits
```

- `Cond`: condição de execução.
- `Type`: `00` para dados/E/S, `01` para memória e `11` para desvio; `10` não
  tem uso atual.
- `Supp`: bit 25 seleciona imediato e bit 24 solicita atualização de flags.
- `Operand2`: imediato com sinal de 10 bits ou `Ro` em `[9:5]`, com `[4:0]=0`.

## Condições e flags

| Sufixo | Código | Condição efetiva |
| --- | --- | --- |
| `do` | `0000` | sempre |
| `eq` | `0001` | `Z` |
| `neq` | `0010` | `!Z` |
| `gt` | `0011` | `!Z && !N` |
| `gteq` | `0100` | `Z || !N` |
| `lt` | `0101` | `N` |
| `lteq` | `0110` | `Z || N` |

Somente `Z` e `N` são produzidos; os bits `[3:2]` do registrador de flags ficam
em zero. Portanto, não trate o estado atual como NZCV completo nem suponha a
semântica de comparação com overflow do ARM. Códigos de condição fora da tabela
falham. O sufixo `s` atualiza as flags na borda negativa do clock somente quando
a própria condição da instrução é satisfeita. O registrador de flags não possui
reset explícito no RTL atual.

## Sufixos de suporte

| Sufixo | Bits | Efeito |
| --- | --- | --- |
| `na` | `00` | registrador, sem atualizar flags |
| `s` | `01` | registrador e atualização de flags |
| `i` | `10` | imediato, sem atualizar flags |
| `is` | `11` | imediato e atualização de flags |

O assembler também aceita `si` como grafia de entrada e normaliza para `is`.

## Operações

Para `Type=00`, `Funct` seleciona:

| `Funct` | Operação | Semântica atual |
| --- | --- | --- |
| `0000` | `add` | `Rd = Rh + Operand2` |
| `0001` | `sub` | `Rd = Rh - Operand2` |
| `0010` | `mul` | `Rd = Rh * Operand2` |
| `0011` | `div` | `Rd = Rh / Operand2` |
| `0100` | `and` | `Rd = Rh & Operand2` |
| `0101` | `or` | `Rd = Rh | Operand2` |
| `0110` | `xor` | `Rd = Rh ^ Operand2` |
| `0111` | `not` | `Rd = -Rh` |
| `1000` | `mov` | `Rd = Operand2` |
| `1001` | `in` | lê o periférico para `Rd` |
| `1010` | `out` | envia `Operand2` ao registrador de saída |

O nome histórico `not` é enganoso: o RTL executa negação aritmética, não
complemento bit a bit. Não corrija apenas a documentação ou apenas um produtor;
qualquer mudança de semântica exige atualização coordenada do assembler,
simulador, RTL e regressões.

## Memória

Para `Type=01`, `Funct=0000` representa `store` e `Funct=0001` representa
`load`. No contrato funcional atual:

- `store: [Ro] = Rh` grava o valor de `Rh` no endereço contido em `Ro`;
- `load: Rd = [Ro]` lê do endereço contido em `Ro` para `Rd`.

O back-end materializa endereços em registradores. Embora o parser do assembler
aceite uma forma imediata para `load/store`, o RTL continua usando `Ro` como
endereço; não use a forma imediata até que produtor, simulador e RTL sejam
alinhados e testados.

A RAM atual tem 64 endereços (`ADDR_WIDTH=6`), mas o módulo RTL declara palavras
de 64 bits enquanto compilador e simulador operam com 32 bits. O simulador reduz
o endereço aos seis bits inferiores. Trate essa largura divergente e qualquer
alias entre pilha e dados como lacunas arquiteturais, não como contrato estável.

## Desvios e chamadas

O assembler expõe `b` (`Funct=0000`) e `bl` (`Funct=1000`):

- com bit imediato, o destino é `PC + sign_extend(Operand2)`;
- sem bit imediato, o destino é o valor de `Ro`;
- `bl` também salva `PC+1` no registrador de link dedicado.

O RTL reconhece ainda o bit `Funct[22]` para desviar ao registrador de link, o
que produz os padrões históricos chamados `l` e `ll` pelo simulador. Eles não
fazem parte da interface de entrada atual do assembler. O back-end usa `r28`
como registrador de retorno de software e retorna com desvio a registrador;
distinga esse `r28` do registrador de link dedicado do RTL.

O pseudo-operador textual `ret:` do assembler gera um desvio imediato de
offset zero, usado como laço de parada. Ele não implementa retorno de função.
O PC é endereçado em palavras e avança por `PC+1`, não por quatro bytes.

## Extensao opt-in microOS

Esta secao documenta o prototipo anterior, nao o kernel C-minus atual.

No perfil `microos=True`, `sys: N` ocupa Type=10, Funct=0000, Cond=0000,
Supp=00, Rd/Rh=0 e Operand2 unsigned 0..1023. So o novo nucleo microOS e o
modelo `operating_system/kernel.py` implementam esse formato. Assembler e
runner legados rejeitam SYS; load/store imediato e rejeitado no perfil novo.
RAM microOS tem 1024 palavras de 32 bits, com quatro particoes de 224 palavras
locais, traduzidas a partir de 128. Nao aplicar o wrapping legado de 6 bits.
O contrato de servicos/contexto esta em
[CONTRACT.md](../../../../operating_system/CONTRACT.md).

## Invariantes de alteração

Perfil software_os atual: Type10 Funct1 CTX (Rh=save,Ro=load), Funct2 RX,
Funct3 TX e Funct4 AVAIL, sem SYS. CTX transfere 35 palavras de contexto,
sem politica de escalonamento; AVAIL consulta RX sem consumir e evita confundir
input -1 com vazio. ISA original permanece no datapath integrated.v, opt-in.
Mapa e campos completos: [contrato do alvo](../../../../operating_system/target/CONTRACT.md).

- Preserve a concordância dos mapas em `assembler.py` e
  `tools/run_machine_code.py` com `ControlUnit.v`, `alu.v`, `FlagVerifier.v` e
  `PC_main.v`.
- Valide formatos assinados no limite de 10 bits (`-512..511`).
- Ao mudar memória, verifique também `integrated.v`, `DataMemory.v`, o mapa de
  pilha/dados do back-end e o simulador.
- Não apresente comportamento do simulador como evidência suficiente de que a
  temporização ou a bancada RTL foram validadas.
