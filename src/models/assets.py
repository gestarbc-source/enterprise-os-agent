"""Modelos de Inventario (Físico/Digital), Cuentas de Acceso, Marca y Canales v2.1."""

from __future__ import annotations

from abc import ABC
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

FUNCTIONAL_PREFIXES = ("admin@", "infra@", "dev@", "facturacion@", "soporte@")
FUNCTIONAL_PLUS_TOKENS = ("+admin@", "+infra@", "+dev@", "+facturacion@", "+soporte@")


def es_correo_funcional_valido(correo: str) -> bool:
    """Verifica que la cuenta propietaria siga el mapa espejo corporativo y no un correo personal."""
    c = (correo or "").strip().lower()
    if "@" not in c:
        return False
    return c.startswith(FUNCTIONAL_PREFIXES) or any(tok in c for tok in FUNCTIONAL_PLUS_TOKENS)


@dataclass
class Inventario(ABC):
    """Clase base abstracta para activos físicos y digitales de la organización."""

    id_activo: str
    nombre: str
    costo_unitario: float = 0.0
    responsable_id: str = ""
    estado: str = "Activo"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class InventarioFisico(Inventario):
    """Activos tangibles y mercancía (Comercio, Manufactura/Agro, Salud)."""

    sku: str = ""
    cantidad_stock: int = 0
    punto_reorden: int = 0
    ubicacion_bodega: str = "Bodega_Principal"
    lote_trazabilidad: str = ""

    def requiere_reorden(self) -> bool:
        return self.cantidad_stock <= self.punto_reorden


@dataclass
class InventarioDigital(Inventario):
    """Activos intangibles: repositorios, manuales de marca, releases y plantillas."""

    tipo_activo: str = "Repositorio"
    ubicacion_url_o_ruta: str = ""
    version_actual: str = "v1.0"


@dataclass
class CuentaAcceso:
    """Gobierno de accesos SaaS/Cloud separado de InventarioDigital (2FA, offboarding <24h, SaaS sprawl)."""

    id_cuenta: str
    plataforma: str
    correo_propietario: str
    usuarios_con_acceso: List[str] = field(default_factory=list)
    tiene_2fa: bool = True
    costo_mensual_saas: float = 0.0
    ultimo_uso_dias: int = 0
    estado: str = "Activa"
    historial_revocaciones: List[Dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not es_correo_funcional_valido(self.correo_propietario):
            raise ValueError(
                f"Propiedad corporativa violada en {self.plataforma}: '{self.correo_propietario}' "
                "debe ser una cuenta funcional (admin@, infra@, dev@, facturacion@, soporte@ o alias +)."
            )

    def revocar_acceso(self, usuario: str, horas_transcurridas: float = 1.0) -> Dict[str, Any]:
        """Ejecuta protocolo de offboarding <24h sin transferir propiedad fuera del correo funcional."""
        if horas_transcurridas > 24.0:
            raise ValueError(
                f"SLA de offboarding incumplido en {self.plataforma}: "
                f"{horas_transcurridas}h excede el límite máximo de 24h."
            )
        removed = usuario in self.usuarios_con_acceso
        self.usuarios_con_acceso = [u for u in self.usuarios_con_acceso if u != usuario]
        registro = {
            "plataforma": self.plataforma,
            "usuario_revocado": usuario,
            "removido": removed,
            "horas_transcurridas": horas_transcurridas,
            "correo_propietario_intacto": self.correo_propietario,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        self.historial_revocaciones.append(registro)
        return registro

    def es_saas_sprawl(self, umbral_inactividad_dias: int = 30) -> bool:
        return self.costo_mensual_saas > 0 and self.ultimo_uso_dias > umbral_inactividad_dias

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class IdentidadMarca:
    """Fuente única de estilo vinculada a config/design_tokens.json y web/css/tokens.css."""

    ruta_design_tokens: str = "config/design_tokens.json"
    ruta_css_generado: str = "web/css/tokens.css"
    version: str = "2.1.0"
    plantillas: List[str] = field(default_factory=list)


@dataclass
class CanalComunicacion:
    """Canal oficial de comunicación (3 capas de WhatsApp y redes sociales)."""

    id_canal: str
    plataforma: str
    capa_whatsapp: Optional[str] = None
    nombre_canal: str = ""
    correo_administrador: str = "soporte@[Dominio]"
    stakeholder_asociado_id: Optional[str] = None
    solo_contenido_aprobado: bool = True
