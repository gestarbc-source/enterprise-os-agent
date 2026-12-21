#!/usr/bin/env python3
"""Motor SQLite/PostgreSQL de Enterprise-OS Agent v2.1 (`src/database.py`).

Gestiona la persistencia relacional local (SQLite 3.x con `PRAGMA foreign_keys = ON`)
sobre el mismo modelo relacional que `sql/schema_postgres.sql`:
- Empresas, Roles de Agente (RBAC + HITL), Actores y Auditoría de Acciones IA.
- Stakeholders Multi-Poder y tabla puente N:M `stakeholder_paneles_2x2` (Multi-Panel).
- Extensiones `stakeholder_clientes`, `stakeholder_instituciones` y `stakeholder_proveedores`.
- Grafo de Problemas y Soluciones.
- Movimientos Contables con soporte documental obligatorio (`CHECK` en motor SQL).
- KPIs de Sustentabilidad y Sostenibilidad ESG con ranking de ataque rápido al 100%.
"""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent
SQL_DIR = ROOT_DIR / "sql"
DEFAULT_SQLITE_SCHEMA = SQL_DIR / "schema_sqlite.sql"
DEFAULT_QUERIES_FILE = SQL_DIR / "queries_directivas.sql"

QUERY_ALIASES: Dict[str, str] = {
    "financiera": "Q1_salud_financiera_actual",
    "crecimiento": "Q2_proyeccion_crecimiento_clientes",
    "stakeholders": "Q3_stakeholders_multipanel_y_poderes",
    "roles": "Q4_roles_agente_y_auditoria_hitl",
    "ataque_100": "Q5_ataque_rapido_sostenibilidad_sustentabilidad_100",
    "pilares": "Q6_resumen_ejecutivo_por_pilar",
}

CANONICAL_ROLES: List[Tuple[str, str, str, List[str], List[str], int, int]] = [
    (
        "DIRECTOR_HITL",
        "Dirección General / Aprobador Humano HITL",
        "Aprobador_Humano",
        ["00", "01", "02", "03", "04", "05", "06", "07"],
        ["Capa 1", "Capa 2", "Capa 3"],
        1,
        1,
    ),
    (
        "AGENTE_DIRECTIVO",
        "Agente Directivo Orquestador Enterprise-OS",
        "Autonomo_Bajo_Impacto",
        ["00", "05", "06", "07"],
        ["Capa 1"],
        0,
        0,
    ),
    (
        "AGENTE_FINANCIERO",
        "Agente Contable, Banca y Runway",
        "Asistido_HITL",
        ["02", "03"],
        ["Capa 1", "Capa 2"],
        0,
        0,
    ),
    (
        "AGENTE_ESTRATEGICO",
        "Agente de Inteligencia Estratégica y Stakeholders",
        "Autonomo_Bajo_Impacto",
        ["00", "07"],
        ["Capa 1"],
        0,
        0,
    ),
    (
        "AGENTE_LEGAL",
        "Agente Regulatorio, CCB, RUT y Compliance",
        "Asistido_HITL",
        ["01", "02", "04"],
        ["Capa 1"],
        0,
        0,
    ),
    (
        "AGENTE_SOPORTE",
        "Agente Comercial, CRM y Mesa de Ayuda",
        "Asistido_HITL",
        ["05", "07"],
        ["Capa 2", "Capa 3"],
        0,
        0,
    ),
]


def _slug_id(value: str, fallback: str = "empresa") -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", value.strip().lower()).strip("_")
    return cleaned or fallback


def _norm_key(value: str) -> str:
    clean = value.lower().strip()
    for src, dst in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u"), ("ñ", "n")):
        clean = clean.replace(src, dst)
    return re.sub(r"[^a-z0-9]+", " ", clean).strip()


def load_named_queries(queries_path: Path = DEFAULT_QUERIES_FILE) -> Dict[str, str]:
    """Carga consultas nombradas con cabecera `-- NAME: <nombre>`."""
    text = Path(queries_path).read_text(encoding="utf-8")
    queries: Dict[str, str] = {}
    current_name: Optional[str] = None
    buf: List[str] = []

    for line in text.splitlines():
        match = re.match(r"^\s*--\s*NAME:\s*([A-Za-z0-9_]+)\s*$", line)
        if match:
            if current_name and buf:
                sql = "\n".join(buf).strip().rstrip(";")
                if sql:
                    queries[current_name] = sql
            current_name = match.group(1)
            buf = []
        elif current_name is not None:
            buf.append(line)

    if current_name and buf:
        sql = "\n".join(buf).strip().rstrip(";")
        if sql:
            queries[current_name] = sql
    return queries


def _infer_tipo_entidad_y_poder(categoria: str, grupo: str, mandatos: str) -> Tuple[str, str, str]:
    """Clasifica un stakeholder hacia (tipo_entidad, tipo_poder, codigo_rol_agente)."""
    cat = _norm_key(categoria)
    txt = _norm_key(f"{grupo} {mandatos}")

    if any(w in txt for w in ("ministerio", "dian", "sic", "superintendencia", "camara de comercio", "ccb", "hacienda", "secretaria", "autoridad", "regulador")):
        return "Institucion_Reguladora", "Regulatorio_Sancionatorio", "AGENTE_LEGAL"
    if any(w in txt for w in ("banco", "banca", "entidad bancaria", "financiero", "arl", "fondo", "inversionista")) or "financiero" in cat:
        return "Entidad_Financiera", "Financiero_Capital", "AGENTE_FINANCIERO"
    if "cliente" in cat or any(w in txt for w in ("cliente", "pyme", "beneficiario", "trabajadores finales")):
        return "Cliente", "Contractual_Compra", "AGENTE_SOPORTE"
    if "proveedor" in cat or any(w in txt for w in ("proveedor", "fabricante", "distribuidor", "cloud")):
        return "Proveedor", "Tecnico_Operativo", "AGENTE_FINANCIERO"
    if "interno" in cat or any(w in txt for w in ("gerencia", "socio", "equipo", "consultores", "instructores", "personal administrativo")):
        return "Equipo_Interno", "Tecnico_Operativo", "AGENTE_DIRECTIVO"
    if "competencia" in cat or "competencia" in txt:
        return "Competencia", "Reputacional_Influencia", "AGENTE_ESTRATEGICO"
    if any(w in txt for w in ("academia", "universidad", "sena")):
        return "Academia", "Reputacional_Influencia", "AGENTE_ESTRATEGICO"
    if "comunidad digital" in txt:
        return "Comunidad", "Reputacional_Influencia", "AGENTE_SOPORTE"
    return "Gremio_Aliado", "Reputacional_Influencia", "AGENTE_ESTRATEGICO"


def _normalize_categoria_sql(cat: str) -> str:
    norm = _norm_key(cat)
    mapping = {
        "operativo": "Operativo",
        "nomina": "Nomina",
        "impuestos": "Impuestos",
        "saas tech": "SaaS_Tech",
        "saas": "SaaS_Tech",
        "proveedores": "Proveedores",
        "capital": "Capital",
    }
    return mapping.get(norm, "Operativo")


def _default_sustainability_kpis(
    fecha_corte: str,
    contexto: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Genera indicadores base de Sustentabilidad y Sostenibilidad ESG si no vienen en contexto."""
    custom = contexto.get("indicadores_sql")
    if isinstance(custom, list) and custom:
        return custom

    return [
        {
            "pilar": "Sustentabilidad",
            "codigo_kpi": "SUS-01",
            "nombre": "Runway de Caja Disponible",
            "formula_medicion": "Caja Disponible / Burn Rate Mensual",
            "valor_actual": 6.0,
            "meta_100": 6.0,
            "unidad": "meses",
            "es_inverso": False,
            "accion_rapida": "Cobrar anticipos >=40% en contratos nuevos y controlar egresos fijos.",
            "esfuerzo_dias": 15,
        },
        {
            "pilar": "Sustentabilidad",
            "codigo_kpi": "SUS-02",
            "nombre": "Diversificación de Clientes (Máx. Concentración)",
            "formula_medicion": "(Ingresos Cliente #1 / Ingresos Operativos Totales) * 100",
            "valor_actual": 35.0,
            "meta_100": 28.0,
            "unidad": "%",
            "es_inverso": True,
            "accion_rapida": "Activar paquetes modulares recurrentes PYME para diluir peso de cuenta #1.",
            "esfuerzo_dias": 30,
        },
        {
            "pilar": "Sustentabilidad",
            "codigo_kpi": "SUS-03",
            "nombre": "Salud de Cartera y Continuidad de Proveedores",
            "formula_medicion": "% proveedores críticos con Plan B y facturas <=30d",
            "valor_actual": 70.0,
            "meta_100": 100.0,
            "unidad": "%",
            "es_inverso": False,
            "accion_rapida": "Documentar proveedor alterno para servicios críticos y alertas de cobro día 20.",
            "esfuerzo_dias": 10,
        },
        {
            "pilar": "Sostenibilidad_ESG",
            "codigo_kpi": "ESG-01",
            "nombre": "Cero Papel y Firma Electrónica",
            "formula_medicion": "(Documentos digitales firmados / Total documentos emitidos) * 100",
            "valor_actual": 85.0,
            "meta_100": 100.0,
            "unidad": "%",
            "es_inverso": False,
            "accion_rapida": "Emitir actas, propuestas y certificados exclusivamente en digital con QR.",
            "esfuerzo_dias": 7,
        },
        {
            "pilar": "Sostenibilidad_ESG",
            "codigo_kpi": "ESG-02",
            "nombre": "SG-SST y Balance de Cargas Laborales",
            "formula_medicion": "% estándares mínimos SG-SST y empleados con carga <=85%",
            "valor_actual": 80.0,
            "meta_100": 100.0,
            "unidad": "%",
            "es_inverso": False,
            "accion_rapida": "Aplicar evaluación SG-SST interna y delegar tareas repetitivas vía handoff IA.",
            "esfuerzo_dias": 14,
        },
        {
            "pilar": "Sostenibilidad_ESG",
            "codigo_kpi": "ESG-03",
            "nombre": "Gobernanza Legal, Habeas Data y HITL",
            "formula_medicion": "% cruce CCB<->RUT<->Banca y registros con autorización Habeas Data",
            "valor_actual": 75.0,
            "meta_100": 100.0,
            "unidad": "%",
            "es_inverso": False,
            "accion_rapida": "Cerrar registros legales/fiscales pendientes y exigir aprobación HITL en Alto Impacto.",
            "esfuerzo_dias": 15,
        },
    ]


class EnterpriseDatabase:
    """Capa de persistencia SQLite compatible con el esquema PostgreSQL de Enterprise-OS."""

    def __init__(
        self,
        db_path: Path,
        schema_path: Path = DEFAULT_SQLITE_SCHEMA,
        queries_path: Path = DEFAULT_QUERIES_FILE,
    ) -> None:
        self.db_path = Path(db_path)
        self.schema_path = Path(schema_path)
        self.queries_path = Path(queries_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON;")

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> "EnterpriseDatabase":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    def init_schema(self) -> None:
        """Crea tablas/índices SQLite y siembra los 6 roles canónicos de agente."""
        schema_sql = self.schema_path.read_text(encoding="utf-8")
        self.conn.executescript(schema_sql)
        self.conn.execute("PRAGMA foreign_keys = ON;")
        with self.conn:
            for codigo, nombre, autonomia, dominios, capas, conciliar, aprobar in CANONICAL_ROLES:
                self.conn.execute(
                    """
                    INSERT OR IGNORE INTO roles_agente (
                        codigo_rol, nombre_rol, nivel_autonomia,
                        dominios_permitidos_json, capas_whatsapp_json,
                        puede_conciliar, puede_aprobar_chg
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        codigo,
                        nombre,
                        autonomia,
                        json.dumps(dominios, ensure_ascii=False),
                        json.dumps(capas, ensure_ascii=False),
                        conciliar,
                        aprobar,
                    ),
                )

    def _get_role_id(self, codigo_rol: str) -> int:
        row = self.conn.execute(
            "SELECT rol_id FROM roles_agente WHERE codigo_rol = ?", (codigo_rol,)
        ).fetchone()
        if not row:
            raise KeyError(f"Rol de agente no registrado: {codigo_rol}")
        return int(row["rol_id"])

    def _seed_default_actors(self, empresa_id: str, dominio_correo: str = "[Dominio]") -> Dict[str, str]:
        """Crea los actores base (Director Humano HITL + 5 agentes IA por rol)."""
        default_actors = [
            (f"{empresa_id}__ACT-DIR-01", "Empleado", "Dirección General (HITL)", f"admin@{dominio_correo}", "DIRECTOR_HITL", ["aprobacion_hitl", "comite_directivo"]),
            (f"{empresa_id}__AGT-DIR-01", "AgenteIA", "Enterprise-OS Directivo", f"admin@{dominio_correo}", "AGENTE_DIRECTIVO", ["change_manager", "handoff"]),
            (f"{empresa_id}__AGT-FIN-01", "AgenteIA", "Agente Financiero y Contable", f"facturacion@{dominio_correo}", "AGENTE_FINANCIERO", ["contabilidad", "runway_alertas"]),
            (f"{empresa_id}__AGT-EST-01", "AgenteIA", "Agente de Inteligencia Estratégica", f"admin@{dominio_correo}", "AGENTE_ESTRATEGICO", ["skill_inteligencia_estrategica", "skill_generador_informes_corporativos"]),
            (f"{empresa_id}__AGT-LEG-01", "AgenteIA", "Agente Legal y Regulatorio", f"admin@{dominio_correo}", "AGENTE_LEGAL", ["cruce_ccb_rut_banca", "alertas_vigencia"]),
            (f"{empresa_id}__AGT-SOP-01", "AgenteIA", "Agente Comercial y Soporte", f"soporte@{dominio_correo}", "AGENTE_SOPORTE", ["whatsapp_3_capas", "crm_retencion"]),
        ]
        role_to_actor: Dict[str, str] = {}
        with self.conn:
            for actor_id, tipo, nombre, correo, cod_rol, skills in default_actors:
                rol_id = self._get_role_id(cod_rol)
                self.conn.execute(
                    """
                    INSERT OR REPLACE INTO actores (
                        actor_id, empresa_id, tipo_actor, nombre, correo_funcional,
                        rol_id, skills_activas_json, carga_laboral_pct, activo
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)
                    """,
                    (
                        actor_id,
                        empresa_id,
                        tipo,
                        nombre,
                        correo,
                        rol_id,
                        json.dumps(skills, ensure_ascii=False),
                        70.0 if tipo == "Empleado" else None,
                    ),
                )
                role_to_actor[cod_rol] = actor_id
        return role_to_actor

    def register_accounting_movement(self, empresa_id: str, mov: Dict[str, Any]) -> str:
        """Inserta o actualiza un movimiento contable respetando la restricción SQL de soporte obligatorio."""
        mov_id = str(mov.get("id_movimiento") or mov.get("movimiento_id") or "")
        if not mov_id:
            raise ValueError("El movimiento requiere 'id_movimiento' o 'movimiento_id'.")
        stk_id = mov.get("stakeholder_id")
        soporte = mov.get("documento_soporte_id")
        soporte_clean = str(soporte).strip() if soporte is not None else None
        if soporte_clean == "":
            soporte_clean = None

        with self.conn:
            self.conn.execute(
                """
                INSERT OR REPLACE INTO movimientos_contables (
                    movimiento_id, empresa_id, stakeholder_id, fecha, tipo, categoria,
                    monto, tercero_nombre, proyecto_id, documento_soporte_id,
                    estado_conciliacion, horas_registro, notas
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"{empresa_id}__{mov_id}" if not mov_id.startswith(f"{empresa_id}__") else mov_id,
                    empresa_id,
                    stk_id,
                    str(mov.get("fecha") or datetime.now(timezone.utc).date().isoformat())[:10],
                    str(mov["tipo"]),
                    _normalize_categoria_sql(str(mov.get("categoria", "Operativo"))),
                    float(mov["monto"]),
                    str(mov.get("tercero") or mov.get("tercero_nombre") or ""),
                    mov.get("proyecto_id"),
                    soporte_clean,
                    str(mov.get("estado_conciliacion", "Pendiente")),
                    float(mov.get("horas_registro", 1.0)),
                    str(mov.get("notas", "")),
                ),
            )
        return mov_id

    def log_agent_action(
        self,
        empresa_id: str,
        actor_id: str,
        skill_ejecutada: str,
        tabla_objetivo: str,
        registro_id: str,
        impacto: str = "Bajo",
        aprobado_por: Optional[str] = None,
        detalle: str = "",
    ) -> int:
        """Registra auditoría de una acción de agente (CHECK SQL exige aprobado_por si impacto='Alto')."""
        with self.conn:
            cur = self.conn.execute(
                """
                INSERT INTO auditoria_acciones_agente (
                    empresa_id, actor_id, skill_ejecutada, tabla_objetivo,
                    registro_id, impacto, aprobado_por, detalle
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    empresa_id,
                    actor_id,
                    skill_ejecutada,
                    tabla_objetivo,
                    registro_id,
                    impacto,
                    aprobado_por,
                    detalle,
                ),
            )
        return int(cur.lastrowid)

    def sync_from_strategic_dataset(
        self,
        dataset: Dict[str, Any],
        empresa_id: Optional[str] = None,
        nit: str = "[NIT]",
        moneda: str = "COP",
        movimientos: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Carga empresa, roles, actores, stakeholders Multi-Panel, problemas, soluciones, contabilidad y KPIs."""
        self.init_schema()

        meta = dataset.get("meta", {})
        ctx = dataset.get("contexto_operativo", {}) or {}
        razon_social = str(meta.get("empresa") or ctx.get("empresa") or "[Nombre_Empresa]")
        emp_id = empresa_id or _slug_id(razon_social)
        nicho = str(meta.get("nicho") or ctx.get("nicho") or "servicios")
        if nicho not in ("servicios", "comercio", "manufactura_agro", "tecnologia_saas", "salud_educacion"):
            nicho = "servicios"
        fecha_corte = str(ctx.get("fecha_corte") or datetime.now(timezone.utc).date().isoformat())[:10]
        jurisdiccion = str(ctx.get("jurisdiccion") or "Colombia")

        with self.conn:
            self.conn.execute(
                """
                INSERT OR REPLACE INTO empresas (
                    empresa_id, razon_social, nit, nicho, moneda, jurisdiccion, fecha_constitucion, activa
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    emp_id,
                    razon_social,
                    nit or ctx.get("nit") or f"[NIT_{emp_id}]",
                    nicho,
                    moneda,
                    jurisdiccion,
                    ctx.get("fecha_constitucion"),
                ),
            )

        role_to_actor = self._seed_default_actors(emp_id)

        # Mapa auxiliar de clientes pipeline definidos en contexto operativo
        pipeline_map: Dict[str, Dict[str, Any]] = {}
        for item in ctx.get("clientes_pipeline", []):
            key = _norm_key(str(item.get("stk_codigo") or item.get("grupo") or ""))
            if key:
                pipeline_map[key] = item

        # 1. Stakeholders y tabla puente Multi-Panel 2x2
        stk_list = dataset.get("stakeholders", {}).get("stakeholders", [])
        stk_code_to_id: Dict[str, str] = {}
        stk_name_to_id: Dict[str, str] = {}
        total_paneles = 0

        with self.conn:
            for s in stk_list:
                stk_codigo = s["stk_id"]
                stk_uid = f"{emp_id}__{stk_codigo}"
                stk_code_to_id[stk_codigo] = stk_uid
                stk_name_to_id[_norm_key(s["grupo"])] = stk_uid

                tipo_entidad, tipo_poder, cod_rol = _infer_tipo_entidad_y_poder(
                    s.get("categoria", ""), s.get("grupo", ""), s.get("mandatos_recursos", "")
                )
                resp_actor = role_to_actor.get(cod_rol, role_to_actor["AGENTE_ESTRATEGICO"])

                self.conn.execute(
                    """
                    INSERT OR REPLACE INTO stakeholders (
                        stakeholder_id, empresa_id, stk_codigo, nombre_grupo,
                        tipo_entidad, identificacion_fiscal, tipo_poder,
                        poder_base, interes_base, intereses_clave,
                        problemas_percibidos, mandatos_recursos, capa_whatsapp,
                        correo_funcional, habeas_data_vigente, responsable_actor_id
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
                    """,
                    (
                        stk_uid,
                        emp_id,
                        stk_codigo,
                        s["grupo"],
                        tipo_entidad,
                        None,
                        tipo_poder,
                        float(s.get("poder_score", 3.0)),
                        float(s.get("interes_score", 3.0)),
                        s.get("intereses_clave", ""),
                        s.get("problemas_percibidos", ""),
                        s.get("mandatos_recursos", ""),
                        s.get("capa_whatsapp", ""),
                        s.get("correo_funcional", ""),
                        resp_actor,
                    ),
                )

                # Resetear paneles previos para reflejar el corte vigente
                self.conn.execute(
                    "DELETE FROM stakeholder_paneles_2x2 WHERE stakeholder_id = ?", (stk_uid,)
                )
                cuads = s.get("cuadrantes") or [s.get("cuadrante", "Indiferentes")]
                for q in cuads:
                    if q not in ("Promotores", "Latentes", "Defensores", "Indiferentes"):
                        continue
                    poder_panel = max(3.6, float(s.get("poder_score", 3.0))) if q in ("Promotores", "Latentes") else min(3.4, float(s.get("poder_score", 3.0)))
                    interes_panel = max(3.6, float(s.get("interes_score", 3.0))) if q in ("Promotores", "Defensores") else min(3.4, float(s.get("interes_score", 3.0)))
                    self.conn.execute(
                        """
                        INSERT INTO stakeholder_paneles_2x2 (
                            stakeholder_id, cuadrante, poder_en_panel, interes_en_panel,
                            criterio_subsegmento, estrategia_gestion
                        ) VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            stk_uid,
                            q,
                            round(poder_panel, 1),
                            round(interes_panel, 1),
                            s.get("nota_multipanel") or ("Rol principal en matriz 2x2" if len(cuads) == 1 else f"Participación Multi-Panel en {q}"),
                            s.get("estrategia_gestion", ""),
                        ),
                    )
                    total_paneles += 1

                # Extensiones por tipo de stakeholder
                if tipo_entidad == "Cliente":
                    pipe = pipeline_map.get(_norm_key(stk_codigo)) or pipeline_map.get(_norm_key(s["grupo"])) or {}
                    self.conn.execute(
                        """
                        INSERT OR REPLACE INTO stakeholder_clientes (
                            stakeholder_id, segmento, estado_conexion, mrr_actual,
                            ticket_anual_est, prob_conversion_pct, tasa_retencion_pct,
                            dias_mora_cartera, grupo_whatsapp_id
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            stk_uid,
                            str(pipe.get("segmento") or ("B2B_Alto_Riesgo" if "b2b" in _norm_key(s["grupo"]) else "PYME" if "pyme" in _norm_key(s["grupo"]) else "Beneficiarios")),
                            str(pipe.get("estado_conexion") or "Prospecto"),
                            float(pipe.get("mrr_actual", 0.0)),
                            float(pipe.get("ticket_anual_est", 0.0)),
                            float(pipe.get("prob_conversion_pct", 0.0)),
                            float(pipe.get("tasa_retencion_pct", 100.0)),
                            int(pipe.get("dias_mora_cartera", 0)),
                            pipe.get("grupo_whatsapp_id"),
                        ),
                    )
                elif tipo_entidad in ("Institucion_Reguladora", "Entidad_Financiera"):
                    grp_n = _norm_key(s["grupo"])
                    riesgo = "Critico" if any(w in grp_n for w in ("dian", "mintrabajo", "ministerio de trabajo")) else "Alto" if any(w in grp_n for w in ("ccb", "camara", "hacienda", "banco", "arl", "sic")) else "Medio"
                    estado_c = "En_Tramite" if any(w in grp_n for w in ("hacienda", "banco")) else "Al_Dia"
                    self.conn.execute(
                        """
                        INSERT OR REPLACE INTO stakeholder_instituciones (
                            stakeholder_id, jurisdiccion, marco_normativo,
                            riesgo_sancion, proxima_renovacion, estado_cumplimiento
                        ) VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            stk_uid,
                            "Distrital" if "distrital" in grp_n or "bogota" in grp_n else "Nacional",
                            s.get("mandatos_recursos", "")[:240],
                            riesgo,
                            None,
                            estado_c,
                        ),
                    )
                elif tipo_entidad == "Proveedor":
                    self.conn.execute(
                        """
                        INSERT OR REPLACE INTO stakeholder_proveedores (
                            stakeholder_id, categoria_insumo, es_critico,
                            proveedor_plan_b, sla_cumplimiento_pct
                        ) VALUES (?, ?, 1, NULL, 95.0)
                        """,
                        (stk_uid, "Insumos_y_Equipos_Certificados"),
                    )

        # 2. Problemas y Soluciones
        prb_list = dataset.get("problemas", {}).get("problemas", [])
        prb_code_to_id: Dict[str, str] = {}
        with self.conn:
            for p in prb_list:
                p_code = p["prb_id"]
                p_uid = f"{emp_id}__{p_code}"
                prb_code_to_id[p_code] = p_uid
                self.conn.execute(
                    """
                    INSERT OR REPLACE INTO problemas (
                        problema_id, empresa_id, prb_codigo, tipo, severidad,
                        titulo, descripcion, dominio_enterprise_os, fuente
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        p_uid,
                        emp_id,
                        p_code,
                        p.get("tipo", ""),
                        p.get("severidad", "AMBAR"),
                        p.get("titulo", ""),
                        p.get("descripcion", ""),
                        p.get("dominio_enterprise_os", ""),
                        p.get("fuente", ""),
                    ),
                )
                for stk_c in p.get("stakeholders_afectados", []):
                    if stk_c in stk_code_to_id:
                        self.conn.execute(
                            "INSERT OR IGNORE INTO problema_stakeholders (problema_id, stakeholder_id) VALUES (?, ?)",
                            (p_uid, stk_code_to_id[stk_c]),
                        )

            for sol in dataset.get("soluciones", {}).get("soluciones", []):
                sol_code = sol["sol_id"]
                sol_uid = f"{emp_id}__{sol_code}"
                self.conn.execute(
                    """
                    INSERT OR REPLACE INTO soluciones (
                        solucion_id, empresa_id, sol_codigo, prioridad, estrategia_origen,
                        titulo, descripcion, dominio_enterprise_os, entregable_esperado
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        sol_uid,
                        emp_id,
                        sol_code,
                        sol.get("prioridad", "P2"),
                        sol.get("estrategia_origen", ""),
                        sol.get("titulo", ""),
                        sol.get("descripcion", ""),
                        sol.get("dominio_enterprise_os", ""),
                        sol.get("entregable_esperado", ""),
                    ),
                )
                for p_code in sol.get("problemas_resueltos", []):
                    if p_code in prb_code_to_id:
                        self.conn.execute(
                            "INSERT OR IGNORE INTO solucion_problemas (solucion_id, problema_id) VALUES (?, ?)",
                            (sol_uid, prb_code_to_id[p_code]),
                        )

        # 3. Movimientos contables
        movs_to_load = movimientos if movimientos is not None else ctx.get("movimientos_reales", [])
        movs_loaded = 0
        for mov in movs_to_load:
            mov_copy = dict(mov)
            if not mov_copy.get("stakeholder_id"):
                tercero_k = _norm_key(str(mov_copy.get("tercero") or mov_copy.get("tercero_nombre") or ""))
                if tercero_k in stk_name_to_id:
                    mov_copy["stakeholder_id"] = stk_name_to_id[tercero_k]
                elif mov_copy.get("stk_codigo") in stk_code_to_id:
                    mov_copy["stakeholder_id"] = stk_code_to_id[mov_copy["stk_codigo"]]
            self.register_accounting_movement(emp_id, mov_copy)
            movs_loaded += 1

        # 4. Indicadores KPI (Sustentabilidad, Sostenibilidad ESG + Pilares 6D)
        kpis_to_load = _default_sustainability_kpis(fecha_corte, ctx)
        with self.conn:
            for k in kpis_to_load:
                self.conn.execute(
                    """
                    INSERT OR REPLACE INTO indicadores_kpi (
                        empresa_id, fecha_corte, pilar, codigo_kpi, nombre,
                        formula_medicion, valor_actual, meta_100, unidad,
                        es_inverso, accion_rapida, esfuerzo_dias
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        emp_id,
                        str(k.get("fecha_corte") or fecha_corte)[:10],
                        str(k["pilar"]),
                        str(k["codigo_kpi"]),
                        str(k["nombre"]),
                        str(k.get("formula_medicion", "")),
                        float(k["valor_actual"]),
                        float(k["meta_100"]),
                        str(k.get("unidad", "%")),
                        1 if k.get("es_inverso") else 0,
                        str(k.get("accion_rapida", "")),
                        max(1, int(k.get("esfuerzo_dias", 7))),
                    ),
                )

        # 5. Registro de auditoría de la sincronización
        self.log_agent_action(
            empresa_id=emp_id,
            actor_id=role_to_actor["AGENTE_ESTRATEGICO"],
            skill_ejecutada="db_sync",
            tabla_objetivo="stakeholders,movimientos_contables,indicadores_kpi",
            registro_id=emp_id,
            impacto="Bajo",
            detalle=f"Sincronización SQLite: {len(stk_list)} stakeholders, {total_paneles} paneles 2x2, {movs_loaded} movimientos, {len(kpis_to_load)} KPIs.",
        )

        return {
            "status": "ok",
            "db_path": str(self.db_path),
            "empresa_id": emp_id,
            "razon_social": razon_social,
            "stakeholders_cargados": len(stk_list),
            "asignaciones_panel_2x2": total_paneles,
            "problemas_cargados": len(prb_list),
            "soluciones_cargadas": len(dataset.get("soluciones", {}).get("soluciones", [])),
            "movimientos_cargados": movs_loaded,
            "kpis_cargados": len(kpis_to_load),
            "roles_canonicos": len(CANONICAL_ROLES),
        }

    def run_query(self, query_name: str, empresa_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Ejecuta una consulta nombrada del catálogo `sql/queries_directivas.sql`."""
        resolved = QUERY_ALIASES.get(query_name, query_name)
        queries = load_named_queries(self.queries_path)
        if resolved not in queries:
            raise KeyError(f"Consulta no encontrada: '{query_name}'. Válidas: {sorted(queries.keys())}")
        sql = queries[resolved]
        rows = self.conn.execute(sql, {"empresa_id": empresa_id}).fetchall()
        return [dict(r) for r in rows]

    def run_all_executive_queries(self, empresa_id: Optional[str] = None) -> Dict[str, List[Dict[str, Any]]]:
        """Ejecuta todas las consultas directivas (Q1..Q6) y devuelve un diccionario estructurado."""
        queries = load_named_queries(self.queries_path)
        return {name: self.run_query(name, empresa_id=empresa_id) for name in queries}
