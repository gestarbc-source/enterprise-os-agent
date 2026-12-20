---
name: skill-generador-informes-corporativos
description: Compila datasets estratégicos JSON o especificaciones Markdown en entregables corporativos DOCX, XLSX (6 pestañas), HTML imprimible/PDF y MD gobernados por design_tokens.json y listos para Google Drive.
---

# Skill: Generador de Informes Corporativos con Manual de Marca

Usa esta skill para materializar cualquier investigación o informe semestral siguiendo la identidad visual de cada empresa (`config/design_tokens.json`):

1. **Ajustar marca por empresa:** editar o pasar `--tokens /ruta/design_tokens_empresa.json` (paleta HEX `primary`, `secondary`, `accent`, superficies, tipografías y semáforos KPI `VERDE`/`AMBAR`/`ROJO`).
2. **Generar paquete completo corporativo** (`DOCX` Mapa de Stakeholders Multi-Panel, `DOCX` Informe Semestral, `XLSX` Matriz Analítica de 6 pestañas, `HTML` Panel Ejecutivo imprimible/PDF, `DOCX`+`MD` Memoria Metodológica y `JSON` versionado):
   ```bash
   python skills/corporate_report_generator.py generate \
     --dataset "/ruta/dataset_estrategico.json" \
     --output-dir "/ruta/entregables_semestre" \
     --tokens "config/design_tokens.json"
   ```
3. **Convertir especificaciones Markdown a DOCX corporativo:** usar `CorporateReportGenerator.markdown_to_branded_docx(md_path, docx_path, title, subtitle)`.
4. **Publicar o actualizar en Google Drive:**
   - Subir nativo: `gdrive mutate upload archivo.docx --mime-type "application/vnd.google-apps.document" --parent FOLDER_ID` (o `spreadsheet` para `.xlsx`).
   - Actualizar conservando enlace: `gdrive mutate update FILE_ID archivo_actualizado.docx`.
5. **Revisar la guía completa** en [skills/skill_generador_informes_corporativos.md](../../../skills/skill_generador_informes_corporativos.md).
