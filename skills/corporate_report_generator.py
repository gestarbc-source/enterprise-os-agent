#!/usr/bin/env python3
"""Generador de Informes Corporativos gobernado por config/design_tokens.json.

Produce a partir del dataset JSON de `strategic_intelligence.py`:
1) Mapa de Stakeholders y Matriz Poder vs. Interés (.docx + .html)
2) Matriz Analítica Multi-Pestaña (.xlsx con 6 pestañas corporativas)
3) Informe Semestral de Gestión e Inteligencia Estratégica (.docx + .html listo para PDF)
4) Memoria Metodológica — Cómo se realizó (.docx + .md)
"""

from __future__ import annotations

import argparse
import html
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from docx import Document as DocxDocument
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from docx.shared import Inches, Pt, RGBColor

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_TOKENS_PATH = ROOT_DIR / "config" / "design_tokens.json"


def _hex_to_rgb(hex_color: str) -> RGBColor:
    clean = hex_color.lstrip("#")
    return RGBColor(int(clean[0:2], 16), int(clean[2:4], 16), int(clean[4:6], 16))


def _hex_bare(hex_color: str) -> str:
    return hex_color.lstrip("#").upper()


def _slug(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]+", "-", value.strip()).strip("-")
    return cleaned or "Empresa"


def _set_cell_bg(cell: Any, hex_bare: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_bare}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _format_docx_table(table: Any, headers: List[str], rows: List[List[Any]], primary_hex: str, subtle_hex: str) -> None:
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"
    hdr_cells = table.rows[0].cells
    for idx, h_text in enumerate(headers):
        cell = hdr_cells[idx]
        cell.text = ""
        run = cell.paragraphs[0].add_run(str(h_text))
        run.bold = True
        run.font.size = Pt(9)
        run.font.color.rgb = RGBColor(255, 255, 255)
        _set_cell_bg(cell, _hex_bare(primary_hex))

    for r_idx, row_vals in enumerate(rows):
        row_cells = table.add_row().cells
        bg = _hex_bare(subtle_hex) if r_idx % 2 == 1 else "FFFFFF"
        for c_idx, val in enumerate(row_vals):
            cell = row_cells[c_idx]
            cell.text = ""
            run = cell.paragraphs[0].add_run(str(val if val is not None else ""))
            run.font.size = Pt(8.5)
            _set_cell_bg(cell, bg)


def _format_cuadrantes(s: Dict[str, Any]) -> str:
    cuads = s.get("cuadrantes") or [s["cuadrante"]]
    return " + ".join(cuads)


class CorporateReportGenerator:
    """Genera entregables corporativos DOCX, XLSX, HTML y MD usando design_tokens.json."""

    def __init__(self, tokens_path: Path = DEFAULT_TOKENS_PATH) -> None:
        self.tokens_path = Path(tokens_path)
        self.tokens = json.loads(self.tokens_path.read_text(encoding="utf-8"))
        self.colors = self.tokens["colors"]
        self.semaforos = self.tokens["kpi_semaforos"]

    def _new_docx(self, title: str, subtitle: str) -> DocxDocument:
        doc = DocxDocument()
        for section in doc.sections:
            section.top_margin = Inches(0.7)
            section.bottom_margin = Inches(0.7)
            section.left_margin = Inches(0.75)
            section.right_margin = Inches(0.75)

        normal_style = doc.styles["Normal"]
        normal_style.font.name = "Calibri"
        normal_style.font.size = Pt(10)
        normal_style.font.color.rgb = _hex_to_rgb(self.colors["text_primary"])

        p_eye = doc.add_paragraph()
        r_eye = p_eye.add_run("ENTERPRISE-OS AGENT · GOBERNANZA CORPORATIVA")
        r_eye.bold = True
        r_eye.font.size = Pt(8.5)
        r_eye.font.color.rgb = _hex_to_rgb(self.colors["accent"])

        p_title = doc.add_paragraph()
        r_title = p_title.add_run(title)
        r_title.bold = True
        r_title.font.size = Pt(18)
        r_title.font.color.rgb = _hex_to_rgb(self.colors["primary"])

        p_sub = doc.add_paragraph()
        r_sub = p_sub.add_run(subtitle)
        r_sub.font.size = Pt(10.5)
        r_sub.font.color.rgb = _hex_to_rgb(self.colors["text_muted"])

        return doc

    def _add_h2(self, doc: DocxDocument, text: str) -> None:
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(12)
        p.paragraph_format.space_after = Pt(4)
        run = p.add_run(text)
        run.bold = True
        run.font.size = Pt(13)
        run.font.color.rgb = _hex_to_rgb(self.colors["primary"])

    def _add_h3(self, doc: DocxDocument, text: str) -> None:
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(2)
        run = p.add_run(text)
        run.bold = True
        run.font.size = Pt(11)
        run.font.color.rgb = _hex_to_rgb(self.colors["secondary"])

    def generate_stakeholder_map_docx(self, dataset: Dict[str, Any], out_path: Path) -> Path:
        meta = dataset["meta"]
        empresa = meta.get("empresa", "[Nombre_Empresa]")
        periodo = meta.get("periodo", "2026-II")
        stk_block = dataset["stakeholders"]
        stks = stk_block["stakeholders"]
        matriz = stk_block["matriz_poder_interes"]
        audit = stk_block["auditoria_matriz"]
        total_asig = stk_block.get("total_asignaciones_panel", sum(len(v) for v in matriz.values()))
        modo_mp = stk_block.get("modo_multipanel", True)
        actores_mp = audit.get("actores_multipanel", [])

        doc = self._new_docx(
            title=f"Mapa de Stakeholders y Matriz Poder vs. Interés — {empresa}",
            subtitle=f"Corte: {periodo} | Stakeholders Únicos: {len(stks)} | Asignaciones en Paneles 2x2: {total_asig} | Nomenclatura Enterprise-OS",
        )

        self._add_h2(doc, "1. Resumen Ejecutivo y Auditoría de Consistencia 2x2 (Multi-Panel)")
        if modo_mp:
            doc.add_paragraph(
                f"Este documento consolida los {len(stks)} grupos de interés únicos identificados para {empresa} "
                f"({total_asig} ubicaciones activas en los 4 paneles de la Matriz Poder vs. Interés), cruzando los insumos "
                "históricos de investigación estratégica con la operación societaria, fiscal, bancaria y tecnológica vigente. "
                "Se habilitó la regla Multi-Panel 2x2: un mismo stakeholder puede participar simultáneamente en distintos "
                "cuadrantes cuando agrupa subsegmentos con distinto nivel de poder contractual o ejerce roles duales según la fase del proyecto."
            )
            doc.add_paragraph(
                f"• Stakeholders Multi-Panel activos (presentes en 2+ cuadrantes): {len(actores_mp)}"
            )
            for mp in actores_mp:
                cuads_txt = " + ".join(mp["cuadrantes"])
                doc.add_paragraph(
                    f"   - {mp['stk_id']} {mp['grupo']} [{cuads_txt}]: {mp.get('nota', 'Gestión diferenciada por subsegmento o rol.')}"
                )
        else:
            doc.add_paragraph(
                f"Este documento consolida los {len(stks)} grupos de interés identificados para {empresa}, "
                "ejecutado en modo de cuadrante único (--single-quadrant)."
            )
        if audit.get("duplicados_resueltos"):
            doc.add_paragraph(
                f"• Duplicados consolidados a cuadrante único: {len(audit.get('duplicados_resueltos', []))}"
            )
            for dup in audit.get("duplicados_resueltos", []):
                doc.add_paragraph(
                    f"   - {dup['grupo']}: aparecía en {dup['cuadrantes_previos']} -> consolidado por puntaje."
                )
        doc.add_paragraph(
            f"• Huérfanos clasificados desde tabla maestra: {len(audit.get('huerfanos_clasificados', []))}"
        )
        for h in audit.get("huerfanos_clasificados", []):
            doc.add_paragraph(f"   - {h}: clasificado según mandato regulatorio e interés.")
        if audit.get("agregados_desde_contexto"):
            doc.add_paragraph(
                "• Actores institucionales incorporados del ciclo de formalización vigente: "
                + ", ".join(audit["agregados_desde_contexto"])
            )

        self._add_h2(doc, "2. Distribución en Matriz Poder vs. Interés (2x2)")
        doc.add_paragraph(
            f"Total de stakeholders únicos: {len(stks)} | Total de asignaciones en paneles 2x2: {total_asig}. "
            "Los grupos marcados con [Multi-Panel] participan en más de un cuadrante y reciben gestión diferenciada."
        )
        quad_rows = []
        acciones = {
            "Promotores": "Gestionar de cerca (comités, seguimiento continuo, compliance estricto)",
            "Latentes": "Mantener satisfechos (reportes de cumplimiento, alertas y SLA formal)",
            "Defensores": "Mantener informados (comunicación periódica, portales y capacitación)",
            "Indiferentes": "Monitorear (benchmarking y vigilancia periódica)",
        }
        for q_name in ("Promotores", "Latentes", "Defensores", "Indiferentes"):
            items = matriz.get(q_name, [])
            nombres = "; ".join(
                f"{s['stk_id']} {s['grupo']}{' [Multi-Panel]' if s.get('es_multipanel') else ''}"
                for s in items
            )
            quad_rows.append([f"{q_name} ({len(items)})", acciones[q_name], nombres or "Sin actores"])
        table_q = doc.add_table(rows=1, cols=3)
        _format_docx_table(
            table_q,
            ["Cuadrante", "Estrategia Directriz", "Stakeholders Asignados"],
            quad_rows,
            self.colors["primary"],
            self.colors["bg_elevated"],
        )

        self._add_h2(doc, "3. Catálogo Maestro de Stakeholders, Canal WhatsApp y Correo Funcional")
        stk_rows = [
            [
                s["stk_id"],
                s["grupo"],
                f"{_format_cuadrantes(s)}{' [Multi-Panel]' if s.get('es_multipanel') else ''} (P:{s['poder_score']} / I:{s['interes_score']})",
                s["intereses_clave"],
                s["problemas_percibidos"],
                s["estrategia_gestion"],
                f"{s['capa_whatsapp']} | {s['correo_funcional']}",
            ]
            for s in stks
        ]
        table_s = doc.add_table(rows=1, cols=7)
        _format_docx_table(
            table_s,
            ["ID", "Grupo (Stakeholder)", "Cuadrante(s) / Score", "Intereses Clave", "Problemas Percibidos", "Estrategia de Gestión", "Canal WhatsApp / Correo"],
            stk_rows,
            self.colors["primary"],
            self.colors["bg_elevated"],
        )

        self._add_h2(doc, "4. Trazabilidad Cruzada: Stakeholder ↔ Problema ↔ Solución")
        problemas = dataset["problemas"]["problemas"]
        soluciones = dataset["soluciones"]["soluciones"]
        trace_rows = []
        for s in stks:
            prbs = [p["prb_id"] for p in problemas if s["stk_id"] in p.get("stakeholders_afectados", [])]
            sols = [sol["sol_id"] for sol in soluciones if s["stk_id"] in sol.get("stakeholders_beneficiados", [])]
            trace_rows.append(
                [
                    s["stk_id"],
                    s["grupo"],
                    _format_cuadrantes(s),
                    ", ".join(prbs) or "Transversal",
                    ", ".join(sols) or "Transversal",
                ]
            )
        table_t = doc.add_table(rows=1, cols=5)
        _format_docx_table(
            table_t,
            ["ID", "Stakeholder", "Cuadrante(s)", "Problemas Asociados", "Soluciones Asignadas"],
            trace_rows,
            self.colors["primary"],
            self.colors["bg_elevated"],
        )

        out_path.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(out_path))
        return out_path

    def generate_semestral_report_docx(self, dataset: Dict[str, Any], out_path: Path) -> Path:
        meta = dataset["meta"]
        ctx = dataset.get("contexto_operativo", {})
        empresa = meta.get("empresa", "[Nombre_Empresa]")
        periodo = meta.get("periodo", "2026-II")
        stks = dataset["stakeholders"]
        prb = dataset["problemas"]
        sol = dataset["soluciones"]

        doc = self._new_docx(
            title=f"Informe Semestral de Gestión e Inteligencia Estratégica — {empresa}",
            subtitle=f"Periodo: {periodo} | Fecha de corte: {ctx.get('fecha_corte', datetime.now(timezone.utc).date().isoformat())} | Versión 1.0",
        )

        self._add_h2(doc, "1. Resumen Ejecutivo del Semestre")
        doc.add_paragraph(
            ctx.get(
                "resumen_ejecutivo",
                f"Durante el periodo {periodo}, {empresa} consolidó su estructura societaria, documental y "
                "tecnológica bajo la arquitectura Enterprise-OS, integrando la investigación estratégica previa "
                "con controles reales de formalización legal, tributaria, bancaria y gobierno de software.",
            )
        )

        self._add_h2(doc, "2. Hitos de Formalización Legal, Societaria y Gobernanza")
        hitos_legales = ctx.get("hitos_legales", [])
        if hitos_legales:
            rows_leg = [
                [h.get("item", ""), h.get("detalle", ""), h.get("estado", ""), h.get("soporte", "")]
                for h in hitos_legales
            ]
            t_leg = doc.add_table(rows=1, cols=4)
            _format_docx_table(
                t_leg,
                ["Componente", "Detalle Oficial", "Estado", "Soporte Drive"],
                rows_leg,
                self.colors["primary"],
                self.colors["bg_elevated"],
            )
        else:
            doc.add_paragraph("Registro societario, estatutos, RUT y libros oficiales en seguimiento bajo 01_Legal_y_CCB.")

        self._add_h2(doc, "3. Mapa de Stakeholders y Priorización 2x2 (Multi-Panel)")
        matriz = stks["matriz_poder_interes"]
        total_asig = stks.get("total_asignaciones_panel", sum(len(v) for v in matriz.values()))
        actores_mp = stks.get("auditoria_matriz", {}).get("actores_multipanel", [])
        doc.add_paragraph(
            f"Total de actores únicos mapeados: {stks['total_stakeholders']} "
            f"({total_asig} asignaciones activas en los 4 paneles; {len(actores_mp)} multi-panel) — "
            f"Promotores: {len(matriz['Promotores'])}, Latentes: {len(matriz['Latentes'])}, "
            f"Defensores: {len(matriz['Defensores'])}, Indiferentes: {len(matriz['Indiferentes'])}."
        )
        rows_2x2 = [
            [
                q,
                len(matriz[q]),
                "; ".join(
                    f"{s['grupo']}{' [Multi-Panel]' if s.get('es_multipanel') else ''}"
                    for s in matriz[q]
                ),
            ]
            for q in ("Promotores", "Latentes", "Defensores", "Indiferentes")
        ]
        t_2x2 = doc.add_table(rows=1, cols=3)
        _format_docx_table(
            t_2x2,
            ["Cuadrante", "Cantidad", "Grupos Priorizados"],
            rows_2x2,
            self.colors["primary"],
            self.colors["bg_elevated"],
        )

        self._add_h2(doc, "4. Diagnóstico Integral: Problemas, PESTEL y DOFA")
        self._add_h3(doc, "4.1 Problema Central y Causas Raíz (Marco Lógico)")
        doc.add_paragraph(prb.get("problema_central") or "Operación fragmentada sin sistema de datos unificado.")
        rows_prb = [
            [p["prb_id"], p["tipo"], p["severidad"], p["titulo"], p["dominio_enterprise_os"]]
            for p in prb.get("problemas", [])[:15]
        ]
        t_prb = doc.add_table(rows=1, cols=5)
        _format_docx_table(
            t_prb,
            ["ID", "Tipo", "Severidad", "Problema / Riesgo Detectado", "Dominio Enterprise-OS"],
            rows_prb,
            self.colors["primary"],
            self.colors["bg_elevated"],
        )

        if prb.get("pestel"):
            self._add_h3(doc, "4.2 Análisis de Macroentorno (PESTEL)")
            rows_pes = [
                [f["factor"], f["impacto"], f["tendencia"], f["implicacion_estrategica"]]
                for f in prb["pestel"]
            ]
            t_pes = doc.add_table(rows=1, cols=4)
            _format_docx_table(
                t_pes,
                ["Factor", "Impacto", "Tendencia", "Estrategia de Afrontamiento"],
                rows_pes,
                self.colors["primary"],
                self.colors["bg_elevated"],
            )

        self._add_h2(doc, "5. Soluciones, Estrategias DOFA y Alternativas Evaluadas")
        doc.add_paragraph(f"Objetivo General: {sol.get('objetivo_general', 'Consolidar plataforma operativa integrada.')}")
        if sol.get("conciliacion_estrategica"):
            doc.add_paragraph(f"Decisión Estratégica Conciliada: {sol['conciliacion_estrategica']}")
        if sol.get("alternativas_evaluadas"):
            rows_alt = [
                [a["id"], a["alternativa"], a["costo"], a["impacto"], a["viabilidad_tecnica"], a["total"]]
                for a in sol["alternativas_evaluadas"]
            ]
            t_alt = doc.add_table(rows=1, cols=6)
            _format_docx_table(
                t_alt,
                ["ID", "Alternativa", "Costo", "Impacto", "Viabilidad", "Total"],
                rows_alt,
                self.colors["primary"],
                self.colors["bg_elevated"],
            )

        rows_sol = [
            [s["sol_id"], s["prioridad"], s["estrategia_origen"], s["titulo"], ", ".join(s["problemas_resueltos"]) or "Transversal"]
            for s in sol.get("soluciones", [])[:15]
        ]
        t_sol = doc.add_table(rows=1, cols=5)
        _format_docx_table(
            t_sol,
            ["ID", "Prioridad", "Origen", "Solución Propuesta", "Problemas Resueltos"],
            rows_sol,
            self.colors["primary"],
            self.colors["bg_elevated"],
        )

        self._add_h2(doc, "6. Desempeño Financiero, Contable y Vinculación Bancaria")
        fin = ctx.get("finanzas_semestre", {})
        if fin:
            rows_fin = [
                ["Capital Suscrito y Pagado", str(fin.get("capital_inicial", "N/A"))],
                ["Ingresos Registrados", str(fin.get("total_ingresos", "N/A"))],
                ["Egresos / Reservas", str(fin.get("total_salidas", "N/A"))],
                ["Caja Disponible", str(fin.get("caja_disponible", "N/A"))],
                ["Avance Vinculación Bancaria", str(fin.get("estado_banca", "En Progreso"))],
            ]
            t_fin = doc.add_table(rows=1, cols=2)
            _format_docx_table(
                t_fin,
                ["Indicador Financiero / Bancario", "Valor / Estado del Corte"],
                rows_fin,
                self.colors["primary"],
                self.colors["bg_elevated"],
            )
        else:
            doc.add_paragraph("Control contable gobernado por Registro_Contable_Ingresos_Salidas con soporte documental obligatorio.")

        self._add_h2(doc, "7. Evaluación de los 6 Pilares KPI y Control de Cambios (CHG)")
        kpis = ctx.get("kpis_6_dimensiones", [])
        if kpis:
            rows_kpi = [
                [k.get("dimension", ""), f"{k.get('actual', '')} vs {k.get('meta', '')}", k.get("semaforo", ""), k.get("observacion", "")]
                for k in kpis
            ]
            t_kpi = doc.add_table(rows=1, cols=4)
            _format_docx_table(
                t_kpi,
                ["Dimensión KPI", "Actual vs Meta", "Semáforo", "Observación Directriz"],
                rows_kpi,
                self.colors["primary"],
                self.colors["bg_elevated"],
            )

        self._add_h2(doc, "8. Plan de Acción Siguiente Semestre y Trazabilidad SHA-256")
        for idx, item in enumerate(sol.get("backlog_accionable", [])[:8], start=1):
            doc.add_paragraph(
                f"{idx}. [{item['ID_Item']}] {item['Nombre_Iniciativa']} — Dominio: {item['Dominio_Principal']} "
                f"(Ejecutor: {item['Ejecutor_ID']} -> QA: {item['Revisor_QA_ID']})"
            )

        self._add_h3(doc, "Anexo: Fuentes Auditadas (Huella SHA-256)")
        rows_src = [
            [f["archivo_relativo"], f["extension"], f["tamano_bytes"], f["sha256"][:20] + "..."]
            for f in dataset.get("fuentes_auditadas", [])
        ]
        if rows_src:
            t_src = doc.add_table(rows=1, cols=4)
            _format_docx_table(
                t_src,
                ["Archivo Fuente", "Tipo", "Bytes", "SHA-256 (Prefijo)"],
                rows_src,
                self.colors["primary"],
                self.colors["bg_elevated"],
            )

        out_path.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(out_path))
        return out_path

    def generate_analytics_xlsx(self, dataset: Dict[str, Any], out_path: Path) -> Path:
        wb = openpyxl.Workbook()
        # Eliminar hoja por defecto al final
        default_ws = wb.active

        header_fill = PatternFill("solid", fgColor=_hex_bare(self.colors["primary"]))
        header_font = Font(color="FFFFFF", bold=True, size=10)
        alt_fill = PatternFill("solid", fgColor=_hex_bare(self.colors["bg_elevated"]))
        thin_side = Side(style="thin", color=_hex_bare(self.colors["border_subtle"]))
        border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

        def _add_sheet(title: str, headers: List[str], rows: List[List[Any]]) -> None:
            ws = wb.create_sheet(title=title[:31])
            ws.append(headers)
            for col_idx in range(1, len(headers) + 1):
                c = ws.cell(row=1, column=col_idx)
                c.fill = header_fill
                c.font = header_font
                c.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
                c.border = border
            for r_idx, row in enumerate(rows, start=2):
                ws.append(row)
                for col_idx in range(1, len(headers) + 1):
                    c = ws.cell(row=r_idx, column=col_idx)
                    c.alignment = Alignment(vertical="top", wrap_text=True)
                    c.border = border
                    if r_idx % 2 == 1:
                        c.fill = alt_fill
            ws.freeze_panes = "A2"
            for col_idx, h_val in enumerate(headers, start=1):
                col_letter = get_column_letter(col_idx)
                max_len = max([len(str(h_val))] + [len(str(r[col_idx - 1])) if col_idx - 1 < len(r) else 0 for r in rows[:40]])
                ws.column_dimensions[col_letter].width = min(52, max(16, max_len + 4))

        stks = dataset["stakeholders"]["stakeholders"]
        _add_sheet(
            "01_Mapa_Stakeholders",
            ["STK_ID", "Grupo", "Categoría", "Cuadrante_Primario", "Cuadrantes_2x2", "Es_MultiPanel", "Nota_MultiPanel", "Poder", "Interés", "Intereses_Clave", "Problemas_Percibidos", "Mandatos_Recursos", "Estrategia_Gestion", "Capa_WhatsApp", "Correo_Funcional"],
            [
                [
                    s["stk_id"], s["grupo"], s["categoria"], s["cuadrante"],
                    _format_cuadrantes(s), "Sí" if s.get("es_multipanel") else "No",
                    s.get("nota_multipanel", ""),
                    s["poder_score"], s["interes_score"], s["intereses_clave"],
                    s["problemas_percibidos"], s["mandatos_recursos"], s["estrategia_gestion"],
                    s["capa_whatsapp"], s["correo_funcional"],
                ]
                for s in stks
            ],
        )

        matriz = dataset["stakeholders"]["matriz_poder_interes"]
        _add_sheet(
            "02_Matriz_Poder_Interes",
            ["Cuadrante", "Cantidad", "Stakeholders", "Cuadrantes_Originales_Detectados"],
            [
                [
                    q,
                    len(matriz[q]),
                    "; ".join(
                        f"{s['stk_id']} {s['grupo']}{' [Multi-Panel]' if s.get('es_multipanel') else ''}"
                        for s in matriz[q]
                    ),
                    "; ".join(f"{s['stk_id']}:{','.join(s['cuadrantes_originales']) or 'Nuevo/Huérfano'}" for s in matriz[q]),
                ]
                for q in ("Promotores", "Latentes", "Defensores", "Indiferentes")
            ],
        )

        prbs = dataset["problemas"]["problemas"]
        _add_sheet(
            "03_Arbol_Problemas_y_Causas",
            ["PRB_ID", "Tipo", "Severidad", "Título", "Descripción", "Dominio_Enterprise_OS", "Fuente", "Stakeholders_Afectados"],
            [
                [
                    p["prb_id"], p["tipo"], p["severidad"], p["titulo"], p["descripcion"],
                    p["dominio_enterprise_os"], p["fuente"], ", ".join(p["stakeholders_afectados"]),
                ]
                for p in prbs
            ],
        )

        pestel_rows = [
            ["PESTEL", f["factor"], f["impacto"], f["tendencia"], f["analisis"], f["implicacion_estrategica"]]
            for f in dataset["problemas"].get("pestel", [])
        ]
        dofa_rows = (
            [["DOFA", "Fortaleza", "Positivo", "Interna", item, "Potenciar FO/FA"] for item in dataset["soluciones"].get("fortalezas_dofa", [])]
            + [["DOFA", "Oportunidad", "Positivo", "Externa", item, "Capturar FO/DO"] for item in dataset["soluciones"].get("oportunidades_dofa", [])]
            + [["DOFA", "Debilidad", "Negativo", "Interna", item, "Corregir DO/DA"] for item in dataset["problemas"].get("debilidades_dofa", [])]
            + [["DOFA", "Amenaza", "Negativo", "Externa", item, "Mitigar FA/DA"] for item in dataset["problemas"].get("amenazas_dofa", [])]
        )
        _add_sheet(
            "04_PESTEL_y_DOFA",
            ["Marco", "Factor / Cuadrante", "Impacto / Naturaleza", "Tendencia / Ámbito", "Descripción", "Estrategia / Implicación"],
            pestel_rows + dofa_rows,
        )

        sols = dataset["soluciones"]["soluciones"]
        alt_rows = [
            [
                f"ALT-{a['id']}", a["alternativa"], "Evaluación Ponderada", "P1",
                a["descripcion"], f"Costo:{a['costo']} | Imp:{a['impacto']} | Sost:{a['sostenibilidad']} | Viab:{a['viabilidad_tecnica']} | Soc:{a['aceptacion_social']} | TOTAL:{a['total']}",
                "", "",
            ]
            for a in dataset["soluciones"].get("alternativas_evaluadas", [])
        ]
        sol_rows = [
            [
                s["sol_id"], s["titulo"], s["estrategia_origen"], s["prioridad"],
                s["descripcion"], s["entregable_esperado"],
                ", ".join(s["problemas_resueltos"]), ", ".join(s["stakeholders_beneficiados"]),
            ]
            for s in sols
        ]
        _add_sheet(
            "05_Soluciones_y_Alternativas",
            ["ID", "Título / Alternativa", "Origen", "Prioridad", "Descripción", "Criterio / Entregable", "PRB_Resueltos", "STK_Beneficiados"],
            alt_rows + sol_rows,
        )

        _add_sheet(
            "06_Trazabilidad_y_Backlog",
            ["ID_Item", "Tipo_Nivel", "Iniciativa", "Dominio_Principal", "Tipo_Ejecucion", "Stakeholder_ID", "Ejecutor_ID", "Revisor_QA_ID", "Entregar_A_ID", "Accion_IA_Post_Entrega", "Estado"],
            [
                [
                    b["ID_Item"], b["Tipo_Nivel"], b["Nombre_Iniciativa"], b["Dominio_Principal"],
                    b["Tipo_Ejecucion"], b["Stakeholder_ID"], b["Ejecutor_ID"],
                    b["Revisor_QA_ID"], b["Entregar_A_ID"], b["Accion_IA_Post_Entrega"], b["Estado"],
                ]
                for b in dataset["soluciones"].get("backlog_accionable", [])
            ],
        )

        wb.remove(default_ws)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        wb.save(str(out_path))
        return out_path

    def generate_executive_html(self, dataset: Dict[str, Any], out_path: Path) -> Path:
        meta = dataset["meta"]
        ctx = dataset.get("contexto_operativo", {})
        empresa = html.escape(meta.get("empresa", "[Nombre_Empresa]"))
        periodo = html.escape(meta.get("periodo", "2026-II"))
        stk_block = dataset["stakeholders"]
        stks = stk_block["stakeholders"]
        matriz = stk_block["matriz_poder_interes"]
        prbs = dataset["problemas"]["problemas"]
        sols = dataset["soluciones"]["soluciones"]
        alts = dataset["soluciones"].get("alternativas_evaluadas", [])

        stk_rows_html = "".join(
            f"<tr><td class='mono'>{html.escape(s['stk_id'])}</td>"
            f"<td><strong>{html.escape(s['grupo'])}</strong><br><small>{html.escape(s['personas_o_instituciones'])}</small></td>"
            f"<td><span class='pill'>{html.escape(_format_cuadrantes(s))}</span>"
            f"{'<br><small class=\"mp-tag\">Multi-Panel</small>' if s.get('es_multipanel') else ''}</td>"
            f"<td>{html.escape(s['intereses_clave'])}</td>"
            f"<td>{html.escape(s['problemas_percibidos'])}</td>"
            f"<td>{html.escape(s['estrategia_gestion'])}</td>"
            f"<td class='mono'>{html.escape(s['capa_whatsapp'])}<br>{html.escape(s['correo_funcional'])}</td></tr>"
            for s in stks
        )

        prb_rows_html = "".join(
            f"<tr><td class='mono'>{html.escape(p['prb_id'])}</td>"
            f"<td>{html.escape(p['tipo'])}</td>"
            f"<td><span class='sev {html.escape(p['severidad'])}'>{html.escape(p['severidad'])}</span></td>"
            f"<td><strong>{html.escape(p['titulo'])}</strong><br><small>{html.escape(p['descripcion'][:260])}</small></td>"
            f"<td class='mono'>{html.escape(p['dominio_enterprise_os'])}</td>"
            f"<td class='mono'>{html.escape(', '.join(p['stakeholders_afectados']) or 'Transversal')}</td></tr>"
            for p in prbs
        )

        sol_rows_html = "".join(
            f"<tr><td class='mono'>{html.escape(s['sol_id'])}</td>"
            f"<td><span class='pill'>{html.escape(s['prioridad'])}</span></td>"
            f"<td><strong>{html.escape(s['titulo'])}</strong><br><small>{html.escape(s['descripcion'][:260])}</small></td>"
            f"<td class='mono'>{html.escape(', '.join(s['problemas_resueltos']) or 'Transversal')}</td>"
            f"<td class='mono'>{html.escape(', '.join(s['stakeholders_beneficiados']))}</td></tr>"
            for s in sols
        )

        alt_rows_html = "".join(
            f"<tr><td class='mono'>{html.escape(str(a['id']))}</td>"
            f"<td><strong>{html.escape(a['alternativa'])}</strong><br><small>{html.escape(a['descripcion'])}</small></td>"
            f"<td class='mono'>{html.escape(str(a['costo']))}</td>"
            f"<td class='mono'>{html.escape(str(a['impacto']))}</td>"
            f"<td class='mono'>{html.escape(str(a['sostenibilidad']))}</td>"
            f"<td class='mono'>{html.escape(str(a['viabilidad_tecnica']))}</td>"
            f"<td class='mono'>{html.escape(str(a['aceptacion_social']))}</td>"
            f"<td class='mono'><strong>{html.escape(str(a['total']))}</strong></td></tr>"
            for a in alts
        )

        html_doc = f"""<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Informe Semestral {periodo} y Mapa de Stakeholders · {empresa}</title>
  <style>
    :root {{
      --primary: {self.colors['primary']};
      --header: {self.colors['bg_header']};
      --canvas: {self.colors['bg_canvas']};
      --surface: {self.colors['bg_surface']};
      --elevated: {self.colors['bg_elevated']};
      --text: {self.colors['text_primary']};
      --muted: {self.colors['text_muted']};
      --border: {self.colors['border_subtle']};
      --verde-bg: {self.semaforos['VERDE']['bg']};
      --verde-tx: {self.semaforos['VERDE']['text']};
      --ambar-bg: {self.semaforos['AMBAR']['bg']};
      --ambar-tx: {self.semaforos['AMBAR']['text']};
      --rojo-bg: {self.semaforos['ROJO']['bg']};
      --rojo-tx: {self.semaforos['ROJO']['text']};
    }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; font-family: {self.tokens['typography']['font_sans']}; background: var(--canvas); color: var(--text); line-height: 1.55; }}
    .wrap {{ max-width: 1240px; margin: 0 auto; padding: 24px; }}
    header.hero {{ background: var(--header); color: #fff; border-radius: 14px; padding: 32px; margin-bottom: 20px; }}
    .eyebrow {{ font-size: 0.75rem; letter-spacing: 0.08em; text-transform: uppercase; color: #94a3b8; font-weight: 700; }}
    h1 {{ margin: 6px 0 8px; font-size: 1.85rem; }}
    .stats {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; margin-top: 18px; }}
    .stat {{ background: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.14); border-radius: 10px; padding: 12px 14px; }}
    .stat small {{ color: #cbd5e1; display: block; font-size: 0.75rem; }}
    .stat strong {{ font-size: 1.35rem; font-family: monospace; }}
    nav {{ position: sticky; top: 0; background: #fff; border: 1px solid var(--border); border-radius: 10px; padding: 10px; display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 20px; }}
    nav a {{ text-decoration: none; color: var(--primary); font-weight: 600; font-size: 0.85rem; padding: 6px 10px; border-radius: 6px; }}
    nav a:hover {{ background: var(--elevated); }}
    section {{ background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 24px; margin-bottom: 20px; }}
    h2 {{ margin: 0 0 12px; color: var(--primary); font-size: 1.25rem; }}
    .quad-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 12px; }}
    .quad-card {{ background: var(--elevated); border: 1px solid var(--border); border-radius: 10px; padding: 14px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.86rem; }}
    th {{ background: var(--elevated); text-align: left; padding: 10px; border-bottom: 2px solid var(--border); font-size: 0.76rem; text-transform: uppercase; color: var(--muted); }}
    td {{ padding: 10px; border-bottom: 1px solid var(--border); vertical-align: top; }}
    .mono {{ font-family: {self.tokens['typography']['font_mono']}; font-size: 0.8rem; }}
    .pill {{ display: inline-block; padding: 2px 9px; border-radius: 999px; background: #E6F1F4; color: var(--primary); font-weight: 700; font-size: 0.75rem; }}
    .mp-tag {{ display: inline-block; margin-top: 4px; color: var(--ambar-tx); background: var(--ambar-bg); padding: 1px 6px; border-radius: 999px; font-weight: 700; font-size: 0.68rem; }}
    .sev {{ display: inline-block; padding: 2px 8px; border-radius: 999px; font-weight: 700; font-size: 0.75rem; }}
    .sev.ROJO {{ background: var(--rojo-bg); color: var(--rojo-tx); }}
    .sev.AMBAR {{ background: var(--ambar-bg); color: var(--ambar-tx); }}
    .sev.VERDE {{ background: var(--verde-bg); color: var(--verde-tx); }}
    .callout {{ background: var(--elevated); border-left: 4px solid var(--primary); padding: 12px 16px; border-radius: 0 8px 8px 0; margin: 12px 0; }}
    @media print {{ body {{ background: #fff; }} nav {{ display: none; }} section {{ break-inside: avoid; }} }}
  </style>
</head>
<body>
  <div class="wrap">
    <header class="hero">
      <div class="eyebrow">Enterprise-OS Agent v2.1 · Inteligencia Estratégica &amp; Informe Semestral</div>
      <h1>{empresa} — Corte {periodo}</h1>
      <p>{html.escape(ctx.get("resumen_ejecutivo", "Consolidación de Mapa de Stakeholders, Matriz Poder vs. Interés, Marco Lógico, PESTEL, DOFA y Alternativas Estratégicas."))}</p>
      <div class="stats">
        <div class="stat"><small>Stakeholders Únicos</small><strong>{stk_block['total_stakeholders']}</strong></div>
        <div class="stat"><small>Asignaciones Panel 2x2</small><strong>{stk_block.get('total_asignaciones_panel', sum(len(v) for v in matriz.values()))}</strong></div>
        <div class="stat"><small>Problemas Catalogados</small><strong>{dataset['problemas']['total_problemas']}</strong></div>
        <div class="stat"><small>Soluciones Sintetizadas</small><strong>{dataset['soluciones']['total_soluciones']}</strong></div>
        <div class="stat"><small>Fuentes Auditadas (SHA-256)</small><strong>{len(dataset.get('fuentes_auditadas', []))}</strong></div>
      </div>
    </header>

    <nav>
      <a href="#matriz-2x2">Matriz 2x2</a>
      <a href="#stakeholders">Stakeholders ({stk_block['total_stakeholders']})</a>
      <a href="#problemas">Problemas ({dataset['problemas']['total_problemas']})</a>
      <a href="#soluciones">Soluciones y Alternativas ({dataset['soluciones']['total_soluciones']})</a>
    </nav>

    <section id="matriz-2x2">
      <h2>1. Matriz Poder vs. Interés (2x2 — Regla Multi-Panel)</h2>
      <div class="callout">
        <strong>Auditoría Automática:</strong>
        Stakeholders Multi-Panel: {len(stk_block['auditoria_matriz'].get('actores_multipanel', []))} ·
        Duplicados consolidados (--single-quadrant): {len(stk_block['auditoria_matriz'].get('duplicados_resueltos', []))} ·
        Huérfanos clasificados: {len(stk_block['auditoria_matriz'].get('huerfanos_clasificados', []))} ·
        Actores agregados de formalización: {len(stk_block['auditoria_matriz'].get('agregados_desde_contexto', []))}
      </div>
      <div class="quad-grid">
        {''.join(f"<div class='quad-card'><h3>{html.escape(q)} ({len(matriz[q])})</h3><p>{html.escape('; '.join(s['grupo'] + (' [Multi-Panel]' if s.get('es_multipanel') else '') for s in matriz[q]))}</p></div>" for q in ('Promotores', 'Latentes', 'Defensores', 'Indiferentes'))}
      </div>
    </section>

    <section id="stakeholders">
      <h2>2. Catálogo Maestro de Stakeholders, Canal WhatsApp y Correo Funcional</h2>
      <div style="overflow-x:auto;">
        <table>
          <thead><tr><th>ID</th><th>Grupo</th><th>Cuadrante(s)</th><th>Intereses</th><th>Problemas Percibidos</th><th>Gestión</th><th>WhatsApp / Correo</th></tr></thead>
          <tbody>{stk_rows_html}</tbody>
        </table>
      </div>
    </section>

    <section id="problemas">
      <h2>3. Diagnóstico de Problemas, Causas Raíz y Macroentorno</h2>
      <div class="callout"><strong>Problema Central:</strong> {html.escape(dataset['problemas'].get('problema_central', 'N/A'))}</div>
      <div style="overflow-x:auto;">
        <table>
          <thead><tr><th>ID</th><th>Tipo</th><th>Severidad</th><th>Problema / Brecha</th><th>Dominio</th><th>Stakeholders Afectados</th></tr></thead>
          <tbody>{prb_rows_html}</tbody>
        </table>
      </div>
    </section>

    <section id="soluciones">
      <h2>4. Evaluación de Alternativas y Soluciones Sintetizadas</h2>
      <div class="callout"><strong>Conciliación Estratégica:</strong> {html.escape(dataset['soluciones'].get('conciliacion_estrategica', 'Arquitectura modular por fases.'))}</div>
      {f"<table><thead><tr><th>ID</th><th>Alternativa</th><th>Costo</th><th>Impacto</th><th>Sost.</th><th>Viab.</th><th>Soc.</th><th>Total</th></tr></thead><tbody>{alt_rows_html}</tbody></table><br>" if alt_rows_html else ""}
      <div style="overflow-x:auto;">
        <table>
          <thead><tr><th>ID</th><th>Prioridad</th><th>Solución / Estrategia</th><th>Problemas Resueltos</th><th>Stakeholders Beneficiados</th></tr></thead>
          <tbody>{sol_rows_html}</tbody>
        </table>
      </div>
    </section>
  </div>
</body>
</html>
"""
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(html_doc, encoding="utf-8")
        return out_path

    def generate_methodology_docs(self, dataset: Dict[str, Any], docx_path: Path, md_path: Path) -> tuple[Path, Path]:
        meta = dataset["meta"]
        empresa = meta.get("empresa", "[Nombre_Empresa]")
        stk_block = dataset["stakeholders"]
        audit = stk_block["auditoria_matriz"]
        fuentes = dataset.get("fuentes_auditadas", [])
        total_asig = stk_block.get("total_asignaciones_panel", stk_block["total_stakeholders"])

        md_lines = [
            f"# Memoria Metodológica — Mapa de Stakeholders, Informe Semestral y Automatización ({empresa})",
            "",
            f"**Versión:** 1.1 | **Periodo:** {meta.get('periodo', '2026-II')} | **Motor:** `skill_inteligencia_estrategica` + `skill_generador_informes_corporativos`",
            "",
            "## 1. Cómo se realizó este trabajo (Paso a Paso)",
            "1. **Ingesta automatizada con huella SHA-256:** Se procesó el paquete de investigación (6 libros `.xlsx` de Stakeholders, Poder vs. Interés, Marco Lógico, PESTEL, DOFA y Alternativas Estratégicas, más informes HTML y documentos societarios), calculando SHA-256 de cada archivo fuente.",
            f"2. **Descubrimiento, fusión y auditoría Multi-Panel 2x2 de Stakeholders:** Se consolidaron {stk_block['total_stakeholders']} stakeholders únicos ({total_asig} asignaciones activas en los 4 paneles de la Matriz Poder vs. Interés), fusionando los grupos del libro `STAKEHOLDERS.xlsx` con los actores institucionales clave del contexto operativo (`extra_stakeholders`):",
            f"   - Stakeholders Multi-Panel (presentes en 2+ cuadrantes por subsegmentos o roles duales): `{len(audit.get('actores_multipanel', []))}`",
            f"   - Duplicados consolidados a cuadrante único (solo si se usa `--single-quadrant`): `{len(audit.get('duplicados_resueltos', []))}`",
            f"   - Actores huérfanos clasificados desde tabla maestra: `{len(audit.get('huerfanos_clasificados', []))}`",
            f"   - Actores nuevos del contexto incorporados: `{len(audit.get('agregados_desde_contexto', []))}`",
            "3. **Enrutamiento a WhatsApp 3 Capas y Correos Funcionales:** A cada stakeholder se le asignó su capa aislada de WhatsApp (`Capa 1 Interna`, `Capa 2 Individual por Tercero`, `Capa 3 Canal Público`) y correo funcional (`admin@`, `infra@`, `dev@`, `facturacion@`, `soporte@`).",
            "4. **Grafo de Problemas (`PRB-*`) y Soluciones (`SOL-*`):** Se unificaron causas raíz del Árbol de Problemas (5 Porqués), debilidades/amenazas DOFA y riesgos PESTEL, cruzándolos contra estrategias `FO/DO/FA/DA`, medios del Árbol de Objetivos y la matriz de Alternativas Estratégicas.",
            "5. **Conciliación de Alternativas y Backlog con Relevos:** Se detectó y concilió la alternativa óptima (núcleo modular propio + despliegue incremental por fases + compra de capacidades commodity), generando un backlog directo para `Registro_Proyectos_y_Tareas` con cadena `Ejecutor -> Revisor_QA -> Entregar_A`.",
            "6. **Generación Corporativa gobernada por `design_tokens.json`:** Se compilaron automáticamente versiones `.docx`, `.xlsx`, `.html` y `.json` manteniendo alineación visual estricta y trazabilidad para futuras comparaciones semestrales (`--previous-json`).",
            "",
            "## 2. Cómo ejecutar la automatización en próximos semestres o para nuevas empresas",
            "```bash",
            "# 1) Actualizar descubrimiento estratégico comparando contra el corte anterior",
            "python skills/strategic_intelligence.py analyze \\",
            "  --source ruta/investigacion_nueva.zip \\",
            "  --context-json ruta/contexto_semestral.json \\",
            "  --previous-json ruta/dataset_semestre_anterior.json \\",
            "  --output ruta/dataset_nuevo.json",
            "",
            "# 2) Generar todos los entregables corporativos con los tokens de marca",
            "python skills/corporate_report_generator.py generate \\",
            "  --dataset ruta/dataset_nuevo.json \\",
            "  --output-dir ruta/entregables_semestre",
            "",
            "# 3) O en un solo comando desde el núcleo Enterprise-OS:",
            "python src/enterprise_agent.py analyze-strategy \\",
            "  --source ruta/investigacion_nueva.zip \\",
            "  --context-json ruta/contexto_semestral.json \\",
            "  --output-dir ruta/entregables_semestre",
            "```",
            "",
            "## 3. Fuentes Auditadas en este Corte",
            "| Archivo | Bytes | SHA-256 |",
            "| :--- | ---: | :--- |",
        ]
        for f in fuentes:
            md_lines.append(f"| `{f['archivo_relativo']}` | {f['tamano_bytes']} | `{f['sha256']}` |")

        md_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

        doc = self._new_docx(
            title=f"Memoria Metodológica y Guía de Automatización — {empresa}",
            subtitle=f"Documentación técnica y operativa de cómo se realizó ({meta.get('periodo', '2026-II')})",
        )
        for line in md_lines[3:]:
            if line.startswith("## "):
                self._add_h2(doc, line.replace("## ", ""))
            elif line.startswith("|"):
                continue
            elif line.strip():
                doc.add_paragraph(line.replace("**", "").replace("`", ""))

        if fuentes:
            self._add_h3(doc, "Registro SHA-256 de Insumos Procesados")
            t = doc.add_table(rows=1, cols=3)
            _format_docx_table(
                t,
                ["Archivo Fuente", "Tamaño (Bytes)", "SHA-256"],
                [[f["archivo_relativo"], f["tamano_bytes"], f["sha256"]] for f in fuentes],
                self.colors["primary"],
                self.colors["bg_elevated"],
            )

        docx_path.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(docx_path))
        return docx_path, md_path

    def markdown_to_branded_docx(
        self,
        md_path: Path,
        docx_path: Path,
        title: str,
        subtitle: str,
    ) -> Path:
        """Convierte una especificación Markdown (encabezados, tablas, código y listas) en DOCX con design_tokens."""
        md_path = Path(md_path)
        lines = md_path.read_text(encoding="utf-8").splitlines()
        doc = self._new_docx(title=title, subtitle=subtitle)

        in_code = False
        code_buf: List[str] = []
        table_buf: List[List[str]] = []

        def _flush_table() -> None:
            if not table_buf:
                return
            headers = table_buf[0]
            data_rows = []
            for row in table_buf[1:]:
                # Ignorar línea separadora Markdown | :--- | ---: |
                if all(re.fullmatch(r":?-{2,}:?", c.strip()) for c in row if c.strip()):
                    continue
                padded = row + [""] * max(0, len(headers) - len(row))
                data_rows.append(padded[: len(headers)])
            if headers:
                t = doc.add_table(rows=1, cols=len(headers))
                _format_docx_table(
                    t,
                    [h.replace("**", "").replace("`", "").strip() for h in headers],
                    [[c.replace("**", "").replace("`", "").strip() for c in r] for r in data_rows],
                    self.colors["primary"],
                    self.colors["bg_elevated"],
                )
                doc.add_paragraph()
            table_buf.clear()

        def _flush_code() -> None:
            if not code_buf:
                return
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Inches(0.25)
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(6)
            run = p.add_run("\n".join(code_buf))
            run.font.name = "Courier New"
            run.font.size = Pt(8.5)
            run.font.color.rgb = _hex_to_rgb(self.colors["text_primary"])
            code_buf.clear()

        for raw in lines:
            stripped = raw.strip()
            if stripped.startswith("```"):
                _flush_table()
                if in_code:
                    _flush_code()
                    in_code = False
                else:
                    in_code = True
                continue
            if in_code:
                code_buf.append(raw)
                continue

            if stripped.startswith("|") and stripped.endswith("|"):
                cells = [c.strip() for c in stripped.strip("|").split("|")]
                table_buf.append(cells)
                continue
            _flush_table()

            if not stripped or stripped == "---":
                continue
            if stripped.startswith("# "):
                # El título principal ya fue agregado por _new_docx; omitir duplicado
                continue
            if stripped.startswith("## "):
                self._add_h2(doc, stripped[3:].replace("**", "").replace("`", ""))
            elif stripped.startswith("### "):
                self._add_h3(doc, stripped[4:].replace("**", "").replace("`", ""))
            elif stripped.startswith(("- ", "* ")):
                p = doc.add_paragraph()
                p.paragraph_format.left_indent = Inches(0.2)
                p.paragraph_format.space_after = Pt(2)
                p.add_run("• " + stripped[2:].replace("**", "").replace("`", ""))
            elif re.match(r"^\d+\.\s+", stripped):
                p = doc.add_paragraph()
                p.paragraph_format.left_indent = Inches(0.2)
                p.paragraph_format.space_after = Pt(2)
                p.add_run(stripped.replace("**", "").replace("`", ""))
            elif stripped.startswith("> "):
                p = doc.add_paragraph()
                p.paragraph_format.left_indent = Inches(0.25)
                r = p.add_run(stripped[2:].replace("**", "").replace("`", ""))
                r.italic = True
                r.font.color.rgb = _hex_to_rgb(self.colors["secondary"])
            else:
                doc.add_paragraph(stripped.replace("**", "").replace("`", ""))

        _flush_table()
        _flush_code()

        docx_path = Path(docx_path)
        docx_path.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(docx_path))
        return docx_path

    def generate_all(
        self,
        dataset: Dict[str, Any],
        output_dir: Path,
        fecha_corte: Optional[str] = None,
    ) -> Dict[str, str]:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        meta = dataset["meta"]
        slug_emp = _slug(meta.get("empresa", "Empresa"))
        periodo = _slug(meta.get("periodo", "2026-II"))
        fecha_tag = fecha_corte or datetime.now(timezone.utc).date().isoformat()

        map_docx = output_dir / f"DIR_MAN_Mapa-Stakeholders-{slug_emp}_{fecha_tag}_v1.docx"
        sem_docx = output_dir / f"DIR_REP_Informe-Semestral-{periodo}-{slug_emp}_{fecha_tag}_v1.docx"
        mat_xlsx = output_dir / f"DIR_REP_Matriz-Analitica-Stakeholders-Problemas-Soluciones_{fecha_tag}_v1.xlsx"
        panel_html = output_dir / f"DIR_REP_Panel-Ejecutivo-Informe-Semestral-{periodo}_{fecha_tag}_v1.html"
        memo_docx = output_dir / f"DEV_SOP_Memoria-Metodologica-y-Automatizacion-Stakeholders_{fecha_tag}_v1.docx"
        memo_md = output_dir / f"DEV_SOP_Memoria-Metodologica-y-Automatizacion-Stakeholders_{fecha_tag}_v1.md"
        dataset_json = output_dir / f"DIR_REP_Dataset-Inteligencia-Estrategica-{periodo}_{fecha_tag}_v1.json"

        self.generate_stakeholder_map_docx(dataset, map_docx)
        self.generate_semestral_report_docx(dataset, sem_docx)
        self.generate_analytics_xlsx(dataset, mat_xlsx)
        self.generate_executive_html(dataset, panel_html)
        self.generate_methodology_docs(dataset, memo_docx, memo_md)
        dataset_json.write_text(json.dumps(dataset, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        return {
            "mapa_stakeholders_docx": str(map_docx),
            "informe_semestral_docx": str(sem_docx),
            "matriz_analitica_xlsx": str(mat_xlsx),
            "panel_ejecutivo_html": str(panel_html),
            "memoria_metodologica_docx": str(memo_docx),
            "memoria_metodologica_md": str(memo_md),
            "dataset_json": str(dataset_json),
        }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generador de Informes Corporativos Enterprise-OS gobernado por design_tokens.json."
    )
    sub = parser.add_subparsers(dest="command", required=True)
    p_gen = sub.add_parser("generate", help="Genera entregables .docx, .xlsx, .html y .md desde dataset JSON")
    p_gen.add_argument("--dataset", type=Path, required=True)
    p_gen.add_argument("--output-dir", type=Path, required=True)
    p_gen.add_argument("--tokens", type=Path, default=DEFAULT_TOKENS_PATH)
    p_gen.add_argument("--fecha", default=None)

    args = parser.parse_args(argv)
    if args.command == "generate":
        dataset = json.loads(args.dataset.read_text(encoding="utf-8"))
        gen = CorporateReportGenerator(tokens_path=args.tokens)
        outputs = gen.generate_all(dataset=dataset, output_dir=args.output_dir, fecha_corte=args.fecha)
        print(json.dumps({"status": "ok", "archivos_generados": outputs}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
