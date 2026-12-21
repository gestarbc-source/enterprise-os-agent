-- ============================================================================
-- Enterprise-OS Agent v2.1 — Esquema Producción PostgreSQL 15+ (con RLS)
-- Multi-empresa | Roles de Agente (RBAC + HITL) | Stakeholders Multi-Panel 2x2
-- Contabilidad con Soporte Obligatorio | KPIs de Sustentabilidad y ESG (100%)
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- ----------------------------------------------------------------------------
-- 1. MULTIEMPRESA, ROLES DE AGENTE Y AUDITORÍA HITL
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS empresas (
    empresa_id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    razon_social        TEXT NOT NULL,
    nit                 TEXT NOT NULL UNIQUE,
    nicho               TEXT NOT NULL CHECK (nicho IN (
                            'servicios','comercio','manufactura_agro','tecnologia_saas','salud_educacion'
                        )),
    moneda              TEXT NOT NULL DEFAULT 'COP',
    jurisdiccion        TEXT NOT NULL DEFAULT 'Colombia',
    fecha_constitucion  DATE,
    activa              BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en           TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS roles_agente (
    rol_id              SERIAL PRIMARY KEY,
    codigo_rol          TEXT NOT NULL UNIQUE,
    nombre_rol          TEXT NOT NULL,
    nivel_autonomia     TEXT NOT NULL CHECK (nivel_autonomia IN (
                            'Solo_Lectura','Asistido_HITL','Autonomo_Bajo_Impacto','Aprobador_Humano'
                        )),
    dominios_permitidos TEXT[] NOT NULL,
    capas_whatsapp      TEXT[] NOT NULL,
    puede_conciliar     BOOLEAN NOT NULL DEFAULT FALSE,
    puede_aprobar_chg   BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS actores (
    actor_id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    empresa_id          UUID NOT NULL REFERENCES empresas(empresa_id) ON DELETE CASCADE,
    tipo_actor          TEXT NOT NULL CHECK (tipo_actor IN ('Empleado','AgenteIA')),
    nombre              TEXT NOT NULL,
    correo_funcional    TEXT NOT NULL,
    rol_id              INT NOT NULL REFERENCES roles_agente(rol_id),
    skills_activas      TEXT[] NOT NULL DEFAULT '{}',
    carga_laboral_pct   NUMERIC(5,2),
    activo              BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS auditoria_acciones_agente (
    auditoria_id    BIGSERIAL PRIMARY KEY,
    empresa_id      UUID NOT NULL REFERENCES empresas(empresa_id) ON DELETE CASCADE,
    actor_id        UUID NOT NULL REFERENCES actores(actor_id),
    skill_ejecutada TEXT NOT NULL,
    tabla_objetivo  TEXT NOT NULL,
    registro_id     TEXT NOT NULL,
    impacto         TEXT NOT NULL CHECK (impacto IN ('Bajo','Alto')),
    aprobado_por    UUID REFERENCES actores(actor_id),
    detalle         TEXT NOT NULL DEFAULT '',
    creado_en       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_hitl_alto_impacto CHECK (impacto = 'Bajo' OR aprobado_por IS NOT NULL)
);

-- ----------------------------------------------------------------------------
-- 2. STAKEHOLDERS (CLIENTES, INSTITUCIONES, PROVEEDORES) Y PODERES MULTI-PANEL
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS stakeholders (
    stakeholder_id       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    empresa_id           UUID NOT NULL REFERENCES empresas(empresa_id) ON DELETE CASCADE,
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
    poder_base           NUMERIC(2,1) NOT NULL CHECK (poder_base BETWEEN 1.0 AND 5.0),
    interes_base         NUMERIC(2,1) NOT NULL CHECK (interes_base BETWEEN 1.0 AND 5.0),
    intereses_clave      TEXT NOT NULL DEFAULT '',
    problemas_percibidos TEXT NOT NULL DEFAULT '',
    mandatos_recursos    TEXT NOT NULL DEFAULT '',
    capa_whatsapp        TEXT NOT NULL DEFAULT '',
    correo_funcional     TEXT NOT NULL DEFAULT '',
    habeas_data_vigente  BOOLEAN NOT NULL DEFAULT TRUE,
    responsable_actor_id UUID REFERENCES actores(actor_id),
    UNIQUE (empresa_id, stk_codigo)
);

CREATE TABLE IF NOT EXISTS stakeholder_paneles_2x2 (
    panel_id             BIGSERIAL PRIMARY KEY,
    stakeholder_id       UUID NOT NULL REFERENCES stakeholders(stakeholder_id) ON DELETE CASCADE,
    cuadrante            TEXT NOT NULL CHECK (cuadrante IN ('Promotores','Latentes','Defensores','Indiferentes')),
    poder_en_panel       NUMERIC(2,1) NOT NULL CHECK (poder_en_panel BETWEEN 1.0 AND 5.0),
    interes_en_panel     NUMERIC(2,1) NOT NULL CHECK (interes_en_panel BETWEEN 1.0 AND 5.0),
    criterio_subsegmento TEXT NOT NULL DEFAULT '',
    estrategia_gestion   TEXT NOT NULL DEFAULT '',
    UNIQUE (stakeholder_id, cuadrante)
);

CREATE TABLE IF NOT EXISTS stakeholder_clientes (
    stakeholder_id      UUID PRIMARY KEY REFERENCES stakeholders(stakeholder_id) ON DELETE CASCADE,
    segmento            TEXT NOT NULL,
    estado_conexion     TEXT NOT NULL CHECK (estado_conexion IN ('Prospecto','Propuesta','Activo','En_Riesgo','Churned')),
    mrr_actual          NUMERIC(14,2) NOT NULL DEFAULT 0,
    ticket_anual_est    NUMERIC(14,2) NOT NULL DEFAULT 0,
    prob_conversion_pct NUMERIC(5,2) NOT NULL DEFAULT 100 CHECK (prob_conversion_pct BETWEEN 0 AND 100),
    tasa_retencion_pct  NUMERIC(5,2) NOT NULL DEFAULT 100 CHECK (tasa_retencion_pct BETWEEN 0 AND 100),
    dias_mora_cartera   INT NOT NULL DEFAULT 0 CHECK (dias_mora_cartera >= 0),
    grupo_whatsapp_id   TEXT
);

CREATE TABLE IF NOT EXISTS stakeholder_instituciones (
    stakeholder_id      UUID PRIMARY KEY REFERENCES stakeholders(stakeholder_id) ON DELETE CASCADE,
    jurisdiccion        TEXT NOT NULL,
    marco_normativo     TEXT NOT NULL,
    riesgo_sancion      TEXT NOT NULL CHECK (riesgo_sancion IN ('Bajo','Medio','Alto','Critico')),
    proxima_renovacion  DATE,
    estado_cumplimiento TEXT NOT NULL CHECK (estado_cumplimiento IN ('Al_Dia','En_Tramite','Vencido'))
);

CREATE TABLE IF NOT EXISTS stakeholder_proveedores (
    stakeholder_id       UUID PRIMARY KEY REFERENCES stakeholders(stakeholder_id) ON DELETE CASCADE,
    categoria_insumo     TEXT NOT NULL,
    es_critico           BOOLEAN NOT NULL DEFAULT FALSE,
    proveedor_plan_b     TEXT,
    sla_cumplimiento_pct NUMERIC(5,2) NOT NULL DEFAULT 100 CHECK (sla_cumplimiento_pct BETWEEN 0 AND 100)
);

-- ----------------------------------------------------------------------------
-- 3. GRAFO DE PROBLEMAS Y SOLUCIONES
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS problemas (
    problema_id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    empresa_id            UUID NOT NULL REFERENCES empresas(empresa_id) ON DELETE CASCADE,
    prb_codigo            TEXT NOT NULL,
    tipo                  TEXT NOT NULL,
    severidad             TEXT NOT NULL,
    titulo                TEXT NOT NULL,
    descripcion           TEXT NOT NULL DEFAULT '',
    dominio_enterprise_os TEXT NOT NULL DEFAULT '',
    fuente                TEXT NOT NULL DEFAULT '',
    UNIQUE (empresa_id, prb_codigo)
);

CREATE TABLE IF NOT EXISTS soluciones (
    solucion_id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    empresa_id            UUID NOT NULL REFERENCES empresas(empresa_id) ON DELETE CASCADE,
    sol_codigo            TEXT NOT NULL,
    prioridad             TEXT NOT NULL,
    estrategia_origen     TEXT NOT NULL,
    titulo                TEXT NOT NULL,
    descripcion           TEXT NOT NULL DEFAULT '',
    dominio_enterprise_os TEXT NOT NULL DEFAULT '',
    entregable_esperado   TEXT NOT NULL DEFAULT '',
    UNIQUE (empresa_id, sol_codigo)
);

CREATE TABLE IF NOT EXISTS problema_stakeholders (
    problema_id    UUID NOT NULL REFERENCES problemas(problema_id) ON DELETE CASCADE,
    stakeholder_id UUID NOT NULL REFERENCES stakeholders(stakeholder_id) ON DELETE CASCADE,
    PRIMARY KEY (problema_id, stakeholder_id)
);

CREATE TABLE IF NOT EXISTS solucion_problemas (
    solucion_id UUID NOT NULL REFERENCES soluciones(solucion_id) ON DELETE CASCADE,
    problema_id UUID NOT NULL REFERENCES problemas(problema_id) ON DELETE CASCADE,
    PRIMARY KEY (solucion_id, problema_id)
);

-- ----------------------------------------------------------------------------
-- 4. CONTABILIDAD (SOPORTE OBLIGATORIO) E INDICADORES KPI / ESG / SUSTENTABILIDAD
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS movimientos_contables (
    movimiento_id        UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    empresa_id           UUID NOT NULL REFERENCES empresas(empresa_id) ON DELETE CASCADE,
    stakeholder_id       UUID REFERENCES stakeholders(stakeholder_id) ON DELETE SET NULL,
    fecha                DATE NOT NULL,
    tipo                 TEXT NOT NULL CHECK (tipo IN ('Ingreso','Salida')),
    categoria            TEXT NOT NULL CHECK (categoria IN ('Operativo','Nomina','Impuestos','SaaS_Tech','Proveedores','Capital')),
    monto                NUMERIC(14,2) NOT NULL CHECK (monto > 0),
    tercero_nombre       TEXT NOT NULL DEFAULT '',
    proyecto_id          TEXT,
    documento_soporte_id TEXT,
    estado_conciliacion  TEXT NOT NULL DEFAULT 'Pendiente' CHECK (estado_conciliacion IN ('Pendiente','Conciliado','Observado')),
    horas_registro       NUMERIC(6,2) NOT NULL DEFAULT 1.0,
    notas                TEXT NOT NULL DEFAULT '',
    CONSTRAINT chk_soporte_obligatorio CHECK (
        estado_conciliacion <> 'Conciliado'
        OR (documento_soporte_id IS NOT NULL AND LENGTH(TRIM(documento_soporte_id)) > 0)
    )
);

CREATE TABLE IF NOT EXISTS indicadores_kpi (
    kpi_id           BIGSERIAL PRIMARY KEY,
    empresa_id       UUID NOT NULL REFERENCES empresas(empresa_id) ON DELETE CASCADE,
    fecha_corte      DATE NOT NULL,
    pilar            TEXT NOT NULL CHECK (pilar IN (
                         'Identidad_Marca','Legal_Cumplimiento','Financiero_Runway',
                         'Sustentabilidad','Sostenibilidad_ESG','Inventario_Activos','Costos_SaaS'
                     )),
    codigo_kpi       TEXT NOT NULL,
    nombre           TEXT NOT NULL,
    formula_medicion TEXT NOT NULL DEFAULT '',
    valor_actual     NUMERIC(10,2) NOT NULL,
    meta_100         NUMERIC(10,2) NOT NULL,
    unidad           TEXT NOT NULL DEFAULT '%',
    es_inverso       BOOLEAN NOT NULL DEFAULT FALSE,
    accion_rapida    TEXT NOT NULL DEFAULT '',
    esfuerzo_dias    INT NOT NULL DEFAULT 7 CHECK (esfuerzo_dias >= 1),
    UNIQUE (empresa_id, fecha_corte, codigo_kpi)
);

-- ----------------------------------------------------------------------------
-- 5. ROLES DE BASE DE DATOS Y POLÍTICAS ROW-LEVEL SECURITY (RLS) POR EMPRESA
-- ----------------------------------------------------------------------------
-- Uso desde la aplicación:
--   SET LOCAL app.empresa_id = '00000000-0000-0000-0000-000000000000';
--   SET LOCAL ROLE enterprise_agente_financiero;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'enterprise_agente_financiero') THEN
        CREATE ROLE enterprise_agente_financiero NOLOGIN;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'enterprise_agente_estrategico') THEN
        CREATE ROLE enterprise_agente_estrategico NOLOGIN;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'enterprise_agente_soporte') THEN
        CREATE ROLE enterprise_agente_soporte NOLOGIN;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'enterprise_director_hitl') THEN
        CREATE ROLE enterprise_director_hitl NOLOGIN;
    END IF;
END $$;

-- Privilegios mínimos por rol
GRANT SELECT, INSERT, UPDATE ON movimientos_contables, indicadores_kpi TO enterprise_agente_financiero;
GRANT SELECT ON empresas, stakeholders, stakeholder_clientes, stakeholder_proveedores TO enterprise_agente_financiero;
GRANT INSERT ON auditoria_acciones_agente TO enterprise_agente_financiero;

GRANT SELECT, INSERT, UPDATE ON stakeholders, stakeholder_paneles_2x2, stakeholder_clientes,
    stakeholder_instituciones, stakeholder_proveedores, problemas, soluciones,
    problema_stakeholders, solucion_problemas, indicadores_kpi TO enterprise_agente_estrategico;
GRANT SELECT ON empresas, actores, roles_agente TO enterprise_agente_estrategico;
GRANT INSERT ON auditoria_acciones_agente TO enterprise_agente_estrategico;

GRANT SELECT ON empresas, stakeholders, stakeholder_clientes TO enterprise_agente_soporte;
GRANT INSERT ON auditoria_acciones_agente TO enterprise_agente_soporte;

GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO enterprise_director_hitl;

-- Aislamiento estricto por empresa (tenant isolation)
ALTER TABLE actores ENABLE ROW LEVEL SECURITY;
ALTER TABLE auditoria_acciones_agente ENABLE ROW LEVEL SECURITY;
ALTER TABLE stakeholders ENABLE ROW LEVEL SECURITY;
ALTER TABLE problemas ENABLE ROW LEVEL SECURITY;
ALTER TABLE soluciones ENABLE ROW LEVEL SECURITY;
ALTER TABLE movimientos_contables ENABLE ROW LEVEL SECURITY;
ALTER TABLE indicadores_kpi ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS rls_actores_empresa ON actores;
CREATE POLICY rls_actores_empresa ON actores
    USING (empresa_id = NULLIF(current_setting('app.empresa_id', true), '')::uuid);

DROP POLICY IF EXISTS rls_auditoria_empresa ON auditoria_acciones_agente;
CREATE POLICY rls_auditoria_empresa ON auditoria_acciones_agente
    USING (empresa_id = NULLIF(current_setting('app.empresa_id', true), '')::uuid);

DROP POLICY IF EXISTS rls_stakeholders_empresa ON stakeholders;
CREATE POLICY rls_stakeholders_empresa ON stakeholders
    USING (empresa_id = NULLIF(current_setting('app.empresa_id', true), '')::uuid);

DROP POLICY IF EXISTS rls_problemas_empresa ON problemas;
CREATE POLICY rls_problemas_empresa ON problemas
    USING (empresa_id = NULLIF(current_setting('app.empresa_id', true), '')::uuid);

DROP POLICY IF EXISTS rls_soluciones_empresa ON soluciones;
CREATE POLICY rls_soluciones_empresa ON soluciones
    USING (empresa_id = NULLIF(current_setting('app.empresa_id', true), '')::uuid);

DROP POLICY IF EXISTS rls_movimientos_empresa ON movimientos_contables;
CREATE POLICY rls_movimientos_empresa ON movimientos_contables
    USING (empresa_id = NULLIF(current_setting('app.empresa_id', true), '')::uuid);

DROP POLICY IF EXISTS rls_kpis_empresa ON indicadores_kpi;
CREATE POLICY rls_kpis_empresa ON indicadores_kpi
    USING (empresa_id = NULLIF(current_setting('app.empresa_id', true), '')::uuid);
