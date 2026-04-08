# Extractor EPS Rimac

Extractor en Python para convertir un PDF de planes EPS (texto seleccionable) a Excel crudo.

## Estructura

```text
extractor_eps/
|-- extractor_rimac.py
|-- extractor_rimac_gui.py
|-- run_extractor_gui.bat
|-- utils_pdf.py
|-- utils_cleaning.py
|-- requirements.txt
`-- README.md
```

## Requisitos

- Python 3.10 o superior
- PDF con texto seleccionable (sin OCR)

Instalacion:

```bash
pip install -r requirements.txt
```

## Uso por consola (CLI)

```bash
python extractor_rimac.py archivo.pdf
```

Salida por defecto:

```text
output_rimac.xlsx
```

Con nombre/ruta personalizada:

```bash
python extractor_rimac.py archivo.pdf -o salida.xlsx
```

## Uso con interfaz (GUI)

Ejecuta:

```bash
python extractor_rimac_gui.py
```

Flujo:
1. Click en `Buscar PDF` y selecciona el archivo.
2. Click en `Guardar como` y elige donde guardar el Excel.
3. Click en `Procesar`.

## Crear acceso directo en Windows

1. Ve a la carpeta `extractor_eps`.
2. Click derecho en `run_extractor_gui.bat`.
3. Selecciona `Enviar a > Escritorio (crear acceso directo)`.
4. Abre ese acceso directo para ejecutar la interfaz sin usar terminal.

## Hojas generadas

1. `Datos`
- Columnas: `aseguradora | asistencia_medica | red | plan | copago | cobertura`

2. `Clinicas`
- Columnas: `aseguradora | clinica | red | plan | copago | cobertura`

## Reglas implementadas

- Secciones whitelist:
  - `Ambulatorio`
  - `Hospitalario`
  - `Maternidad Simple`
  - `Maternidad Compleja`
- Mapeo de planes:
  - `Plan Base -> B`
  - `Plan Adicional 1 -> A1`
  - `Plan Adicional 2 -> A2`
- Deteccion de red:
  - `Red N`
  - `Red N ampliada` (se normaliza como `Red N`)
- Limpieza de valores:
  - `S/. 30.00 -> 30.00`
  - `90% -> 90`
  - `Sin copago -> 0`
  - Ignora textos de `copago maximo`
- Maneja tablas partidas en varias paginas.

## Nota

El Excel no aplica estilos, colores ni formatos especiales. Solo datos crudos.
