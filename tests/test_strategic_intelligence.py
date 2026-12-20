import json
import zipfile
from pathlib import Path

import openpyxl

from skills.corporate_report_generator import CorporateReportGenerator
from skills.strategic_intelligence import StrategicIntelligenceEngine
from src.enterprise_agent import EnterpriseAgent


def _build_synthetic_research_zip(tmp_path: Path) -> Path:
    src_dir = tmp_path / "src_research"
    src_dir.mkdir(parents=True, exist_ok=True)

    # 1. STAKEHOLDERS.xlsx
    wb_stk = openpyxl.Workbook()
    ws = wb_stk.active
    ws.title = "Sheet1"
    ws.append([
        "Grupo (Stakeholder)",
        "Intereses Clave",
        "Problemas Percibidos",
        "Mandatos / Recursos",
        "Estrategia de Participación",
        "Estrategia de Gestión",
        "Personas o Instituciones",
    ])
    ws.append([
        "Gerencia y Socios",
        "Rentabilidad y control digitalizado",
        "Datos dispersos en hojas sueltas",
        "Capital y patrocinio, tomador de decisiones",
        "Comité quincenal",
        "Gestionar de cerca con KPIs",
        "Dirección General",
    ])
    ws.append([
        "Clientes PYME",
        "Cumplimiento a bajo costo",
        "Demoras en cotización y entrega",
        "Volumen agregado",
        "Encuestas de satisfacción",
        "Mantener informados",
        "Sector PYME",
    ])
    ws.append([
        "Autoridad Reguladora",
        "Cumplimiento normativo estricto",
        "Informalidad documental",
        "Poder de inspección y sanciones IVC",
        "Vigilancia normativa",
        "Gestionar de cerca",
        "Regulador Nacional",
    ])
    ws.append([
        "Autoridad Transporte",
        "Seguridad vial corporativa",
        "Planes incompletos",
        "Resolución sectorial",
        "Actualización técnica",
        "Mantener satisfechos",
        "Ministerio Sectorial",
    ])
    wb_stk.save(src_dir / "STAKEHOLDERS.xlsx")

    # 2. Matriz Poder vs. Interés.xlsx (Clientes PYME multi-panel y Autoridad Transporte huérfano)
    wb_mat = openpyxl.Workbook()
    ws_m = wb_mat.active
    ws_m.append(["Cuadrante", "Grupo (Stakeholder)"])
    ws_m.append(["Promotores (Alto Poder / Alto Interés)", "Gerencia y Socios, Clientes PYME, Autoridad Reguladora"])
    ws_m.append(["Defensores (Bajo Poder / Alto Interés)", "Clientes PYME"])
    wb_mat.save(src_dir / "Matriz Poder vs. Interés.xlsx")

    # 3. MARCO_LOGICO.xlsx
    wb_ml = openpyxl.Workbook()
    ws_p = wb_ml.active
    ws_p.title = "Arbol_problemas"
    ws_p.append(["EFECTOS INDIRECTOS", "Menor rentabilidad y riesgo reputacional"])
    ws_p.append(["EFECTOS DIRECTOS", "Reprocesos en facturación y retrasos de entrega"])
    ws_p.append(["TRONCO: PROBLEMA CENTRAL", "Operación fragmentada sin sistema de datos integrado."])
    ws_p.append(["CAUSAS DIRECTAS", "Inexistencia de modelo UML unificado. ¿Por qué? → Falta de arquitectura."])
    ws_p.append(["CAUSAS INDIRECTAS", "Crecimiento reactivo sin estándar documental."])

    ws_o = wb_ml.create_sheet("Arbol_objetivos")
    ws_o.append(["FINES INDIRECTOS", "Crecimiento sostenible y escalabilidad"])
    ws_o.append(["FINES DIRECTOS", "Trazabilidad completa de clientes y facturas"])
    ws_o.append(["TRONCO: OBJETIVO GENERAL", "Implementar arquitectura modular integrada Enterprise-OS."])
    ws_o.append(["MEDIOS DIRECTOS", "Estandarizar modelo de datos, CRM y matriz normativa."])
    ws_o.append(["MEDIOS INDIRECTOS", "Definir gobierno de datos y capacitación."])
    wb_ml.save(src_dir / "MARCO_LOGICO.xlsx")

    # 4. PESTEL.xlsx
    wb_pes = openpyxl.Workbook()
    ws_pes = wb_pes.active
    ws_pes.append(["Factor", "Impacto", "Tendencia", "Análisis", "Implicación"])
    ws_pes.append(["Legal", "Altamente determinante", "Más estricta", "Exigencia de cumplimiento y Habeas Data", "Mantener matriz legal versionada"])
    ws_pes.append(["Tecnológico", "Positivo", "Acelerada", "Adopción cloud e IA aplicada", "Automatizar alertas y tablero web"])
    wb_pes.save(src_dir / "PESTEL.xlsx")

    # 5. DOFA.xlsx
    wb_dofa = openpyxl.Workbook()
    ws_d = wb_dofa.active
    ws_d.append(["", "Positivas", "Negativas"])
    ws_d.append(["Internas", "Fortalezas\n- Portafolio integral", "Debilidades\n- Procesos manuales\n- Baja trazabilidad"])
    ws_d.append(["Externas", "Oportunidades\n- Demanda digitalización", "Amenazas\n- Riesgo de sanciones"])
    ws_d.append(["ESTRATEGIAS", "FO: Paquetes anuales integrados.\nDO: Automatizar trazabilidad documental.\nFA: Diferenciación por evidencia.\nDA: Gobierno de datos previo."])
    wb_dofa.save(src_dir / "DOFA.xlsx")

    # 6. ALTERNATIVAS_ESTRATEGICAS.xlsx
    wb_alt = openpyxl.Workbook()
    ws_a = wb_alt.active
    ws_a.append(["ID", "Alternativa", "Descripción", "Costo", "Impacto", "Sostenibilidad", "Viabilidad Técnica", "Aceptación Social", "TOTAL"])
    ws_a.append(["A", "Desarrollo modular propio", "Plataforma propia con UML central", "4", "5", "4", "4", "5", "22"])
    ws_a.append(["C", "Desarrollo por fases MVP", "Despliegue incremental CRM + Facturación", "3", "4", "4", "5", "5", "21"])
    ws_a.append(["RECOMENDACIÓN FINAL:", "Diseñar arquitectura modular por fases y comprar facturación electrónica."])
    ws_a.append(["SECUENCIA RECOMENDADA:", "1) Procesos y UML\n2) CRM y Tablero\n3) Módulos de cumplimiento"])
    wb_alt.save(src_dir / "ALTERNATIVAS_ESTRATEGICAS.xlsx")

    zip_path = tmp_path / "investigacion_demo.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        for file_p in src_dir.glob("*.xlsx"):
            zf.write(file_p, arcname=f"PANELES/{file_p.name}")
    return zip_path


def test_strategic_intelligence_multipanel_default_diffs_and_anonymizes(tmp_path: Path):
    zip_path = _build_synthetic_research_zip(tmp_path)
    ctx_path = tmp_path / "contexto.json"
    ctx_path.write_text(
        json.dumps(
            {
                "empresa": "Empresa Demo Alfa SAS",
                "periodo": "2026-II",
                "nicho": "servicios",
                "identificadores_anonimizacion": {"Empresa Demo Alfa SAS": "[Nombre_Empresa]"},
                "extra_stakeholders": [
                    {
                        "grupo": "Entidad Bancaria Corporativa",
                        "intereses_clave": "Vinculación segura y cumplimiento SARLAFT",
                        "problemas_percibidos": "Formularios incompletos",
                        "mandatos_recursos": "Apertura de cuenta y recaudo",
                        "estrategia_participacion": "Radicación documental",
                        "estrategia_gestion": "Mantener satisfechos",
                        "cuadrantes": ["Latentes", "Promotores"],
                        "nota_multipanel": "Promotor durante onboarding y Latente en operación estable.",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    engine = StrategicIntelligenceEngine()
    dataset = engine.analyze(source_path=zip_path, context_path=ctx_path)

    stk_block = dataset["stakeholders"]
    # 4 de Excel + 1 de contexto = 5 únicos; PYME en 2 paneles y Banco en 2 paneles => 7 asignaciones
    assert stk_block["modo_multipanel"] is True
    assert stk_block["total_stakeholders"] == 5
    assert stk_block["total_asignaciones_panel"] == 7

    pyme = next(s for s in stk_block["stakeholders"] if "PYME" in s["grupo"])
    assert pyme["cuadrantes"] == ["Promotores", "Defensores"]
    assert pyme["es_multipanel"] is True
    assert any(s["grupo"] == pyme["grupo"] for s in stk_block["matriz_poder_interes"]["Promotores"])
    assert any(s["grupo"] == pyme["grupo"] for s in stk_block["matriz_poder_interes"]["Defensores"])

    banco = next(s for s in stk_block["stakeholders"] if "Bancaria" in s["grupo"])
    assert banco["cuadrantes"] == ["Promotores", "Latentes"]
    assert banco["es_multipanel"] is True

    audit = stk_block["auditoria_matriz"]
    assert audit["duplicados_resueltos"] == []
    assert len(audit["actores_multipanel"]) == 2
    assert "Autoridad Transporte" in audit["huerfanos_clasificados"]
    assert "Entidad Bancaria Corporativa" in audit["agregados_desde_contexto"]

    # Problemas, soluciones y conciliación
    assert dataset["problemas"]["total_problemas"] >= 4
    assert dataset["soluciones"]["total_soluciones"] >= 5
    assert "Alternativa A" in dataset["soluciones"]["conciliacion_estrategica"]
    assert len(dataset["soluciones"]["backlog_accionable"]) > 0

    # Diff contra corte previo simulado (sin el actor de contexto y en modo single-quadrant)
    prev_dataset = engine.analyze(source_path=zip_path, allow_multi_quadrant=False)
    diff = engine.diff_reports(dataset, prev_dataset)
    assert "Entidad Bancaria Corporativa" in diff["nuevos_stakeholders"]
    assert any("PYME" in c["grupo"] for c in diff["cambios_cuadrante"])

    # Anonimización
    anon = engine.analyze(source_path=zip_path, context_path=ctx_path, anonymize=True)
    assert anon["meta"]["empresa"] == "[Nombre_Empresa]"


def test_single_quadrant_consolidation_mode_optional(tmp_path: Path):
    zip_path = _build_synthetic_research_zip(tmp_path)
    engine = StrategicIntelligenceEngine()
    dataset = engine.analyze(source_path=zip_path, allow_multi_quadrant=False)

    stk_block = dataset["stakeholders"]
    assert stk_block["modo_multipanel"] is False
    assert stk_block["total_stakeholders"] == 4
    assert stk_block["total_asignaciones_panel"] == 4
    assert len(stk_block["auditoria_matriz"]["duplicados_resueltos"]) == 1
    assert "Clientes PYME" in stk_block["auditoria_matriz"]["duplicados_resueltos"][0]["grupo"]
    assert stk_block["auditoria_matriz"]["actores_multipanel"] == []


def test_corporate_report_generator_and_agent_cli(tmp_path: Path):
    zip_path = _build_synthetic_research_zip(tmp_path)
    out_dir = tmp_path / "reportes_demo"

    agent = EnterpriseAgent()
    res = agent.ejecutar_inteligencia_estrategica(
        source_path=zip_path,
        output_dir=out_dir,
        fecha_corte="2026-12-17",
    )
    assert res["status"] == "ok"
    assert res["modo_multipanel"] is True
    assert res["asignaciones_panel"] == 5  # 4 únicos + Clientes PYME en 2 paneles
    archivos = res["archivos_generados"]
    for key in (
        "mapa_stakeholders_docx",
        "informe_semestral_docx",
        "matriz_analitica_xlsx",
        "panel_ejecutivo_html",
        "memoria_metodologica_docx",
        "memoria_metodologica_md",
        "dataset_json",
    ):
        assert Path(archivos[key]).exists()

    # Verificar pestañas y columnas multi-panel del Excel generado
    wb = openpyxl.load_workbook(archivos["matriz_analitica_xlsx"])
    assert wb.sheetnames == [
        "01_Mapa_Stakeholders",
        "02_Matriz_Poder_Interes",
        "03_Arbol_Problemas_y_Causas",
        "04_PESTEL_y_DOFA",
        "05_Soluciones_y_Alternativas",
        "06_Trazabilidad_y_Backlog",
    ]
    ws_stk = wb["01_Mapa_Stakeholders"]
    headers = [c.value for c in ws_stk[1]]
    assert "Cuadrantes_2x2" in headers
    assert "Es_MultiPanel" in headers

    # Verificar uso de tokens de diseño y etiqueta Multi-Panel en HTML
    html_text = Path(archivos["panel_ejecutivo_html"]).read_text(encoding="utf-8")
    assert "#0F4C5C" in html_text
    assert "Multi-Panel" in html_text

    # Verificar conversor markdown_to_branded_docx y plantilla JSON reutilizable
    gen = CorporateReportGenerator()
    assert gen.colors["primary"] == "#0F4C5C"
    docx_skill = gen.markdown_to_branded_docx(
        md_path=Path("skills/skill_inteligencia_estrategica.md"),
        docx_path=tmp_path / "skill_test.docx",
        title="Skill Test",
        subtitle="Subtitulo Test",
    )
    assert docx_skill.exists() and docx_skill.stat().st_size > 5000

    tpl_path = Path("config/templates/contexto_estrategico_plantilla.json")
    assert tpl_path.exists()
    tpl = json.loads(tpl_path.read_text(encoding="utf-8"))
    assert tpl["empresa"] == "[Nombre_Empresa]"
    assert any(isinstance(s.get("cuadrantes"), list) and len(s["cuadrantes"]) >= 2 for s in tpl["extra_stakeholders"])
