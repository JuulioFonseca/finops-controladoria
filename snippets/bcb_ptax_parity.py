"""
Padrão sanitizado: conversão oficial de paridades PTAX do Banco Central do Brasil
usando aritmética financeira exata (Decimal).

Regra oficial BCB (endpoint Olinda /Moedas):
  - Tipo A: paridade expressa como unidades da moeda por 1 USD -> BRL = USD_BRL / Paridade
  - Tipo B: paridade expressa como USD por 1 unidade da moeda  -> BRL = USD_BRL * Paridade
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

TIPO_MOEDA_BCB: dict[str, str] = {
    "USD": "A",
    "EUR": "B",
    "GBP": "B",
    "AUD": "B",
    "CAD": "A",
    "CHF": "A",
    "JPY": "A",
    "ARS": "A",
}


def calcular_taxa_brl(
    moeda: str,
    usd_brl: Decimal,
    paridade_usd: Decimal,
) -> Decimal:
    """Retorna a taxa da moeda em reais (4 casas decimais) seguindo a convenção Tipo A/B do BCB."""
    codigo = moeda.strip().upper()
    tipo = TIPO_MOEDA_BCB.get(codigo)
    if not tipo:
        raise ValueError(f"Moeda não mapeada na tabela PTAX: {codigo}")
    if paridade_usd <= 0:
        raise ValueError("A paridade informada deve ser maior que zero.")

    if codigo == "USD":
        taxa = usd_brl
    elif tipo == "B":
        taxa = usd_brl * paridade_usd
    else:
        taxa = usd_brl / paridade_usd

    return taxa.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def converter_para_brl(valor_origem: Decimal, taxa_brl: Decimal) -> Decimal:
    """Converte um saldo/lançamento para BRL com arredondamento financeiro padrão (2 casas)."""
    return (valor_origem * taxa_brl).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
