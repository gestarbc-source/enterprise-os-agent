"""Modelos de actores internos y externos (Stakeholders) de Enterprise-OS v2.1."""

from __future__ import annotations

from abc import ABC
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class Actor(ABC):
    """Clase base abstracta para ejecutores y revisores (Humanos o Agentes IA)."""

    id_actor: str
    nombre: str
    correo_funcional: str
    activo: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Empleado(Actor):
    """Colaborador humano; un mismo empleado puede encargar múltiples DominioArea."""

    cargo: str = ""
    estado_sgsss: str = "Al día"
    carga_laboral_pct: float = 70.0
    areas_encargadas: List[str] = field(default_factory=list)

    def esta_sobrecargado(self, umbral: float = 85.0) -> bool:
        return self.carga_laboral_pct > umbral

    def asignar_area(self, codigo_area: str) -> None:
        if codigo_area not in self.areas_encargadas:
            self.areas_encargadas.append(codigo_area)


@dataclass
class AgenteIA(Actor):
    """Agente autónomo o asistido que ejecuta skills y relevos en Enterprise-OS."""

    version: str = "2.1.0"
    skills_activas: List[str] = field(default_factory=list)
    nivel_autonomia: str = "Asistido_HITL"


@dataclass
class Stakeholder(ABC):
    """Clase base abstracta para contrapartes externas (Clientes y Proveedores)."""

    id_stakeholder: str
    nombre: str
    identificacion_fiscal: str = "[NIT]"
    correo_contacto: str = ""
    telefono: str = ""
    habeas_data_vigente: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Cliente(Stakeholder):
    """Cliente externo con seguimiento de concentración (>35%), retención y WhatsApp Capa 2."""

    segmento: str = "Corporativo"
    porcentaje_facturacion: float = 0.0
    tasa_retencion: float = 100.0
    dias_mora_cartera: int = 0
    grupo_whatsapp_id: Optional[str] = None
    pqrs_abiertas: int = 0

    def supera_concentracion(self, limite: float = 35.0) -> bool:
        return self.porcentaje_facturacion > limite


@dataclass
class Proveedor(Stakeholder):
    """Proveedor externo con validación de continuidad operativa (Plan B obligatorio si es crítico)."""

    categoria_insumo: str = "Servicios"
    es_critico: bool = False
    proveedor_plan_b: Optional[str] = None
    sla_cumplimiento_pct: float = 100.0

    def cumple_continuidad(self) -> bool:
        if not self.es_critico:
            return True
        return bool(self.proveedor_plan_b and self.proveedor_plan_b.strip())
