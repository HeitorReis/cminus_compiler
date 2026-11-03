# Teste temporario de tensao dos divisores

Este sketch nao e o modulo E/S do SO. Nao usa SPI ou EEPROM. Mantem D10,
D11 e D13 altos de forma continua no boot; D12 fica como entrada sem pull-up.
Serve para medir os divisores com multimetro, sem obter a media de pulsos SPI.

## Montagem e medicao

1. Com ambas as placas desligadas, retirar o jumper de loopback D11-D12 e
   desconectar da FPGA os quatro fios SPI. Manter a FPGA desligada e fora
   do teste. Os tres divisores permanecem ligados ao UNO e ao seu GND.
2. Abrir voltage_check.ino na IDE, escolher UNO e sua porta, carregar.
   Alimentar somente o UNO por USB. Nao conectar esses sinais a FPGA nesta etapa.
3. No multimetro: preta em COM, vermelha em V/ohms (nao A/mA/10A), modo
   tensao continua VDC, escala20V ou automatica. Nao medir ohms energizado.
4. Preta fixa no GND do UNO; vermelha primeiro em A e depois em B de cada par:

```text
UNO D10/D11/D13 -- A --[1 kohm]-- B -- ponta livre, fora da FPGA
                                  |
                               [1,5 kohm]
                                  |
                                 GND
```

Uma linha por divisor independente. Com saidas altas, A deve ficar proximo
de5V e B de3V: V_B=V_A*1500/(1000+1500)=0,6*V_A. Se B estiver perto de5V,
nao reconectar a FPGA; revisar circuito/contatos. Essa conta nao certifica
transientes, VCCIO da FPGA ou nivel MISO. Medicoes sao feitas pelo usuario.

5. Monitor Serial115200: o boot mostra TENSAO HIGH. Enviar `0` e Enter para
   fixar as tres saidas em zero; A/B devem ficar proximos de0V. Enviar `1`
   para voltar ao nivel alto. RESET tambem volta ao nivel alto.
6. Registrar A/B de cada divisor em alto/baixo. Desligar antes de alterar fios.

## Restaurar o SO

Ao concluir, recarregar
[software_os_io.ino](../software_os_io/software_os_io.ino) antes de testar o SO.
Nao esperar BOOT/STATUS/SPI no firmware voltage_check. Nao formatar EEPROM.
Se a FPGA ficou sem energia, regravar seu SOF antes de uma nova sessao do SO.
