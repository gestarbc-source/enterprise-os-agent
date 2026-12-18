# Skill — Inteligencia Estratégica y Descubrimiento de Stakeholders (`skill_inteligencia_estrategica`)

**Código:** `skill_inteligencia_estrategica` | **Versión:** `1.0.0` | **Motor Python:** [strategic_intelligence.py](strategic_intelligence.py)

## 1. Propósito y Alcance
`skill_inteligencia_estrategica` automatiza la ingesta, auditoría, cruce y actualización periódica de investigaciones estratégicas de cualquier organización. A partir de un paquete de insumos (`.zip` o directorio con libros `.xlsx`, documentos `.docx`, informes `.html` y contexto operativo `.json`), extrae de forma determinista y auditable:

1. **Mapa Normalizado de Stakeholders** (`STK-01..STK-NN`) y **Matriz Poder vs. Interés (2x2)** depurada automáticamente (detectando actores duplicados en varios cuadrantes o huérfanos sin clasificar).
2. **Grafo de Problemas y Causas Raíz** (`PRB-01..PRB-NN`), combinando Marco Lógico (*Árbol de Problemas* y cadenas *5 Porqués*), debilidades/amenazas *DOFA*, factores críticos *PESTEL* y brechas percibidas por cada grupo de interés.
3. **Catálogo de Soluciones y Alternativas Estratégicas** (`SOL-01..SOL-NN`), cruzando *Árbol de Objetivos*, estrategias `FO/DO/FA/DA` y evaluación ponderada de alternativas (con detección y conciliación de discrepancias entre puntaje y narrativa por fases).
4. **Comparación Incremental entre Periodos (`diff_reports`)**: al recibir el JSON del corte anterior, calcula qué actores, cuadrantes, problemas o soluciones cambiaron respecto al semestre previo.

## 2. Flujo Operativo de 5 Fases
1. **Ingesta Multi-Formato y Huella SHA-256:** Lee archivos `.xlsx`, `.docx`, `.html` y `.json`/`.yaml` ignorando temporales (`~$*`), calculando el SHA-256 de cada fuente para garantizar trazabilidad documental.
2. **Descubrimiento y Auditoría 2x2 de Stakeholders:** Consolida la tabla maestra de involucrados, fusiona actores institucionales del contexto operativo (`extra_stakeholders`), calcula puntaje `Poder (1-5)` e `Interés (1-5)` y asigna cada actor a un único cuadrante canónico (`Promotores`, `Latentes`, `Defensores`, `Indiferentes`), asignando canal de **WhatsApp (3 Capas)** y **correo funcional** responsable (`admin@`, `infra@`, `dev@`, `facturacion@`, `soporte@`).
3. **Diagnóstico de Problemas y Mapeo a Dominios Enterprise-OS:** Clasifica cada problema por severidad (`ROJO`/`AMBAR`), lo enruta al dominio oficial (`00`..`09`) y lo enlaza con los `STK-ID` afectados.
4. **Síntesis de Soluciones y Backlog Relevo:** Vincula soluciones con los `PRB-ID` que resuelven y genera filas accionables listas para `Registro_Proyectos_y_Tareas` (incluyendo cadena de relevo `Ejecutor_ID` → `Revisor_QA_ID` → `Entregar_A_ID` + `Accion_IA_Post_Entrega`).
5. **Salida JSON Estructurada y Anonimización Opcional (`--anonymize`):** Persiste el dataset estándar versionado para alimentar el generador de informes corporativos y, cuando se marca para promoción hacia `00_PLANTILLA_BASE_Enterprise_OS`, reemplaza datos propios por placeholders (`[Nombre_Empresa]`, `[Dominio]`, `[NIT]`, etc.).

## 3. Uso por CLI
```bash
python skills/strategic_intelligence.py analyze \
  --source "/ruta/investigacion.zip" \
  --context-json "/ruta/contexto_semestral.json" \
  --output "/ruta/salida/dataset_estrategico.json"

# Con comparación respecto al informe anterior y anonimización para plantilla:
python skills/strategic_intelligence.py analyze \
  --source "/ruta/investigacion.zip" \
  --previous-json "/ruta/corte_anterior.json" \
  --anonymize \
  --output "/ruta/salida/dataset_plantilla.json"
```
