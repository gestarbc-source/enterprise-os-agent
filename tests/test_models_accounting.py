import pytest

from src.models import (
    AgenteIA,
    Contabilidad,
    CuentaAcceso,
    DominioArea,
    Empleado,
    Empresa,
    InventarioDigital,
    InventarioFisico,
    MovimientoContable,
    Proveedor,
)


def test_empresa_requires_minimum_8_dominios_and_multi_area_empleado():
    emp = Empleado(
        id_actor="EMP-01",
        nombre="Líder General",
        correo_funcional="admin@demo.co",
        cargo="Director",
        carga_laboral_pct=75.0,
    )
    dominios = [
        DominioArea(
            codigo_area=f"{i:02d}",
            nombre_dominio=f"Dom_{i}",
            ruta_drive=f"Dom_{i}",
            encargado_id=emp.id_actor,
        )
        for i in range(7)
    ]
    with pytest.raises(ValueError, match="mínimo 8 DominioArea"):
        Empresa(
            id_empresa="demo",
            razon_social="Demo",
            nicho="servicios",
            correo_principal="admin@demo.co",
            dominios=dominios,
        ).validar_estructura_minima()

    dominios.append(
        DominioArea(
            codigo_area="07",
            nombre_dominio="07_Operacion",
            ruta_drive="07_Operacion",
            encargado_id=emp.id_actor,
        )
    )
    dominios.append(
        DominioArea(
            codigo_area="08",
            nombre_dominio="08_Extension",
            ruta_drive="08_Extension",
            encargado_id=emp.id_actor,
            es_extension_nicho=True,
        )
    )
    for d in dominios:
        emp.asignar_area(d.codigo_area)

    empresa = Empresa(
        id_empresa="demo",
        razon_social="Demo",
        nicho="servicios",
        correo_principal="admin@demo.co",
        dominios=dominios,
        actores=[emp, AgenteIA(id_actor="IA-1", nombre="Agent", correo_funcional="dev@demo.co")],
    )
    empresa.validar_estructura_minima()
    assert len(empresa.dominios) == 9
    assert len(emp.areas_encargadas) == 9


def test_movimiento_contable_blocks_conciliado_without_support():
    with pytest.raises(ValueError, match="documento_soporte_id"):
        MovimientoContable(
            id_movimiento="MOV-001",
            fecha="2026-12-17",
            tipo="Ingreso",
            categoria="Operativo",
            monto=1000.0,
            tercero="Cliente X",
            documento_soporte_id=None,
            estado_conciliacion="Conciliado",
        )

    mov = MovimientoContable(
        id_movimiento="MOV-002",
        fecha="2026-12-17",
        tipo="Salida",
        categoria="Proveedores",
        monto=500.0,
        tercero="Proveedor Y",
    )
    assert mov.estado_conciliacion == "Pendiente"
    with pytest.raises(ValueError, match="documento_soporte_id"):
        mov.conciliar()

    mov.conciliar("FIN_FAC_002_2026-12-17_v1.pdf")
    assert mov.estado_conciliacion == "Conciliado"
    assert len(mov.to_sheets_row()) == 10


def test_contabilidad_recalculates_cash_runway_projection_and_alerts():
    cont = Contabilidad(
        moneda="USD",
        saldo_inicial_caja=5000.0,
        cuentas_por_cobrar_30d=3000.0,
        cuentas_por_cobrar_60d=2000.0,
        cuentas_por_cobrar_90d=1000.0,
    )
    cont.registrar_movimiento(
        MovimientoContable(
            id_movimiento="MOV-1",
            fecha="2026-12-10",
            tipo="Ingreso",
            categoria="Operativo",
            monto=8000.0,
            tercero="Cliente_Concentrado",
            documento_soporte_id="FAC-01",
            estado_conciliacion="Conciliado",
        )
    )
    cont.registrar_movimiento(
        MovimientoContable(
            id_movimiento="MOV-2",
            fecha="2026-12-12",
            tipo="Ingreso",
            categoria="Operativo",
            monto=2000.0,
            tercero="Cliente_Secundario",
            documento_soporte_id="FAC-02",
            estado_conciliacion="Conciliado",
        )
    )
    cont.registrar_movimiento(
        MovimientoContable(
            id_movimiento="MOV-3",
            fecha="2026-12-15",
            tipo="Salida",
            categoria="Nómina",
            monto=6000.0,
            tercero="Equipo",
            horas_registro=30.0,
        )
    )

    assert cont.total_ingresos == 10000.0
    assert cont.total_salidas == 6000.0
    assert cont.caja_disponible == 9000.0
    assert cont.burn_rate_mensual == 6000.0
    assert cont.runway_meses == 1.5

    proj = cont.proyectar_liquidez_30_60_90()
    assert proj["30d"]["saldo_proyectado"] == 6000.0
    assert proj["90d"]["saldo_proyectado"] == -3000.0
    assert proj["90d"]["semaforo"] == "ROJO"

    alert_areas = {a["area"] for a in cont.generar_alertas()}
    assert {
        "Runway Financiero",
        "Concentración de Cliente",
        "Soporte Documental Contable",
        "Oportunidad de Registro (<24h)",
    }.issubset(alert_areas)


def test_cuenta_acceso_offboarding_saas_sprawl_and_assets():
    with pytest.raises(ValueError, match="Propiedad corporativa violada"):
        CuentaAcceso(
            id_cuenta="ACC-BAD",
            plataforma="GitHub",
            correo_propietario="personal@gmail.com",
        )

    acc = CuentaAcceso(
        id_cuenta="ACC-01",
        plataforma="Cloudflare",
        correo_propietario="infra@demo.co",
        usuarios_con_acceso=["infra@demo.co", "dev.saliente@demo.co"],
        tiene_2fa=True,
        costo_mensual_saas=45.0,
        ultimo_uso_dias=45,
    )
    assert acc.es_saas_sprawl(umbral_inactividad_dias=30) is True

    with pytest.raises(ValueError, match="SLA de offboarding incumplido"):
        acc.revocar_acceso("dev.saliente@demo.co", horas_transcurridas=28.0)

    rev = acc.revocar_acceso("dev.saliente@demo.co", horas_transcurridas=4.0)
    assert rev["removido"] is True
    assert acc.usuarios_con_acceso == ["infra@demo.co"]
    assert acc.correo_propietario == "infra@demo.co"

    fis = InventarioFisico(
        id_activo="INV-F1",
        nombre="Empaque Eco",
        sku="SKU-100",
        cantidad_stock=12,
        punto_reorden=20,
        lote_trazabilidad="L-2026-01",
    )
    assert fis.requiere_reorden() is True

    dig = InventarioDigital(
        id_activo="INV-D1",
        nombre="Manual Marca",
        tipo_activo="Activo_Marca",
        ubicacion_url_o_ruta="05_Activos_Digitales_y_Marca",
        version_actual="v2.1",
    )
    assert dig.tipo_activo == "Activo_Marca"

    prov_sin_plan = Proveedor(
        id_stakeholder="PRV-1",
        nombre="Hosting Crítico",
        es_critico=True,
        proveedor_plan_b=None,
    )
    assert prov_sin_plan.cumple_continuidad() is False
