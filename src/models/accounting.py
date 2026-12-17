"""Modelos de Contabilidad, Movimientos Contables y Alertas de Liquidez v2.1."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import Any, Dict, List, Optional


class TipoMovimiento(str, Enum):
    INGRESO = "Ingreso"
    SALIDA = "Salida"


class CategoriaContable(str, Enum):
    OPERATIVO = "Operativo"
    NOMINA = "Nómina"
    IMPUESTOS = "Impuestos"
    SAAS_TECH = "SaaS_Tech"
    PROVEEDORES = "Proveedores"
    CAPITAL = "Capital"


class EstadoConciliacion(str, Enum):
    PENDIENTE = "Pendiente"
    CONCILIADO = "Conciliado"
    OBSERVADO = "Observado"


ACCOUNTING_SHEETS_HEADERS = [
    "ID_Movimiento",
    "Fecha",
    "Tipo",
    "Categoria",
    "Monto",
    "Tercero",
    "Proyecto_ID",
    "Documento_Soporte_ID",
    "Estado_Conciliacion",
    "Notas",
]


@dataclass
class MovimientoContable:
    """Movimiento de ingreso o salida sujeto a regla de soporte documental obligatorio."""

    id_movimiento: str
    fecha: str
    tipo: str
    categoria: str
    monto: float
    tercero: str
    proyecto_id: Optional[str] = None
    documento_soporte_id: Optional[str] = None
    estado_conciliacion: str = EstadoConciliacion.PENDIENTE.value
    horas_registro: float = 1.0
    notas: str = ""

    def __post_init__(self) -> None:
        if isinstance(self.fecha, (date, datetime)):
            self.fecha = self.fecha.isoformat()[:10]
        if isinstance(self.tipo, TipoMovimiento):
            self.tipo = self.tipo.value
        if isinstance(self.categoria, CategoriaContable):
            self.categoria = self.categoria.value
        if isinstance(self.estado_conciliacion, EstadoConciliacion):
            self.estado_conciliacion = self.estado_conciliacion.value

        valid_tipos = {t.value for t in TipoMovimiento}
        if self.tipo not in valid_tipos:
            raise ValueError(f"Tipo de movimiento inválido '{self.tipo}'. Válidos: {sorted(valid_tipos)}")

        valid_cats = {c.value for c in CategoriaContable}
        if self.categoria not in valid_cats:
            raise ValueError(f"Categoría contable inválida '{self.categoria}'. Válidas: {sorted(valid_cats)}")

        valid_estados = {e.value for e in EstadoConciliacion}
        if self.estado_conciliacion not in valid_estados:
            raise ValueError(
                f"Estado de conciliación inválido '{self.estado_conciliacion}'. Válidos: {sorted(valid_estados)}"
            )

        self.monto = float(self.monto)
        if self.monto <= 0:
            raise ValueError(f"El monto del movimiento {self.id_movimiento} debe ser mayor a cero.")

        if self.documento_soporte_id is not None:
            self.documento_soporte_id = self.documento_soporte_id.strip() or None

        if self.estado_conciliacion == EstadoConciliacion.CONCILIADO.value and not self.documento_soporte_id:
            raise ValueError(
                f"Regla contable violada en {self.id_movimiento}: "
                "ningún movimiento puede pasar a 'Conciliado' sin 'documento_soporte_id'."
            )

    def conciliar(self, documento_soporte_id: Optional[str] = None) -> "MovimientoContable":
        """Marca el movimiento como Conciliado exigiendo un documento_soporte_id válido."""
        if documento_soporte_id is not None:
            self.documento_soporte_id = documento_soporte_id.strip() or None

        if not self.documento_soporte_id:
            raise ValueError(
                f"No se puede conciliar {self.id_movimiento}: falta 'documento_soporte_id' obligatorio."
            )
        self.estado_conciliacion = EstadoConciliacion.CONCILIADO.value
        return self

    def excede_plazo_registro_24h(self) -> bool:
        return float(self.horas_registro) > 24.0

    def to_sheets_row(self) -> List[Any]:
        return [
            self.id_movimiento,
            self.fecha,
            self.tipo,
            self.categoria,
            round(self.monto, 2),
            self.tercero,
            self.proyecto_id or "",
            self.documento_soporte_id or "",
            self.estado_conciliacion,
            self.notas,
        ]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Contabilidad:
    """Motor contable que recalcula Caja, Burn Rate, Runway 30/60/90d y Concentración >35%."""

    moneda: str = "[Moneda]"
    saldo_inicial_caja: float = 0.0
    cuentas_por_cobrar_30d: float = 0.0
    cuentas_por_cobrar_60d: float = 0.0
    cuentas_por_cobrar_90d: float = 0.0
    burn_rate_referencia: float = 0.0
    movimientos: List[MovimientoContable] = field(default_factory=list)

    def registrar_movimiento(self, mov: MovimientoContable) -> MovimientoContable:
        if any(m.id_movimiento == mov.id_movimiento for m in self.movimientos):
            raise ValueError(f"Ya existe un movimiento con ID '{mov.id_movimiento}'.")
        self.movimientos.append(mov)
        return mov

    def conciliar_movimiento(
        self,
        id_movimiento: str,
        documento_soporte_id: Optional[str] = None,
    ) -> MovimientoContable:
        for mov in self.movimientos:
            if mov.id_movimiento == id_movimiento:
                return mov.conciliar(documento_soporte_id=documento_soporte_id)
        raise KeyError(f"Movimiento no encontrado: {id_movimiento}")

    @property
    def total_ingresos(self) -> float:
        return round(
            sum(m.monto for m in self.movimientos if m.tipo == TipoMovimiento.INGRESO.value),
            2,
        )

    @property
    def total_salidas(self) -> float:
        return round(
            sum(m.monto for m in self.movimientos if m.tipo == TipoMovimiento.SALIDA.value),
            2,
        )

    @property
    def caja_disponible(self) -> float:
        return round(self.saldo_inicial_caja + self.total_ingresos - self.total_salidas, 2)

    @property
    def burn_rate_mensual(self) -> float:
        salidas_operativas = sum(
            m.monto
            for m in self.movimientos
            if m.tipo == TipoMovimiento.SALIDA.value and m.categoria != CategoriaContable.CAPITAL.value
        )
        if salidas_operativas > 0:
            return round(salidas_operativas, 2)
        return round(self.burn_rate_referencia, 2)

    @property
    def runway_meses(self) -> float:
        burn = self.burn_rate_mensual
        if burn <= 0:
            return 12.0 if self.caja_disponible > 0 else 0.0
        return round(max(0.0, self.caja_disponible / burn), 2)

    def calcular_concentracion_clientes(self) -> Dict[str, float]:
        ingresos_operativos = [
            m
            for m in self.movimientos
            if m.tipo == TipoMovimiento.INGRESO.value and m.categoria != CategoriaContable.CAPITAL.value
        ]
        total = sum(m.monto for m in ingresos_operativos)
        if total <= 0:
            return {}
        por_tercero: Dict[str, float] = {}
        for mov in ingresos_operativos:
            por_tercero[mov.tercero] = por_tercero.get(mov.tercero, 0.0) + mov.monto
        return {
            tercero: round((monto / total) * 100.0, 2)
            for tercero, monto in sorted(por_tercero.items(), key=lambda x: -x[1])
        }

    def proyectar_liquidez_30_60_90(self) -> Dict[str, Dict[str, Any]]:
        """Proyecta flujo de caja neto esperado a 30, 60 y 90 días."""
        caja = self.caja_disponible
        burn = self.burn_rate_mensual
        cobros = {
            30: self.cuentas_por_cobrar_30d,
            60: self.cuentas_por_cobrar_30d + self.cuentas_por_cobrar_60d,
            90: self.cuentas_por_cobrar_30d + self.cuentas_por_cobrar_60d + self.cuentas_por_cobrar_90d,
        }
        proyeccion: Dict[str, Dict[str, Any]] = {}
        for dias in (30, 60, 90):
            meses = dias / 30.0
            saldo_proy = round(caja + cobros[dias] - (burn * meses), 2)
            semaforo = "VERDE" if saldo_proy >= burn * 3 else "AMBAR" if saldo_proy > 0 else "ROJO"
            proyeccion[f"{dias}d"] = {
                "saldo_proyectado": saldo_proy,
                "cobros_esperados": round(cobros[dias], 2),
                "egresos_proyectados": round(burn * meses, 2),
                "semaforo": semaforo,
            }
        return proyeccion

    def generar_alertas(self, umbral_concentracion_pct: float = 35.0) -> List[Dict[str, str]]:
        """Evalúa concentración >35%, runway <3m/<6m, falta de soporte y registro >24h."""
        alertas: List[Dict[str, str]] = []

        runway = self.runway_meses
        if runway < 3.0:
            alertas.append(
                {
                    "area": "Runway Financiero",
                    "nivel": "ROJO",
                    "detalle": f"Runway crítico de {runway} meses (< 3.0 meses de operación).",
                }
            )
        elif runway < 6.0:
            alertas.append(
                {
                    "area": "Runway Financiero",
                    "nivel": "AMBAR",
                    "detalle": f"Runway preventivo de {runway} meses (meta >= 6.0 meses).",
                }
            )

        concentracion = self.calcular_concentracion_clientes()
        for cliente, pct in concentracion.items():
            if pct > umbral_concentracion_pct:
                alertas.append(
                    {
                        "area": "Concentración de Cliente",
                        "nivel": "ROJO",
                        "detalle": (
                            f"{cliente} representa {pct}% de los ingresos operativos "
                            f"(umbral máximo {umbral_concentracion_pct}%)."
                        ),
                    }
                )

        sin_soporte = [m.id_movimiento for m in self.movimientos if not m.documento_soporte_id]
        if sin_soporte:
            alertas.append(
                {
                    "area": "Soporte Documental Contable",
                    "nivel": "AMBAR",
                    "detalle": (
                        f"{len(sin_soporte)} movimiento(s) sin documento_soporte_id "
                        f"({', '.join(sin_soporte)}): bloqueo para pasar a Conciliado."
                    ),
                }
            )

        tardios = [m.id_movimiento for m in self.movimientos if m.excede_plazo_registro_24h()]
        if tardios:
            alertas.append(
                {
                    "area": "Oportunidad de Registro (<24h)",
                    "nivel": "AMBAR",
                    "detalle": f"Movimiento(s) registrados fuera de ventana de 24h: {', '.join(tardios)}.",
                }
            )

        return alertas

    def resumen_ejecutivo(self) -> Dict[str, Any]:
        conciliados = sum(
            1 for m in self.movimientos if m.estado_conciliacion == EstadoConciliacion.CONCILIADO.value
        )
        return {
            "moneda": self.moneda,
            "saldo_inicial_caja": round(self.saldo_inicial_caja, 2),
            "total_ingresos": self.total_ingresos,
            "total_salidas": self.total_salidas,
            "caja_disponible": self.caja_disponible,
            "burn_rate_mensual": self.burn_rate_mensual,
            "runway_meses": self.runway_meses,
            "movimientos_totales": len(self.movimientos),
            "movimientos_conciliados": conciliados,
            "proyeccion_30_60_90": self.proyectar_liquidez_30_60_90(),
            "concentracion_clientes_pct": self.calcular_concentracion_clientes(),
            "alertas": self.generar_alertas(),
        }

    def export_sheets_table(self) -> Dict[str, Any]:
        return {
            "sheet": "Registro_Contable_Ingresos_Salidas",
            "headers": ACCOUNTING_SHEETS_HEADERS,
            "rows": [m.to_sheets_row() for m in self.movimientos],
        }
