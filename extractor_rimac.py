from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from utils_pdf import extract_records


DATOS_COLUMNS = [
    "aseguradora",
    "asistencia_medica",
    "red",
    "plan",
    "copago",
    "cobertura",
]

CLINICAS_COLUMNS = [
    "aseguradora",
    "clinica",
    "red",
    "plan",
    "copago",
    "cobertura",
]


def export_excel(pdf_path: str | Path, output_path: str | Path, aseguradora: str = "rimac") -> tuple[int, int]:
    """
    Execute extraction for one PDF and write raw data to an Excel file.

    Returns:
        (row_count_datos, row_count_clinicas)
    """
    pdf_file = Path(pdf_path)
    if not pdf_file.exists():
        raise FileNotFoundError(f"No existe el archivo PDF: {pdf_file}")

    datos, clinicas = extract_records(str(pdf_file), aseguradora=aseguradora)

    datos_df = pd.DataFrame(datos, columns=DATOS_COLUMNS)
    clinicas_df = pd.DataFrame(clinicas, columns=CLINICAS_COLUMNS)

    output_file = Path(output_path)
    with pd.ExcelWriter(output_file, engine="openpyxl") as writer:
        datos_df.to_excel(writer, sheet_name="Datos", index=False)
        clinicas_df.to_excel(writer, sheet_name="Clinicas", index=False)

    return len(datos_df), len(clinicas_df)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Extractor EPS Rimac: PDF -> Excel (Datos + Clinicas)."
    )
    parser.add_argument("pdf", help="Ruta del PDF de entrada (texto seleccionable).")
    parser.add_argument(
        "-o",
        "--output",
        default="output_rimac.xlsx",
        help="Ruta del Excel de salida. Por defecto: output_rimac.xlsx",
    )
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    rows_datos, rows_clinicas = export_excel(args.pdf, args.output, aseguradora="rimac")
    print(f"Excel generado: {Path(args.output)}")
    print(f"Filas Datos: {rows_datos}")
    print(f"Filas Clinicas: {rows_clinicas}")


if __name__ == "__main__":
    main()
