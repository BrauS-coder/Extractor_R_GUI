from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from extractor_rimac import export_excel


class RimacExtractorGUI:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Extractor EPS Rimac")
        self.root.geometry("760x240")
        self.root.minsize(680, 220)

        self.pdf_var = tk.StringVar()
        self.output_var = tk.StringVar(value=str(Path.cwd() / "output_rimac.xlsx"))
        self.status_var = tk.StringVar(value="Listo para procesar.")

        self._build_ui()

    def _build_ui(self) -> None:
        frame = ttk.Frame(self.root, padding=14)
        frame.pack(fill="both", expand=True)

        title = ttk.Label(frame, text="PDF a Excel (Rimac)", font=("Segoe UI", 12, "bold"))
        title.grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 12))

        ttk.Label(frame, text="PDF origen:").grid(row=1, column=0, sticky="w", pady=4)
        ttk.Entry(frame, textvariable=self.pdf_var).grid(row=1, column=1, sticky="ew", padx=8, pady=4)
        ttk.Button(frame, text="Buscar PDF", command=self._select_pdf).grid(row=1, column=2, sticky="ew", pady=4)

        ttk.Label(frame, text="Excel destino:").grid(row=2, column=0, sticky="w", pady=4)
        ttk.Entry(frame, textvariable=self.output_var).grid(row=2, column=1, sticky="ew", padx=8, pady=4)
        ttk.Button(frame, text="Guardar como", command=self._select_output).grid(row=2, column=2, sticky="ew", pady=4)

        self.process_button = ttk.Button(frame, text="Procesar", command=self._process)
        self.process_button.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(14, 6))

        ttk.Label(frame, textvariable=self.status_var).grid(row=4, column=0, columnspan=3, sticky="w", pady=(8, 0))

        frame.columnconfigure(1, weight=1)

    def _select_pdf(self) -> None:
        selected = filedialog.askopenfilename(
            title="Selecciona el PDF",
            filetypes=[("PDF", "*.pdf"), ("Todos los archivos", "*.*")],
        )
        if selected:
            self.pdf_var.set(selected)

    def _select_output(self) -> None:
        selected = filedialog.asksaveasfilename(
            title="Guardar Excel como",
            defaultextension=".xlsx",
            filetypes=[("Excel", "*.xlsx")],
            initialfile="output_rimac.xlsx",
        )
        if selected:
            self.output_var.set(selected)

    def _process(self) -> None:
        pdf_path = Path(self.pdf_var.get().strip())
        output_path = Path(self.output_var.get().strip())

        if not pdf_path:
            messagebox.showerror("Error", "Debes seleccionar un PDF.")
            return
        if not pdf_path.exists():
            messagebox.showerror("Error", f"No existe el PDF seleccionado:\n{pdf_path}")
            return
        if output_path.suffix.lower() != ".xlsx":
            messagebox.showerror("Error", "El archivo destino debe tener extensión .xlsx")
            return

        self.process_button.configure(state="disabled")
        self.status_var.set("Procesando PDF, espera unos segundos...")
        self.root.update_idletasks()

        try:
            rows_datos, rows_clinicas = export_excel(pdf_path, output_path, aseguradora="rimac")
        except Exception as exc:
            self.status_var.set("Ocurrió un error durante el proceso.")
            messagebox.showerror("Error", str(exc))
        else:
            self.status_var.set(
                f"Proceso terminado. Datos: {rows_datos} | Clinicas: {rows_clinicas}"
            )
            messagebox.showinfo(
                "Completado",
                f"Excel generado:\n{output_path}\n\nFilas Datos: {rows_datos}\nFilas Clinicas: {rows_clinicas}",
            )
        finally:
            self.process_button.configure(state="normal")


def main() -> None:
    root = tk.Tk()
    RimacExtractorGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
