#!/usr/bin/env python3
"""Núcleo v2.1 de Enterprise-OS Agent (Asistente Directivo IA Multisectorial).

Capacidades principales:
1. Asistente de onboarding desde plantilla + blueprint sectorial instanciando el modelo Empresa (8..* DominioArea),
   mapa espejo de correos funcionales, CuentaAcceso y estructura WhatsApp en 3 capas aisladas.
2. Registro y conciliación contable (`Contabilidad` y `MovimientoContable`) con soporte obligatorio,
   cálculo de Caja Disponible, Burn Rate, Runway 30/60/90d y alertas de concentración (>35%).
3. Validación maestra CCB↔RUT↔Banca, alertas CCB 60/90d y cálculo de semáforos KPI en 6 dimensiones.
4. Orquestación de relevos Humano ↔ IA (`HandoffEngine`) y sincronización hacia Google Drive / Sheets
   (`Registro_Proyectos_y_Tareas`, `Registro_Contable_Ingresos_Salidas` e `Historial_Cambios_y_Versiones`).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from skills.change_manager import ChangeManager  # noqa: E402
from src.google_workspace import (  # noqa: E402
    ACCOUNTING_HEADERS,
    CHANGES_HEADERS,
    PROJECTS_HEADERS,
    GoogleWorkspaceConnector,
)
from src.models import (  # noqa: E402
    AgenteIA,
    CanalComunicacion,
    Contabilidad,
    CuentaAcceso,
    Documento,
    DominioArea,
    Empleado,
    Empresa,
    IdentidadMarca,
    IndicadorKPI,
    MovimientoContable,
)
from src.workflows.handoff import WhatsAppThreeLayerRouter  # noqa: E402

BLUEPRINTS_DIR = ROOT_DIR / "config" / "blueprints"
BUSINESS_RULES_PATH = ROOT_DIR / "config" / "business_rules.yaml"
DESIGN_TOKENS_PATH = ROOT_DIR / "config" / "design_tokens.json"

VALID_NICHOS = (
    "servicios",
    "comercio",
    "manufactura_agro",
    "tecnologia_saas",
    "salud_educacion",
)

MARCADOR_BRECHA = "[Pendiente / Brecha]"

# Alias compatible con código que importaba DocumentoCorporativo en v1
DocumentoCorporativo = Documento


def _slugify(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", value.strip()).strip("_").lower()
    return cleaned or "empresa_enterprise_os"


class EnterpriseAgent:
    """Agente Directivo IA Multisectorial v2.1 de Enterprise-OS."""

    def __init__(
        self,
        rules_path: Path = BUSINESS_RULES_PATH,
        blueprints_dir: Path = BLUEPRINTS_DIR,
        connector: Optional[GoogleWorkspaceConnector] = None,
    ) -> None:
        self.rules_path = Path(rules_path)
        self.blueprints_dir = Path(blueprints_dir)
        self.rules = self._load_rules()
        self.connector = connector or GoogleWorkspaceConnector()

    def _load_rules(self) -> Dict[str, Any]:
        if not self.rules_path.exists():
            raise FileNotFoundError(f"No se encontró business_rules.yaml en {self.rules_path}")
        with self.rules_path.open("r", encoding="utf-8") as fh:
            return yaml.safe_load(fh)

    def load_blueprint(self, nicho: str) -> Dict[str, Any]:
        """Carga el blueprint JSON correspondiente al nicho solicitado."""
        if nicho not in VALID_NICHOS:
            raise ValueError(f"Nicho no soportado '{nicho}'. Opciones válidas: {VALID_NICHOS}")
        bp_path = self.blueprints_dir / f"{nicho}.json"
        if not bp_path.exists():
            raise FileNotFoundError(f"Blueprint no encontrado: {bp_path}")
        return json.loads(bp_path.read_text(encoding="utf-8"))

    def validar_nomenclatura_documento(self, nombre_archivo: str) -> Dict[str, Any]:
        """Valida si un nombre de archivo cumple `[Area]_[Tipo]_[Desc]_[YYYY-MM-DD]_v[N].[ext]`."""
        regex_str = self.rules["gobernanza_documental"]["nomenclatura"]["regex"]
        valido = bool(re.match(regex_str, nombre_archivo.strip()))
        return {
            "archivo": nombre_archivo,
            "valido": valido,
            "formato_esperado": self.rules["gobernanza_documental"]["nomenclatura"]["formato"],
        }

    def generar_mapa_correos(
        self,
        correo_principal: str,
        forzar_alias: bool = False,
    ) -> Dict[str, Any]:
        """Genera el mapa espejo de correos funcionales a partir del correo principal."""
        correo = correo_principal.strip()
        if "@" not in correo or correo.startswith("@") or correo.endswith("@"):
            raise ValueError(f"Correo principal inválido: '{correo_principal}'")

        local_part, domain_part = correo.split("@", 1)
        domain_lower = domain_part.lower()
        correo_cfg = self.rules["correos_funcionales"]
        public_providers = set(correo_cfg.get("proveedores_publicos_alias", []))
        roles = correo_cfg.get("roles_canonicos", [])

        usa_alias = forzar_alias or (domain_lower in public_providers) or domain_part.startswith("[")
        modo = "fase_inicial_alias" if usa_alias else "dominio_propio"
        base_alias = local_part.split("+", 1)[0]

        cuentas: Dict[str, str] = {}
        detalle_roles: List[Dict[str, str]] = []
        for rol_info in roles:
            rol_id = rol_info["id"]
            if usa_alias:
                email_funcional = f"{base_alias}+{rol_id}@{domain_part}"
            else:
                email_funcional = f"{rol_id}@{domain_part}"
            cuentas[rol_id] = email_funcional
            detalle_roles.append(
                {
                    "rol": rol_id,
                    "correo": email_funcional,
                    "descripcion": rol_info["descripcion"],
                }
            )

        propiedad_raw = correo_cfg.get("propiedad_herramientas", {})
        matriz_propiedad = {
            herramienta: {
                "rol_responsable": rol_id,
                "correo_asignado": cuentas.get(rol_id, correo),
            }
            for herramienta, rol_id in propiedad_raw.items()
        }

        return {
            "correo_principal": correo,
            "dominio": domain_part,
            "modo": modo,
            "requiere_migracion_dominio": usa_alias,
            "cuentas": cuentas,
            "detalle_roles": detalle_roles,
            "matriz_propiedad_herramientas": matriz_propiedad,
            "reglas_seguridad": correo_cfg.get("seguridad_accesos", {}),
        }

    def construir_contabilidad_desde_blueprint(
        self,
        nicho: str,
        moneda: str = "[Moneda]",
    ) -> Contabilidad:
        """Instancia Contabilidad y sus MovimientoContable iniciales desde el blueprint del nicho."""
        bp = self.load_blueprint(nicho)
        cfg = bp.get("contabilidad_base", {})
        cont = Contabilidad(
            moneda=moneda,
            saldo_inicial_caja=float(cfg.get("saldo_inicial_caja", 0.0)),
            cuentas_por_cobrar_30d=float(cfg.get("cuentas_por_cobrar_30d", 0.0)),
            cuentas_por_cobrar_60d=float(cfg.get("cuentas_por_cobrar_60d", 0.0)),
            cuentas_por_cobrar_90d=float(cfg.get("cuentas_por_cobrar_90d", 0.0)),
        )
        for item in cfg.get("movimientos_iniciales", []):
            mov = MovimientoContable(
                id_movimiento=item["id_movimiento"],
                fecha=item["fecha"],
                tipo=item["tipo"],
                categoria=item["categoria"],
                monto=float(item["monto"]),
                tercero=item["tercero"],
                proyecto_id=item.get("proyecto_id"),
                documento_soporte_id=item.get("documento_soporte_id") or None,
                estado_conciliacion=item.get("estado_conciliacion", "Pendiente"),
                horas_registro=float(item.get("horas_registro", 1.0)),
                notas=item.get("notas", ""),
            )
            cont.registrar_movimiento(mov)
        return cont

    def registrar_y_evaluar_movimiento(
        self,
        contabilidad: Contabilidad,
        id_movimiento: str,
        fecha: str,
        tipo: str,
        categoria: str,
        monto: float,
        tercero: str,
        proyecto_id: Optional[str] = None,
        documento_soporte_id: Optional[str] = None,
        conciliar_inmediato: bool = False,
        horas_registro: float = 1.0,
        notas: str = "",
    ) -> Dict[str, Any]:
        """Registra un MovimientoContable, valida soporte si solicita conciliación y recalcula KPIs financieros."""
        estado_inicial = "Conciliado" if conciliar_inmediato else "Pendiente"
        mov = MovimientoContable(
            id_movimiento=id_movimiento,
            fecha=fecha,
            tipo=tipo,
            categoria=categoria,
            monto=monto,
            tercero=tercero,
            proyecto_id=proyecto_id,
            documento_soporte_id=documento_soporte_id,
            estado_conciliacion=estado_inicial,
            horas_registro=horas_registro,
            notas=notas,
        )
        contabilidad.registrar_movimiento(mov)
        return {
            "movimiento": mov.to_dict(),
            "resumen_contable": contabilidad.resumen_ejecutivo(),
        }

    def validar_consistencia_maestra(
        self,
        fuentes: Dict[str, Dict[str, str]],
        fecha_expedicion_ccb: Optional[date] = None,
        hoy: Optional[date] = None,
    ) -> Dict[str, Any]:
        """Ejecuta cruce carácter por carácter entre CCB, RUT y Banca + vigencia CCB 60/90d."""
        cruce_cfg = self.rules["gobernanza_documental"]["cruce_obligatorio"]
        campos_criticos = cruce_cfg["campos_criticos"]
        fuentes_esperadas = cruce_cfg["fuentes"]

        brechas_faltantes: List[Dict[str, str]] = []
        discrepancias: List[Dict[str, Any]] = []

        for fuente_nombre in fuentes_esperadas:
            if fuente_nombre not in fuentes:
                brechas_faltantes.append(
                    {
                        "fuente": fuente_nombre,
                        "campo": "documento_completo",
                        "estado": MARCADOR_BRECHA,
                    }
                )

        for campo in campos_criticos:
            valores_por_fuente: Dict[str, str] = {}
            for fuente_nombre, datos in fuentes.items():
                raw_val = str(datos.get(campo, "") or "").strip()
                if not raw_val or raw_val == MARCADOR_BRECHA:
                    brechas_faltantes.append(
                        {
                            "fuente": fuente_nombre,
                            "campo": campo,
                            "estado": MARCADOR_BRECHA,
                        }
                    )
                else:
                    valores_por_fuente[fuente_nombre] = raw_val

            if len(set(valores_por_fuente.values())) > 1:
                discrepancias.append(
                    {
                        "campo": campo,
                        "valores": valores_por_fuente,
                    }
                )

        alerta_ccb = None
        if fecha_expedicion_ccb is not None:
            ccb_doc = Documento(
                codigo_area="LEG",
                tipo_doc="CCB",
                descripcion="CertificadoExistencia",
                fecha_emision=fecha_expedicion_ccb,
                vigencia_dias=90,
            )
            alerta_ccb = ccb_doc.estado_vigencia(hoy=hoy)

        bloqueo_operativo = bool(discrepancias) or (
            alerta_ccb is not None and alerta_ccb["semaforo"] == "ROJO"
        )
        consistente = (
            len(discrepancias) == 0
            and len(brechas_faltantes) == 0
            and (alerta_ccb is None or alerta_ccb["semaforo"] != "ROJO")
        )

        return {
            "consistente": consistente,
            "bloqueo_operativo": bloqueo_operativo,
            "discrepancias": discrepancias,
            "brechas_pendientes": brechas_faltantes,
            "alerta_ccb": alerta_ccb,
        }

    def evaluar_radar_sustentabilidad(self, metricas_riesgo: Dict[str, Any]) -> Dict[str, Any]:
        """Evalúa concentración de clientes (>35%), runway (<3m), cartera (>30/60d) y SaaS sprawl."""
        sust_cfg = self.rules["sustentabilidad"]
        alertas: List[Dict[str, str]] = []

        concentracion = float(metricas_riesgo.get("concentracion_cliente_max_pct", 0.0))
        if concentracion > sust_cfg["concentracion_cliente"]["umbral_critico_max_pct"]:
            alertas.append(
                {
                    "area": "Concentración de Cliente",
                    "nivel": "ROJO",
                    "detalle": (
                        f"Cliente principal concentra {concentracion}% de ingresos "
                        f"(límite máximo {sust_cfg['concentracion_cliente']['umbral_critico_max_pct']}%)."
                    ),
                }
            )
        elif concentracion >= sust_cfg["concentracion_cliente"]["umbral_preventivo_pct"]:
            alertas.append(
                {
                    "area": "Concentración de Cliente",
                    "nivel": "AMBAR",
                    "detalle": f"Concentración preventiva en {concentracion}% (umbral crítico 35%).",
                }
            )

        runway = float(metricas_riesgo.get("runway_meses", 6.0))
        if runway < sust_cfg["liquidez_y_runway"]["runway_critico_menor_meses"]:
            alertas.append(
                {
                    "area": "Runway Financiero",
                    "nivel": "ROJO",
                    "detalle": f"Runway crítico de {runway} meses (< 3 meses de operación).",
                }
            )
        elif runway < sust_cfg["liquidez_y_runway"]["runway_verde_min_meses"]:
            alertas.append(
                {
                    "area": "Runway Financiero",
                    "nivel": "AMBAR",
                    "detalle": f"Runway en zona preventiva ({runway} meses; meta >= 6 meses).",
                }
            )

        mora_dias = int(metricas_riesgo.get("cartera_mora_max_dias", 0))
        if mora_dias > sust_cfg["cartera_vencida"]["bloqueo_servicios_dias"]:
            alertas.append(
                {
                    "area": "Cartera Vencida",
                    "nivel": "ROJO",
                    "detalle": f"Cartera con {mora_dias} días de mora (>60d): activar bloqueo de servicios.",
                }
            )
        elif mora_dias > sust_cfg["cartera_vencida"]["alerta_comercial_dias"]:
            alertas.append(
                {
                    "area": "Cartera Vencida",
                    "nivel": "AMBAR",
                    "detalle": f"Cartera con {mora_dias} días de mora (>30d): emitir alerta comercial.",
                }
            )

        saas_inactivas = int(metricas_riesgo.get("licencias_saas_inactivas_30d", 0))
        if saas_inactivas > 0:
            alertas.append(
                {
                    "area": "SaaS Sprawl",
                    "nivel": "AMBAR",
                    "detalle": f"Se detectaron {saas_inactivas} licencia(s) SaaS sin uso >30 días.",
                }
            )

        estado_global = "VERDE"
        if any(a["nivel"] == "ROJO" for a in alertas):
            estado_global = "ROJO"
        elif any(a["nivel"] == "AMBAR" for a in alertas):
            estado_global = "AMBAR"

        return {
            "estado_global": estado_global,
            "alertas": alertas,
        }

    def calcular_kpis_seis_dimensiones(
        self,
        metricas: Optional[Dict[str, Any]] = None,
        nicho: str = "servicios",
    ) -> Dict[str, Any]:
        """Calcula los semáforos KPI en las 6 dimensiones corporativas."""
        blueprint = self.load_blueprint(nicho)
        dim_cfg = self.rules["dimensiones_kpi"]
        metricas = metricas or {}

        defaults_by_dim = {k["dimension"]: k for k in blueprint["kpis_especificos"]}

        specs = [
            ("identidad_marca", "Identidad & Marca", "KPI-ID-01", "identidad_marca_pct"),
            ("legal_cumplimiento", "Legal & Cumplimiento", "KPI-LEG-01", "legal_cumplimiento_pct"),
            ("financiero_runway", "Financiero & Runway", "KPI-FIN-01", "runway_meses"),
            ("sostenibilidad_esg", "Sostenibilidad ESG", "KPI-ESG-01", "sostenibilidad_esg_pct"),
            ("inventario_activos", "Inventario & Activos", "KPI-INV-01", "inventario_disponibilidad_pct"),
            ("costos_saas", "Costos & SaaS", "KPI-CST-01", "desviacion_costos_pct"),
        ]

        indicadores: List[IndicadorKPI] = []
        for cfg_key, dim_label, code, metric_key in specs:
            cfg = dim_cfg[cfg_key]
            bp_item = defaults_by_dim.get(dim_label, {})
            actual_val = float(metricas.get(metric_key, bp_item.get("actual", 0.0)))
            meta_val = float(bp_item.get("meta", cfg["meta_verde"]))
            kpi = IndicadorKPI(
                dimension=dim_label,
                codigo=bp_item.get("codigo", code),
                nombre=bp_item.get("nombre", cfg["nombre"]),
                actual=actual_val,
                meta=meta_val,
                unidad=bp_item.get("unidad", cfg["unidad"]),
                inverso=bool(bp_item.get("inverso", cfg["inverso"])),
                umbral_ambar=float(cfg["umbral_ambar"]),
                metrica_sectorial=bp_item.get("metrica_sectorial", ""),
            )
            indicadores.append(kpi)

        promedio_salud = round(
            sum(k.cumplimiento for k in indicadores) / max(1, len(indicadores)), 1
        )
        radar_riesgos = self.evaluar_radar_sustentabilidad(
            {
                "concentracion_cliente_max_pct": metricas.get("concentracion_cliente_max_pct", 24.0),
                "runway_meses": next(
                    (k.actual for k in indicadores if k.dimension == "Financiero & Runway"), 6.0
                ),
                "cartera_mora_max_dias": metricas.get("cartera_mora_max_dias", 18),
                "licencias_saas_inactivas_30d": metricas.get("licencias_saas_inactivas_30d", 0),
            }
        )

        return {
            "nicho": nicho,
            "nombre_nicho": blueprint["nombre_nicho"],
            "indice_salud_global_pct": promedio_salud,
            "indicadores": [k.to_dict() for k in indicadores],
            "radar_sustentabilidad": radar_riesgos,
            "criterios_esg_sector": blueprint["reglas_sostenibilidad_esg"],
        }

    def generar_arquitectura_carpetas(self, nicho: str) -> List[str]:
        """Combina los 8 dominios universales con las subcarpetas del blueprint sectorial."""
        blueprint = self.load_blueprint(nicho)
        rutas: List[str] = []
        for dominio in self.rules["dominios_base"]:
            base = dominio["nombre"]
            rutas.append(base)
            for sub in dominio.get("subcarpetas", []):
                rutas.append(f"{base}/{sub}")
        for sub_bp in blueprint.get("subcarpetas_adicionales", []):
            rutas.append(sub_bp)
        return rutas

    def instanciar_empresa(
        self,
        nombre_empresa: str,
        nicho: str,
        correo_principal: str,
        jurisdiccion: str = "[Jurisdiccion]",
        ciiu: Optional[str] = None,
        moneda: str = "[Moneda]",
        forzar_alias: bool = False,
    ) -> Empresa:
        """Crea el grafo completo de objetos v2.1 (`Empresa`, 8..* `DominioArea`, `Actor`, `Contabilidad`, `CuentaAcceso`)."""
        blueprint = self.load_blueprint(nicho)
        mapa_correos = self.generar_mapa_correos(correo_principal, forzar_alias=forzar_alias)
        cuentas = mapa_correos["cuentas"]

        director = Empleado(
            id_actor="EMP-DIR-01",
            nombre="Dirección General",
            correo_funcional=cuentas["admin"],
            cargo="Director General / Representante Legal",
            carga_laboral_pct=72.0,
        )
        ia_agent = AgenteIA(
            id_actor="IA-CHIEF-STAFF",
            nombre="Enterprise-OS Agent",
            correo_funcional=cuentas["dev"],
            version="2.1.0",
            skills_activas=["skill_gestor_cambios", "handoff_engine", "contabilidad_runway"],
            nivel_autonomia="Asistido_HITL",
        )

        dominios: List[DominioArea] = []
        for dom in self.rules["dominios_base"]:
            codigo = dom["codigo"]
            director.asignar_area(codigo)
            dominios.append(
                DominioArea(
                    codigo_area=codigo,
                    nombre_dominio=dom["nombre"],
                    ruta_drive=dom["nombre"],
                    encargado_id=director.id_actor,
                    es_extension_nicho=False,
                )
            )

        for idx, sub_bp in enumerate(blueprint.get("subcarpetas_adicionales", []), start=8):
            if "/" not in sub_bp:
                code = f"{idx:02d}"
                director.asignar_area(code)
                dominios.append(
                    DominioArea(
                        codigo_area=code,
                        nombre_dominio=sub_bp,
                        ruta_drive=sub_bp,
                        encargado_id=director.id_actor,
                        es_extension_nicho=True,
                    )
                )

        contabilidad = self.construir_contabilidad_desde_blueprint(nicho=nicho, moneda=moneda)
        cuentas_acceso = [
            CuentaAcceso(
                id_cuenta="ACC-01",
                plataforma="Google Workspace & Drive",
                correo_propietario=cuentas["admin"],
                usuarios_con_acceso=[cuentas["admin"]],
                tiene_2fa=True,
                costo_mensual_saas=18.0,
            ),
            CuentaAcceso(
                id_cuenta="ACC-02",
                plataforma="GitHub Organization",
                correo_propietario=cuentas["dev"],
                usuarios_con_acceso=[cuentas["dev"]],
                tiene_2fa=True,
                costo_mensual_saas=0.0,
            ),
            CuentaAcceso(
                id_cuenta="ACC-03",
                plataforma="Hostinger VPS & Cloudflare DNS",
                correo_propietario=cuentas["infra"],
                usuarios_con_acceso=[cuentas["infra"]],
                tiene_2fa=True,
                costo_mensual_saas=14.0,
            ),
        ]

        wa_router = WhatsAppThreeLayerRouter(nombre_empresa=nombre_empresa)
        canales = [
            CanalComunicacion(
                id_canal="CAN-WA-1",
                plataforma="WhatsApp",
                capa_whatsapp="Capa_1_Comunidad_Interna",
                nombre_canal=f"{nombre_empresa} — Operación",
                correo_administrador=cuentas["admin"],
                solo_contenido_aprobado=False,
            ),
            CanalComunicacion(
                id_canal="CAN-WA-2",
                plataforma="WhatsApp",
                capa_whatsapp="Capa_2_Grupos_Foraneos_Aislados",
                nombre_canal=f"{nombre_empresa} x [Stakeholder]",
                correo_administrador=cuentas["soporte"],
                stakeholder_asociado_id="STK-01",
                solo_contenido_aprobado=True,
            ),
            CanalComunicacion(
                id_canal="CAN-WA-3",
                plataforma="WhatsApp",
                capa_whatsapp="Capa_3_Canal_Publico",
                nombre_canal=f"{nombre_empresa} — Canal Oficial",
                correo_administrador=cuentas["soporte"],
                solo_contenido_aprobado=True,
            ),
        ]

        empresa = Empresa(
            id_empresa=_slugify(nombre_empresa),
            razon_social=nombre_empresa,
            nicho=nicho,
            correo_principal=correo_principal,
            jurisdiccion=jurisdiccion,
            ciiu=ciiu or ", ".join(blueprint.get("codigos_ciiu_referencia", [])),
            dominios=dominios,
            actores=[director, ia_agent],
            contabilidad=contabilidad,
            cuentas_acceso=cuentas_acceso,
            identidad_marca=IdentidadMarca(),
            canales=canales,
        )
        empresa.validar_estructura_minima()
        _ = wa_router
        return empresa

    def onboard_company(
        self,
        nombre_empresa: str,
        nicho: str,
        correo_principal: str,
        jurisdiccion: str = "[Jurisdiccion]",
        ciiu: Optional[str] = None,
        moneda: str = "[Moneda]",
        output_dir: Optional[Path] = None,
        forzar_alias: bool = False,
        export_web_state: bool = False,
    ) -> Dict[str, Any]:
        """Ejecuta onboarding completo v2.1: carpetas, ficha, correos, cuentas, contabilidad, relevos y CHG."""
        blueprint = self.load_blueprint(nicho)
        slug = _slugify(nombre_empresa)
        target_dir = Path(output_dir) if output_dir else ROOT_DIR / "instances" / slug
        target_dir.mkdir(parents=True, exist_ok=True)

        # 1. Crear jerarquía de carpetas Drive espejo en disco
        carpetas = self.generar_arquitectura_carpetas(nicho)
        for rel_folder in carpetas:
            (target_dir / rel_folder).mkdir(parents=True, exist_ok=True)

        # 2. Instanciar modelo Empresa v2.1
        empresa = self.instanciar_empresa(
            nombre_empresa=nombre_empresa,
            nicho=nicho,
            correo_principal=correo_principal,
            jurisdiccion=jurisdiccion,
            ciiu=ciiu,
            moneda=moneda,
            forzar_alias=forzar_alias,
        )

        # 3. Guardar mapa espejo de correos y cuentas de acceso (06_Software)
        mapa_correos = self.generar_mapa_correos(correo_principal, forzar_alias=forzar_alias)
        correos_path = target_dir / "00_Contexto_Corporativo" / "01_Gobierno_y_Ficha_Maestra" / "correos_funcionales.json"
        correos_path.write_text(json.dumps(mapa_correos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        cuentas_path = target_dir / "06_Software_y_Automatizacion" / "02_Licencias_y_Accesos" / "cuentas_acceso.json"
        cuentas_path.parent.mkdir(parents=True, exist_ok=True)
        cuentas_path.write_text(
            json.dumps([c.to_dict() for c in empresa.cuentas_acceso], ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

        # 4. Guardar arquitectura WhatsApp 3 capas aisladas
        wa_router = WhatsAppThreeLayerRouter(nombre_empresa=nombre_empresa)
        wa_path = target_dir / "00_Contexto_Corporativo" / "02_Asistente_Directivo_IA" / "whatsapp_3_capas.json"
        wa_path.write_text(
            json.dumps(wa_router.describir_arquitectura(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

        # 5. Ficha Maestra
        ficha_maestra = {
            "empresa": nombre_empresa,
            "version_framework": "2.1.0",
            "nicho": nicho,
            "nombre_nicho": blueprint["nombre_nicho"],
            "carpeta_blueprint": blueprint["carpeta_blueprint"],
            "jurisdiccion": jurisdiccion,
            "ciiu": empresa.ciiu,
            "moneda": moneda,
            "correo_principal": correo_principal,
            "dominio": mapa_correos["dominio"],
            "dominios_activos": len(empresa.dominios),
            "datos_legales_fiscales": {
                "razon_social": nombre_empresa,
                "nit": MARCADOR_BRECHA,
                "direccion": MARCADOR_BRECHA,
                "telefono": MARCADOR_BRECHA,
                "correo_notificacion": mapa_correos["cuentas"]["admin"],
                "representante_legal": MARCADOR_BRECHA,
            },
            "documentos_requeridos": blueprint["documentos_requeridos"],
            "creado_en": datetime.now(timezone.utc).isoformat(),
        }
        ficha_path = target_dir / "00_Contexto_Corporativo" / "01_Gobierno_y_Ficha_Maestra" / "Ficha_Maestra.json"
        ficha_path.write_text(json.dumps(ficha_maestra, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        # 6. Reglas de negocio parametrizadas
        instance_rules = yaml.safe_load(yaml.safe_dump(self.rules))
        instance_rules["meta"]["empresa"] = nombre_empresa
        instance_rules["meta"]["dominio"] = mapa_correos["dominio"]
        instance_rules["meta"]["correo_principal"] = correo_principal
        instance_rules["meta"]["jurisdiccion"] = jurisdiccion
        instance_rules["meta"]["ciiu"] = empresa.ciiu
        instance_rules["meta"]["moneda"] = moneda
        rules_inst_path = target_dir / "00_Contexto_Corporativo" / "02_Asistente_Directivo_IA" / "business_rules_instance.yaml"
        rules_inst_path.write_text(yaml.safe_dump(instance_rules, allow_unicode=True, sort_keys=False), encoding="utf-8")

        # 7. Contabilidad inicial y resumen ejecutivo
        resumen_contable = empresa.contabilidad.resumen_ejecutivo()
        accounting_path = target_dir / "03_Banca_y_Finanzas" / "03_Contabilidad_y_Estados" / "Registro_Contable_Ingresos_Salidas.json"
        accounting_path.parent.mkdir(parents=True, exist_ok=True)
        accounting_path.write_text(
            json.dumps(
                {
                    "headers": ACCOUNTING_HEADERS,
                    "resumen": resumen_contable,
                    "movimientos": [m.to_dict() for m in empresa.contabilidad.movimientos],
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

        # 8. KPIs 6D integrando alertas contables
        kpi_snapshot = self.calcular_kpis_seis_dimensiones(
            metricas={"runway_meses": resumen_contable["runway_meses"] or 5.2},
            nicho=nicho,
        )
        kpi_path = target_dir / "07_Operacion_Comercial_y_KPIs" / "01_Tableros_e_Indicadores" / "kpi_snapshot.json"
        kpi_path.write_text(json.dumps(kpi_snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        # 9. Registro_Proyectos_y_Tareas con relevos
        backlog = []
        for item in blueprint["backlog_onboarding"]:
            cloned = dict(item)
            cloned["Nombre_Iniciativa"] = cloned["Nombre_Iniciativa"].replace("[Nombre_Empresa]", nombre_empresa)
            backlog.append(cloned)
        projects_path = target_dir / "07_Operacion_Comercial_y_KPIs" / "01_Tableros_e_Indicadores" / "Registro_Proyectos_y_Tareas.json"
        projects_path.write_text(
            json.dumps({"headers": PROJECTS_HEADERS, "rows": backlog}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

        # 10. Historial_Cambios_y_Versiones con CHG inicial
        cm = ChangeManager(
            root_dir=target_dir,
            registry_path=target_dir / "00_Contexto_Corporativo" / "02_Asistente_Directivo_IA" / "chg_registry.json",
            backups_dir=target_dir / "05_Activos_Digitales_y_Marca" / "99_Historial_Marca",
            tokens_path=DESIGN_TOKENS_PATH,
        )
        chg_init = cm.create_ticket(
            tipo_cambio="Proyecto",
            solicitante="Dirección General",
            descripcion_antes="Entidad sin estructura Enterprise-OS v2.1",
            descripcion_despues=f"Onboarding v2.1 de {nombre_empresa} con blueprint {blueprint['carpeta_blueprint']}",
            archivos_impactados=[
                "00_Contexto_Corporativo/01_Gobierno_y_Ficha_Maestra/Ficha_Maestra.json",
                "03_Banca_y_Finanzas/03_Contabilidad_y_Estados/Registro_Contable_Ingresos_Salidas.json",
                "07_Operacion_Comercial_y_KPIs/01_Tableros_e_Indicadores/Registro_Proyectos_y_Tareas.json",
            ],
            nivel_impacto="Bajo",
            promover_a_plantilla="No",
        )

        history_path = target_dir / "07_Operacion_Comercial_y_KPIs" / "01_Tableros_e_Indicadores" / "Historial_Cambios_y_Versiones.json"
        history_path.write_text(
            json.dumps(cm.export_sheets_table(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

        if export_web_state:
            web_state = self.build_dashboard_state(
                nombre_empresa=nombre_empresa,
                active_nicho=nicho,
                correo_principal=correo_principal,
            )
            web_state_path = ROOT_DIR / "web" / "data" / "dashboard_state.json"
            web_state_path.parent.mkdir(parents=True, exist_ok=True)
            web_state_path.write_text(json.dumps(web_state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        return {
            "empresa": nombre_empresa,
            "version_framework": "2.1.0",
            "nicho": nicho,
            "output_dir": str(target_dir),
            "carpetas_creadas": len(carpetas),
            "dominios_modelo": len(empresa.dominios),
            "ficha_maestra": str(ficha_path),
            "mapa_correos": mapa_correos,
            "resumen_contable": resumen_contable,
            "kpis": kpi_snapshot,
            "tareas_iniciales": len(backlog),
            "ticket_inicial": chg_init.chg_id,
        }

    def build_dashboard_state(
        self,
        nombre_empresa: str = "[Nombre_Empresa]",
        active_nicho: str = "servicios",
        correo_principal: str = "contacto@[Dominio]",
    ) -> Dict[str, Any]:
        """Construye el JSON v2.1 consumido por el Tablero Directivo Web (sin datos reales)."""
        nichos_payload: Dict[str, Any] = {}
        for nicho_id in VALID_NICHOS:
            bp = self.load_blueprint(nicho_id)
            kpi_res = self.calcular_kpis_seis_dimensiones(nicho=nicho_id)
            cont = self.construir_contabilidad_desde_blueprint(nicho=nicho_id, moneda="USD")
            nichos_payload[nicho_id] = {
                "nicho_id": nicho_id,
                "nombre_nicho": bp["nombre_nicho"],
                "carpeta_blueprint": bp["carpeta_blueprint"],
                "codigos_ciiu": bp["codigos_ciiu_referencia"],
                "indice_salud_global_pct": kpi_res["indice_salud_global_pct"],
                "indicadores": kpi_res["indicadores"],
                "contabilidad": {
                    **cont.resumen_ejecutivo(),
                    "movimientos": [m.to_dict() for m in cont.movimientos],
                },
                "radar_metricas": bp["radar_metricas_base"],
                "radar_alertas": kpi_res["radar_sustentabilidad"]["alertas"],
                "reglas_esg": bp["reglas_sostenibilidad_esg"],
                "tareas": bp["backlog_onboarding"],
            }

        today_tag = datetime.now(timezone.utc).strftime("%Y%m%d")
        sample_tickets = [
            {
                "chg_id": f"CHG-{today_tag}-001",
                "fecha_hora": datetime.now(timezone.utc).isoformat(),
                "tipo_cambio": "Regla",
                "solicitante": "Dirección General",
                "nivel_impacto": "Alto",
                "descripcion_antes": "Dominios base sin reglas contables ni relevos QA",
                "descripcion_despues": "Activación de Contabilidad v2.1 (soporte obligatorio) y relevos Humano↔IA",
                "archivos_impactados": ["config/business_rules.yaml", "src/models/accounting.py"],
                "ruta_respaldo_historial": f"backups/99_Historial_Reglas/business_rules_v1_{datetime.now(timezone.utc).strftime('%Y-%m-%d')}.yaml",
                "aprobado_por": "Dirección General",
                "estado": "Ejecutado",
                "promover_a_plantilla": "Sí",
            },
            {
                "chg_id": f"CHG-{today_tag}-002",
                "fecha_hora": datetime.now(timezone.utc).isoformat(),
                "tipo_cambio": "Estilo/Marca",
                "solicitante": "Líder de Marca",
                "nivel_impacto": "Alto",
                "descripcion_antes": "Tokens v1.0 sin módulo contable ni Kanban de relevos",
                "descripcion_despues": "Actualización design_tokens.json v2.1 y propagación a web/css/tokens.css",
                "archivos_impactados": ["config/design_tokens.json", "web/css/tokens.css"],
                "ruta_respaldo_historial": "Pendiente de ejecución (bloqueado por HITL)",
                "aprobado_por": "Pendiente de Aprobación Humana",
                "estado": "En Revisión",
                "promover_a_plantilla": "Pendiente",
            },
            {
                "chg_id": f"CHG-{today_tag}-003",
                "fecha_hora": datetime.now(timezone.utc).isoformat(),
                "tipo_cambio": "Redes",
                "solicitante": "Asistente Directivo IA",
                "nivel_impacto": "Bajo",
                "descripcion_antes": "Sin grilla para Canal Público WhatsApp Capa 3",
                "descripcion_despues": "Borrador semanal aprobado para difusión en Capa 3 Canal Oficial",
                "archivos_impactados": ["05_Activos_Digitales_y_Marca/03_Canales_Web_y_Multimedia"],
                "ruta_respaldo_historial": "N/A (borrador inicial)",
                "aprobado_por": "Automático (Política Bajo Impacto)",
                "estado": "Ejecutado",
                "promover_a_plantilla": "No",
            },
        ]

        wa_router = WhatsAppThreeLayerRouter(nombre_empresa=nombre_empresa)
        return {
            "meta": {
                "empresa": nombre_empresa,
                "active_nicho": active_nicho,
                "correo_principal": correo_principal,
                "version_framework": "2.1.0",
                "generado_en": datetime.now(timezone.utc).isoformat(),
            },
            "correos_funcionales": self.generar_mapa_correos(correo_principal),
            "whatsapp_capas": wa_router.describir_arquitectura()["capas"],
            "nichos": nichos_payload,
            "tickets_chg": sample_tickets,
        }

    def sincronizar_proyectos_y_tareas(self, records: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Sincroniza la pestaña Registro_Proyectos_y_Tareas usando GoogleWorkspaceConnector."""
        return self.connector.sync_proyectos_y_tareas(records)

    def sincronizar_contabilidad(self, contabilidad: Contabilidad) -> Dict[str, Any]:
        """Sincroniza los MovimientoContable hacia Registro_Contable_Ingresos_Salidas."""
        table = contabilidad.export_sheets_table()
        headers = table["headers"]
        records = [dict(zip(headers, row)) for row in table["rows"]]
        return self.connector.sync_registro_contable(records)

    def sincronizar_historial_cambios(self, change_manager: ChangeManager) -> Dict[str, Any]:
        """Exporta todos los tickets CHG hacia Historial_Cambios_y_Versiones."""
        table = change_manager.export_sheets_table()
        headers = table["headers"]
        records = [dict(zip(headers, row)) for row in table["rows"]]
        return self.connector.sync_historial_cambios(records)

    def ejecutar_inteligencia_estrategica(
        self,
        source_path: Path,
        output_dir: Path,
        context_path: Optional[Path] = None,
        previous_json_path: Optional[Path] = None,
        anonymize: bool = False,
        fecha_corte: Optional[str] = None,
        allow_multi_quadrant: bool = True,
    ) -> Dict[str, Any]:
        """Ejecuta el motor de descubrimiento estratégico y genera los entregables corporativos."""
        from skills.corporate_report_generator import CorporateReportGenerator
        from skills.strategic_intelligence import StrategicIntelligenceEngine

        engine = StrategicIntelligenceEngine()
        dataset = engine.analyze(
            source_path=source_path,
            context_path=context_path,
            previous_json_path=previous_json_path,
            anonymize=anonymize,
            allow_multi_quadrant=allow_multi_quadrant,
        )
        generator = CorporateReportGenerator(tokens_path=DESIGN_TOKENS_PATH)
        archivos = generator.generate_all(
            dataset=dataset,
            output_dir=output_dir,
            fecha_corte=fecha_corte,
        )
        return {
            "status": "ok",
            "empresa": dataset["meta"]["empresa"],
            "stakeholders_total": dataset["stakeholders"]["total_stakeholders"],
            "asignaciones_panel": dataset["stakeholders"]["total_asignaciones_panel"],
            "modo_multipanel": dataset["stakeholders"]["modo_multipanel"],
            "problemas_total": dataset["problemas"]["total_problemas"],
            "soluciones_total": dataset["soluciones"]["total_soluciones"],
            "auditoria_matriz": dataset["stakeholders"]["auditoria_matriz"],
            "archivos_generados": archivos,
        }

    def sincronizar_base_datos_sql(
        self,
        db_path: Path,
        dataset_path: Path,
        accounting_json_path: Optional[Path] = None,
        nit: str = "[NIT]",
        moneda: str = "COP",
        empresa_id: Optional[str] = None,
        export_summary_path: Optional[Path] = None,
    ) -> Dict[str, Any]:
        """Carga un dataset estratégico y movimientos contables hacia SQLite compatible con PostgreSQL."""
        from src.database import EnterpriseDatabase

        dataset = json.loads(Path(dataset_path).read_text(encoding="utf-8"))
        movimientos: Optional[List[Dict[str, Any]]] = None
        if accounting_json_path and Path(accounting_json_path).exists():
            raw_acct = json.loads(Path(accounting_json_path).read_text(encoding="utf-8"))
            movimientos = raw_acct.get("movimientos", raw_acct) if isinstance(raw_acct, dict) else raw_acct

        with EnterpriseDatabase(db_path=db_path) as db:
            sync_res = db.sync_from_strategic_dataset(
                dataset=dataset,
                empresa_id=empresa_id,
                nit=nit,
                moneda=moneda,
                movimientos=movimientos,
            )
            if export_summary_path:
                summary = {
                    "sincronizacion": sync_res,
                    "consultas": db.run_all_executive_queries(empresa_id=sync_res["empresa_id"]),
                }
                export_p = Path(export_summary_path)
                export_p.parent.mkdir(parents=True, exist_ok=True)
                export_p.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                sync_res["resumen_exportado"] = str(export_p)
        return sync_res

    def consultar_base_datos_sql(
        self,
        db_path: Path,
        query_name: str = "all",
        empresa_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Ejecuta una o todas las consultas SQL directivas sobre la base de datos SQLite."""
        from src.database import EnterpriseDatabase

        with EnterpriseDatabase(db_path=db_path) as db:
            if query_name == "all":
                return db.run_all_executive_queries(empresa_id=empresa_id)
            return {query_name: db.run_query(query_name, empresa_id=empresa_id)}


def _interactive_prompt(prompt_text: str, default: str) -> str:
    resp = input(f"{prompt_text} [{default}]: ").strip()
    return resp or default


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Enterprise-OS Agent v2.1 CLI — Onboarding, Contabilidad, Relevos, KPIs 6D y Google Sync."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_onboard = subparsers.add_parser("onboard", help="Asistente de onboarding de una nueva empresa")
    p_onboard.add_argument("--empresa", help="Nombre o Razón Social (ej. '[Nombre_Empresa]')")
    p_onboard.add_argument("--nicho", choices=VALID_NICHOS, help="Blueprint de nicho económico")
    p_onboard.add_argument("--correo", help="Correo principal corporativo o inicial")
    p_onboard.add_argument("--jurisdiccion", default="[Jurisdiccion]")
    p_onboard.add_argument("--ciiu", default=None)
    p_onboard.add_argument("--moneda", default="[Moneda]")
    p_onboard.add_argument("--output-dir", type=Path, default=None)
    p_onboard.add_argument("--forzar-alias", action="store_true")
    p_onboard.add_argument("--export-web", action="store_true", help="Actualiza web/data/dashboard_state.json")
    p_onboard.add_argument("--interactive", action="store_true", help="Modo asistente interactivo")

    p_validate = subparsers.add_parser("validate", help="Valida consistencia maestra y calcula KPIs 6D")
    p_validate.add_argument("--nicho", choices=VALID_NICHOS, default="servicios")
    p_validate.add_argument("--ccb-dias", type=int, default=45, help="Antigüedad en días del certificado CCB")
    p_validate.add_argument("--runway", type=float, default=5.2, help="Runway en meses")

    p_acct = subparsers.add_parser("accounting", help="Registra movimiento contable y calcula Caja/Runway/Alertas")
    p_acct.add_argument("--nicho", choices=VALID_NICHOS, default="servicios")
    p_acct.add_argument("--tipo", choices=("Ingreso", "Salida"), required=True)
    p_acct.add_argument(
        "--categoria",
        choices=("Operativo", "Nómina", "Impuestos", "SaaS_Tech", "Proveedores", "Capital"),
        default="Operativo",
    )
    p_acct.add_argument("--monto", type=float, required=True)
    p_acct.add_argument("--tercero", required=True)
    p_acct.add_argument("--soporte", default="", help="documento_soporte_id requerido para conciliar")
    p_acct.add_argument("--conciliar", action="store_true")

    p_emails = subparsers.add_parser("emails", help="Genera el mapa espejo de correos funcionales")
    p_emails.add_argument("--correo", required=True, help="Correo principal (ej. contacto@empresa.co o base@gmail.com)")
    p_emails.add_argument("--forzar-alias", action="store_true")

    p_sync = subparsers.add_parser("sync-sheets", help="Sincroniza proyectos, contabilidad y cambios con Google Workspace / Local")
    p_sync.add_argument("--nicho", choices=VALID_NICHOS, default="servicios")

    p_web = subparsers.add_parser("export-web", help="Regenera web/data/dashboard_state.json anonimizado")
    p_web.add_argument("--empresa", default="[Nombre_Empresa]")
    p_web.add_argument("--nicho", choices=VALID_NICHOS, default="servicios")
    p_web.add_argument("--correo", default="contacto@[Dominio]")

    p_strat = subparsers.add_parser(
        "analyze-strategy",
        help="Descubre Stakeholders, Problemas y Soluciones desde investigación (.zip/carpeta) y genera entregables",
    )
    p_strat.add_argument("--source", type=Path, required=True, help="Ruta a .zip o carpeta de investigación")
    p_strat.add_argument("--output-dir", type=Path, required=True, help="Carpeta de salida para reportes")
    p_strat.add_argument("--context-json", type=Path, default=None, help="Contexto operativo JSON/YAML")
    p_strat.add_argument("--previous-json", type=Path, default=None, help="Dataset JSON del corte previo")
    p_strat.add_argument("--fecha", default=None, help="Fecha de corte YYYY-MM-DD")
    p_strat.add_argument("--anonymize", action="store_true", help="Anonimiza datos propios para Plantilla Base")
    p_strat.add_argument(
        "--single-quadrant",
        action="store_true",
        help="Fuerza un único cuadrante 2x2 por stakeholder (desactiva el modo Multi-Panel por defecto)",
    )

    p_dbsync = subparsers.add_parser(
        "db-sync",
        help="Carga dataset estratégico, roles de agente, stakeholders Multi-Panel y contabilidad en SQLite",
    )
    p_dbsync.add_argument("--db", type=Path, required=True, help="Ruta al archivo SQLite (.db)")
    p_dbsync.add_argument("--dataset", type=Path, required=True, help="Ruta al JSON estratégico")
    p_dbsync.add_argument("--accounting-json", type=Path, default=None, help="JSON opcional de movimientos contables")
    p_dbsync.add_argument("--nit", default="[NIT]", help="NIT o identificación fiscal")
    p_dbsync.add_argument("--moneda", default="COP", help="Moneda base")
    p_dbsync.add_argument("--empresa-id", default=None, help="ID de empresa opcional")
    p_dbsync.add_argument("--export-summary", type=Path, default=None, help="Exporta JSON con resultados Q1..Q6")

    p_dbq = subparsers.add_parser(
        "db-query",
        help="Ejecuta consultas SQL directivas (salud financiera, proyección clientes, ataque 100% ESG/Sustentabilidad)",
    )
    p_dbq.add_argument("--db", type=Path, required=True, help="Ruta al archivo SQLite (.db)")
    p_dbq.add_argument(
        "--query",
        default="all",
        choices=("all", "financiera", "crecimiento", "stakeholders", "roles", "ataque_100", "pilares"),
        help="Consulta directiva a ejecutar",
    )
    p_dbq.add_argument("--empresa-id", default=None, help="Filtrar por empresa_id")

    args = parser.parse_args(argv)
    agent = EnterpriseAgent()

    if args.command == "onboard":
        if args.interactive:
            empresa = _interactive_prompt("Nombre de la empresa", args.empresa or "[Nombre_Empresa]")
            nicho = _interactive_prompt(f"Nicho ({'/'.join(VALID_NICHOS)})", args.nicho or "servicios")
            correo = _interactive_prompt("Correo principal", args.correo or "contacto@[Dominio]")
            jurisdiccion = _interactive_prompt("Jurisdicción", args.jurisdiccion)
        else:
            empresa = args.empresa or "[Nombre_Empresa]"
            nicho = args.nicho or "servicios"
            correo = args.correo or "contacto@[Dominio]"
            jurisdiccion = args.jurisdiccion

        result = agent.onboard_company(
            nombre_empresa=empresa,
            nicho=nicho,
            correo_principal=correo,
            jurisdiccion=jurisdiccion,
            ciiu=args.ciiu,
            moneda=args.moneda,
            output_dir=args.output_dir,
            forzar_alias=args.forzar_alias,
            export_web_state=args.export_web,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    if args.command == "validate":
        fecha_ccb = date.today() - timedelta(days=args.ccb_dias)
        fuentes_demo = {
            "CCB": {
                "razon_social": "[Nombre_Empresa]",
                "nit": "900000000-1",
                "direccion": "[Direccion_Fiscal]",
                "telefono": "[Telefono_Corporativo]",
                "correo": "admin@[Dominio]",
                "representante_legal": "[Representante_Legal]",
            },
            "RUT": {
                "razon_social": "[Nombre_Empresa]",
                "nit": "900000000-1",
                "direccion": "[Direccion_Fiscal]",
                "telefono": "[Telefono_Corporativo]",
                "correo": "admin@[Dominio]",
                "representante_legal": "[Representante_Legal]",
            },
            "Banca": {
                "razon_social": "[Nombre_Empresa]",
                "nit": "900000000-1",
                "direccion": "[Direccion_Fiscal]",
                "telefono": "[Telefono_Corporativo]",
                "correo": "admin@[Dominio]",
                "representante_legal": "[Representante_Legal]",
            },
        }
        cruce = agent.validar_consistencia_maestra(fuentes_demo, fecha_expedicion_ccb=fecha_ccb)
        kpis = agent.calcular_kpis_seis_dimensiones(metricas={"runway_meses": args.runway}, nicho=args.nicho)
        print(json.dumps({"validacion_cruzada": cruce, "kpis_6_dimensiones": kpis}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "accounting":
        cont = agent.construir_contabilidad_desde_blueprint(nicho=args.nicho)
        try:
            res = agent.registrar_y_evaluar_movimiento(
                contabilidad=cont,
                id_movimiento=f"MOV-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
                fecha=date.today().isoformat(),
                tipo=args.tipo,
                categoria=args.categoria,
                monto=args.monto,
                tercero=args.tercero,
                documento_soporte_id=args.soporte or None,
                conciliar_inmediato=args.conciliar,
            )
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0
        except ValueError as exc:
            print(f"ERROR CONTABLE: {exc}", file=sys.stderr)
            return 1

    if args.command == "emails":
        mapa = agent.generar_mapa_correos(args.correo, forzar_alias=args.forzar_alias)
        print(json.dumps(mapa, ensure_ascii=False, indent=2))
        return 0

    if args.command == "sync-sheets":
        bp = agent.load_blueprint(args.nicho)
        res_proj = agent.sincronizar_proyectos_y_tareas(bp["backlog_onboarding"])
        cont = agent.construir_contabilidad_desde_blueprint(nicho=args.nicho)
        res_acct = agent.sincronizar_contabilidad(cont)
        cm = ChangeManager()
        if not cm.list_tickets():
            cm.create_ticket(
                tipo_cambio="Proyecto",
                solicitante="Enterprise-OS Agent",
                descripcion_antes="Sin registros sincronizados",
                descripcion_despues=f"Sincronización inicial v2.1 de {bp['nombre_nicho']}",
                archivos_impactados=["Registro_Proyectos_y_Tareas", "Registro_Contable_Ingresos_Salidas"],
                nivel_impacto="Bajo",
                promover_a_plantilla="No",
            )
        res_chg = agent.sincronizar_historial_cambios(cm)
        print(
            json.dumps(
                {"proyectos": res_proj, "contabilidad": res_acct, "cambios": res_chg},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.command == "export-web":
        state = agent.build_dashboard_state(
            nombre_empresa=args.empresa,
            active_nicho=args.nicho,
            correo_principal=args.correo,
        )
        out = ROOT_DIR / "web" / "data" / "dashboard_state.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": "ok", "output": str(out)}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "analyze-strategy":
        res = agent.ejecutar_inteligencia_estrategica(
            source_path=args.source,
            output_dir=args.output_dir,
            context_path=args.context_json,
            previous_json_path=args.previous_json,
            anonymize=args.anonymize,
            fecha_corte=args.fecha,
            allow_multi_quadrant=not args.single_quadrant,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.command == "db-sync":
        res = agent.sincronizar_base_datos_sql(
            db_path=args.db,
            dataset_path=args.dataset,
            accounting_json_path=args.accounting_json,
            nit=args.nit,
            moneda=args.moneda,
            empresa_id=args.empresa_id,
            export_summary_path=args.export_summary,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.command == "db-query":
        res = agent.consultar_base_datos_sql(
            db_path=args.db,
            query_name=args.query,
            empresa_id=args.empresa_id,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
