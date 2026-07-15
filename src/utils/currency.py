"""ISO 4217 currency validation and common symbol mapping."""

from __future__ import annotations

# A pragmatic subset of active ISO 4217 codes (extend as needed).
ISO_4217 = {
    "USD",
    "EUR",
    "GBP",
    "JPY",
    "CNY",
    "CAD",
    "AUD",
    "CHF",
    "SEK",
    "NOK",
    "DKK",
    "NZD",
    "INR",
    "BRL",
    "ZAR",
    "MXN",
    "SGD",
    "HKD",
    "KRW",
    "PLN",
    "AED",
    "SAR",
    "TRY",
    "RUB",
    "THB",
    "IDR",
    "MYR",
    "PHP",
    "CZK",
    "HUF",
    "ILS",
    "CLP",
    "COP",
    "ARS",
    "EGP",
    "NGN",
    "KES",
    "PKR",
    "BDT",
    "VND",
}

_SYMBOL_TO_CODE = {
    "$": "USD",
    "€": "EUR",
    "£": "GBP",
    "¥": "JPY",
    "₹": "INR",
    "₩": "KRW",
    "₽": "RUB",
    "₺": "TRY",
    "R$": "BRL",
}


def is_valid_currency(code: str | None) -> bool:
    return bool(code) and code.upper() in ISO_4217


def normalize_currency(value: str | None) -> str | None:
    """Map a symbol or code to an ISO 4217 code, or None if unrecognized."""

    if not value:
        return None
    value = value.strip()
    if value in _SYMBOL_TO_CODE:
        return _SYMBOL_TO_CODE[value]
    code = value.upper()[:3]
    return code if code in ISO_4217 else None
