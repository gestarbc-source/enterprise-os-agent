# Skill — Inteligencia Estratégica, Stakeholders Multi-Panel e Informe Semestral (`skill_inteligencia_estrategica`)

**Código:** `skill_inteligencia_estrategica` | **Versión:** `1.1.0` | **Motor Python:** [strategic_intelligence.py](strategic_intelligence.py) | **Plantilla Contexto:** [contexto_estrategico_plantilla.json](../config/templates/contexto_estrategico_plantilla.json)

## 1. Propósito y Alcance Multisectorial
Esta skill estandariza el proceso completo para **investigar, recolectar, auditar, comparar y redactar el Informe General / Semestral y el Mapa de Stakeholders** de **cualquier empresa o proyecto**, combinando investigación estructurada (asistida con herramientas gratuitas de IA como Perplexity, Google Search/Gemini, ChatGPT o libros `.xlsx`/`.html`) con el motor determinista de **Enterprise-OS Agent**.

Qué automatiza para cada nueva empresa:
1. **Ingesta multi-formato con trazabilidad SHA-256** (`.zip` o carpeta con `.xlsx`, `.docx`, `.html`, `.json`, `.yaml`, ignorando temporales `~$`).
2. **Descubrimiento normalizado de Stakeholders** (`STK-01..STK-NN`) y **Matriz Poder vs. Interés (2x2) con soporte Multi-Panel por defecto**: un mismo stakeholder **SÍ puede pertenecer a múltiples cuadrantes** cuando agrupa subsegmentos con distinto nivel de poder/interés o cumple roles duales.
3. **Grafo de Problemas (`PRB-01..PRB-NN`)**: Árbol de Problemas (*Marco Lógico* + *5 Porqués*), Debilidades/Amenazas *DOFA*, factores críticos *PESTEL* y brechas operativas actuales.
4. **Portafolio de Soluciones (`SOL-01..SOL-NN`) y Backlog de Relevos**: Árbol de Objetivos, estrategias `FO/DO/FA/DA`, evaluación ponderada de alternativas y tareas listas para `Registro_Proyectos_y_Tareas` (`Ejecutor_ID` → `Revisor_QA_ID` → `Entregar_A_ID`).
5. **Comparación Incremental (`--previous-json`)**: detecta automáticamente nuevos stakeholders, cambios en los paneles 2x2 asignados, nuevos problemas y nuevas soluciones frente al semestre anterior.
6. **Anonimización para Plantilla Maestra (`--anonymize`)**: sustituye datos reales por placeholders (`[Nombre_Empresa]`, `[Dominio]`, `[NIT]`, etc.) para promover mejoras a `00_PLANTILLA_BASE_Enterprise_OS`.

---

## 2. Cuestionario de Onboarding Estratégico (Obligatorio para Nueva Empresa)
Antes de lanzar la investigación para otra empresa, solicita y confirma estas **5 definiciones**:

| # | Campo requerido | Descripción / Ejemplo genérico |
| :--- | :--- | :--- |
| 1 | **Nombre de la Empresa / Proyecto** | Razón social o nombre comercial (`[Nombre_Empresa]`). |
| 2 | **Objetivo de la Aplicación / Informe** | Qué decisión ejecutiva busca soportar (ej. expansión, formalización, producto MVP, renovación semestral). |
| 3 | **Descripción, Alcance y Nicho** | Qué hace la organización y cuál blueprint aplica (`servicios`, `comercio`, `manufactura_agro`, `tecnologia_saas`, `salud_educacion`). |
| 4 | **Contexto Geográfico, Sectorial y Regulatorio** | País/ciudad (por defecto Colombia), normas clave, autoridades competentes y moneda. |
| 5 | **Población o Mercado Objetivo** | Segmentos de clientes B2B/B2C, tamaño de empresa, beneficiarios finales y aliados críticos. |

---

## 3. Regla Oficial: Stakeholders Multi-Panel en Matriz Poder vs. Interés (2x2)
> **Política Enterprise-OS v1.1+:** Un stakeholder **SÍ puede aparecer en distintos paneles (cuadrantes) de la Matriz 2x2 simultáneamente** cuando el actor agrupa subsegmentos heterogéneos o ejerce roles duales según el tipo de contrato, tamaño o fase del proyecto.

Ejemplos típicos de uso legítimo Multi-Panel:
- **Clientes PYME (`Promotores` + `Defensores`):** cuentas con contratos recurrentes de alto ticket actúan como *Promotores*; clientes ocasionales/microempresa con bajo poder individual pero alto interés actúan como *Defensores*.
- **Gremios y Asociaciones (`Latentes` + `Indiferentes`):** en licitaciones, comités sectoriales o regulación actúan como *Latentes*; en la operación diaria rutinaria se comportan como *Indiferentes*.
- **Aliados / Socios Tecnológicos (`Promotores` + `Latentes`):** activos durante implementación (*Promotores*) y pasivos tras estabilización (*Latentes*).

**Comportamiento del motor Python:**
- **Por defecto (`allow_multi_quadrant=True`):** conserva **todos** los cuadrantes donde aparece el actor (en el `.xlsx` de la Matriz 2x2 o en `"cuadrantes": [...]` dentro de `extra_stakeholders`), los incluye en cada panel correspondiente, calcula `total_asignaciones_panel` aparte de `total_stakeholders` únicos, los etiqueta con `[Multi-Panel]` y registra la nota de gestión diferenciada en `auditoria_matriz.actores_multipanel`.
- **Opcional (`--single-quadrant`):** si una empresa solicita estrictamente una asignación 1 a 1, consolida cada actor en un único cuadrante por puntaje y deja rastro en `auditoria_matriz.duplicados_resueltos`.

---

## 4. Prompt Maestro de Recolección (6 Paneles — Compatible con IAs Gratuitas)
Usa este prompt en Perplexity, Gemini, ChatGPT o cualquier investigador para generar los insumos antes de correr el script Python:

```text
# ROL Y PERFIL PROFESIONAL
Actúa como un Senior Project Manager y Consultor Estratégico certificado en PMI (PMBOK 7ma Edición),
marcos ágiles (Scrum, Kanban) y tradicionales (Waterfall). Estilo analítico, específico y orientado a
decisiones ejecutivas.

# DATOS DEL PROYECTO
- Nombre del Proyecto / Empresa: [Completar]
- Objetivo de la Aplicación: [Completar]
- Descripción y Alcance General: [Completar]
- Contexto Geográfico / Sectorial: [Completar]
- Población o Mercado Objetivo: [Completar]

# ESTRUCTURA DE SALIDA OBLIGATORIA (6 PANELES)
1. PANEL 1 — Análisis de Stakeholders (Matriz de Involucrados):
   Tabla con columnas: Grupo (Stakeholder) | Intereses Clave | Problemas Percibidos |
   Mandatos / Recursos | Estrategia de Participación | Estrategia de Gestión | Personas o Instituciones.
   Cubrir beneficiarios, clientes por tamaño, equipo interno, reguladores, banca, proveedores,
   competencia, gremios, academia y comunidad digital.
2. PANEL 2 — Matriz Poder vs. Interés (2x2 — Multi-Panel Permitido):
   Clasificar en Promotores (Alto/Alto - Gestionar de cerca), Latentes (Alto/Bajo - Mantener satisfechos),
   Defensores (Bajo/Alto - Mantener informados) e Indiferentes (Bajo/Bajo - Monitorear).
   Un mismo grupo PUEDE aparecer en 2+ paneles si tiene subsegmentos o roles duales; cuando ocurra,
   justificar brevemente el criterio de gestión diferenciada en cada panel.
3. PANEL 3 — Diagnóstico y Objetivos (Marco Lógico):
   Árbol de Problemas (Tronco + Raíces con 5 Porqués Directas/Indirectas + Efectos Directos/Indirectos)
   y Árbol de Objetivos (Objetivo General + Medios + Fines) con estricta coherencia vertical.
4. PANEL 4 — Matriz PESTEL (Macroentorno):
   Político, Económico, Social, Tecnológico, Ecológico/Ambiental y Legal, indicando Impacto,
   Tendencia y Estrategia de Afrontamiento por factor.
5. PANEL 5 — Matriz DOFA / SWOT Estratégica:
   Fortalezas, Debilidades, Oportunidades, Amenazas y estrategias cruzadas FO / DO / FA / DA.
6. PANEL 6 — Matriz de Evaluación de Alternativas Estratégicas:
   Evaluar 3 a 5 alternativas (Costo 1=Alto..5=Bajo, Impacto 1-5, Sostenibilidad 1-5,
   Viabilidad Técnica 1-5, Aceptación Social 1-5, TOTAL) y justificar la selección óptima.
```

Organiza las tablas exportadas en `.xlsx` (`STAKEHOLDERS.xlsx`, `Matriz Poder vs. Interés.xlsx`, `MARCO_LOGICO.xlsx`, `PESTEL.xlsx`, `DOFA.xlsx`, `ALTERNATIVAS_ESTRATEGICAS.xlsx`) dentro de una carpeta o `.zip`, y copia `config/templates/contexto_estrategico_plantilla.json` con los datos del corte.

---

## 5. Flujo Operativo del Motor (5 Fases)
1. **Ingesta y huella SHA-256:** Lee `.xlsx`, `.docx`, `.html`, `.json`/`.yaml` y `.txt`/`.md`, guardando tamaño y SHA-256 de cada insumo.
2. **Descubrimiento y Auditoría Multi-Panel 2x2:** Fusiona actores de Excel con `extra_stakeholders` (soporta `"cuadrante": "..."` o `"cuadrantes": ["...", "..."]` + `"nota_multipanel"`), detecta huérfanos sin cuadrante, asigna capa de **WhatsApp (3 Capas)** y **correo funcional** (`admin@`, `infra@`, `dev@`, `facturacion@`, `soporte@`).
3. **Extracción de Problemas (`PRB-*`):** Clasifica severidad (`ROJO`/`AMBAR`), enruta al dominio oficial (`00`..`09`) y enlaza `STK-ID` afectados.
4. **Síntesis de Soluciones (`SOL-*`) y Backlog:** Vincula soluciones con `PRB-ID` y genera tareas con relevo `Ejecutor_ID` → `Revisor_QA_ID` → `Entregar_A_ID` + `Accion_IA_Post_Entrega`.
5. **Salida JSON, Diff y Anonimización:** Persiste el dataset estándar para alimentar `skill_generador_informes_corporativos` y futuras comparaciones semestrales.

---

## 6. Comandos CLI (Para Replicar en Otras Empresas)
```bash
# 1) Nueva empresa (ejecuta descubrimiento Multi-Panel + genera todos los entregables corporativos)
python src/enterprise_agent.py analyze-strategy \
  --source "/ruta/investigacion_empresa.zip" \
  --context-json "/ruta/contexto_empresa.json" \
  --output-dir "/ruta/entregables_2027_I"

# 2) Corte semestral incremental (compara cambios de stakeholders, paneles 2x2, problemas y soluciones)
python skills/strategic_intelligence.py analyze \
  --source "/ruta/investigacion_2027_I.zip" \
  --context-json "/ruta/contexto_2027_I.json" \
  --previous-json "/ruta/DIR_REP_Dataset-Inteligencia-Estrategica-2026-II.json" \
  --output "/ruta/dataset_2027_I.json"

# 3) Promoción anonimizada hacia 00_PLANTILLA_BASE_Enterprise_OS
python src/enterprise_agent.py analyze-strategy \
  --source "/ruta/investigacion_empresa.zip" \
  --context-json "/ruta/contexto_empresa.json" \
  --anonymize \
  --output-dir "/ruta/plantilla_anonimizada"

# 4) Modo opcional de cuadrante único (solo si la empresa exige 1 actor = 1 panel)
python src/enterprise_agent.py analyze-strategy \
  --source "/ruta/investigacion_empresa.zip" \
  --single-quadrant \
  --output-dir "/ruta/entregables_cuadrante_unico"
```
