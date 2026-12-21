-- ============================================================================
-- Enterprise-OS Agent v2.1 — Catálogo de Consultas SQL Directivas
-- Compatibles con SQLite 3.x (y equivalentes directos en PostgreSQL).
-- Parámetro opcional de filtro multiempresa: :empresa_id (NULL = todas)
-- ============================================================================

-- NAME: Q1_salud_financiera_actual
WITH flujo AS (
    SELECT
        empresa_id,
        SUM(CASE WHEN tipo = 'Ingreso' THEN monto ELSE 0.0 END) AS total_ingresos,
        SUM(CASE WHEN tipo = 'Salida' THEN monto ELSE 0.0 END) AS total_salidas,
        SUM(CASE
            WHEN tipo = 'Salida' AND categoria <> 'Capital'
                 AND fecha >= date('now', '-90 days')
            THEN monto ELSE 0.0
        END) / 3.0 AS burn_rate_mensual,
        SUM(CASE WHEN estado_conciliacion <> 'Conciliado' THEN 1 ELSE 0 END) AS movs_pendientes_soporte,
        SUM(CASE WHEN estado_conciliacion = 'Conciliado' THEN 1 ELSE 0 END) AS movs_conciliados
    FROM movimientos_contables
    GROUP BY empresa_id
)
SELECT
    e.empresa_id,
    e.razon_social,
    e.moneda,
    ROUND(COALESCE(f.total_ingresos, 0.0), 2) AS total_ingresos,
    ROUND(COALESCE(f.total_salidas, 0.0), 2) AS total_salidas,
    ROUND(COALESCE(f.total_ingresos, 0.0) - COALESCE(f.total_salidas, 0.0), 2) AS caja_disponible,
    ROUND(COALESCE(f.burn_rate_mensual, 0.0), 2) AS burn_rate_mensual,
    CASE
        WHEN COALESCE(f.burn_rate_mensual, 0.0) > 0
        THEN ROUND((COALESCE(f.total_ingresos, 0.0) - COALESCE(f.total_salidas, 0.0)) / f.burn_rate_mensual, 2)
        WHEN (COALESCE(f.total_ingresos, 0.0) - COALESCE(f.total_salidas, 0.0)) > 0
        THEN 12.0
        ELSE 0.0
    END AS runway_meses,
    COALESCE(f.movs_conciliados, 0) AS movs_conciliados,
    COALESCE(f.movs_pendientes_soporte, 0) AS movs_pendientes_soporte,
    CASE
        WHEN (COALESCE(f.total_ingresos, 0.0) - COALESCE(f.total_salidas, 0.0)) <= 0 THEN 'ROJO'
        WHEN COALESCE(f.burn_rate_mensual, 0.0) > 0
             AND (COALESCE(f.total_ingresos, 0.0) - COALESCE(f.total_salidas, 0.0)) / f.burn_rate_mensual < 3.0 THEN 'ROJO'
        WHEN COALESCE(f.burn_rate_mensual, 0.0) > 0
             AND (COALESCE(f.total_ingresos, 0.0) - COALESCE(f.total_salidas, 0.0)) / f.burn_rate_mensual < 6.0 THEN 'AMBAR'
        ELSE 'VERDE'
    END AS semaforo_liquidez
FROM empresas e
LEFT JOIN flujo f ON f.empresa_id = e.empresa_id
WHERE (:empresa_id IS NULL OR e.empresa_id = :empresa_id)
ORDER BY e.razon_social;

-- NAME: Q2_proyeccion_crecimiento_clientes
WITH ventas_cliente AS (
    SELECT
        m.empresa_id,
        COALESCE(s.nombre_grupo, m.tercero_nombre) AS cliente,
        SUM(m.monto) AS facturacion_12m
    FROM movimientos_contables m
    LEFT JOIN stakeholders s ON s.stakeholder_id = m.stakeholder_id
    WHERE m.tipo = 'Ingreso'
      AND m.categoria <> 'Capital'
      AND m.fecha >= date('now', '-365 days')
    GROUP BY m.empresa_id, COALESCE(s.nombre_grupo, m.tercero_nombre)
),
totales_venta AS (
    SELECT
        empresa_id,
        SUM(facturacion_12m) AS ingresos_operativos_12m,
        MAX(facturacion_12m) AS max_cliente_12m
    FROM ventas_cliente
    GROUP BY empresa_id
),
proyeccion_clientes AS (
    SELECT
        s.empresa_id,
        SUM(CASE WHEN c.estado_conexion = 'Activo' THEN 1 ELSE 0 END) AS clientes_activos,
        SUM(CASE WHEN c.estado_conexion IN ('Prospecto','Propuesta') THEN 1 ELSE 0 END) AS clientes_en_pipeline,
        SUM(CASE
            WHEN c.estado_conexion = 'Activo'
                THEN (c.mrr_actual * 12.0) * (c.tasa_retencion_pct / 100.0)
            WHEN c.estado_conexion IN ('Prospecto','Propuesta')
                THEN c.ticket_anual_est * (c.prob_conversion_pct / 100.0)
            ELSE 0.0
        END) AS ingreso_proyectado_12m,
        AVG(CASE WHEN c.estado_conexion = 'Activo' THEN c.tasa_retencion_pct ELSE NULL END) AS retencion_promedio_pct,
        MAX(c.dias_mora_cartera) AS max_mora_dias
    FROM stakeholders s
    JOIN stakeholder_clientes c ON c.stakeholder_id = s.stakeholder_id
    GROUP BY s.empresa_id
)
SELECT
    e.empresa_id,
    e.razon_social,
    e.moneda,
    COALESCE(p.clientes_activos, 0) AS clientes_activos,
    COALESCE(p.clientes_en_pipeline, 0) AS clientes_en_pipeline,
    ROUND(COALESCE(t.ingresos_operativos_12m, 0.0), 2) AS ingresos_operativos_12m,
    ROUND(COALESCE(p.ingreso_proyectado_12m, 0.0), 2) AS ingreso_proyectado_12m,
    ROUND(
        CASE WHEN COALESCE(t.ingresos_operativos_12m, 0.0) > 0
             THEN (t.max_cliente_12m / t.ingresos_operativos_12m) * 100.0
             ELSE 0.0
        END, 2
    ) AS concentracion_mayor_cliente_pct,
    ROUND(COALESCE(p.retencion_promedio_pct, 0.0), 1) AS retencion_promedio_pct,
    COALESCE(p.max_mora_dias, 0) AS max_mora_dias,
    CASE
        WHEN COALESCE(t.ingresos_operativos_12m, 0.0) > 0
             AND (t.max_cliente_12m / t.ingresos_operativos_12m) * 100.0 > 35.0
        THEN 'ALERTA: DIVERSIFICAR (>35%)'
        WHEN COALESCE(p.clientes_activos, 0) = 0 AND COALESCE(p.clientes_en_pipeline, 0) > 0
        THEN 'PRE-OPERATIVO: CONVERTIR PIPELINE'
        ELSE 'SALUDABLE'
    END AS estado_concentracion
FROM empresas e
LEFT JOIN totales_venta t ON t.empresa_id = e.empresa_id
LEFT JOIN proyeccion_clientes p ON p.empresa_id = e.empresa_id
WHERE (:empresa_id IS NULL OR e.empresa_id = :empresa_id)
ORDER BY e.razon_social;

-- NAME: Q3_stakeholders_multipanel_y_poderes
SELECT
    e.razon_social,
    s.stk_codigo,
    s.nombre_grupo,
    s.tipo_entidad,
    s.tipo_poder,
    s.poder_base,
    s.interes_base,
    GROUP_CONCAT(sp.cuadrante, ' + ') AS cuadrantes_2x2,
    COUNT(sp.panel_id) AS total_paneles,
    CASE WHEN COUNT(sp.panel_id) > 1 THEN 'Sí' ELSE 'No' END AS es_multipanel,
    s.capa_whatsapp,
    s.correo_funcional,
    COALESCE(r.codigo_rol, 'SIN_ROL') AS rol_agente_responsable
FROM stakeholders s
JOIN empresas e ON e.empresa_id = s.empresa_id
LEFT JOIN stakeholder_paneles_2x2 sp ON sp.stakeholder_id = s.stakeholder_id
LEFT JOIN actores a ON a.actor_id = s.responsable_actor_id
LEFT JOIN roles_agente r ON r.rol_id = a.rol_id
WHERE (:empresa_id IS NULL OR s.empresa_id = :empresa_id)
GROUP BY s.stakeholder_id
ORDER BY s.stk_codigo;

-- NAME: Q4_roles_agente_y_auditoria_hitl
SELECT
    r.codigo_rol,
    r.nombre_rol,
    r.nivel_autonomia,
    r.dominios_permitidos_json,
    r.puede_conciliar,
    r.puede_aprobar_chg,
    COUNT(DISTINCT a.actor_id) AS actores_asignados,
    COUNT(DISTINCT CASE WHEN au.impacto = 'Bajo' THEN au.auditoria_id END) AS acciones_bajo_impacto,
    COUNT(DISTINCT CASE WHEN au.impacto = 'Alto' THEN au.auditoria_id END) AS acciones_alto_impacto_hitl
FROM roles_agente r
LEFT JOIN actores a ON a.rol_id = r.rol_id
    AND (:empresa_id IS NULL OR a.empresa_id = :empresa_id)
LEFT JOIN auditoria_acciones_agente au ON au.actor_id = a.actor_id
    AND (:empresa_id IS NULL OR au.empresa_id = :empresa_id)
GROUP BY r.rol_id
ORDER BY r.codigo_rol;

-- NAME: Q5_ataque_rapido_sostenibilidad_sustentabilidad_100
WITH calc AS (
    SELECT
        e.empresa_id,
        e.razon_social,
        k.fecha_corte,
        k.pilar,
        k.codigo_kpi,
        k.nombre,
        k.formula_medicion,
        k.valor_actual,
        k.meta_100,
        k.unidad,
        k.esfuerzo_dias,
        k.accion_rapida,
        CASE
            WHEN k.es_inverso = 1 THEN
                CASE
                    WHEN k.valor_actual <= k.meta_100 THEN 100.0
                    ELSE ROUND((k.meta_100 / NULLIF(k.valor_actual, 0.0)) * 100.0, 1)
                END
            ELSE
                CASE
                    WHEN k.meta_100 <= 0 THEN 100.0
                    ELSE ROUND(MIN(100.0, (k.valor_actual / k.meta_100) * 100.0), 1)
                END
        END AS cumplimiento_pct
    FROM indicadores_kpi k
    JOIN empresas e ON e.empresa_id = k.empresa_id
    WHERE k.pilar IN ('Sustentabilidad', 'Sostenibilidad_ESG')
      AND k.fecha_corte = (
          SELECT MAX(k2.fecha_corte)
          FROM indicadores_kpi k2
          WHERE k2.empresa_id = k.empresa_id
      )
      AND (:empresa_id IS NULL OR k.empresa_id = :empresa_id)
)
SELECT
    razon_social,
    fecha_corte,
    pilar,
    codigo_kpi,
    nombre,
    formula_medicion,
    valor_actual,
    meta_100,
    unidad,
    cumplimiento_pct,
    ROUND(100.0 - cumplimiento_pct, 1) AS brecha_al_100_pct,
    esfuerzo_dias,
    ROUND((100.0 - cumplimiento_pct) / MAX(esfuerzo_dias, 1), 2) AS puntaje_ataque_rapido,
    accion_rapida
FROM calc
ORDER BY puntaje_ataque_rapido DESC, brecha_al_100_pct DESC;

-- NAME: Q6_resumen_ejecutivo_por_pilar
WITH calc AS (
    SELECT
        e.empresa_id,
        e.razon_social,
        k.pilar,
        CASE
            WHEN k.es_inverso = 1 THEN
                CASE
                    WHEN k.valor_actual <= k.meta_100 THEN 100.0
                    ELSE (k.meta_100 / NULLIF(k.valor_actual, 0.0)) * 100.0
                END
            ELSE
                CASE
                    WHEN k.meta_100 <= 0 THEN 100.0
                    ELSE MIN(100.0, (k.valor_actual / k.meta_100) * 100.0)
                END
        END AS cumplimiento_pct
    FROM indicadores_kpi k
    JOIN empresas e ON e.empresa_id = k.empresa_id
    WHERE k.fecha_corte = (
        SELECT MAX(k2.fecha_corte)
        FROM indicadores_kpi k2
        WHERE k2.empresa_id = k.empresa_id
    )
      AND (:empresa_id IS NULL OR k.empresa_id = :empresa_id)
)
SELECT
    razon_social,
    pilar,
    COUNT(*) AS total_kpis,
    ROUND(AVG(cumplimiento_pct), 1) AS cumplimiento_promedio_pct,
    ROUND(100.0 - AVG(cumplimiento_pct), 1) AS brecha_global_100_pct,
    CASE
        WHEN AVG(cumplimiento_pct) >= 85.0 THEN 'VERDE'
        WHEN AVG(cumplimiento_pct) >= 70.0 THEN 'AMBAR'
        ELSE 'ROJO'
    END AS semaforo_pilar
FROM calc
GROUP BY empresa_id, razon_social, pilar
ORDER BY cumplimiento_promedio_pct ASC;
