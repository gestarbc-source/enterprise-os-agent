#!/usr/bin/env python3
"""Motor automatizado de Inteligencia Estratégica (Stakeholders -> Problemas -> Soluciones).

Procesa paquetes de investigación (.zip o carpeta con .xlsx, .docx, .html, .json, .yaml)
más contexto operativo opcional para:
1) Extraer y depurar Stakeholders y Matriz Poder vs. Interés (detectando duplicados y huérfanos).
2) Construir el grafo de Problemas (Marco Lógico, DOFA, PESTEL y percepciones de actores).
3) Sintetizar Soluciones, estrategias FO/DO/FA/DA, alternativas ponderadas y backlog con relevos.
4) Comparar cortes contra un informe JSON previo y generar salida JSON estructurada/anonimizada.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import tempfile
import zipfile
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import openpyxl
import yaml

try:
    from docx import Document as DocxDocument
except ImportError:  # pragma: no cover
    DocxDocument = None


IGNORED_PREFIXES = ("~$", "~", ".")
IGNORED_PARTS = ("__MACOSX", "~BROMIUM")
CANONICAL_QUADRANTS: Tuple[str, ...] = ("Promotores", "Latentes", "Defensores", "Indiferentes")


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(8192), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _norm_text(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def _norm_key(value: str) -> str:
    clean = value.lower().strip()
    replacements = {
        "á": "a",
        "é": "e",
        "í": "i",
        "ó": "o",
        "ú": "u",
        "ñ": "n",
    }
    for src, dst in replacements.items():
        clean = clean.replace(src, dst)
    return re.sub(r"[^a-z0-9]+", " ", clean).strip()


def _split_bullets(text: str) -> List[str]:
    if not text:
        return []
    raw_lines = [line.strip() for line in text.split("\n") if line.strip()]
    items: List[str] = []
    for line in raw_lines:
        cleaned = re.sub(r"^[-•*+]\s*", "", line).strip()
        if cleaned:
            items.append(cleaned)
    return items


class _SimpleHTMLTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.headings: List[str] = []
        self._current_tag: Optional[str] = None
        self._buf: List[str] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        if tag.lower() in ("h1", "h2", "h3"):
            self._current_tag = tag.lower()
            self._buf = []

    def handle_endtag(self, tag: str) -> None:
        if self._current_tag and tag.lower() == self._current_tag:
            text = _norm_text("".join(self._buf))
            if text:
                self.headings.append(text)
            self._current_tag = None
            self._buf = []

    def handle_data(self, data: str) -> None:
        if self._current_tag:
            self._buf.append(data)


@dataclass
class StakeholderRecord:
    stk_id: str
    grupo: str
    categoria: str
    intereses_clave: str
    problemas_percibidos: str
    mandatos_recursos: str
    estrategia_participacion: str
    estrategia_gestion: str
    personas_o_instituciones: str
    poder_score: float
    interes_score: float
    cuadrante: str
    cuadrantes: List[str] = field(default_factory=list)
    es_multipanel: bool = False
    nota_multipanel: str = ""
    cuadrantes_originales: List[str] = field(default_factory=list)
    capa_whatsapp: str = "Capa 2: Grupo Individual Aislado"
    correo_funcional: str = "soporte@[Dominio]"
    origen: str = "investigacion_xlsx"


@dataclass
class ProblemRecord:
    prb_id: str
    tipo: str
    titulo: str
    descripcion: str
    severidad: str
    dominio_enterprise_os: str
    fuente: str
    causas_raiz_5_porques: List[str] = field(default_factory=list)
    stakeholders_afectados: List[str] = field(default_factory=list)


@dataclass
class SolutionRecord:
    sol_id: str
    titulo: str
    descripcion: str
    estrategia_origen: str
    prioridad: str
    dominio_enterprise_os: str
    problemas_resueltos: List[str] = field(default_factory=list)
    stakeholders_beneficiados: List[str] = field(default_factory=list)
    entregable_esperado: str = ""


class StrategicIntelligenceEngine:
    """Motor automatizado para descubrir Stakeholders, Problemas y Soluciones."""

    DOMAIN_KEYWORDS: List[Tuple[str, Tuple[str, ...]]] = [
        ("01_Legal_y_Registro_Mercantil", ("legal", "ccb", "estatut", "normativ", "sancion", "regulador", "mintrabajo", "minsalud", "mintransporte", "compliance", "ley", "resolucion", "contrato")),
        ("02_Impuestos_y_Tributario", ("dian", "rut", "rit", "tribut", "impuest", "iva", "ica", "factura", "facturacion")),
        ("03_Banca_y_Finanzas", ("banca", "banco", "financier", "caja", "cartera", "runway", "costo", "precio", "capital", "credito", "inversion", "margen", "rentabilidad")),
        ("04_Talento_Humano_y_Empleados", ("empleado", "consultor", "instructor", "talento", "sg-sst", "sgsss", "carga", "personal", "capacitacion", "brigad", "copasst")),
        ("05_Activos_Digitales_y_Marca", ("marca", "blog", "seo", "comunidad digital", "contenido", "redes", "whatsapp", "portal", "portafolio", "identidad")),
        ("06_Software_y_Automatizacion", ("uml", "software", "automatiz", "sistema", "datos", "sic", "habeas", "tecnolog", "qr", "plataforma", "erp", "crm", "ti", "github", "cloud")),
        ("07_Operacion_Comercial_y_KPIs", ("cliente", "venta", "comercial", "cotiz", "arl", "competencia", "gremio", "inventario", "proveedor", "equipo", "certificad", "kpi", "trazabilidad")),
    ]

    def ingest_research_bundle(self, source_path: Path) -> Dict[str, Any]:
        """Lee un .zip o carpeta con investigaciones (.xlsx, .docx, .html, .json) y calcula SHA-256."""
        source_path = Path(source_path)
        if not source_path.exists():
            raise FileNotFoundError(f"Fuente de investigación no encontrada: {source_path}")

        if source_path.is_file() and source_path.suffix.lower() == ".zip":
            with tempfile.TemporaryDirectory() as tmp_dir:
                with zipfile.ZipFile(source_path) as zf:
                    zf.extractall(tmp_dir)
                return self._scan_directory(Path(tmp_dir), origin_label=source_path.name)

        if source_path.is_dir():
            return self._scan_directory(source_path, origin_label=source_path.name)

        raise ValueError(f"Formato de fuente no soportado (use .zip o carpeta): {source_path}")

    def _scan_directory(self, root: Path, origin_label: str) -> Dict[str, Any]:
        fuentes_auditadas: List[Dict[str, Any]] = []
        parsed_xlsx: List[Dict[str, Any]] = []
        parsed_html: List[Dict[str, Any]] = []
        parsed_docx: List[Dict[str, Any]] = []
        parsed_json: List[Dict[str, Any]] = []
        notes_text: List[str] = []

        for file_path in sorted(root.rglob("*")):
            if not file_path.is_file():
                continue
            rel = str(file_path.relative_to(root))
            if any(part in rel for part in IGNORED_PARTS) or file_path.name.startswith(IGNORED_PREFIXES):
                continue

            suffix = file_path.suffix.lower()
            sha = _sha256_file(file_path)
            fuentes_auditadas.append(
                {
                    "archivo_relativo": rel,
                    "extension": suffix,
                    "tamano_bytes": file_path.stat().st_size,
                    "sha256": sha,
                }
            )

            if suffix == ".xlsx":
                parsed_xlsx.append(self._parse_xlsx(file_path, rel))
            elif suffix in (".html", ".htm"):
                parsed_html.append(self._parse_html(file_path, rel))
            elif suffix == ".docx" and DocxDocument is not None:
                parsed_docx.append(self._parse_docx(file_path, rel))
            elif suffix == ".json":
                try:
                    parsed_json.append(
                        {"archivo": rel, "data": json.loads(file_path.read_text(encoding="utf-8"))}
                    )
                except Exception:
                    pass
            elif suffix in (".txt", ".md"):
                try:
                    notes_text.append(file_path.read_text(encoding="utf-8", errors="ignore")[:4000])
                except Exception:
                    pass

        return {
            "origen": origin_label,
            "fuentes_auditadas": fuentes_auditadas,
            "xlsx_paneles": parsed_xlsx,
            "html_informes": parsed_html,
            "docx_documentos": parsed_docx,
            "json_recursos": parsed_json,
            "notas_texto": notes_text,
        }

    def _parse_xlsx(self, path: Path, rel: str) -> Dict[str, Any]:
        wb = openpyxl.load_workbook(path, data_only=True)
        sheets: Dict[str, List[List[str]]] = {}
        for name in wb.sheetnames:
            ws = wb[name]
            rows: List[List[str]] = []
            for row in ws.iter_rows(values_only=True):
                str_row = [_norm_text(cell) for cell in row]
                if any(str_row):
                    # Trim trailing empty cells for clean rows
                    while str_row and not str_row[-1]:
                        str_row.pop()
                    rows.append(str_row)
            sheets[name] = rows
        return {
            "archivo": rel,
            "panel_tipo": self._classify_xlsx(rel, sheets),
            "sheets": sheets,
        }

    @staticmethod
    def _classify_xlsx(rel: str, sheets: Dict[str, List[List[str]]]) -> str:
        name_norm = _norm_key(rel)
        if "poder" in name_norm or "interes" in name_norm:
            return "matriz_poder_interes"
        if "stakeholder" in name_norm or "involucrado" in name_norm:
            return "stakeholders"
        if "marco" in name_norm or "logico" in name_norm:
            return "marco_logico"
        if "pestel" in name_norm:
            return "pestel"
        if "dofa" in name_norm or "swot" in name_norm:
            return "dofa"
        if "alternativa" in name_norm:
            return "alternativas"

        # Fallback por contenido de encabezados
        flat_text = _norm_key(" ".join(" ".join(r) for rows in sheets.values() for r in rows[:3]))
        if "intereses clave" in flat_text and "problemas percibidos" in flat_text:
            return "stakeholders"
        if "promotores" in flat_text and "latentes" in flat_text:
            return "matriz_poder_interes"
        if "problema central" in flat_text or "objetivo general" in flat_text:
            return "marco_logico"
        if "fortalezas" in flat_text and "debilidades" in flat_text:
            return "dofa"
        if "politico" in flat_text and "economico" in flat_text:
            return "pestel"
        if "alternativa" in flat_text and "viabilidad" in flat_text:
            return "alternativas"
        return "desconocido"

    @staticmethod
    def _parse_html(path: Path, rel: str) -> Dict[str, Any]:
        content = path.read_text(encoding="utf-8", errors="ignore")
        extractor = _SimpleHTMLTextExtractor()
        extractor.feed(content)
        title_match = re.search(r"<title[^>]*>(.*?)</title>", content, re.IGNORECASE | re.DOTALL)
        return {
            "archivo": rel,
            "titulo": _norm_text(title_match.group(1)) if title_match else Path(rel).stem,
            "headings": extractor.headings[:30],
        }

    @staticmethod
    def _parse_docx(path: Path, rel: str) -> Dict[str, Any]:
        try:
            doc = DocxDocument(str(path))
            paras = [_norm_text(p.text) for p in doc.paragraphs if _norm_text(p.text)]
            return {"archivo": rel, "parrafos_muestra": paras[:20], "total_parrafos": len(paras)}
        except Exception:
            return {"archivo": rel, "parrafos_muestra": [], "total_parrafos": 0}

    def _infer_categoria_y_canal(self, grupo: str, mandatos: str) -> Tuple[str, str, str]:
        txt = _norm_key(f"{grupo} {mandatos}")
        if any(w in txt for w in ("gerencia", "socio", "equipo", "interno", "personal", "desarrollo ti", "consultor")):
            if "desarrollo" in txt or "ti" in txt:
                return "Interno", "Capa 1: Comunidad Interna (Soporte_Tech_y_Cambios)", "dev@[Dominio]"
            if "administrativo" in txt or "comercial" in txt:
                return "Interno", "Capa 1: Comunidad Interna (Operacion_y_Proyectos)", "facturacion@[Dominio]"
            if "gerencia" in txt or "socio" in txt:
                return "Interno", "Capa 1: Comunidad Interna (Avisos_y_KPIs)", "admin@[Dominio]"
            return "Interno", "Capa 1: Comunidad Interna (Relevos_IA_y_Tareas)", "admin@[Dominio]"

        if any(w in txt for w in ("cliente", "pyme", "trabajadores finales", "beneficiario")):
            return "Cliente", "Capa 2: Grupo Individual Aislado ([Empresa] x [Cliente])", "soporte@[Dominio]"
        if any(w in txt for w in ("proveedor", "fabricante", "distribuidor", "cloud")):
            return "Proveedor", "Capa 2: Grupo Individual Aislado ([Empresa] x [Proveedor])", "facturacion@[Dominio]"
        if any(w in txt for w in ("ministerio", "dian", "sic", "superintendencia", "camara de comercio", "ccb", "hacienda", "secretaria")):
            return "Regulador", "Capa 2: Canal Institucional Formal (Sin grupo externo compartido)", "admin@[Dominio]"
        if any(w in txt for w in ("banca", "banco", "entidad bancaria", "financiero", "arl", "fondo", "inversionista")):
            return "Aliado_Financiero_Canal", "Capa 2: Grupo Individual Aislado ([Empresa] x [Aliado])", "facturacion@[Dominio]"
        if any(w in txt for w in ("competencia", "sena")):
            return "Competencia", "Monitoreo Externo (Sin canal WhatsApp directo)", "soporte@[Dominio]"
        if "comunidad digital" in txt:
            return "Ecosistema_Digital", "Capa 3: Canal Público Oficial ([Nombre_Empresa])", "soporte@[Dominio]"
        return "Ecosistema", "Capa 2: Grupo Individual Aislado / Alianzas", "soporte@[Dominio]"

    def _score_poder_interes(
        self,
        grupo: str,
        mandatos: str,
        intereses: str,
        estrategia_gestion: str,
        cuadrantes_hint: List[str],
    ) -> Tuple[float, float, str]:
        txt = _norm_key(f"{grupo} {mandatos} {intereses} {estrategia_gestion}")

        # Poder (1.0 - 5.0)
        poder = 2.5
        if any(w in txt for w in ("gerencia", "socio", "capital", "tomador de decisiones", "patrocinador")):
            poder = 5.0
        elif any(w in txt for w in ("regulador", "sancion", "ivc", "dian", "sic", "mintrabajo", "ministerio", "camara de comercio", "hacienda")):
            poder = 4.8
        elif any(w in txt for w in ("arl", "banca", "banco", "entidad bancaria", "financiero", "inversionista", "riesgo alto", "poder de compra")):
            poder = 4.3
        elif any(w in txt for w in ("desarrollo ti", "consultor de software", "proveedor", "sena", "gremio", "minsalud", "mintransporte")):
            poder = 3.8
        elif any(w in txt for w in ("interno", "consultores", "instructores", "administrativo", "comercial", "pyme", "trabajadores", "comunidad", "competencia", "academia", "socorro")):
            poder = 2.6

        # Interés (1.0 - 5.0)
        interes = 2.6
        if any(w in txt for w in ("gerencia", "socio", "interno", "consultor", "instructor", "administrativo", "comercial", "desarrollo ti")):
            interes = 4.8
        elif any(w in txt for w in ("riesgo alto", "arl", "trabajadores", "beneficiarios", "comunidad digital", "mintrabajo", "camara de comercio", "banca", "banco", "entidad bancaria")):
            interes = 4.3
        elif "pyme" in txt:
            interes = 3.8
        elif any(w in txt for w in ("dian", "sic", "minsalud", "mintransporte", "hacienda", "sena", "proveedor", "financiero")):
            interes = 2.7
        elif any(w in txt for w in ("competencia", "academia", "socorro", "gremio")):
            interes = 2.2

        # Ajuste suave por cuadrante único original si no hubo ambigüedad
        if len(cuadrantes_hint) == 1:
            hint = cuadrantes_hint[0]
            if hint == "Promotores":
                poder = max(poder, 3.8)
                interes = max(interes, 3.8)
            elif hint == "Latentes":
                poder = max(poder, 3.8)
                interes = min(interes, 3.1)
            elif hint == "Defensores":
                poder = min(poder, 3.1)
                interes = max(interes, 3.8)
            elif hint == "Indiferentes":
                poder = min(poder, 3.0)
                interes = min(interes, 3.0)

        if poder >= 3.5 and interes >= 3.5:
            cuadrante = "Promotores"
        elif poder >= 3.5 and interes < 3.5:
            cuadrante = "Latentes"
        elif poder < 3.5 and interes >= 3.5:
            cuadrante = "Defensores"
        else:
            cuadrante = "Indiferentes"

        return round(poder, 1), round(interes, 1), cuadrante

    def discover_stakeholders(
        self,
        bundle: Dict[str, Any],
        context_data: Optional[Dict[str, Any]] = None,
        allow_multi_quadrant: bool = True,
    ) -> Dict[str, Any]:
        """Extrae, normaliza, fusiona con contexto y audita la Matriz Poder vs. Interés (Multi-Panel por defecto)."""
        raw_rows: List[Dict[str, Any]] = []
        quadrant_hints: Dict[str, List[str]] = {}

        for panel in bundle.get("xlsx_paneles", []):
            if panel["panel_tipo"] == "stakeholders":
                for rows in panel["sheets"].values():
                    if not rows:
                        continue
                    headers = [_norm_key(h) for h in rows[0]]
                    idx_map = {
                        "grupo": next((i for i, h in enumerate(headers) if "grupo" in h or "stakeholder" in h), 0),
                        "intereses": next((i for i, h in enumerate(headers) if "interes" in h), 1),
                        "problemas": next((i for i, h in enumerate(headers) if "problema" in h), 2),
                        "mandatos": next((i for i, h in enumerate(headers) if "mandato" in h or "recurso" in h), 3),
                        "participacion": next((i for i, h in enumerate(headers) if "participacion" in h), 4),
                        "gestion": next((i for i, h in enumerate(headers) if "gestion" in h), 5),
                        "personas": next((i for i, h in enumerate(headers) if "persona" in h or "institucion" in h), 6),
                    }
                    for r in rows[1:]:
                        def _get(col_key: str) -> str:
                            idx = idx_map[col_key]
                            return r[idx] if idx < len(r) else ""

                        grupo = _get("grupo")
                        if not grupo:
                            continue
                        raw_rows.append(
                            {
                                "grupo": grupo,
                                "intereses_clave": _get("intereses"),
                                "problemas_percibidos": _get("problemas"),
                                "mandatos_recursos": _get("mandatos"),
                                "estrategia_participacion": _get("participacion"),
                                "estrategia_gestion": _get("gestion"),
                                "personas_o_instituciones": _get("personas"),
                                "origen": panel["archivo"],
                            }
                        )

            elif panel["panel_tipo"] == "matriz_poder_interes":
                for rows in panel["sheets"].values():
                    for r in rows:
                        if len(r) < 2:
                            continue
                        quad_label = _norm_key(r[0])
                        quad_name = None
                        if "promotor" in quad_label:
                            quad_name = "Promotores"
                        elif "latente" in quad_label:
                            quad_name = "Latentes"
                        elif "defensor" in quad_label:
                            quad_name = "Defensores"
                        elif "indiferente" in quad_label:
                            quad_name = "Indiferentes"
                        if quad_name:
                            quadrant_hints[quad_name] = quadrant_hints.get(quad_name, []) + [r[1]]

        # Agregar extra_stakeholders del contexto operativo (si los hay)
        if context_data:
            for extra in context_data.get("extra_stakeholders", []):
                grupo_extra = _norm_text(extra.get("grupo", ""))
                if not grupo_extra:
                    continue
                if any(_norm_key(existing["grupo"]) == _norm_key(grupo_extra) for existing in raw_rows):
                    continue
                raw_cuadrantes = extra.get("cuadrantes")
                cuadrantes_forzados: List[str] = []
                if isinstance(raw_cuadrantes, list):
                    for q in raw_cuadrantes:
                        qn = _norm_text(q)
                        if qn in CANONICAL_QUADRANTS and qn not in cuadrantes_forzados:
                            cuadrantes_forzados.append(qn)
                single_q = _norm_text(extra.get("cuadrante", ""))
                if single_q in CANONICAL_QUADRANTS and single_q not in cuadrantes_forzados:
                    cuadrantes_forzados.insert(0, single_q)
                cuadrantes_forzados = [q for q in CANONICAL_QUADRANTS if q in cuadrantes_forzados]
                raw_rows.append(
                    {
                        "grupo": grupo_extra,
                        "intereses_clave": _norm_text(extra.get("intereses_clave", "")),
                        "problemas_percibidos": _norm_text(extra.get("problemas_percibidos", "")),
                        "mandatos_recursos": _norm_text(extra.get("mandatos_recursos", "")),
                        "estrategia_participacion": _norm_text(extra.get("estrategia_participacion", "")),
                        "estrategia_gestion": _norm_text(extra.get("estrategia_gestion", "")),
                        "personas_o_instituciones": _norm_text(extra.get("personas_o_instituciones", "")),
                        "cuadrante_forzado": single_q,
                        "cuadrantes_forzados": cuadrantes_forzados,
                        "nota_multipanel": _norm_text(extra.get("nota_multipanel", "")),
                        "origen": "contexto_operativo",
                    }
                )

        # Cruzar con hints originales de la matriz 2x2 para detectar multi-panel/duplicados y huérfanos
        stakeholders: List[StakeholderRecord] = []
        duplicados_detectados: List[Dict[str, Any]] = []
        actores_multipanel: List[Dict[str, Any]] = []
        huerfanos_detectados: List[str] = []

        for idx, item in enumerate(raw_rows, start=1):
            stk_id = f"STK-{idx:02d}"
            grupo = item["grupo"]
            grupo_norm = _norm_key(grupo)
            matched_quads_raw: List[str] = []
            for q_name in CANONICAL_QUADRANTS:
                texts = quadrant_hints.get(q_name, [])
                if not texts:
                    continue
                combined_q = _norm_key(" ".join(texts))
                # Coincidencia por nombre completo o prefijo distintivo (hasta paréntesis o guion)
                base_name = _norm_key(re.split(r"[\(\-]", grupo)[0])
                if grupo_norm in combined_q or (len(base_name) >= 4 and base_name in combined_q):
                    matched_quads_raw.append(q_name)
            matched_quads = [q for q in CANONICAL_QUADRANTS if q in set(matched_quads_raw)]

            if len(matched_quads) > 1 and not allow_multi_quadrant:
                duplicados_detectados.append(
                    {"grupo": grupo, "cuadrantes_previos": matched_quads}
                )
            elif len(matched_quads) == 0 and item.get("origen") != "contexto_operativo":
                huerfanos_detectados.append(grupo)

            poder, interes, scored_cuadrante = self._score_poder_interes(
                grupo=grupo,
                mandatos=item["mandatos_recursos"],
                intereses=item["intereses_clave"],
                estrategia_gestion=item["estrategia_gestion"],
                cuadrantes_hint=matched_quads,
            )

            cuadrantes_forzados = item.get("cuadrantes_forzados") or []
            cuadrante_forzado = item.get("cuadrante_forzado", "")
            es_multipanel = False
            nota_multipanel = ""

            if allow_multi_quadrant:
                if cuadrantes_forzados:
                    active_quads = [q for q in CANONICAL_QUADRANTS if q in cuadrantes_forzados]
                elif len(matched_quads) >= 2:
                    active_quads = list(matched_quads)
                elif len(matched_quads) == 1:
                    active_quads = [matched_quads[0]]
                elif cuadrante_forzado in CANONICAL_QUADRANTS:
                    active_quads = [cuadrante_forzado]
                else:
                    active_quads = [scored_cuadrante]

                cuadrante = active_quads[0]
                if len(active_quads) >= 2:
                    es_multipanel = True
                    nota_multipanel = item.get("nota_multipanel") or (
                        f"Stakeholder multi-panel ({' + '.join(active_quads)}): "
                        "requiere gestión diferenciada por subsegmento, poder contractual o rol operativo."
                    )
                    actores_multipanel.append(
                        {
                            "stk_id": stk_id,
                            "grupo": grupo,
                            "cuadrantes": active_quads,
                            "nota": nota_multipanel,
                        }
                    )
                if cuadrantes_forzados or cuadrante_forzado in CANONICAL_QUADRANTS:
                    if any(q in ("Promotores", "Latentes") for q in active_quads):
                        poder = max(poder, 4.2)
                    if any(q in ("Promotores", "Defensores") for q in active_quads):
                        interes = max(interes, 4.2)
            else:
                cuadrante = scored_cuadrante
                if cuadrante_forzado in CANONICAL_QUADRANTS:
                    cuadrante = cuadrante_forzado
                elif cuadrantes_forzados:
                    cuadrante = cuadrantes_forzados[0]
                if cuadrante_forzado in CANONICAL_QUADRANTS or cuadrantes_forzados:
                    if cuadrante in ("Promotores", "Latentes"):
                        poder = max(poder, 4.2)
                    if cuadrante in ("Promotores", "Defensores"):
                        interes = max(interes, 4.2)
                active_quads = [cuadrante]

            categoria, capa_wa, correo_func = self._infer_categoria_y_canal(
                grupo, item["mandatos_recursos"]
            )
            stakeholders.append(
                StakeholderRecord(
                    stk_id=stk_id,
                    grupo=grupo,
                    categoria=categoria,
                    intereses_clave=item["intereses_clave"],
                    problemas_percibidos=item["problemas_percibidos"],
                    mandatos_recursos=item["mandatos_recursos"],
                    estrategia_participacion=item["estrategia_participacion"],
                    estrategia_gestion=item["estrategia_gestion"],
                    personas_o_instituciones=item["personas_o_instituciones"],
                    poder_score=poder,
                    interes_score=interes,
                    cuadrante=cuadrante,
                    cuadrantes=active_quads,
                    es_multipanel=es_multipanel,
                    nota_multipanel=nota_multipanel,
                    cuadrantes_originales=matched_quads,
                    capa_whatsapp=capa_wa,
                    correo_funcional=correo_func,
                    origen=item["origen"],
                )
            )

        matriz_2x2 = {
            q: [asdict(s) for s in stakeholders if q in s.cuadrantes]
            for q in CANONICAL_QUADRANTS
        }

        return {
            "total_stakeholders": len(stakeholders),
            "total_asignaciones_panel": sum(len(v) for v in matriz_2x2.values()),
            "modo_multipanel": allow_multi_quadrant,
            "stakeholders": [asdict(s) for s in stakeholders],
            "matriz_poder_interes": matriz_2x2,
            "auditoria_matriz": {
                "actores_multipanel": actores_multipanel,
                "duplicados_resueltos": duplicados_detectados if not allow_multi_quadrant else [],
                "huerfanos_clasificados": huerfanos_detectados,
                "agregados_desde_contexto": [
                    s.grupo for s in stakeholders if s.origen == "contexto_operativo"
                ],
            },
        }

    def _infer_domain(self, text: str) -> str:
        norm = _norm_key(text)
        best_domain = "07_Operacion_Comercial_y_KPIs"
        best_hits = 0
        for domain, kws in self.DOMAIN_KEYWORDS:
            hits = sum(1 for kw in kws if kw in norm)
            if hits > best_hits:
                best_hits = hits
                best_domain = domain
        return best_domain

    def _match_affected_stakeholders(
        self,
        text: str,
        stakeholders: List[Dict[str, Any]],
    ) -> List[str]:
        norm_t = _norm_key(text)
        matched: List[str] = []
        for stk in stakeholders:
            tokens = [
                tok
                for tok in _norm_key(stk["grupo"]).split()
                if len(tok) >= 4 and tok not in ("para", "empresas", "grupo", "equipo", "clientes")
            ]
            if any(tok in norm_t for tok in tokens[:4]):
                matched.append(stk["stk_id"])
        return matched[:6]

    def discover_problems(
        self,
        bundle: Dict[str, Any],
        stakeholders: List[Dict[str, Any]],
        context_data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Extrae Árbol de Problemas, Debilidades/Amenazas DOFA, riesgos PESTEL y brechas operativas."""
        problema_central = ""
        causas_directas: List[str] = []
        causas_indirectas: List[str] = []
        efectos_directos: List[str] = []
        efectos_indirectos: List[str] = []
        debilidades: List[str] = []
        amenazas: List[str] = []
        pestel_items: List[Dict[str, str]] = []

        for panel in bundle.get("xlsx_paneles", []):
            if panel["panel_tipo"] == "marco_logico":
                for sheet_name, rows in panel["sheets"].items():
                    if "problema" in _norm_key(sheet_name) or any(
                        "problema central" in _norm_key(r[0]) for r in rows if r
                    ):
                        for r in rows:
                            head = _norm_key(r[0]) if r else ""
                            vals = [c for c in r[1:] if c]
                            if "problema central" in head and vals:
                                problema_central = " ".join(vals)
                            elif "causas directas" in head:
                                causas_directas.extend(vals)
                            elif "causas indirectas" in head:
                                causas_indirectas.extend(vals)
                            elif "efectos directos" in head:
                                efectos_directos.extend(vals)
                            elif "efectos indirectos" in head:
                                efectos_indirectos.extend(vals)

            elif panel["panel_tipo"] == "dofa":
                for rows in panel["sheets"].values():
                    for r in rows:
                        for cell in r:
                            if cell.lower().startswith("debilidades"):
                                debilidades.extend(_split_bullets(cell.split("\n", 1)[-1] if "\n" in cell else cell))
                            elif cell.lower().startswith("amenazas"):
                                amenazas.extend(_split_bullets(cell.split("\n", 1)[-1] if "\n" in cell else cell))

            elif panel["panel_tipo"] == "pestel":
                for rows in panel["sheets"].values():
                    if len(rows) < 2:
                        continue
                    for r in rows[1:]:
                        if len(r) < 4:
                            continue
                        pestel_items.append(
                            {
                                "factor": r[0],
                                "impacto": r[1],
                                "tendencia": r[2],
                                "analisis": r[3],
                                "implicacion_estrategica": r[4] if len(r) > 4 else "",
                            }
                        )

        problemas: List[ProblemRecord] = []
        prb_counter = 1

        def _add_problem(
            tipo: str,
            titulo: str,
            descripcion: str,
            severidad: str,
            fuente: str,
            porques: Optional[List[str]] = None,
        ) -> None:
            nonlocal prb_counter
            dominio = self._infer_domain(f"{titulo} {descripcion}")
            afectados = self._match_affected_stakeholders(f"{titulo} {descripcion}", stakeholders)
            problemas.append(
                ProblemRecord(
                    prb_id=f"PRB-{prb_counter:02d}",
                    tipo=tipo,
                    titulo=titulo[:140],
                    descripcion=descripcion,
                    severidad=severidad,
                    dominio_enterprise_os=dominio,
                    fuente=fuente,
                    causas_raiz_5_porques=porques or [],
                    stakeholders_afectados=afectados,
                )
            )
            prb_counter += 1

        if problema_central:
            _add_problem(
                tipo="Problema_Central",
                titulo="Operación fragmentada y ausencia de sistema integrado de datos",
                descripcion=problema_central,
                severidad="ROJO",
                fuente="Marco Lógico (Tronco)",
            )

        for causa in causas_directas:
            partes = [p.strip() for p in re.split(r"→|->", causa) if p.strip()]
            titulo = partes[0].split("\n")[0]
            _add_problem(
                tipo="Causa_Directa",
                titulo=titulo,
                descripcion=causa,
                severidad="ROJO" if any(w in _norm_key(causa) for w in ("normativ", "compliance", "uml", "manual")) else "AMBAR",
                fuente="Marco Lógico (Causas Directas / 5 Porqués)",
                porques=partes[1:] if len(partes) > 1 else [],
            )

        for deb in debilidades[:8]:
            _add_problem(
                tipo="Debilidad_DOFA",
                titulo=deb.split(".")[0],
                descripcion=deb,
                severidad="AMBAR",
                fuente="DOFA (Debilidades Internas)",
            )

        for amz in amenazas[:8]:
            sev = "ROJO" if any(w in _norm_key(amz) for w in ("sancion", "accidente", "legal", "fraud")) else "AMBAR"
            _add_problem(
                tipo="Amenaza_DOFA",
                titulo=amz.split(".")[0],
                descripcion=amz,
                severidad=sev,
                fuente="DOFA (Amenazas Externas)",
            )

        for factor in pestel_items:
            if any(w in _norm_key(factor["impacto"]) for w in ("negativ", "mixt", "determinant", "estrict")):
                _add_problem(
                    tipo="Riesgo_PESTEL",
                    titulo=f"Factor {factor['factor']}: {factor['impacto']}",
                    descripcion=factor["analisis"],
                    severidad="ROJO" if "determinant" in _norm_key(factor["impacto"]) else "AMBAR",
                    fuente=f"PESTEL ({factor['factor']})",
                )

        if context_data:
            for brecha in context_data.get("brechas_actuales", []):
                _add_problem(
                    tipo="Brecha_Operativa_Vigente",
                    titulo=brecha.get("titulo", "Brecha operativa"),
                    descripcion=brecha.get("descripcion", ""),
                    severidad=brecha.get("severidad", "AMBAR"),
                    fuente="Contexto Operativo Vigente",
                )

        return {
            "problema_central": problema_central,
            "causas_directas": causas_directas,
            "causas_indirectas": causas_indirectas,
            "efectos_directos": efectos_directos,
            "efectos_indirectos": efectos_indirectos,
            "pestel": pestel_items,
            "debilidades_dofa": debilidades,
            "amenazas_dofa": amenazas,
            "total_problemas": len(problemas),
            "problemas": [asdict(p) for p in problemas],
        }

    def synthesize_solutions(
        self,
        bundle: Dict[str, Any],
        stakeholders: List[Dict[str, Any]],
        problems_data: Dict[str, Any],
        context_data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Extrae Árbol de Objetivos, estrategias DOFA, Alternativas ponderadas y backlog accionable."""
        objetivo_general = ""
        medios_directos: List[str] = []
        medios_indirectos: List[str] = []
        fines_directos: List[str] = []
        fines_indirectos: List[str] = []
        fortalezas: List[str] = []
        oportunidades: List[str] = []
        estrategias_dofa: Dict[str, str] = {}
        alternativas: List[Dict[str, Any]] = []
        recomendacion_narrativa = ""
        secuencia_recomendada: List[str] = []

        for panel in bundle.get("xlsx_paneles", []):
            if panel["panel_tipo"] == "marco_logico":
                for sheet_name, rows in panel["sheets"].items():
                    if "objetivo" in _norm_key(sheet_name) or any(
                        "objetivo general" in _norm_key(r[0]) for r in rows if r
                    ):
                        for r in rows:
                            head = _norm_key(r[0]) if r else ""
                            vals = [c for c in r[1:] if c]
                            if "objetivo general" in head and vals:
                                objetivo_general = " ".join(vals)
                            elif "medios directos" in head:
                                medios_directos.extend(vals)
                            elif "medios indirectos" in head:
                                medios_indirectos.extend(vals)
                            elif "fines directos" in head:
                                fines_directos.extend(vals)
                            elif "fines indirectos" in head:
                                fines_indirectos.extend(vals)

            elif panel["panel_tipo"] == "dofa":
                for rows in panel["sheets"].values():
                    for r in rows:
                        for cell in r:
                            low = cell.lower()
                            if low.startswith("fortalezas"):
                                fortalezas.extend(_split_bullets(cell.split("\n", 1)[-1] if "\n" in cell else cell))
                            elif low.startswith("oportunidades"):
                                oportunidades.extend(_split_bullets(cell.split("\n", 1)[-1] if "\n" in cell else cell))
                            elif "fo:" in low and "do:" in low:
                                for code in ("FO", "DO", "FA", "DA"):
                                    m = re.search(rf"{code}:\s*(.*?)(?=\b(?:FO|DO|FA|DA):|$)", cell, re.DOTALL)
                                    if m:
                                        estrategias_dofa[code] = _norm_text(m.group(1))

            elif panel["panel_tipo"] == "alternativas":
                for rows in panel["sheets"].values():
                    for r in rows:
                        if not r:
                            continue
                        first = _norm_key(r[0])
                        if first in ("a", "b", "c", "d", "e") and len(r) >= 9:
                            try:
                                total_val = float(r[8])
                            except ValueError:
                                total_val = 0.0
                            alternativas.append(
                                {
                                    "id": r[0],
                                    "alternativa": r[1],
                                    "descripcion": r[2],
                                    "costo": r[3],
                                    "impacto": r[4],
                                    "sostenibilidad": r[5],
                                    "viabilidad_tecnica": r[6],
                                    "aceptacion_social": r[7],
                                    "total": total_val,
                                }
                            )
                        elif "recomendacion final" in first and len(r) > 1:
                            recomendacion_narrativa = r[1]
                        elif "secuencia recomendada" in first and len(r) > 1:
                            secuencia_recomendada = _split_bullets(r[1])

        # Conciliar alternativa óptima por puntaje vs recomendación por fases
        mejor_puntaje = max(alternativas, key=lambda x: x["total"]) if alternativas else None
        conciliacion_estrategica = ""
        if mejor_puntaje and recomendacion_narrativa:
            conciliacion_estrategica = (
                f"Puntaje máximo: Alternativa {mejor_puntaje['id']} ({mejor_puntaje['alternativa']}, "
                f"{mejor_puntaje['total']} pts). Enfoque ejecutivo conciliado: ejecutar la arquitectura "
                "modular propia por fases incrementales (combinando núcleo UML propio A + despliegue progresivo C "
                "e integración de servicios commodity como facturación electrónica y contabilidad)."
            )

        problemas = problems_data.get("problemas", [])
        soluciones: List[SolutionRecord] = []
        sol_counter = 1

        def _add_solution(
            titulo: str,
            descripcion: str,
            estrategia_origen: str,
            prioridad: str,
            entregable: str,
        ) -> None:
            nonlocal sol_counter
            dominio = self._infer_domain(f"{titulo} {descripcion}")
            resueltos = [
                p["prb_id"]
                for p in problemas
                if p["dominio_enterprise_os"] == dominio
            ][:6]
            beneficiados = self._match_affected_stakeholders(f"{titulo} {descripcion}", stakeholders)
            if not beneficiados and stakeholders:
                beneficiados = [stakeholders[0]["stk_id"]]
            soluciones.append(
                SolutionRecord(
                    sol_id=f"SOL-{sol_counter:02d}",
                    titulo=titulo[:140],
                    descripcion=descripcion,
                    estrategia_origen=estrategia_origen,
                    prioridad=prioridad,
                    dominio_enterprise_os=dominio,
                    problemas_resueltos=resueltos,
                    stakeholders_beneficiados=beneficiados,
                    entregable_esperado=entregable,
                )
            )
            sol_counter += 1

        for code, strat_text in estrategias_dofa.items():
            _add_solution(
                titulo=f"Estrategia DOFA {code}",
                descripcion=strat_text,
                estrategia_origen=f"DOFA_{code}",
                prioridad="P1" if code in ("DO", "FO") else "P2",
                entregable=f"Plan de ejecución estratégica {code} con KPIs y trazabilidad",
            )

        for medio in medios_directos[:6]:
            titulo_m = medio.split("\n")[0].split(".")[0]
            _add_solution(
                titulo=titulo_m,
                descripcion=medio,
                estrategia_origen="Marco_Logico_Medio_Directo",
                prioridad="P1",
                entregable="Módulo operativo integrado en Enterprise-OS / Arquitectura UML",
            )

        for factor in problems_data.get("pestel", []):
            if factor.get("implicacion_estrategica"):
                _add_solution(
                    titulo=f"Afrontamiento PESTEL {factor['factor']}",
                    descripcion=factor["implicacion_estrategica"],
                    estrategia_origen=f"PESTEL_{factor['factor']}",
                    prioridad="P1" if factor["factor"].lower() in ("legal", "tecnológico", "tecnologico") else "P2",
                    entregable=f"Controles e indicadores del factor {factor['factor']}",
                )

        if context_data:
            for sol_ctx in context_data.get("soluciones_activas", []):
                _add_solution(
                    titulo=sol_ctx.get("titulo", "Solución en curso"),
                    descripcion=sol_ctx.get("descripcion", ""),
                    estrategia_origen="Implementacion_Activa",
                    prioridad=sol_ctx.get("prioridad", "P1"),
                    entregable=sol_ctx.get("entregable", "Entregable en Drive / GitHub"),
                )

        backlog = [
            {
                "ID_Item": f"TAR-STR-{idx:02d}",
                "Tipo_Nivel": "Tarea",
                "Nombre_Iniciativa": sol.titulo,
                "Dominio_Principal": sol.dominio_enterprise_os,
                "Ruta_Destino_Drive": f"{sol.dominio_enterprise_os}",
                "Archivos_a_Modificar": sol.entregable_esperado,
                "Tipo_Ejecucion": "Máquina IA" if idx % 2 == 0 else "Humano",
                "Stakeholder_ID": ", ".join(sol.stakeholders_beneficiados[:2]) or "STK-01",
                "Responsable": "Dirección General" if idx % 2 != 0 else "Enterprise-OS Agent",
                "Ejecutor_ID": "EMP-DIR-01" if idx % 2 != 0 else "IA-CHIEF-STAFF",
                "Revisor_QA_ID": "IA-CHIEF-STAFF" if idx % 2 != 0 else "EMP-DIR-01",
                "Entregar_A_ID": "EMP-OPS-01",
                "Accion_IA_Post_Entrega": f"Actualizar matriz de soluciones ({sol.sol_id}) y notificar en WhatsApp Capa 1.",
                "Estado": "Pendiente",
                "Avance_%": 0,
            }
            for idx, sol in enumerate(soluciones[:10], start=1)
        ]

        return {
            "objetivo_general": objetivo_general,
            "medios_directos": medios_directos,
            "medios_indirectos": medios_indirectos,
            "fines_directos": fines_directos,
            "fines_indirectos": fines_indirectos,
            "fortalezas_dofa": fortalezas,
            "oportunidades_dofa": oportunidades,
            "estrategias_dofa": estrategias_dofa,
            "alternativas_evaluadas": alternativas,
            "recomendacion_narrativa": recomendacion_narrativa,
            "conciliacion_estrategica": conciliacion_estrategica,
            "secuencia_implementacion": secuencia_recomendada,
            "total_soluciones": len(soluciones),
            "soluciones": [asdict(s) for s in soluciones],
            "backlog_accionable": backlog,
        }

    @staticmethod
    def diff_reports(current: Dict[str, Any], previous: Dict[str, Any]) -> Dict[str, Any]:
        """Compara un dataset estratégico actual contra el corte anterior."""
        prev_stks = {
            _norm_key(s["grupo"]): sorted(s.get("cuadrantes") or [s["cuadrante"]])
            for s in previous.get("stakeholders", {}).get("stakeholders", [])
        }
        curr_stks = {
            _norm_key(s["grupo"]): sorted(s.get("cuadrantes") or [s["cuadrante"]])
            for s in current.get("stakeholders", {}).get("stakeholders", [])
        }

        nuevos_stk = [
            s["grupo"]
            for s in current.get("stakeholders", {}).get("stakeholders", [])
            if _norm_key(s["grupo"]) not in prev_stks
        ]
        removidos_stk = [
            s["grupo"]
            for s in previous.get("stakeholders", {}).get("stakeholders", [])
            if _norm_key(s["grupo"]) not in curr_stks
        ]
        cambios_cuadrante = [
            {
                "grupo": s["grupo"],
                "antes": prev_stks[_norm_key(s["grupo"])],
                "despues": sorted(s.get("cuadrantes") or [s["cuadrante"]]),
            }
            for s in current.get("stakeholders", {}).get("stakeholders", [])
            if _norm_key(s["grupo"]) in prev_stks
            and prev_stks[_norm_key(s["grupo"])] != sorted(s.get("cuadrantes") or [s["cuadrante"]])
        ]

        prev_prb = {_norm_key(p["titulo"]) for p in previous.get("problemas", {}).get("problemas", [])}
        nuevos_prb = [
            p["titulo"]
            for p in current.get("problemas", {}).get("problemas", [])
            if _norm_key(p["titulo"]) not in prev_prb
        ]

        prev_sol = {_norm_key(s["titulo"]) for s in previous.get("soluciones", {}).get("soluciones", [])}
        nuevas_sol = [
            s["titulo"]
            for s in current.get("soluciones", {}).get("soluciones", [])
            if _norm_key(s["titulo"]) not in prev_sol
        ]

        return {
            "fecha_corte_anterior": previous.get("meta", {}).get("generado_en", "N/A"),
            "nuevos_stakeholders": nuevos_stk,
            "stakeholders_removidos": removidos_stk,
            "cambios_cuadrante": cambios_cuadrante,
            "nuevos_problemas": nuevos_prb,
            "nuevas_soluciones": nuevas_sol,
        }

    @classmethod
    def anonymize_data(cls, payload: Any, replacements: Dict[str, str]) -> Any:
        """Reemplaza de forma recursiva identificadores reales por placeholders agnósticos."""
        if isinstance(payload, dict):
            return {k: cls.anonymize_data(v, replacements) for k, v in payload.items()}
        if isinstance(payload, list):
            return [cls.anonymize_data(item, replacements) for item in payload]
        if isinstance(payload, str):
            text = payload
            for raw_val, token in sorted(replacements.items(), key=lambda kv: -len(kv[0])):
                if raw_val and raw_val.strip():
                    text = re.sub(re.escape(raw_val.strip()), token, text, flags=re.IGNORECASE)
            return text
        return payload

    def analyze(
        self,
        source_path: Path,
        context_path: Optional[Path] = None,
        previous_json_path: Optional[Path] = None,
        anonymize: bool = False,
        allow_multi_quadrant: bool = True,
    ) -> Dict[str, Any]:
        """Orquesta la ingesta y el descubrimiento completo Stakeholders -> Problemas -> Soluciones."""
        context_data: Optional[Dict[str, Any]] = None
        if context_path and Path(context_path).exists():
            raw_ctx = Path(context_path).read_text(encoding="utf-8")
            if Path(context_path).suffix.lower() in (".yaml", ".yml"):
                context_data = yaml.safe_load(raw_ctx)
            else:
                context_data = json.loads(raw_ctx)

        bundle = self.ingest_research_bundle(source_path)
        stk_res = self.discover_stakeholders(
            bundle,
            context_data=context_data,
            allow_multi_quadrant=allow_multi_quadrant,
        )
        prb_res = self.discover_problems(bundle, stk_res["stakeholders"], context_data=context_data)
        sol_res = self.synthesize_solutions(
            bundle, stk_res["stakeholders"], prb_res, context_data=context_data
        )

        report: Dict[str, Any] = {
            "meta": {
                "version_motor": "1.1.0",
                "empresa": (context_data or {}).get("empresa", "[Nombre_Empresa]"),
                "periodo": (context_data or {}).get("periodo", "2026-II"),
                "nicho": (context_data or {}).get("nicho", "servicios"),
                "generado_en": datetime.now(timezone.utc).isoformat(),
                "total_fuentes_auditadas": len(bundle["fuentes_auditadas"]),
            },
            "fuentes_auditadas": bundle["fuentes_auditadas"],
            "html_referencias": bundle["html_informes"],
            "contexto_operativo": context_data or {},
            "stakeholders": stk_res,
            "problemas": prb_res,
            "soluciones": sol_res,
        }

        if previous_json_path and Path(previous_json_path).exists():
            prev = json.loads(Path(previous_json_path).read_text(encoding="utf-8"))
            report["comparacion_corte_anterior"] = self.diff_reports(report, prev)

        if anonymize:
            replacements = copy.deepcopy((context_data or {}).get("identificadores_anonimizacion", {}))
            if context_data and context_data.get("empresa"):
                replacements[context_data["empresa"]] = "[Nombre_Empresa]"
            if isinstance(report.get("contexto_operativo"), dict):
                report["contexto_operativo"].pop("identificadores_anonimizacion", None)
            report = self.anonymize_data(report, replacements)
            report["meta"]["anonimizado"] = True

        return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Motor de Inteligencia Estratégica Enterprise-OS (Stakeholders Multi-Panel, Problemas y Soluciones)."
    )
    sub = parser.add_subparsers(dest="command", required=True)
    p_an = sub.add_parser("analyze", help="Ejecuta extracción y análisis estratégico desde .zip o carpeta")
    p_an.add_argument("--source", type=Path, required=True, help="Ruta a .zip o carpeta de investigación")
    p_an.add_argument("--context-json", type=Path, default=None, help="Contexto operativo semestral JSON/YAML")
    p_an.add_argument("--previous-json", type=Path, default=None, help="Dataset JSON del corte anterior para diff")
    p_an.add_argument("--output", type=Path, required=True, help="Archivo JSON de salida")
    p_an.add_argument("--anonymize", action="store_true", help="Anonimiza datos propios para Plantilla Maestra")
    p_an.add_argument(
        "--single-quadrant",
        action="store_true",
        help="Fuerza un único cuadrante 2x2 por stakeholder (desactiva el modo Multi-Panel por defecto)",
    )

    args = parser.parse_args(argv)
    if args.command == "analyze":
        engine = StrategicIntelligenceEngine()
        report = engine.analyze(
            source_path=args.source,
            context_path=args.context_json,
            previous_json_path=args.previous_json,
            anonymize=args.anonymize,
            allow_multi_quadrant=not args.single_quadrant,
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(
            json.dumps(
                {
                    "status": "ok",
                    "output": str(args.output),
                    "stakeholders": report["stakeholders"]["total_stakeholders"],
                    "asignaciones_panel": report["stakeholders"]["total_asignaciones_panel"],
                    "modo_multipanel": report["stakeholders"]["modo_multipanel"],
                    "problemas": report["problemas"]["total_problemas"],
                    "soluciones": report["soluciones"]["total_soluciones"],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
