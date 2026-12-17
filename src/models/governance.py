"""Modelos de Gobernanza, Estructura 8..* DominioArea, Proyectos/Relevos y Empresa v2.1."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date
import re
from typing import Any, Dict, List, Optional

from src.models.accounting import Contabilidad
from src.models.actors import Actor, Stakeholder
from src.models.assets import CanalComunicacion, CuentaAcceso, IdentidadMarca, Inventario

ESTADOS_TAREA_VALIDOS = (
    "Bloqueado",
    "Pendiente",
    "En Progreso",
    "En Revisión QA",
    "Devuelto",
    "Completado",
)


@dataclass
class Documento:
    """Documento corporativo bajo nomenclatura [Area]_[Tipo]_[Desc]_[YYYY-MM-DD]_v[N].[ext]."""

    codigo_area: str
    tipo_doc: str
    descripcion: str
    fecha_emision: date
    version: int = 1
    extension: str = "pdf"
    vigencia_dias: Optional[int] = None
    metadatos: Dict[str, Any] = field(default_factory=dict)

    def nombre_estandar(self) -> str:
        desc_limpia = re.sub(r"[^A-Za-z0-9-]+", "-", self.descripcion.strip()).strip("-")
        return (
            f"{self.codigo_area}_{self.tipo_doc}_{desc_limpia}_"
            f"{self.fecha_emision.isoformat()}_v{self.version}.{self.extension}"
        )

    def estado_vigencia(self, hoy: Optional[date] = None) -> Dict[str, Any]:
        hoy = hoy or date.today()
        dias_transcurridos = (hoy - self.fecha_emision).days
        if self.tipo_doc == "CCB":
            if dias_transcurridos >= 90:
                return {
                    "semaforo": "ROJO",
                    "dias_transcurridos": dias_transcurridos,
                    "mensaje": "Bloqueo preventivo bancario: CCB con 90 o más días de expedición.",
                }
            if dias_transcurridos >= 60:
                return {
                    "semaforo": "AMBAR",
                    "dias_transcurridos": dias_transcurridos,
                    "mensaje": "Alerta preventiva (60+ días): renovar Certificado de Cámara de Comercio.",
                }
            return {
                "semaforo": "VERDE",
                "dias_transcurridos": dias_transcurridos,
                "mensaje": "Certificado CCB vigente dentro de ventana operativa (<60 días).",
            }

        if not self.vigencia_dias:
            return {
                "semaforo": "VERDE",
                "dias_transcurridos": dias_transcurridos,
                "mensaje": "Documento permanente sin vencimiento programado.",
            }

        if dias_transcurridos > self.vigencia_dias:
            return {
                "semaforo": "ROJO",
                "dias_transcurridos": dias_transcurridos,
                "mensaje": f"Documento vencido ({dias_transcurridos}d > {self.vigencia_dias}d).",
            }
        if dias_transcurridos >= int(self.vigencia_dias * 0.75):
            return {
                "semaforo": "AMBAR",
                "dias_transcurridos": dias_transcurridos,
                "mensaje": f"Próximo a vencer ({dias_transcurridos}d de {self.vigencia_dias}d).",
            }
        return {
            "semaforo": "VERDE",
            "dias_transcurridos": dias_transcurridos,
            "mensaje": "Documento vigente.",
        }


@dataclass
class IndicadorKPI:
    """Indicador ejecutivo con semáforo Verde/Ámbar/Rojo."""

    dimension: str
    codigo: str
    nombre: str
    actual: float
    meta: float
    unidad: str = "%"
    inverso: bool = False
    umbral_ambar: Optional[float] = None
    metrica_sectorial: str = ""

    @property
    def cumplimiento(self) -> float:
        if self.inverso:
            if self.actual <= self.meta:
                return 100.0
            if self.meta == 0:
                return 0.0
            ratio = self.meta / max(self.actual, 0.0001)
            return round(max(0.0, min(100.0, ratio * 100.0)), 1)

        if self.meta == 0:
            return 100.0 if self.actual == 0 else 0.0
        return round(max(0.0, min(100.0, (self.actual / self.meta) * 100.0)), 1)

    @property
    def semaforo(self) -> str:
        if self.inverso:
            limite_ambar = self.umbral_ambar if self.umbral_ambar is not None else self.meta * 2.0
            if self.actual <= self.meta:
                return "VERDE"
            if self.actual <= limite_ambar:
                return "AMBAR"
            return "ROJO"

        if self.umbral_ambar is not None:
            if self.actual >= self.meta:
                return "VERDE"
            if self.actual >= self.umbral_ambar:
                return "AMBAR"
            return "ROJO"

        pct = self.cumplimiento
        if pct >= 90.0:
            return "VERDE"
        if pct >= 70.0:
            return "AMBAR"
        return "ROJO"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "dimension": self.dimension,
            "codigo": self.codigo,
            "nombre": self.nombre,
            "actual": self.actual,
            "meta": self.meta,
            "unidad": self.unidad,
            "inverso": self.inverso,
            "cumplimiento_pct": self.cumplimiento,
            "semaforo": self.semaforo,
            "metrica_sectorial": self.metrica_sectorial,
        }


@dataclass
class DominioArea:
    """Dominio operativo (00..07 universales + 08..* extensiones de blueprint)."""

    codigo_area: str
    nombre_dominio: str
    ruta_drive: str
    encargado_id: str
    es_extension_nicho: bool = False
    documentos: List[Documento] = field(default_factory=list)
    indicadores: List[IndicadorKPI] = field(default_factory=list)

    def agregar_documento(self, doc: Documento) -> None:
        self.documentos.append(doc)


@dataclass
class Tarea:
    """Unidad atómica ejecutable con cadena de relevo Humano <-> IA."""

    id_tarea: str
    nombre: str
    tipo_ejecucion: str
    ejecutor_id: str
    revisor_qa_id: str
    entregar_a_id: str
    accion_ia_post_entrega: str
    estado: str = "Pendiente"
    avance_porcentaje: float = 0.0
    ruta_entregable: str = ""
    tarea_siguiente_id: Optional[str] = None
    observaciones_qa: str = ""

    def __post_init__(self) -> None:
        if self.estado not in ESTADOS_TAREA_VALIDOS:
            raise ValueError(f"Estado de tarea inválido '{self.estado}'. Válidos: {ESTADOS_TAREA_VALIDOS}")


@dataclass
class Actividad:
    """Bloque funcional de entregables dentro de un Proyecto."""

    id_actividad: str
    nombre: str
    proyecto_id: str
    tareas: List[Tarea] = field(default_factory=list)

    @property
    def avance_porcentaje(self) -> float:
        if not self.tareas:
            return 0.0
        return round(sum(t.avance_porcentaje for t in self.tareas) / len(self.tareas), 1)


@dataclass
class Proyecto:
    """Iniciativa macro compuesta por Actividades y Tareas con relevo."""

    id_proyecto: str
    nombre: str
    dominio_principal: str
    es_transversal: bool = False
    ruta_drive: str = ""
    actividades: List[Actividad] = field(default_factory=list)

    @property
    def avance_porcentaje(self) -> float:
        if not self.actividades:
            return 0.0
        return round(sum(a.avance_porcentaje for a in self.actividades) / len(self.actividades), 1)


@dataclass
class TicketCambio:
    """Representación de dominio del Ticket CHG-YYYYMMDD-NNN."""

    chg_id: str
    tipo_cambio: str
    nivel_impacto: str
    promover_a_plantilla: str = "Pendiente"
    ruta_respaldo: str = ""
    estado: str = "Abierto"


@dataclass
class Empresa:
    """Entidad raíz de Enterprise-OS v2.1 con 8..* DominioArea, Contabilidad, Actores y Activos."""

    id_empresa: str
    razon_social: str
    nicho: str
    correo_principal: str
    jurisdiccion: str = "[Jurisdiccion]"
    nit: str = "[NIT]"
    ciiu: str = "[CIIU]"
    dominios: List[DominioArea] = field(default_factory=list)
    actores: List[Actor] = field(default_factory=list)
    stakeholders: List[Stakeholder] = field(default_factory=list)
    contabilidad: Contabilidad = field(default_factory=Contabilidad)
    inventarios: List[Inventario] = field(default_factory=list)
    cuentas_acceso: List[CuentaAcceso] = field(default_factory=list)
    identidad_marca: IdentidadMarca = field(default_factory=IdentidadMarca)
    canales: List[CanalComunicacion] = field(default_factory=list)
    proyectos: List[Proyecto] = field(default_factory=list)

    def validar_estructura_minima(self) -> None:
        if len(self.dominios) < 8:
            raise ValueError(
                f"Una Empresa requiere mínimo 8 DominioArea universales (actual: {len(self.dominios)})."
            )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
