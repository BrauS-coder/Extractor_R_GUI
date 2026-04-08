from __future__ import annotations

import re
import unicodedata
from typing import Iterable

WHITELIST_SECTIONS = {
    "Ambulatorio",
    "Hospitalario",
    "Maternidad Simple",
    "Maternidad Compleja",
}


def normalize_spaces(value: str | None) -> str:
    """Collapse repeated whitespace and trim text."""
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def _strip_accents(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def normalize_for_match(value: str | None) -> str:
    text = normalize_spaces(value)
    text = _strip_accents(text).lower()
    return re.sub(r"\s+", " ", text).strip()


def detect_plan(text: str | None) -> str | None:
    normalized = normalize_for_match(text)
    if re.search(r"\bplan\s+base\b", normalized):
        return "B"
    if re.search(r"\bplan\s+adicional\s*(?:1|i)\b", normalized):
        return "A1"
    if re.search(r"\bplan\s+adicional\s*(?:2|ii)\b", normalized):
        return "A2"
    return None


def detect_section(text: str | None) -> str | None:
    normalized = normalize_for_match(text)
    if re.search(r"\bambulatorio\b", normalized):
        return "Ambulatorio"
    if re.search(r"\bhospitalario\b", normalized):
        return "Hospitalario"
    if re.search(r"\bmaternidad\s+simple\b", normalized):
        return "Maternidad Simple"
    if re.search(r"\bmaternidad\s+compleja\b", normalized):
        return "Maternidad Compleja"
    return None


def extract_red(text: str | None) -> tuple[str, str] | None:
    normalized = normalize_for_match(text)
    match = re.search(r"\bred\s*(\d{1,2})\b", normalized)
    if not match and re.fullmatch(r"\d{1,2}", normalized):
        match = re.match(r"(\d{1,2})", normalized)
    if not match:
        return None
    number = str(int(match.group(1)))
    return f"Red {number}", number


def _first_numeric_token(text: str) -> str:
    match = re.search(r"\d+(?:[\.,]\d+)?", text)
    if not match:
        return ""
    return match.group(0).replace(",", ".")


def clean_numeric_text(value: str | None, field: str) -> str:
    """
    Return plain numeric text (no symbols or words).

    Rules:
    - "Sin copago" -> "0"
    - "S/. 30.00" -> "30.00"
    - "90%" -> "90"
    - ignore "copago maximo" fragments
    """
    raw = normalize_spaces(value)
    if not raw:
        return ""

    normalized = normalize_for_match(raw)

    if field == "copago":
        if "sin copago" in normalized or "no copago" in normalized:
            return "0"
        if "sin costo" in normalized or "exonerado" in normalized:
            return "0"
        raw = re.sub(r"(?i)copago\s*m[áa]ximo[^\n;,|]*", " ", raw)

    if field == "cobertura":
        if "no cubre" in normalized or "sin cobertura" in normalized:
            return "0"
        raw = re.sub(r"(?i)cobertura\s*m[áa]xima[^\n;,|]*", " ", raw)

    return _first_numeric_token(raw)


def split_clinics(value: str | None) -> list[str]:
    """Split multiline or multi-column clinic text into individual clinic rows."""
    raw = normalize_spaces(value)
    if not raw:
        return []

    expanded = str(value).replace("\r", "\n")
    for token in [";", "|", "•", "·"]:
        expanded = expanded.replace(token, "\n")

    rows: list[str] = []
    for piece in expanded.split("\n"):
        clinic = normalize_spaces(piece)
        if not clinic:
            continue
        if re.fullmatch(r"[-,/]+", clinic):
            continue
        rows.append(clinic)

    seen: set[str] = set()
    unique_rows: list[str] = []
    for clinic in rows:
        key = normalize_for_match(clinic)
        if key in seen:
            continue
        seen.add(key)
        unique_rows.append(clinic)
    return unique_rows


def is_header_row(cells: Iterable[str]) -> bool:
    combined = normalize_for_match(" ".join(cells))
    return (
        "red" in combined
        and "copago" in combined
        and "cobertura" in combined
        and "clinica" in combined
    )
