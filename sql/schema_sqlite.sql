-- ============================================================================
-- Enterprise-OS Agent v2.1 — Esquema Relacional SQLite 3.x (Local / PC)
-- Multi-empresa | Roles de Agente (RBAC + HITL) | Stakeholders Multi-Panel 2x2
-- Contabilidad con Soporte Obligatorio | KPIs de Sustentabilidad y ESG (100%)
-- ============================================================================

PRAGMA foreign_keys = ON;

-- ----------------------------------------------------------------------------
-- 1. MULTIEMPRESA, ROLES DE AGENTE Y AUDITORÍA HITL
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS empresas (
    empresa_id          TEXT PRIMARY KEY,
    razon_social        TEXT NOT NULL,
    nit                 TEXT NOT NULL UNIQUE,
    nicho               TEXT NOT NULL CHECK (nicho IN (
                            'servicios','comercio','manufactura_agro','tecnologia_saas','salud_educacion'
                        )),
    moneda              TEXT NOT NULL DEFAULT 'COP',
    jurisdiccion        TEXT NOT NULL DEFAULT 'Colombia',
    fecha_constitucion  TEXT,
    activa              INTEGER NOT NULL DEFAULT 1 CHECK (activa IN (0, 1)),
    creado_en           TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS roles_agente (
    rol_id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo_rol              TEXT NOT NULL UNIQUE,
    nombre_rol              TEXT NOT NULL,
    nivel_autonomia         TEXT NOT NULL CHECK (nivel_autonomia IN (
                                'Solo_Lectura','Asistido_HITL','Autonomo_Bajo_Impacto','Aprobador_Humano'
                            )),
    dominios_permitidos_json TEXT NOT NULL,
    capas_whatsapp_json     TEXT NOT NULL,
    puede_conciliar         INTEGER NOT NULL DEFAULT 0 CHECK (puede_conciliar IN (0, 1)),
    puede_aprobar_chg       INTEGER NOT NULL DEFAULT 0 CHECK (puede_aprobar_chg IN (0, 1))
);

CREATE TABLE IF NOT EXISTS actores (
    actor_id            TEXT PRIMARY KEY,
    empresa_id          TEXT NOT NULL,
    tipo_actor          TEXT NOT NULL CHECK (tipo_actor IN ('Empleado','AgenteIA')),
    nombre              TEXT NOT NULL,
    correo_funcional    TEXT NOT NULL,
    rol_id              INTEGER NOT NULL,
    skills_activas_json TEXT NOT NULL DEFAULT '[]',
    carga_laboral_pct   REAL,
    activo              INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1)),
    FOREIGN KEY (empresa_id) REFERENCES empresas(empresa_id) ON DELETE CASCADE,
    FOREIGN KEY (rol_id) REFERENCES roles_agente(rol_id)
);

CREATE TABLE IF NOT EXISTS auditoria_acciones_agente (
    auditoria_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    empresa_id      TEXT NOT NULL,
    actor_id        TEXT NOT NULL,
    skill_ejecutada TEXT NOT NULL,
    tabla_objetivo  TEXT NOT NULL,
    registro_id     TEXT NOT NULL,
    impacto         TEXT NOT NULL CHECK (impacto IN ('Bajo','Alto')),
    aprobado_por    TEXT,
    detalle         TEXT NOT NULL DEFAULT '',
    creado_en       TEXT NOT NULL DEFAULT (datetime('now')),
    CONSTRAINT chk_hitl_alto_impacto CHECK (impacto = 'Bajo' OR aprobado_por IS NOT NULL),
    FOREIGN KEY (empresa_id) REFERENCES empresas(empresa_id) ON DELETE CASCADE,
    FOREIGN KEY (actor_id) REFERENCES actores(actor_id),
    FOREIGN KEY (aprobado_por) REFERENCES actores(actor_id)
);

-- ----------------------------------------------------------------------------
-- 2. STAKEHOLDERS (CLIENTES, INSTITUCIONES, PROVEEDORES) Y PODERES MULTI-PANEL
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS stakeholders (
    stakeholder_id       TEXT PRIMARY KEY,
    empresa_id           TEXT NOT NULL,
    stk_codigo           TEXT NOT NULL,
    nombre_grupo         TEXT NOT NULL,
    tipo_entidad         TEXT NOT NULL CHECK (tipo_entidad IN (
                             'Cliente','Institucion_Reguladora','Entidad_Financiera',
                             'Proveedor','Gremio_Aliado','Equipo_Interno','Academia','Competencia','Comunidad'
                         )),
    identificacion_fiscal TEXT,
    tipo_poder           TEXT NOT NULL CHECK (tipo_poder IN (
                             'Regulatorio_Sancionatorio','Contractual_Compra','Financiero_Capital',
                             'Tecnico_Operativo','Reputacional_Influencia'
                         )),
    poder_base           REAL NOT NULL CHECK (poder_base BETWEEN 1.0 AND 5.0),
    interes_base         REAL NOT NULL CHECK (interes_base BETWEEN 1.0 AND 5.0),
    intereses_clave      TEXT NOT NULL DEFAULT '',
    problemas_percibidos TEXT NOT NULL DEFAULT '',
    mandatos_recursos    TEXT NOT NULL DEFAULT '',
    capa_whatsapp        TEXT NOT NULL DEFAULT '',
    correo_funcional     TEXT NOT NULL DEFAULT '',
    habeas_data_vigente  INTEGER NOT NULL DEFAULT 1 CHECK (habeas_data_vigente IN (0, 1)),
    responsable_actor_id TEXT,
    UNIQUE (empresa_id, stk_codigo),
    FOREIGN KEY (empresa_id) REFERENCES empresas(empresa_id) ON DELETE CASCADE,
    FOREIGN KEY (responsable_actor_id) REFERENCES actores(actor_id)
);

-- Tabla puente N:M que permite un mismo stakeholder en MÚLTIPLES paneles 2x2
CREATE TABLE IF NOT EXISTS stakeholder_paneles_2x2 (
    panel_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    stakeholder_id      TEXT NOT NULL,
    cuadrante           TEXT NOT NULL CHECK (cuadrante IN ('Promotores','Latentes','Defensores','Indiferentes')),
    poder_en_panel      REAL NOT NULL CHECK (poder_en_panel BETWEEN 1.0 AND 5.0),
    interes_en_panel    REAL NOT NULL CHECK (interes_en_panel BETWEEN 1.0 AND 5.0),
    criterio_subsegmento TEXT NOT NULL DEFAULT '',
    estrategia_gestion  TEXT NOT NULL DEFAULT '',
    UNIQUE (stakeholder_id, cuadrante),
    FOREIGN KEY (stakeholder_id) REFERENCES stakeholders(stakeholder_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS stakeholder_clientes (
    stakeholder_id      TEXT PRIMARY KEY,
    segmento            TEXT NOT NULL,
    estado_conexion     TEXT NOT NULL CHECK (estado_conexion IN ('Prospecto','Propuesta','Activo','En_Riesgo','Churned')),
    mrr_actual          REAL NOT NULL DEFAULT 0.0,
    ticket_anual_est    REAL NOT NULL DEFAULT 0.0,
    prob_conversion_pct REAL NOT NULL DEFAULT 100.0 CHECK (prob_conversion_pct BETWEEN 0.0 AND 100.0),
    tasa_retencion_pct  REAL NOT NULL DEFAULT 100.0 CHECK (tasa_retencion_pct BETWEEN 0.0 AND 100.0),
    dias_mora_cartera   INTEGER NOT NULL DEFAULT 0 CHECK (dias_mora_cartera >= 0),
    grupo_whatsapp_id   TEXT,
    FOREIGN KEY (stakeholder_id) REFERENCES stakeholders(stakeholder_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS stakeholder_instituciones (
    stakeholder_id      TEXT PRIMARY KEY,
    jurisdiccion        TEXT NOT NULL,
    marco_normativo     TEXT NOT NULL,
    riesgo_sancion      TEXT NOT NULL CHECK (riesgo_sancion IN ('Bajo','Medio','Alto','Critico')),
    proxima_renovacion  TEXT,
    estado_cumplimiento TEXT NOT NULL CHECK (estado_cumplimiento IN ('Al_Dia','En_Tramite','Vencido')),
    FOREIGN KEY (stakeholder_id) REFERENCES stakeholders(stakeholder_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS stakeholder_proveedores (
    stakeholder_id      TEXT PRIMARY KEY,
    categoria_insumo    TEXT NOT NULL,
    es_critico          INTEGER NOT NULL DEFAULT 0 CHECK (es_critico IN (0, 1)),
    proveedor_plan_b    TEXT,
    sla_cumplimiento_pct REAL NOT NULL DEFAULT 100.0 CHECK (sla_cumplimiento_pct BETWEEN 0.0 AND 100.0),
    FOREIGN KEY (stakeholder_id) REFERENCES stakeholders(stakeholder_id) ON DELETE CASCADE
);

-- ----------------------------------------------------------------------------
-- 3. GRAFO DE PROBLEMAS Y SOLUCIONES
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS problemas (
    problema_id           TEXT PRIMARY KEY,
    empresa_id            TEXT NOT NULL,
    prb_codigo            TEXT NOT NULL,
    tipo                  TEXT NOT NULL,
    severidad             TEXT NOT NULL,
    titulo                TEXT NOT NULL,
    descripcion           TEXT NOT NULL DEFAULT '',
    dominio_enterprise_os TEXT NOT NULL DEFAULT '',
    fuente                TEXT NOT NULL DEFAULT '',
    UNIQUE (empresa_id, prb_codigo),
    FOREIGN KEY (empresa_id) REFERENCES empresas(empresa_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS soluciones (
    solucion_id           TEXT PRIMARY KEY,
    empresa_id            TEXT NOT NULL,
    sol_codigo            TEXT NOT NULL,
    prioridad             TEXT NOT NULL,
    estrategia_origen     TEXT NOT NULL,
    titulo                TEXT NOT NULL,
    descripcion           TEXT NOT NULL DEFAULT '',
    dominio_enterprise_os TEXT NOT NULL DEFAULT '',
    entregable_esperado   TEXT NOT NULL DEFAULT '',
    UNIQUE (empresa_id, sol_codigo),
    FOREIGN KEY (empresa_id) REFERENCES empresas(empresa_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS problema_stakeholders (
    problema_id    TEXT NOT NULL,
    stakeholder_id TEXT NOT NULL,
    PRIMARY KEY (problema_id, stakeholder_id),
    FOREIGN KEY (problema_id) REFERENCES problemas(problema_id) ON DELETE CASCADE,
    FOREIGN KEY (stakeholder_id) REFERENCES stakeholders(stakeholder_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS solucion_problemas (
    solucion_id TEXT NOT NULL,
    problema_id TEXT NOT NULL,
    PRIMARY KEY (solucion_id, problema_id),
    FOREIGN KEY (solucion_id) REFERENCES soluciones(solucion_id) ON DELETE CASCADE,
    FOREIGN KEY (problema_id) REFERENCES problemas(problema_id) ON DELETE CASCADE
);

-- ----------------------------------------------------------------------------
-- 4. CONTABILIDAD (SOPORTE OBLIGATORIO) E INDICADORES KPI / ESG / SUSTENTABILIDAD
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS movimientos_contables (
    movimiento_id        TEXT PRIMARY KEY,
    empresa_id           TEXT NOT NULL,
    stakeholder_id       TEXT,
    fecha                TEXT NOT NULL,
    tipo                 TEXT NOT NULL CHECK (tipo IN ('Ingreso','Salida')),
    categoria            TEXT NOT NULL CHECK (categoria IN ('Operativo','Nomina','Impuestos','SaaS_Tech','Proveedores','Capital')),
    monto                REAL NOT NULL CHECK (monto > 0),
    tercero_nombre       TEXT NOT NULL DEFAULT '',
    proyecto_id          TEXT,
    documento_soporte_id TEXT,
    estado_conciliacion  TEXT NOT NULL DEFAULT 'Pendiente' CHECK (estado_conciliacion IN ('Pendiente','Conciliado','Observado')),
    horas_registro       REAL NOT NULL DEFAULT 1.0,
    notas                TEXT NOT NULL DEFAULT '',
    CONSTRAINT chk_soporte_obligatorio CHECK (
        estado_conciliacion <> 'Conciliado'
        OR (documento_soporte_id IS NOT NULL AND length(trim(documento_soporte_id)) > 0)
    ),
    FOREIGN KEY (empresa_id) REFERENCES empresas(empresa_id) ON DELETE CASCADE,
    FOREIGN KEY (stakeholder_id) REFERENCES stakeholders(stakeholder_id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS indicadores_kpi (
    kpi_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    empresa_id       TEXT NOT NULL,
    fecha_corte      TEXT NOT NULL,
    pilar            TEXT NOT NULL CHECK (pilar IN (
                         'Identidad_Marca','Legal_Cumplimiento','Financiero_Runway',
                         'Sustentabilidad','Sostenibilidad_ESG','Inventario_Activos','Costos_SaaS'
                     )),
    codigo_kpi       TEXT NOT NULL,
    nombre           TEXT NOT NULL,
    formula_medicion TEXT NOT NULL DEFAULT '',
    valor_actual     REAL NOT NULL,
    meta_100         REAL NOT NULL,
    unidad           TEXT NOT NULL DEFAULT '%',
    es_inverso       INTEGER NOT NULL DEFAULT 0 CHECK (es_inverso IN (0, 1)),
    accion_rapida    TEXT NOT NULL DEFAULT '',
    esfuerzo_dias    INTEGER NOT NULL DEFAULT 7 CHECK (esfuerzo_dias >= 1),
    UNIQUE (empresa_id, fecha_corte, codigo_kpi),
    FOREIGN KEY (empresa_id) REFERENCES empresas(empresa_id) ON DELETE CASCADE
);

-- Índices para consultas ejecutivas y filtros por empresa
CREATE INDEX IF NOT EXISTS idx_actores_empresa ON actores(empresa_id);
CREATE INDEX IF NOT EXISTS idx_auditoria_empresa ON auditoria_acciones_agente(empresa_id, creado_en);
CREATE INDEX IF NOT EXISTS idx_stakeholders_empresa ON stakeholders(empresa_id, tipo_entidad);
CREATE INDEX IF NOT EXISTS idx_paneles_cuadrante ON stakeholder_paneles_2x2(cuadrante);
CREATE INDEX IF NOT EXISTS idx_movimientos_empresa_fecha ON movimientos_contables(empresa_id, fecha);
CREATE INDEX IF NOT EXISTS idx_kpis_empresa_pilar ON indicadores_kpi(empresa_id, fecha_corte, pilar);
