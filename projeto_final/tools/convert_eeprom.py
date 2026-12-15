"""Converte um dump binário de 1024 bytes da EEPROM antiga para a área fixa v2."""

import argparse
from pathlib import Path


def convert(source: bytes) -> bytes:
    if len(source) != 1024:
        raise ValueError('O dump deve conter exatamente 1024 bytes em formato binário bruto.')
    if source[:4] == b'\xa5CB\x02':
        raise ValueError('O dump já usa o formato de área fixa, versão 2.')
    valid_a = source[:4] == b'\xa5CB\x01'
    valid_b = source[512:516] == b'\xa5CB\x01'
    if not valid_a and not valid_b:
        raise ValueError('Nenhum banco antigo possui cabeçalho válido; nada foi convertido.')
    bank = 1 if valid_b else 0
    if valid_a and valid_b:
        sequence_a = int.from_bytes(source[4:6], 'little')
        sequence_b = int.from_bytes(source[516:518], 'little')
        delta = (sequence_b - sequence_a) & 0xFFFF
        if delta == 0x8000:
            raise ValueError('A sequência dos bancos é ambígua; preserve o dump para análise.')
        if delta == 0 and source[8:456] != source[520:968]:
            raise ValueError('Bancos com a mesma sequência possuem dados diferentes.')
        bank = 1 if 0 < delta < 0x8000 else 0
    result = bytearray(source)
    result[:8] = b'\xa5CB\x02\x00\x00\x00\x00'
    base = bank * 512
    result[8:456] = source[base + 8:base + 456]
    # Os demais bytes são preservados; o firmware v2 não os utiliza.
    return bytes(result)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='dump original, que será apenas lido')
    parser.add_argument('destination', type=Path, help='novo dump; não pode ser um arquivo existente')
    args = parser.parse_args()
    try:
        converted = convert(args.source.read_bytes())
        with args.destination.open('xb') as destination:
            destination.write(converted)
    except (OSError, ValueError) as error:
        parser.exit(1, f'Erro: {error}\n')
    print(f'Dump convertido para {args.destination}. O arquivo original foi preservado.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
