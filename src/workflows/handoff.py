"""Motor de Relevos Humano <-> Máquina IA y Enrutador WhatsApp en 3 Capas Aisladas.

Implementa:
1. Ciclo de relevo en 4 campos: Ejecutor -> Revisor_QA -> Entregar_A + Accion_IA_Post_Entrega.
2. Enrutamiento estricto para las 3 capas de WhatsApp:
   - Capa 1: Comunidad Interna (solo equipo interno; cero externos).
   - Capa 2: Grupos individuales aislados por Cliente o Proveedor (prohibido mezclar terceros).
   - Capa 3: Canal Público de difusión (solo contenido aprobado sin datos internos).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
import re
from typing import Any, Dict, List, Optional

from src.models.actors import Actor, Stakeholder
from src.models.governance import Tarea

GRUPOS_INTERNOS_CAPA_1 = (
    "Avisos_y_KPIs",
    "Relevos_IA_y_Tareas",
    "Operacion_y_Proyectos",
    "Soporte_Tech_y_Cambios",
)

PUBLIC_LEAK_PATTERNS = (
    re.compile(r"\bCHG-\d{8}-\d{3}\b"),
    re.compile(r"00_Contexto_Corporativo", re.IGNORECASE),
    re.compile(r"03_Banca_y_Finanzas", re.IGNORECASE),
    re.compile(r"\b(burn_rate|runway_meses|documento_soporte_id)\b", re.IGNORECASE),
    re.compile(r"\bNIT\s*[:=]\s*\d+", re.IGNORECASE),
)


class WhatsAppCapa(str, Enum):
    CAPA_1_COMUNIDAD_INTERNA = "Capa_1_Comunidad_Interna"
    CAPA_2_GRUPOS_FORANEOS = "Capa_2_Grupos_Foraneos_Aislados"
    CAPA_3_CANAL_PUBLICO = "Capa_3_Canal_Publico"


@dataclass
class WhatsAppNotification:
    capa: str
    grupo_o_canal: str
    destinatarios: List[str]
    mensaje: str
    stakeholder_id: Optional[str] = None
    aprobado_publicacion: bool = True
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class WhatsAppThreeLayerRouter:
    """Enrutador con aislamiento estricto entre equipo interno, terceros y canal público."""

    def __init__(self, nombre_empresa: str = "[Nombre_Empresa]") -> None:
        self.nombre_empresa = nombre_empresa
        self.log_notificaciones: List[WhatsAppNotification] = []

    def enviar_capa_1_interna(
        self,
        grupo: str,
        destinatarios: List[str],
        mensaje: str,
        actores_registrados: Optional[Dict[str, Actor]] = None,
        participantes_externos: Optional[List[Stakeholder]] = None,
    ) -> WhatsAppNotification:
        """Envía alertas operativas dentro de la Comunidad Interna (cero externos)."""
        if grupo not in GRUPOS_INTERNOS_CAPA_1:
            raise ValueError(
                f"Grupo inválido en Capa 1 '{grupo}'. Permitidos: {GRUPOS_INTERNOS_CAPA_1}"
            )
        if participantes_externos:
            raise PermissionError(
                "Regla de aislamiento WhatsApp Capa 1 violada: "
                "prohibido incluir clientes o proveedores en la Comunidad Interna."
            )
        for dest in destinatarios:
            upper_dest = dest.upper()
            if upper_dest.startswith(("STK-", "CLI-", "PRV-")):
                raise PermissionError(
                    f"Destinatario externo '{dest}' bloqueado en Capa 1 Comunidad Interna."
                )
            if actores_registrados is not None and dest not in actores_registrados:
                raise PermissionError(
                    f"Destinatario '{dest}' no pertenece al directorio interno de Actores."
                )

        notif = WhatsAppNotification(
            capa=WhatsAppCapa.CAPA_1_COMUNIDAD_INTERNA.value,
            grupo_o_canal=f"{self.nombre_empresa} — Operación / {grupo}",
            destinatarios=list(destinatarios),
            mensaje=mensaje,
        )
        self.log_notificaciones.append(notif)
        return notif

    def enviar_capa_2_foranea(
        self,
        stakeholder_ids: List[str],
        grupo_nombre: str,
        mensaje: str,
    ) -> WhatsAppNotification:
        """Envía mensaje a un grupo individual cliente/proveedor (prohibido mezclar terceros)."""
        unicos = sorted({s.strip() for s in stakeholder_ids if s and s.strip()})
        if len(unicos) != 1:
            raise PermissionError(
                "Regla de aislamiento WhatsApp Capa 2 violada: "
                f"cada grupo foráneo debe corresponder exactamente a 1 tercero (recibidos: {unicos})."
            )
        notif = WhatsAppNotification(
            capa=WhatsAppCapa.CAPA_2_GRUPOS_FORANEOS.value,
            grupo_o_canal=grupo_nombre,
            destinatarios=unicos,
            mensaje=mensaje,
            stakeholder_id=unicos[0],
        )
        self.log_notificaciones.append(notif)
        return notif

    def publicar_capa_3_publica(
        self,
        mensaje: str,
        aprobado_publicacion: bool = False,
        canal_nombre: Optional[str] = None,
    ) -> WhatsAppNotification:
        """Publica en el Canal Oficial únicamente contenido aprobado sin fuga de datos internos."""
        if not aprobado_publicacion:
            raise PermissionError(
                "Regla WhatsApp Capa 3 violada: toda pieza en Canal Público requiere aprobación previa."
            )
        for pattern in PUBLIC_LEAK_PATTERNS:
            if pattern.search(mensaje):
                raise PermissionError(
                    "Regla WhatsApp Capa 3 violada: el mensaje contiene información interna o técnica confidencial."
                )

        notif = WhatsAppNotification(
            capa=WhatsAppCapa.CAPA_3_CANAL_PUBLICO.value,
            grupo_o_canal=canal_nombre or f"{self.nombre_empresa} — Canal Oficial",
            destinatarios=["PUBLIC_CHANNEL_SUBSCRIBERS"],
            mensaje=mensaje,
            aprobado_publicacion=True,
        )
        self.log_notificaciones.append(notif)
        return notif

    def describir_arquitectura(self) -> Dict[str, Any]:
        """Devuelve la configuración estructurada de las 3 capas para onboarding y tablero."""
        return {
            "empresa": self.nombre_empresa,
            "capas": [
                {
                    "capa_id": "capa_1",
                    "nombre": f"{self.nombre_empresa} — Operación (Comunidad Interna)",
                    "participantes": "Solo Empleados y Agente IA (cero externos)",
                    "grupos": list(GRUPOS_INTERNOS_CAPA_1),
                    "regla_seguridad": "Prohibido acceso a clientes/proveedores; guarda alertas QA y CHG.",
                },
                {
                    "capa_id": "capa_2",
                    "nombre": f"{self.nombre_empresa} x [Cliente/Proveedor] (Grupos Individuales)",
                    "participantes": "Equipo asignado + 1 único tercero por grupo",
                    "grupos": [f"{self.nombre_empresa} x [Stakeholder]"],
                    "regla_seguridad": "Aislamiento total; nunca mezclar clientes en una misma comunidad.",
                },
                {
                    "capa_id": "capa_3",
                    "nombre": f"{self.nombre_empresa} — Canal Oficial (Difusión Pública)",
                    "participantes": "Público general y prospectos (números ocultos)",
                    "grupos": [f"{self.nombre_empresa} — Canal Oficial"],
                    "regla_seguridad": "Solo contenido aprobado desde 05_Activos_Digitales_y_Marca; cero datos financieros o internos.",
                },
            ],
        }


class HandoffEngine:
    """Orquesta transiciones de relevo Ejecutor -> Revisor_QA -> Entregar_A + Accion_IA_Post_Entrega."""

    def __init__(
        self,
        nombre_empresa: str = "[Nombre_Empresa]",
        router: Optional[WhatsAppThreeLayerRouter] = None,
    ) -> None:
        self.actores: Dict[str, Actor] = {}
        self.tareas: Dict[str, Tarea] = {}
        self.router = router or WhatsAppThreeLayerRouter(nombre_empresa=nombre_empresa)
        self.bitacora_relevos: List[Dict[str, Any]] = []

    def registrar_actor(self, actor: Actor) -> None:
        self.actores[actor.id_actor] = actor

    def registrar_tarea(self, tarea: Tarea) -> None:
        self.tareas[tarea.id_tarea] = tarea

    def iniciar_tarea(self, id_tarea: str) -> Tarea:
        if id_tarea not in self.tareas:
            raise KeyError(f"Tarea no encontrada: {id_tarea}")
        tarea = self.tareas[id_tarea]
        if tarea.estado == "Bloqueado":
            raise RuntimeError(f"La tarea {id_tarea} está bloqueada esperando un relevo previo.")
        tarea.estado = "En Progreso"
        return tarea

    def entregar_a_revision_qa(
        self,
        id_tarea: str,
        ruta_entregable: str,
        notas: str = "",
    ) -> Dict[str, Any]:
        """Paso 1-2 del relevo: Ejecutor entrega y la IA notifica al Revisor_QA en Capa 1."""
        if id_tarea not in self.tareas:
            raise KeyError(f"Tarea no encontrada: {id_tarea}")
        tarea = self.tareas[id_tarea]
        tarea.ruta_entregable = ruta_entregable
        tarea.estado = "En Revisión QA"
        tarea.avance_porcentaje = max(tarea.avance_porcentaje, 85.0)
        if notas:
            tarea.observaciones_qa = notas

        notif = self.router.enviar_capa_1_interna(
            grupo="Relevos_IA_y_Tareas",
            destinatarios=[tarea.revisor_qa_id],
            mensaje=(
                f"[QA Pendiente] Tarea {tarea.id_tarea} ('{tarea.nombre}') entregada por "
                f"{tarea.ejecutor_id}. Revisar archivo: {ruta_entregable}"
            ),
            actores_registrados=self.actores if self.actores else None,
        )
        evento = {
            "evento": "ENTREGA_A_QA",
            "id_tarea": tarea.id_tarea,
            "ejecutor_id": tarea.ejecutor_id,
            "revisor_qa_id": tarea.revisor_qa_id,
            "estado": tarea.estado,
            "notificacion": notif.to_dict(),
        }
        self.bitacora_relevos.append(evento)
        return evento

    def devolver_tarea_qa(
        self,
        id_tarea: str,
        revisor_id: str,
        motivo: str,
    ) -> Dict[str, Any]:
        """Paso 3A del relevo: Revisor_QA devuelve con correcciones al Ejecutor."""
        if id_tarea not in self.tareas:
            raise KeyError(f"Tarea no encontrada: {id_tarea}")
        tarea = self.tareas[id_tarea]
        if revisor_id != tarea.revisor_qa_id:
            raise PermissionError(
                f"Solo el Revisor_QA asignado ({tarea.revisor_qa_id}) puede devolver {id_tarea}."
            )
        tarea.estado = "Devuelto"
        tarea.observaciones_qa = motivo

        notif = self.router.enviar_capa_1_interna(
            grupo="Relevos_IA_y_Tareas",
            destinatarios=[tarea.ejecutor_id],
            mensaje=f"[QA Devuelto] Tarea {tarea.id_tarea} devuelta por {revisor_id}. Motivo: {motivo}",
            actores_registrados=self.actores if self.actores else None,
        )
        evento = {
            "evento": "DEVUELTO_POR_QA",
            "id_tarea": tarea.id_tarea,
            "revisor_qa_id": revisor_id,
            "ejecutor_id": tarea.ejecutor_id,
            "motivo": motivo,
            "estado": tarea.estado,
            "notificacion": notif.to_dict(),
        }
        self.bitacora_relevos.append(evento)
        return evento

    def aprobar_qa_y_disparar_relevo(
        self,
        id_tarea: str,
        revisor_id: str,
        comentario: str = "",
    ) -> Dict[str, Any]:
        """Paso 3B-4 del relevo: Aprueba QA, ejecuta Accion_IA_Post_Entrega, desbloquea siguiente tarea y notifica Entregar_A."""
        if id_tarea not in self.tareas:
            raise KeyError(f"Tarea no encontrada: {id_tarea}")
        tarea = self.tareas[id_tarea]
        if revisor_id != tarea.revisor_qa_id:
            raise PermissionError(
                f"Solo el Revisor_QA asignado ({tarea.revisor_qa_id}) puede aprobar {id_tarea}."
            )

        tarea.estado = "Completado"
        tarea.avance_porcentaje = 100.0
        if comentario:
            tarea.observaciones_qa = comentario

        tarea_desbloqueada = None
        if tarea.tarea_siguiente_id and tarea.tarea_siguiente_id in self.tareas:
            siguiente = self.tareas[tarea.tarea_siguiente_id]
            if siguiente.estado == "Bloqueado":
                siguiente.estado = "Pendiente"
            tarea_desbloqueada = siguiente.id_tarea

        notif = self.router.enviar_capa_1_interna(
            grupo="Relevos_IA_y_Tareas",
            destinatarios=[tarea.entregar_a_id],
            mensaje=(
                f"[Relevo Aprobado] {tarea.id_tarea} completada por {tarea.ejecutor_id} "
                f"(QA: {revisor_id}). Acción IA ejecutada: {tarea.accion_ia_post_entrega}. "
                f"Insumo listo para {tarea.entregar_a_id}."
            ),
            actores_registrados=self.actores if self.actores else None,
        )

        evento = {
            "evento": "RELEVO_COMPLETADO",
            "id_tarea": tarea.id_tarea,
            "estado": tarea.estado,
            "accion_ia_ejecutada": tarea.accion_ia_post_entrega,
            "entregar_a_id": tarea.entregar_a_id,
            "tarea_desbloqueada": tarea_desbloqueada,
            "notificacion": notif.to_dict(),
        }
        self.bitacora_relevos.append(evento)
        return evento
