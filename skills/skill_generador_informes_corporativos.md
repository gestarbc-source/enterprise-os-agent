# Skill — Generador de Informes Corporativos con Manual de Marca (`skill_generador_informes_corporativos`)

**Código:** `skill_generador_informes_corporativos` | **Versión:** `1.0.0` | **Motor Python:** [corporate_report_generator.py](corporate_report_generator.py)

## 1. Propósito y Alcance
`skill_generador_informes_corporativos` materializa cualquier dataset estratégico producido por `skill_inteligencia_estrategica` en entregables corporativos ejecutivos gobernados estrictamente por la fuente única de estilo `config/design_tokens.json`.

## 2. Entregables Generados Automáticamente
1. **Mapa de Stakeholders (`.docx` + `.html`):**
   - Auditoría de depuración 2x2 (duplicados resueltos, huérfanos clasificados, actores institucionales).
   - Matriz Poder vs. Interés (Promotores, Latentes, Defensores, Indiferentes).
   - Tabla maestra `STK-01..STK-NN` con canal de WhatsApp 3 capas y correo funcional responsable.
   - Trazabilidad `Stakeholder ↔ Problema ↔ Solución`.
2. **Matriz Analítica Multi-Pestaña (`.xlsx`):**
   - 6 pestañas formateadas con paleta de marca: `01_Mapa_Stakeholders`, `02_Matriz_Poder_Interes`, `03_Arbol_Problemas_y_Causas`, `04_PESTEL_y_DOFA`, `05_Soluciones_y_Alternativas`, `06_Trazabilidad_y_Backlog`.
3. **Informe Semestral de Gestión e Inteligencia Estratégica (`.docx` + `.html` listo para PDF):**
   - Resumen ejecutivo, hitos legales/societarios, stakeholders, diagnóstico (Marco Lógico + PESTEL + DOFA), alternativas estratégicas, desempeño financiero/bancario, KPIs 6 dimensiones + historial `CHG`, plan de acción y trazabilidad SHA-256.
4. **Memoria Metodológica (`.docx` + `.md`):**
   - Documentación reproducible de cómo se construyó el análisis y cómo ejecutar futuras actualizaciones semestrales.

## 3. Uso por CLI
```bash
python skills/corporate_report_generator.py generate \
  --dataset "/ruta/dataset_estrategico.json" \
  --output-dir "/ruta/entregables" \
  --tokens "config/design_tokens.json"
```
