# Metodología de Inteligencia Estratégica y Generación de Informes Corporativos

**Skills asociadas:** `skill_inteligencia_estrategica` v1.1.0 ([strategic_intelligence.py](../skills/strategic_intelligence.py)) y `skill_generador_informes_corporativos` v1.1.0 ([corporate_report_generator.py](../skills/corporate_report_generator.py))  
**Plantilla reutilizable:** [contexto_estrategico_plantilla.json](../config/templates/contexto_estrategico_plantilla.json)

## 1. Arquitectura de Descubrimiento Automatizado
El motor transforma carpetas o archivos `.zip` con investigaciones heterogéneas (`.xlsx`, `.docx`, `.html`, `.json`, `.yaml`) más un contexto operativo semestral opcional en un modelo único auditable:

1. **Ingesta con Trazabilidad SHA-256:** Cada fuente procesada queda indexada con tamaño y huella SHA-256 (ignorando temporales `~$`).
2. **Descubrimiento y Auditoría Multi-Panel 2x2 de Stakeholders (`STK-01..STK-NN`):**
   - Extrae grupos de interés desde hojas de involucrados y matrices Poder vs. Interés.
   - Fusiona actores institucionales del ciclo operativo (`extra_stakeholders`, aceptando tanto `"cuadrante"` como la lista `"cuadrantes"` + `"nota_multipanel"`).
   - **Regla Multi-Panel 2x2 (activa por defecto):** Un mismo stakeholder **sí puede ubicarse en distintos paneles** de la Matriz Poder vs. Interés cuando agrupa subsegmentos heterogéneos o roles duales. El motor reporta `total_stakeholders` únicos y `total_asignaciones_panel` totales, etiqueta `[Multi-Panel]` y registra `auditoria_matriz.actores_multipanel`. El flag `--single-quadrant` queda disponible opcionalmente si una empresa exige asignación 1 a 1.
   - Clasifica actores huérfanos mediante puntuación determinista `Poder (1-5)` × `Interés (1-5)`.
   - Asigna canal **WhatsApp en 3 Capas** (`Capa 1 Interna`, `Capa 2 Grupo Individual Aislado`, `Capa 3 Canal Público`) y correo funcional responsable (`admin@`, `infra@`, `dev@`, `facturacion@`, `soporte@`).
3. **Grafo de Problemas (`PRB-01..PRB-NN`):**
   - Integra el Árbol de Problemas (*Marco Lógico* + cadenas *5 Porqués*), debilidades/amenazas *DOFA*, factores *PESTEL* y brechas operativas vigentes.
   - Asigna severidad (`ROJO`/`AMBAR`), enruta al dominio oficial (`00`..`09`) y enlaza los `STK-ID` afectados.
4. **Síntesis de Soluciones (`SOL-01..SOL-NN`) y Conciliación:**
   - Extrae Árbol de Objetivos, estrategias cruzadas `FO/DO/FA/DA`, estrategias de afrontamiento PESTEL y tabla ponderada de Alternativas.
   - Detecta tensiones entre puntaje máximo y narrativa por fases, generando una conciliación ejecutiva y un backlog con cadena de relevo (`Ejecutor_ID` → `Revisor_QA_ID` → `Entregar_A_ID`).
5. **Comparación Semestral (`--previous-json`) y Promoción Anonimizada (`--anonymize`):**
   - Compara automáticamente nuevos stakeholders, cambios en la lista de paneles 2x2, nuevos problemas y soluciones frente al corte previo, y permite anonimizar cualquier salida hacia `[Nombre_Empresa]` para actualizar `00_PLANTILLA_BASE_Enterprise_OS`.

## 2. Flujo de Ejecución para Cualquier Empresa
```bash
python src/enterprise_agent.py analyze-strategy \
  --source ruta/investigacion.zip \
  --context-json config/templates/contexto_estrategico_plantilla.json \
  --output-dir ruta/entregables_semestre
```
