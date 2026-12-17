import pytest

from src.models import AgenteIA, Cliente, Empleado, Tarea
from src.workflows.handoff import HandoffEngine, WhatsAppThreeLayerRouter


def test_handoff_complete_cycle_with_qa_return_and_next_task_unlock():
    engine = HandoffEngine(nombre_empresa="[Nombre_Empresa]")
    emp_exec = Empleado(id_actor="EMP-LEG-01", nombre="Analista Legal", correo_funcional="admin@demo.co")
    emp_qa = Empleado(id_actor="EMP-DIR-01", nombre="Dirección", correo_funcional="admin@demo.co")
    ia_actor = AgenteIA(id_actor="IA-CHIEF-STAFF", nombre="Enterprise-OS Agent", correo_funcional="dev@demo.co")

    engine.registrar_actor(emp_exec)
    engine.registrar_actor(emp_qa)
    engine.registrar_actor(ia_actor)

    t1 = Tarea(
        id_tarea="TAR-01",
        nombre="Validar CCB y RUT",
        tipo_ejecucion="Humano",
        ejecutor_id="EMP-LEG-01",
        revisor_qa_id="IA-CHIEF-STAFF",
        entregar_a_id="EMP-DIR-01",
        accion_ia_post_entrega="Desbloquear radicación bancaria y notificar a Dirección.",
        estado="Pendiente",
        tarea_siguiente_id="TAR-02",
    )
    t2 = Tarea(
        id_tarea="TAR-02",
        nombre="Radicar formulario bancario",
        tipo_ejecucion="Humano",
        ejecutor_id="EMP-DIR-01",
        revisor_qa_id="IA-CHIEF-STAFF",
        entregar_a_id="EMP-DIR-01",
        accion_ia_post_entrega="Marcar vinculación bancaria en KPI.",
        estado="Bloqueado",
    )
    engine.registrar_tarea(t1)
    engine.registrar_tarea(t2)

    with pytest.raises(RuntimeError, match="bloqueada"):
        engine.iniciar_tarea("TAR-02")

    engine.iniciar_tarea("TAR-01")
    assert t1.estado == "En Progreso"

    ev_qa = engine.entregar_a_revision_qa("TAR-01", "01_Legal/LEG_CCB_2026-12-17_v1.pdf")
    assert t1.estado == "En Revisión QA"
    assert ev_qa["notificacion"]["destinatarios"] == ["IA-CHIEF-STAFF"]

    # Solo el Revisor_QA asignado puede devolver o aprobar
    with pytest.raises(PermissionError, match="Revisor_QA"):
        engine.devolver_tarea_qa("TAR-01", revisor_id="EMP-LEG-01", motivo="No autorizado")

    engine.devolver_tarea_qa("TAR-01", revisor_id="IA-CHIEF-STAFF", motivo="Falta página 2 del RUT")
    assert t1.estado == "Devuelto"

    engine.entregar_a_revision_qa("TAR-01", "01_Legal/LEG_CCB_2026-12-17_v2.pdf")
    ev_done = engine.aprobar_qa_y_disparar_relevo("TAR-01", revisor_id="IA-CHIEF-STAFF")
    assert t1.estado == "Completado"
    assert t1.avance_porcentaje == 100.0
    assert t2.estado == "Pendiente"
    assert ev_done["tarea_desbloqueada"] == "TAR-02"
    assert ev_done["notificacion"]["destinatarios"] == ["EMP-DIR-01"]


def test_whatsapp_three_layer_isolation_rules():
    router = WhatsAppThreeLayerRouter(nombre_empresa="[Nombre_Empresa]")
    emp = Empleado(id_actor="EMP-01", nombre="Interno", correo_funcional="admin@demo.co")
    cli = Cliente(id_stakeholder="CLI-01", nombre="Cliente Uno")

    # Capa 1 rechaza externos
    with pytest.raises(PermissionError, match="Capa 1"):
        router.enviar_capa_1_interna(
            grupo="Relevos_IA_y_Tareas",
            destinatarios=["EMP-01"],
            mensaje="Alerta interna",
            actores_registrados={"EMP-01": emp},
            participantes_externos=[cli],
        )

    with pytest.raises(PermissionError, match="externo"):
        router.enviar_capa_1_interna(
            grupo="Avisos_y_KPIs",
            destinatarios=["CLI-01"],
            mensaje="No permitido",
        )

    ok_c1 = router.enviar_capa_1_interna(
        grupo="Avisos_y_KPIs",
        destinatarios=["EMP-01"],
        mensaje="Resumen KPI semanal",
        actores_registrados={"EMP-01": emp},
    )
    assert "Avisos_y_KPIs" in ok_c1.grupo_o_canal

    # Capa 2 prohíbe mezclar dos clientes en el mismo grupo
    with pytest.raises(PermissionError, match="Capa 2"):
        router.enviar_capa_2_foranea(
            stakeholder_ids=["CLI-01", "CLI-02"],
            grupo_nombre="[Nombre_Empresa] x Varios",
            mensaje="No mezclar",
        )

    ok_c2 = router.enviar_capa_2_foranea(
        stakeholder_ids=["CLI-01"],
        grupo_nombre="[Nombre_Empresa] x Cliente Uno",
        mensaje="Entregable aprobado listo para revisión.",
    )
    assert ok_c2.stakeholder_id == "CLI-01"

    # Capa 3 requiere aprobación previa y bloquea fuga de datos internos
    with pytest.raises(PermissionError, match="aprobación"):
        router.publicar_capa_3_publica("Nuevo servicio disponible", aprobado_publicacion=False)

    with pytest.raises(PermissionError, match="confidencial"):
        router.publicar_capa_3_publica(
            "Revisar ticket CHG-20261217-001 en 03_Banca_y_Finanzas",
            aprobado_publicacion=True,
        )

    ok_c3 = router.publicar_capa_3_publica(
        "Conoce nuestra guía de transformación digital empresarial.",
        aprobado_publicacion=True,
    )
    assert ok_c3.aprobado_publicacion is True
