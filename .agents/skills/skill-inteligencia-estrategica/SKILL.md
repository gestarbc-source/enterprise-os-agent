---
name: skill-inteligencia-estrategica
description: Descubre, audita y actualiza Stakeholders (con soporte Multi-Panel 2x2), Problemas (Marco Lógico, PESTEL, DOFA) y Soluciones estratégicas para cualquier empresa o semestre en Enterprise-OS Agent.
---

# Skill: Inteligencia Estratégica y Stakeholders Multi-Panel

Ejecuta el flujo estandarizado para **cualquier nueva empresa o corte semestral**:

1. **Solicitar 5 datos de onboarding** antes de investigar:
   - Nombre de la empresa / proyecto
   - Objetivo de la aplicación / informe
   - Descripción, alcance y nicho (`servicios`, `comercio`, `manufactura_agro`, `tecnologia_saas`, `salud_educacion`)
   - Contexto geográfico, sectorial y regulatorio
   - Población o mercado objetivo
2. **Recolección en 6 Paneles** (compatible con IAs gratuitas o `.xlsx`/`.html`/`.docx`):
   - Panel 1: Stakeholders (Matriz de Involucrados)
   - Panel 2: Matriz Poder vs. Interés (2x2) — **Regla Multi-Panel habilitada por defecto**: un mismo stakeholder **SÍ puede figurar en múltiples cuadrantes** cuando agrupa subsegmentos heterogéneos o roles duales (usar `"cuadrantes": [...]` en `extra_stakeholders` o incluirlo en los cuadrantes correspondientes del Excel). Usar `--single-quadrant` solo si la empresa exige relación 1 a 1.
   - Panel 3: Marco Lógico (Árbol de Problemas con 5 Porqués + Árbol de Objetivos)
   - Panel 4: PESTEL con estrategias de afrontamiento
   - Panel 5: DOFA / SWOT con estrategias `FO/DO/FA/DA`
   - Panel 6: Matriz ponderada de Alternativas Estratégicas
3. **Preparar contexto semestral** copiando `config/templates/contexto_estrategico_plantilla.json` (nunca subir datos reales al repo público).
4. **Ejecutar automatización**:
   ```bash
   python src/enterprise_agent.py analyze-strategy \
     --source "/ruta/investigacion.zip" \
     --context-json "/ruta/contexto_empresa.json" \
     --previous-json "/ruta/corte_anterior.json" \
     --output-dir "/ruta/entregables_semestre"
   ```
   Agregar `--anonymize` para generar plantillas agnósticas hacia `00_PLANTILLA_BASE_Enterprise_OS`.
5. **Revisar la guía completa** en [skills/skill_inteligencia_estrategica.md](../../../skills/skill_inteligencia_estrategica.md).
