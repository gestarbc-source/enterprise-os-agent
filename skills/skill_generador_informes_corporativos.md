# Skill — Generador de Informes Corporativos con Manual de Marca (`skill_generador_informes_corporativos`)

**Código:** `skill_generador_informes_corporativos` | **Versión:** `1.1.0` | **Motor Python:** [corporate_report_generator.py](corporate_report_generator.py) | **Tokens Visuales:** [design_tokens.json](../config/design_tokens.json)

## 1. Propósito y Alcance
`skill_generador_informes_corporativos` convierte cualquier dataset JSON producido por `skill_inteligencia_estrategica` (o cualquier especificación Markdown del proyecto) en entregables corporativos listos para dirección general, **gobernados estrictamente por el manual de marca centralizado en `config/design_tokens.json`** (paleta HEX, tipografías, superficies y semáforos KPI Verde/Ámbar/Rojo).

Permite replicar la misma calidad editorial en **cualquier nueva empresa** cambiando únicamente su archivo `design_tokens.json` y el dataset JSON de entrada.

---

## 2. Personalización de Marca para Otra Empresa (`config/design_tokens.json`)
Antes de compilar informes para una nueva organización, ajusta los colores y tipografías en `config/design_tokens.json` (o pasa `--tokens /ruta/tokens_empresa.json`):

| Bloque JSON | Parámetro | Función en los entregables |
| :--- | :--- | :--- |
| `colors` | `primary`, `secondary`, `accent` | Títulos, encabezados de tablas `.docx`/`.xlsx` y bordes destacados. |
| `colors` | `bg_header`, `bg_canvas`, `bg_surface`, `bg_elevated` | Hero banner HTML, fondos de sección y filas alternas de tabla. |
| `colors` | `text_primary`, `text_muted`, `border_subtle` | Legibilidad y contraste en Word, Excel, HTML y PDF imprimible. |
| `typography` | `font_sans`, `font_mono` | Tipografías de cuerpo y códigos (`STK-*`, `PRB-*`, `SOL-*`, `CHG-*`). |
| `kpi_semaforos` | `VERDE`, `AMBAR`, `ROJO` (`bg`, `text`) | Etiquetas de severidad de problemas y semáforos KPI 6D. |

---

## 3. Entregables Generados Automáticamente (Nomenclatura Oficial)
Todos los archivos siguen `[Area]_[Tipo]_[Desc]_[YYYY-MM-DD]_v[N]`:

| Entregable | Formato | Contenido Principal |
| :--- | :--- | :--- |
| **Mapa de Stakeholders** | `.docx` → Google Doc | Auditoría 2x2 con soporte **Multi-Panel** (`[Multi-Panel]`, `total_stakeholders` únicos vs. `total_asignaciones_panel`), tabla maestra `STK-*`, canal WhatsApp 3 capas, correo funcional y trazabilidad `STK ↔ PRB ↔ SOL`. |
| **Informe Semestral** | `.docx` → Google Doc | Resumen ejecutivo, hitos legales, stakeholders Multi-Panel 2x2, Marco Lógico, PESTEL, soluciones/alternativas, estado financiero/bancario, KPIs 6D, plan de acción y anexo SHA-256. |
| **Matriz Analítica Multi-Pestaña** | `.xlsx` → Google Sheet | 6 hojas formateadas: `01_Mapa_Stakeholders` (incluye `Cuadrantes_2x2`, `Es_MultiPanel`, `Nota_MultiPanel`), `02_Matriz_Poder_Interes`, `03_Arbol_Problemas_y_Causas`, `04_PESTEL_y_DOFA`, `05_Soluciones_y_Alternativas`, `06_Trazabilidad_y_Backlog`. |
| **Panel Ejecutivo Imprimible / PDF** | `.html` (listo `@media print`) | Dashboard ejecutivo navegable con CSS tokens embebidos, KPIs superiores, tarjetas 2x2 Multi-Panel y tablas filtrables/imprimibles a PDF. |
| **Memoria Metodológica** | `.docx` + `.md` | Documentación reproducible de cómo se construyó el corte y registro SHA-256 de fuentes. |
| **Dataset Estructurado** | `.json` | Base versionada para comparar automáticamente el siguiente semestre (`--previous-json`). |
| **Especificaciones de Skills** | `.docx` (`markdown_to_branded_docx`) | Conversor integrado para publicar archivos `.md` como Google Docs nativos con estilo corporativo. |

---

## 4. Comandos CLI y Publicación Nativa en Google Drive
```bash
# 1) Generar todo el paquete corporativo con los design_tokens de la empresa
python skills/corporate_report_generator.py generate \
  --dataset "/ruta/dataset_estrategico.json" \
  --output-dir "/ruta/entregables_semestre" \
  --tokens "config/design_tokens.json"

# 2) Subir DOCX y XLSX convirtiéndolos a Google Docs y Google Sheets nativos
gdrive mutate upload "/ruta/DIR_MAN_Mapa-Stakeholders.docx" \
  --mime-type "application/vnd.google-apps.document" \
  --parent "FOLDER_ID_03_Estrategia_y_Stakeholders"

gdrive mutate upload "/ruta/DIR_REP_Matriz-Analitica.xlsx" \
  --mime-type "application/vnd.google-apps.spreadsheet" \
  --parent "FOLDER_ID_03_Estrategia_y_Stakeholders"

# 3) Actualizar entregables existentes sin perder el enlace ni permisos
gdrive mutate update "FILE_ID_DOC" "/ruta/DIR_MAN_Mapa-Stakeholders_actualizado.docx"
```

## 5. Conversión de Especificaciones `.md` a `.docx` Corporativo
```python
from pathlib import Path
from skills.corporate_report_generator import CorporateReportGenerator

gen = CorporateReportGenerator(tokens_path=Path("config/design_tokens.json"))
gen.markdown_to_branded_docx(
    md_path=Path("skills/skill_inteligencia_estrategica.md"),
    docx_path=Path("/tmp/skill_inteligencia.docx"),
    title="Especificación Skill — Inteligencia Estratégica",
    subtitle="Guía operativa reusable | Enterprise-OS Agent v2.1",
)
```
