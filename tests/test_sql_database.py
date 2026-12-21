import json
import sqlite3
from datetime import date
from pathlib import Path

import pytest

from src.database import CANONICAL_ROLES, EnterpriseDatabase
from src.enterprise_agent import EnterpriseAgent


def _synthetic_dataset() -> dict:
    today = date.today().isoformat()
    return {
        "meta": {
            "version_motor": "1.1.0",
            "empresa": "Empresa Demo SQL SAS",
            "periodo": "2026-II",
            "nicho": "servicios",
        },
        "contexto_operativo": {
            "empresa": "Empresa Demo SQL SAS",
            "nicho": "servicios",
            "fecha_corte": today,
            "jurisdiccion": "Colombia",
            "clientes_pipeline": [
                {
                    "stk_codigo": "STK-01",
                    "segmento": "B2B",
                    "estado_conexion": "Activo",
                    "mrr_actual": 2000.0,
                    "ticket_anual_est": 24000.0,
                    "prob_conversion_pct": 100.0,
                    "tasa_retencion_pct": 90.0,
                    "dias_mora_cartera": 10,
                },
                {
                    "stk_codigo": "STK-02",
                    "segmento": "PYME",
                    "estado_conexion": "Propuesta",
                    "mrr_actual": 0.0,
                    "ticket_anual_est": 10000.0,
                    "prob_conversion_pct": 50.0,
                    "tasa_retencion_pct": 85.0,
                    "dias_mora_cartera": 0,
                },
            ],
            "movimientos_reales": [
                {
                    "id_movimiento": "MOV-001",
                    "fecha": today,
                    "tipo": "Ingreso",
                    "categoria": "Operativo",
                    "monto": 10000.0,
                    "tercero": "Clientes B2B Demo",
                    "stk_codigo": "STK-01",
                    "documento_soporte_id": "FIN_FAC_001.pdf",
                    "estado_conciliacion": "Conciliado",
                },
                {
                    "id_movimiento": "MOV-002",
                    "fecha": today,
                    "tipo": "Salida",
                    "categoria": "SaaS_Tech",
                    "monto": 1500.0,
                    "tercero": "Proveedor Cloud Demo",
                    "stk_codigo": "STK-04",
                    "documento_soporte_id": None,
                    "estado_conciliacion": "Pendiente",
                },
            ],
        },
        "stakeholders": {
            "total_stakeholders": 4,
            "total_asignaciones_panel": 5,
            "modo_multipanel": True,
            "stakeholders": [
                {
                    "stk_id": "STK-01",
                    "grupo": "Clientes B2B Demo",
                    "categoria": "Cliente",
                    "intereses_clave": "SLA y trazabilidad",
                    "problemas_percibidos": "Demoras",
                    "mandatos_recursos": "Poder de compra",
                    "estrategia_gestion": "Gestionar de cerca",
                    "poder_score": 4.5,
                    "interes_score": 4.5,
                    "cuadrante": "Promotores",
                    "cuadrantes": ["Promotores"],
                    "es_multipanel": False,
                    "capa_whatsapp": "Capa 2",
                    "correo_funcional": "soporte@[Dominio]",
                },
                {
                    "stk_id": "STK-02",
                    "grupo": "Clientes PYME Mixto",
                    "categoria": "Cliente",
                    "intereses_clave": "Bajo costo",
                    "problemas_percibidos": "Precio",
                    "mandatos_recursos": "Volumen agregado",
                    "estrategia_gestion": "Gestión diferenciada",
                    "poder_score": 3.5,
                    "interes_score": 4.2,
                    "cuadrante": "Promotores",
                    "cuadrantes": ["Promotores", "Defensores"],
                    "es_multipanel": True,
                    "nota_multipanel": "Promotor en contrato anual; Defensor en transaccional.",
                    "capa_whatsapp": "Capa 2",
                    "correo_funcional": "soporte@[Dominio]",
                },
                {
                    "stk_id": "STK-03",
                    "grupo": "Autoridad Tributaria Nacional",
                    "categoria": "Regulador",
                    "intereses_clave": "Cumplimiento fiscal",
                    "problemas_percibidos": "Omisiones",
                    "mandatos_recursos": "Sanciones y fiscalización DIAN",
                    "estrategia_gestion": "Mantener satisfechos",
                    "poder_score": 4.8,
                    "interes_score": 2.7,
                    "cuadrante": "Latentes",
                    "cuadrantes": ["Latentes"],
                    "es_multipanel": False,
                    "capa_whatsapp": "Capa 2",
                    "correo_funcional": "admin@[Dominio]",
                },
                {
                    "stk_id": "STK-04",
                    "grupo": "Proveedor Cloud Demo",
                    "categoria": "Proveedor",
                    "intereses_clave": "Continuidad SLA",
                    "problemas_percibidos": "Inactividad",
                    "mandatos_recursos": "Infraestructura cloud",
                    "estrategia_gestion": "Monitorear SLA",
                    "poder_score": 3.8,
                    "interes_score": 2.6,
                    "cuadrante": "Latentes",
                    "cuadrantes": ["Latentes"],
                    "es_multipanel": False,
                    "capa_whatsapp": "Capa 2",
                    "correo_funcional": "facturacion@[Dominio]",
                },
            ],
        },
        "problemas": {
            "problemas": [
                {
                    "prb_id": "PRB-01",
                    "tipo": "Problema_Central",
                    "severidad": "ROJO",
                    "titulo": "Fragmentación de datos",
                    "descripcion": "Sin SQL central.",
                    "dominio_enterprise_os": "06_Software_y_Automatizacion",
                    "fuente": "Marco Lógico",
                    "stakeholders_afectados": ["STK-01", "STK-02"],
                }
            ]
        },
        "soluciones": {
            "soluciones": [
                {
                    "sol_id": "SOL-01",
                    "prioridad": "P1",
                    "estrategia_origen": "DOFA_FO",
                    "titulo": "Base relacional SQL",
                    "descripcion": "Unificar stakeholders, roles y finanzas.",
                    "dominio_enterprise_os": "06_Software_y_Automatizacion",
                    "entregable_esperado": "sql/schema_sqlite.sql",
                    "problemas_resueltos": ["PRB-01"],
                }
            ]
        },
    }


def test_sql_database_constraints_multipanel_and_queries(tmp_path: Path):
    db_path = tmp_path / "test_enterprise.db"
    dataset = _synthetic_dataset()

    with EnterpriseDatabase(db_path=db_path) as db:
        res = db.sync_from_strategic_dataset(dataset, nit="900000000-1", moneda="COP")
        assert res["stakeholders_cargados"] == 4
        assert res["asignaciones_panel_2x2"] == 5
        assert res["movimientos_cargados"] == 2
        assert res["roles_canonicos"] == len(CANONICAL_ROLES)

        emp_id = res["empresa_id"]

        # Invariante SQL 1: Prohibir Conciliado sin documento_soporte_id
        with pytest.raises(sqlite3.IntegrityError):
            db.register_accounting_movement(
                emp_id,
                {
                    "id_movimiento": "MOV-BAD",
                    "fecha": date.today().isoformat(),
                    "tipo": "Salida",
                    "categoria": "Operativo",
                    "monto": 500.0,
                    "tercero": "Demo",
                    "documento_soporte_id": None,
                    "estado_conciliacion": "Conciliado",
                },
            )

        # Invariante SQL 2: Prohibir acción de agente Alto impacto sin aprobado_por
        with pytest.raises(sqlite3.IntegrityError):
            db.log_agent_action(
                empresa_id=emp_id,
                actor_id=f"{emp_id}__AGT-FIN-01",
                skill_ejecutada="conciliar_pago",
                tabla_objetivo="movimientos_contables",
                registro_id="MOV-002",
                impacto="Alto",
                aprobado_por=None,
            )

        # Consultas Q1..Q6
        all_q = db.run_all_executive_queries(empresa_id=emp_id)
        q1 = all_q["Q1_salud_financiera_actual"][0]
        assert q1["caja_disponible"] == 8500.0
        assert q1["movs_conciliados"] == 1
        assert q1["movs_pendientes_soporte"] == 1

        q2 = all_q["Q2_proyeccion_crecimiento_clientes"][0]
        assert q2["clientes_activos"] == 1
        assert q2["clientes_en_pipeline"] == 1
        assert q2["concentracion_mayor_cliente_pct"] == 100.0
        assert "DIVERSIFICAR" in q2["estado_concentracion"]
        # Activo: 2000*12*0.9 = 21600; Propuesta: 10000*0.5 = 5000 => 26600
        assert q2["ingreso_proyectado_12m"] == 26600.0

        q3 = all_q["Q3_stakeholders_multipanel_y_poderes"]
        assert len(q3) == 4
        pyme = next(r for r in q3 if r["stk_codigo"] == "STK-02")
        assert pyme["es_multipanel"] == "Sí"
        assert pyme["total_paneles"] == 2
        assert "Promotores" in pyme["cuadrantes_2x2"] and "Defensores" in pyme["cuadrantes_2x2"]

        q4 = all_q["Q4_roles_agente_y_auditoria_hitl"]
        assert len(q4) == 6
        est_role = next(r for r in q4 if r["codigo_rol"] == "AGENTE_ESTRATEGICO")
        assert est_role["acciones_bajo_impacto"] == 1

        q5 = all_q["Q5_ataque_rapido_sostenibilidad_sustentabilidad_100"]
        assert len(q5) >= 6
        assert q5[0]["puntaje_ataque_rapido"] >= q5[-1]["puntaje_ataque_rapido"]

        q6 = all_q["Q6_resumen_ejecutivo_por_pilar"]
        assert len(q6) == 2


def test_agent_db_sync_and_query_integration(tmp_path: Path):
    ds_path = tmp_path / "dataset.json"
    db_path = tmp_path / "agent.db"
    summary_path = tmp_path / "summary.json"
    ds_path.write_text(json.dumps(_synthetic_dataset(), ensure_ascii=False), encoding="utf-8")

    agent = EnterpriseAgent()
    sync_res = agent.sincronizar_base_datos_sql(
        db_path=db_path,
        dataset_path=ds_path,
        nit="900111222-3",
        moneda="COP",
        export_summary_path=summary_path,
    )
    assert sync_res["status"] == "ok"
    assert summary_path.exists()

    q_res = agent.consultar_base_datos_sql(db_path=db_path, query_name="ataque_100")
    assert "ataque_100" in q_res
    assert len(q_res["ataque_100"]) >= 6
