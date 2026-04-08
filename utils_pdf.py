from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pdfplumber

from utils_cleaning import (
    WHITELIST_SECTIONS,
    clean_numeric_text,
    detect_plan,
    detect_section,
    extract_red,
    is_header_row,
    normalize_for_match,
    normalize_spaces,
    split_clinics,
)


@dataclass
class ParsedRow:
    plan: str
    asistencia_medica: str
    red_label: str
    red_number: str
    copago: str
    cobertura: str
    clinicas: list[str]


def _safe_cell(row: list[str], idx: int | None) -> str:
    if idx is None or idx < 0 or idx >= len(row):
        return ""
    return normalize_spaces(row[idx])


def _combine_cells(row: list[str], indices: list[int]) -> str:
    parts = [_safe_cell(row, idx) for idx in indices]
    return "\n".join(part for part in parts if part)


def _line_objects_from_page(page: pdfplumber.page.Page) -> list[dict[str, Any]]:
    words = page.extract_words(keep_blank_chars=False, use_text_flow=True)
    if not words:
        return []

    words = sorted(words, key=lambda w: (float(w.get("top", 0.0)), float(w.get("x0", 0.0))))
    lines: list[dict[str, Any]] = []

    current: dict[str, Any] | None = None
    tolerance = 3.0

    for word in words:
        top = float(word.get("top", 0.0))
        bottom = float(word.get("bottom", top))
        text = normalize_spaces(word.get("text", ""))
        if not text:
            continue

        if current is None:
            current = {"top": top, "bottom": bottom, "words": [word]}
            continue

        if abs(top - float(current["top"])) <= tolerance:
            current["bottom"] = max(float(current["bottom"]), bottom)
            current["words"].append(word)
            continue

        ordered = sorted(current["words"], key=lambda w: float(w.get("x0", 0.0)))
        line_text = normalize_spaces(" ".join(str(w.get("text", "")) for w in ordered))
        if line_text:
            lines.append({"top": current["top"], "bottom": current["bottom"], "text": line_text})
        current = {"top": top, "bottom": bottom, "words": [word]}

    if current:
        ordered = sorted(current["words"], key=lambda w: float(w.get("x0", 0.0)))
        line_text = normalize_spaces(" ".join(str(w.get("text", "")) for w in ordered))
        if line_text:
            lines.append({"top": current["top"], "bottom": current["bottom"], "text": line_text})

    return lines


def _find_columns(header: list[str]) -> tuple[dict[str, int | None], list[int]]:
    mapping: dict[str, int | None] = {"red": None, "copago": None, "cobertura": None}
    clinic_cols: list[int] = []

    for idx, cell in enumerate(header):
        normalized = normalize_for_match(cell)
        if "red" in normalized and mapping["red"] is None:
            mapping["red"] = idx
            continue
        if "copago" in normalized and mapping["copago"] is None:
            mapping["copago"] = idx
            continue
        if "cobertura" in normalized and mapping["cobertura"] is None:
            mapping["cobertura"] = idx
            continue
        if "clinica" in normalized:
            clinic_cols.append(idx)

    if not clinic_cols:
        red_idx = mapping["red"] if mapping["red"] is not None else 0
        boundary_candidates = [
            idx for idx in [mapping["copago"], mapping["cobertura"]] if idx is not None and idx > red_idx
        ]
        boundary = min(boundary_candidates) if boundary_candidates else len(header)
        clinic_cols = [idx for idx in range(red_idx + 1, boundary)]

    if mapping["red"] is None:
        mapping["red"] = 0 if header else None
    if mapping["copago"] is None:
        mapping["copago"] = 2 if len(header) > 2 else None
    if mapping["cobertura"] is None:
        mapping["cobertura"] = 3 if len(header) > 3 else None

    return mapping, clinic_cols


def _header_and_columns(rows: list[list[str]]) -> tuple[int, dict[str, int | None], list[int]]:
    header_idx = -1
    mapping: dict[str, int | None] = {"red": 0, "copago": 2, "cobertura": 3}
    clinic_cols = [1]

    for idx, row in enumerate(rows[:6]):
        clean_row = [normalize_spaces(cell) for cell in row]
        if not any(clean_row):
            continue
        if is_header_row(clean_row):
            header_idx = idx
            mapping, clinic_cols = _find_columns(clean_row)
            return header_idx, mapping, clinic_cols

    # fallback when table split page has no explicit header
    width = max((len(r) for r in rows), default=0)
    if width > 4:
        clinic_cols = [idx for idx in range(1, width - 2)]
    return header_idx, mapping, clinic_cols


def _merge_unique(values: list[str]) -> list[str]:
    seen: set[str] = set()
    merged: list[str] = []
    for value in values:
        key = normalize_for_match(value)
        if not key or key in seen:
            continue
        seen.add(key)
        merged.append(value)
    return merged


def _parse_table_rows(
    table_rows: list[list[str]],
    plan: str,
    asistencia_medica: str,
) -> list[ParsedRow]:
    if not table_rows:
        return []

    rows = [[normalize_spaces(cell) for cell in row] for row in table_rows]
    header_idx, mapping, clinic_cols = _header_and_columns(rows)
    start = header_idx + 1 if header_idx >= 0 else 0

    parsed: list[ParsedRow] = []
    pending: ParsedRow | None = None

    for row in rows[start:]:
        if not any(row):
            continue
        if is_header_row(row):
            continue

        red_text = _safe_cell(row, mapping.get("red"))
        clinic_text = _combine_cells(row, clinic_cols)
        copago_text = _safe_cell(row, mapping.get("copago"))
        cobertura_text = _safe_cell(row, mapping.get("cobertura"))

        red_match = extract_red(red_text)

        if red_match:
            if pending is not None:
                pending.clinicas = _merge_unique(pending.clinicas)
                parsed.append(pending)

            red_label, red_number = red_match
            pending = ParsedRow(
                plan=plan,
                asistencia_medica=asistencia_medica,
                red_label=red_label,
                red_number=red_number,
                copago=clean_numeric_text(copago_text, field="copago"),
                cobertura=clean_numeric_text(cobertura_text, field="cobertura"),
                clinicas=split_clinics(clinic_text),
            )
            continue

        # continuation row for the previously found Red
        if pending is None:
            continue

        if clinic_text:
            pending.clinicas.extend(split_clinics(clinic_text))

        if not pending.copago:
            pending.copago = clean_numeric_text(copago_text, field="copago")

        if not pending.cobertura:
            pending.cobertura = clean_numeric_text(cobertura_text, field="cobertura")

    if pending is not None:
        pending.clinicas = _merge_unique(pending.clinicas)
        parsed.append(pending)

    return parsed


def _table_context(
    lines: list[dict[str, Any]],
    table_top: float,
    carry_plan: str | None,
    carry_section: str | None,
) -> tuple[str | None, str | None]:
    plan: str | None = None
    section: str | None = None

    lookback = 260.0
    for line in lines:
        line_bottom = float(line["bottom"])
        if line_bottom > table_top:
            continue
        if table_top - line_bottom > lookback:
            continue

        text = str(line["text"])
        detected_plan = detect_plan(text)
        if detected_plan:
            plan = detected_plan

        detected_section = detect_section(text)
        if detected_section:
            section = detected_section

    # if a table starts at the very top of the page, it is usually a continuation
    if table_top < 140:
        plan = plan or carry_plan
        section = section or carry_section

    return plan, section


def _carry_context(lines: list[dict[str, Any]], current_plan: str | None, current_section: str | None) -> tuple[str | None, str | None]:
    plan = current_plan
    section = current_section

    for line in lines:
        text = str(line["text"])
        detected_plan = detect_plan(text)
        if detected_plan:
            plan = detected_plan

        detected_section = detect_section(text)
        if detected_section:
            section = detected_section

    return plan, section


def _find_tables(page: pdfplumber.page.Page) -> list[pdfplumber.table.Table]:
    line_settings = {
        "vertical_strategy": "lines",
        "horizontal_strategy": "lines",
        "snap_tolerance": 3,
        "join_tolerance": 3,
        "intersection_tolerance": 3,
    }
    tables = page.find_tables(table_settings=line_settings)

    if not tables:
        text_settings = {
            "vertical_strategy": "text",
            "horizontal_strategy": "text",
            "intersection_tolerance": 5,
        }
        tables = page.find_tables(table_settings=text_settings)

    return sorted(tables, key=lambda t: float(t.bbox[1]))


def _dedupe_rows(rows: list[dict[str, str]], keys: list[str]) -> list[dict[str, str]]:
    seen: set[tuple[str, ...]] = set()
    unique: list[dict[str, str]] = []

    for row in rows:
        signature = tuple(row.get(key, "") for key in keys)
        if signature in seen:
            continue
        seen.add(signature)
        unique.append(row)

    return unique


def extract_records(pdf_path: str, aseguradora: str = "rimac") -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    datos_rows: list[dict[str, str]] = []
    clinicas_rows: list[dict[str, str]] = []

    carry_plan: str | None = None
    carry_section: str | None = None

    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            lines = _line_objects_from_page(page)
            tables = _find_tables(page)

            for table in tables:
                plan, section = _table_context(lines, float(table.bbox[1]), carry_plan, carry_section)
                if not plan or not section:
                    continue
                if section not in WHITELIST_SECTIONS:
                    continue

                extracted = table.extract() or []
                parsed_rows = _parse_table_rows(extracted, plan=plan, asistencia_medica=section)

                for parsed in parsed_rows:
                    datos_rows.append(
                        {
                            "aseguradora": aseguradora,
                            "asistencia_medica": parsed.asistencia_medica,
                            "red": parsed.red_label,
                            "plan": parsed.plan,
                            "copago": parsed.copago,
                            "cobertura": parsed.cobertura,
                        }
                    )

                    for clinica in parsed.clinicas:
                        clinicas_rows.append(
                            {
                                "aseguradora": aseguradora,
                                "clinica": clinica,
                                "red": parsed.red_number,
                                "plan": parsed.plan,
                                "copago": parsed.copago,
                                "cobertura": parsed.cobertura,
                            }
                        )

            carry_plan, carry_section = _carry_context(lines, carry_plan, carry_section)

    datos_rows = _dedupe_rows(
        datos_rows,
        ["aseguradora", "asistencia_medica", "red", "plan", "copago", "cobertura"],
    )
    clinicas_rows = _dedupe_rows(
        clinicas_rows,
        ["aseguradora", "clinica", "red", "plan", "copago", "cobertura"],
    )

    return datos_rows, clinicas_rows
