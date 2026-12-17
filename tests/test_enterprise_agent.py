import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from skills.change_manager import ChangeManager
from src.enterprise_agent import (
    VALID_NICHOS,
    DocumentoCorporativo,
    EnterpriseAgent,
)
from src.google_workspace import GoogleWorkspaceConnector


@pytest.mark.parametrize("nicho", VALID_NICHOS)
def test_onboard_all_five_blueprints(tmp_path: Path, nicho: str):
    agent = EnterpriseAgent()
    out_dir = tmp_path / f"empresa_{nicho}"
    res = agent.onboard_company(
        nombre_empresa=f"Empresa Demo {nicho}",
        nicho=nicho,
        correo_principal="contacto@empresademo.co",
        jurisdiccion="Colombia",
        output_dir=out_dir,
    )
    assert res["nicho"] == nicho
    assert (out_dir / "00_Contexto_Corporativo" / "01_Gobierno_y_Ficha_Maestra" / "Ficha_Maestra.json").exists()
    assert (out_dir / "00_Contexto_Corporativo" / "01_Gobierno_y_Ficha_Maestra" / "correos_funcionales.json").exists()
    assert (out_dir / "07_Operacion_Comercial_y_KPIs" / "01_Tableros_e_Indicadores" / "Registro_Proyectos_y_Tareas.json").exists()
    assert (out_dir / "07_Operacion_Comercial_y_KPIs" / "01_Tableros_e_Indicadores" / "Historial_Cambios_y_Versiones.json").exists()
    assert len(res["kpis"]["indicadores"]) == 6


def test_email_mirror_custom_domain_and_alias_mode():
    agent = EnterpriseAgent()

    propio = agent.generar_mapa_correos("direccion@empresamodelo.co")
    assert propio["modo"] == "dominio_propio"
    assert propio["requiere_migracion_dominio"] is False
    assert propio["cuentas"]["admin"] == "admin@empresamodelo.co"
    assert propio["cuentas"]["infra"] == "infra@empresamodelo.co"
    assert propio["cuentas"]["dev"] == "dev@empresamodelo.co"
    assert propio["cuentas"]["facturacion"] == "facturacion@empresamodelo.co"
    assert propio["cuentas"]["soporte"] == "soporte@empresamodelo.co"

    alias = agent.generar_mapa_correos("proyecto.inicial@gmail.com")
    assert alias["modo"] == "fase_inicial_alias"
    assert alias["requiere_migracion_dominio"] is True
    assert alias["cuentas"]["admin"] == "proyecto.inicial+admin@gmail.com"
    assert alias["cuentas"]["infra"] == "proyecto.inicial+infra@gmail.com"
    assert alias["cuentas"]["dev"] == "proyecto.inicial+dev@gmail.com"
    assert alias["cuentas"]["facturacion"] == "proyecto.inicial+facturacion@gmail.com"
    assert alias["cuentas"]["soporte"] == "proyecto.inicial+soporte@gmail.com"


def test_cross_validation_ccb_rut_banca_and_60_90_day_alerts():
    agent = EnterpriseAgent()
    base = {
        "razon_social": "[Nombre_Empresa]",
        "nit": "900000000-1",
        "direccion": "Calle 10 # 20-30",
        "telefono": "+57 3000000000",
        "correo": "admin@[Dominio]",
        "representante_legal": "[Representante_Legal]",
    }
    hoy = date(2026, 12, 17)

    # Caso consistente y CCB fresco (<60 días)
    ok_res = agent.validar_consistencia_maestra(
        {"CCB": dict(base), "RUT": dict(base), "Banca": dict(base)},
        fecha_expedicion_ccb=hoy - timedelta(days=30),
        hoy=hoy,
    )
    assert ok_res["consistente"] is True
    assert ok_res["bloqueo_operativo"] is False
    assert ok_res["alerta_ccb"]["semaforo"] == "VERDE"

    # Caso alerta preventiva CCB >= 60 días
    amber_res = agent.validar_consistencia_maestra(
        {"CCB": dict(base), "RUT": dict(base), "Banca": dict(base)},
        fecha_expedicion_ccb=hoy - timedelta(days=65),
        hoy=hoy,
    )
    assert amber_res["alerta_ccb"]["semaforo"] == "AMBAR"
    assert amber_res["bloqueo_operativo"] is False

    # Caso bloqueo CCB >= 90 días y discrepancia de dirección
    bad_banca = dict(base)
    bad_banca["direccion"] = "Carrera 99 # 1-10"
    red_res = agent.validar_consistencia_maestra(
        {"CCB": dict(base), "RUT": dict(base), "Banca": bad_banca},
        fecha_expedicion_ccb=hoy - timedelta(days=95),
        hoy=hoy,
    )
    assert red_res["consistente"] is False
    assert red_res["bloqueo_operativo"] is True
    assert red_res["alerta_ccb"]["semaforo"] == "ROJO"
    assert any(d["campo"] == "direccion" for d in red_res["discrepancias"])


def test_kpis_6d_and_sustainability_radar():
    agent = EnterpriseAgent()
    res = agent.calcular_kpis_seis_dimensiones(
        metricas={
            "identidad_marca_pct": 95,
            "legal_cumplimiento_pct": 100,
            "runway_meses": 2.1,
            "sostenibilidad_esg_pct": 90,
            "inventario_disponibilidad_pct": 98,
            "desviacion_costos_pct": 4.0,
            "concentracion_cliente_max_pct": 42.0,
            "cartera_mora_max_dias": 65,
        },
        nicho="tecnologia_saas",
    )
    semaforos = {k["dimension"]: k["semaforo"] for k in res["indicadores"]}
    assert semaforos["Identidad & Marca"] == "VERDE"
    assert semaforos["Legal & Cumplimiento"] == "VERDE"
    assert semaforos["Financiero & Runway"] == "ROJO"
    assert semaforos["Costos & SaaS"] == "VERDE"
    assert res["radar_sustentabilidad"]["estado_global"] == "ROJO"
    areas_alerta = {a["area"] for a in res["radar_sustentabilidad"]["alertas"]}
    assert {"Concentración de Cliente", "Runway Financiero", "Cartera Vencida"}.issubset(areas_alerta)


def test_document_naming_convention_and_google_local_connector(tmp_path: Path):
    doc = DocumentoCorporativo(
        codigo_area="FIN",
        tipo_doc="POL",
        descripcion="PoliticaReembolsos",
        fecha_emision=date(2026, 12, 16),
        version=1,
    )
    nombre = doc.nombre_estandar()
    assert nombre == "FIN_POL_PoliticaReembolsos_2026-12-16_v1.pdf"

    connector = GoogleWorkspaceConnector(sync_mode="local", local_store_dir=tmp_path / "store")
    agent = EnterpriseAgent(connector=connector)
    assert agent.validar_nomenclatura_documento(nombre)["valido"] is True
    assert agent.validar_nomenclatura_documento("archivo_mal_nombrado.pdf")["valido"] is False

    bp = agent.load_blueprint("servicios")
    res_proj = agent.sincronizar_proyectos_y_tareas(bp["backlog_onboarding"])
    assert res_proj["mode"] == "local"
    assert res_proj["rows_count"] == len(bp["backlog_onboarding"])
    assert len(connector.read_proyectos_y_tareas()) == len(bp["backlog_onboarding"])

    cm = ChangeManager(
        root_dir=tmp_path,
        registry_path=tmp_path / "chg.json",
        backups_dir=tmp_path / "backups",
    )
    cm.create_ticket(
        tipo_cambio="Redes",
        solicitante="Marketing",
        descripcion_antes="A",
        descripcion_despues="B",
        archivos_impactados=["plan.md"],
    )
    res_chg = agent.sincronizar_historial_cambios(cm)
    assert res_chg["rows_count"] == 1
    rows_chg = connector.read_historial_cambios()
    assert len(rows_chg) == 1
    assert rows_chg[0]["CHG_ID"].startswith("CHG-")

    cont = agent.construir_contabilidad_desde_blueprint("servicios", moneda="USD")
    res_acct = agent.sincronizar_contabilidad(cont)
    assert res_acct["rows_count"] == len(cont.movimientos)
    rows_acct = connector.read_registro_contable()
    assert len(rows_acct) == len(cont.movimientos)
    assert rows_acct[0]["ID_Movimiento"].startswith("MOV-")


def test_onboard_v21_creates_whatsapp_accounts_and_accounting_files(tmp_path: Path):
    agent = EnterpriseAgent()
    out_dir = tmp_path / "demo_v21"
    res = agent.onboard_company(
        nombre_empresa="Empresa V21 Demo",
        nicho="servicios",
        correo_principal="contacto@demov21.co",
        output_dir=out_dir,
    )
    assert res["dominios_modelo"] >= 8
    assert (out_dir / "00_Contexto_Corporativo" / "02_Asistente_Directivo_IA" / "whatsapp_3_capas.json").exists()
    assert (out_dir / "06_Software_y_Automatizacion" / "02_Licencias_y_Accesos" / "cuentas_acceso.json").exists()
    assert (out_dir / "03_Banca_y_Finanzas" / "03_Contabilidad_y_Estados" / "Registro_Contable_Ingresos_Salidas.json").exists()

