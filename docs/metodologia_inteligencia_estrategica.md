# Metodología de Inteligencia Estratégica y Generación de Informes Corporativos

**Skills asociadas:** `skill_inteligencia_estrategica` ([strategic_intelligence.py](../skills/strategic_intelligence.py)) y `skill_generador_informes_corporativos` ([corporate_report_generator.py](../skills/corporate_report_generator.py))

## 1. Arquitectura de Descubrimiento Automatizado
El motor transforma carpetas o archivos `.zip` con investigaciones heterogéneas (`.xlsx`, `.docx`, `.html`, `.json`, `.yaml`) más un contexto operativo semestral opcional en un modelo único auditable:

1. **Ingesta con Trazabilidad SHA-256:** Cada fuente procesada queda indexada con tamaño y huella SHA-256 (ignorando temporales `~$`).
2. **Descubrimiento y Auditoría de Stakeholders (`STK-01..STK-NN`):**
   - Extrae grupos de interés desde hojas de involucrados y matrices Poder vs. Interés.
   - Fusiona actores institucionales del ciclo operativo (`extra_stakeholders`).
   - Audita automáticamente inconsistencias 2x2: resuelve grupos duplicados en dos cuadrantes y clasifica actores huérfanos mediante puntuación determinista `Poder (1-5)` × `Interés (1-5)`.
   - Asigna canal **WhatsApp en 3 Capas** (`Capa 1 Interna`, `Capa 2 Grupo Individual Aislado`, `Capa 3 Canal Público`) y correo funcional responsable (`admin@`, `infra@`, `dev@`, `facturacion@`, `soporte@`).
3. **Grafo de Problemas (`PRB-01..PRB-NN`):**
   - Integra el Árbol de Problemas (*Marco Lógico* + cadenas *5 Porqués*), debilidades/amenazas *DOFA*, factores *PESTEL* y brechas operativas vigentes.
   - Asigna severidad (`ROJO`/`AMBAR`), enruta al dominio oficial (`00`..`09`) y enlaza los `STK-ID` afectados.
4. **Síntesis de Soluciones (`SOL-01..SOL-NN`) y Conciliación:**
   - Extrae Árbol de Objetivos, estrategias cruzadas `FO/DO/FA/DA`, estrategias de afrontamiento PESTEL y tabla ponderada de Alternativas.
   - Detecta tensiones entre puntaje máximo y narrativa por fases, generando una conciliación ejecutiva y un backlog con cadena de relevo (`Ejecutor_ID` → `Revisor_QA_ID` → `Entregar_A_ID`).
5. **Comparación Semestral (`--previous-json`) y Promoción Anonimizada (`--anonymize`):**
   - Compara automáticamente nuevos stakeholders, cambios de cuadrante, nuevos problemas y soluciones frente al corte previo, y permite anonimizar cualquier salida hacia `[Nombre_Empresa]` para actualizar `00_PLANTILLA_BASE_Enterprise_OS`.

## 2. Flujo de Ejecución
```bash
python src/enterprise_agent.py analyze-strategy \
  --source ruta/investigacion.zip \
  --context-json ruta/contexto_semestral.json \
  --output-dir ruta/entregables_semestre
```
