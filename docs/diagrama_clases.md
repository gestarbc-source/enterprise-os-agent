# Diagrama de Clases UML v2.1 — Enterprise-OS Agent (Multisectorial)

**Versión:** `2.1.0` | **Arquitectura:** Agnóstica al sector económico (`src/models/`)

Este diagrama modela de extremo a extremo la estructura organizacional, documental, contable, operativa y de gobernanza de **Enterprise-OS Agent**, permitiendo activar o extender módulos por nicho económico sin modificar el núcleo de dominio.

## 1. Diagrama de Clases UML (Mermaid)

```mermaid
classDiagram
    class Empresa {
        +String id_empresa
        +String razon_social
        +String nit
        +String ciiu_nicho
        +String correo_principal
        +String jurisdiccion
        +activarBlueprint(nicho)
        +generarMapaCorreos()
        +calcularSaludGlobal()
    }

    class DominioArea {
        +String codigo_area
        +String nombre_dominio
        +String ruta_drive
        +String encargado_id
        +Boolean es_extension_nicho
        +agregarDocumento(doc)
        +calcularKPI()
    }

    class Documento {
        +String codigo_area
        +String tipo_doc
        +String descripcion
        +Date fecha_emision
        +Int version
        +Int vigencia_dias
        +nombreEstandar()
        +estadoVigencia()
    }

    class IndicadorKPI {
        +String dimension
        +String codigo
        +String nombre
        +Float actual
        +Float meta
        +Boolean inverso
        +calcularCumplimiento()
        +semaforo()
    }

    class Actor {
        <<abstract>>
        +String id_actor
        +String nombre
        +String correo_funcional
        +Boolean activo
    }

    class Empleado {
        +String cargo
        +String estado_sgsss
        +Float carga_laboral_pct
        +List~String~ areas_encargadas
        +estaSobrecargado()
    }

    class AgenteIA {
        +String version
        +List~String~ skills_activas
        +String nivel_autonomia
        +ejecutarSkill()
    }

    class Stakeholder {
        <<abstract>>
        +String id_stakeholder
        +String nombre
        +String identificacion_fiscal
        +String correo_contacto
        +Boolean habeas_data_vigente
    }

    class Cliente {
        +String segmento
        +Float porcentaje_facturacion
        +Float tasa_retencion
        +Int dias_mora_cartera
        +String grupo_whatsapp_id
        +superaConcentracion()
    }

    class Proveedor {
        +String categoria_insumo
        +Boolean es_critico
        +String proveedor_plan_b
        +Float sla_cumplimiento_pct
        +cumpleContinuidad()
    }

    class Contabilidad {
        +String moneda
        +Float saldo_inicial_caja
        +Float caja_disponible
        +Float burn_rate_mensual
        +Float runway_meses
        +registrarMovimiento(mov)
        +conciliarMovimiento(id, soporte_id)
        +proyectarLiquidez30_60_90()
        +calcularConcentracionClientes()
        +generarAlertas()
    }

    class MovimientoContable {
        +String id_movimiento
        +Date fecha
        +String tipo
        +String categoria
        +Float monto
        +String tercero
        +String proyecto_id
        +String documento_soporte_id
        +String estado_conciliacion
        +conciliar(documento_soporte_id)
    }

    class Inventario {
        <<abstract>>
        +String id_activo
        +String nombre
        +Float costo_unitario
        +String responsable_id
        +String estado
    }

    class InventarioFisico {
        +String sku
        +Int cantidad_stock
        +Int punto_reorden
        +String ubicacion_bodega
        +String lote_trazabilidad
        +requiereReorden()
    }

    class InventarioDigital {
        +String tipo_activo
        +String ubicacion_url_o_ruta
        +String version_actual
    }

    class CuentaAcceso {
        +String id_cuenta
        +String plataforma
        +String correo_propietario
        +List~String~ usuarios_con_acceso
        +Boolean tiene_2fa
        +Float costo_mensual_saas
        +Int ultimo_uso_dias
        +revocarAcceso(usuario, horas)
        +esSaasSprawl()
    }

    class IdentidadMarca {
        +String ruta_design_tokens
        +String ruta_css_generado
        +String version
        +List~String~ plantillas
    }

    class CanalComunicacion {
        +String id_canal
        +String plataforma
        +String capa_whatsapp
        +String nombre_canal
        +String correo_administrador
        +String stakeholder_asociado_id
        +Boolean solo_contenido_aprobado
    }

    class Proyecto {
        +String id_proyecto
        +String nombre
        +String dominio_principal
        +Boolean es_transversal
        +Float avance_porcentaje
    }

    class Actividad {
        +String id_actividad
        +String nombre
        +String proyecto_id
        +Float avance_porcentaje
    }

    class Tarea {
        +String id_tarea
        +String nombre
        +String tipo_ejecucion
        +String ejecutor_id
        +String revisor_qa_id
        +String entregar_a_id
        +String accion_ia_post_entrega
        +String estado
        +entregarARevisionQA()
        +aprobarYDispararRelevo()
    }

    class TicketCambio {
        +String chg_id
        +String tipo_cambio
        +String nivel_impacto
        +String promover_a_plantilla
        +String ruta_respaldo
        +String estado
        +ejecutarCambio()
        +promoverAPlantillaBase()
    }

    Empresa "1" *-- "8..*" DominioArea : estructura
    DominioArea "1" *-- "*" Documento : custodia
    DominioArea "1" *-- "*" IndicadorKPI : mide
    Actor <|-- Empleado
    Actor <|-- AgenteIA
    Empresa "1" o-- "*" Actor : opera_con
    Empleado "1" --> "0..*" DominioArea : encarga
    Empresa "1" o-- "*" Stakeholder : relaciona
    Stakeholder <|-- Cliente
    Stakeholder <|-- Proveedor
    Empresa "1" *-- "1" Contabilidad : gestiona
    Contabilidad "1" *-- "*" MovimientoContable : registra
    Contabilidad "*" --> "*" Cliente : factura_y_concentracion
    Contabilidad "*" --> "*" Proveedor : pagos_y_soportes
    Empresa "1" o-- "*" Inventario : posee
    Inventario <|-- InventarioFisico
    Inventario <|-- InventarioDigital
    Empresa "1" o-- "*" CuentaAcceso : controla_accesos
    Empresa "1" *-- "1" IdentidadMarca : estandariza
    Empresa "1" o-- "*" CanalComunicacion : opera_comunicacion
    Empresa "1" o-- "*" Proyecto : ejecuta
    Proyecto "1" *-- "*" Actividad : desglosa
    Actividad "1" *-- "*" Tarea : compone
    Tarea --> Actor : relevo_ejecutor_qa_entrega
    TicketCambio ..> DominioArea : versiona
    TicketCambio ..> IdentidadMarca : propaga_tokens
    TicketCambio ..> CuentaAcceso : offboarding_24h
```

## 2. Reglas e Invariantes Arquitectónicas v2.1

1. **Multiplicidad `Empresa` → `DominioArea` (`1` a `8..*`)**:
   - Toda empresa parte de los **8 dominios universales** (`00_Contexto_Corporativo` hasta `07_Operacion_Comercial_y_KPIs`) y acopla `08+` dominios adicionales provenientes del blueprint sectorial (`servicios`, `comercio`, `manufactura_agro`, `tecnologia_saas`, `salud_educacion`).
2. **Encargados Multi-Área (`Empleado` → `0..* DominioArea`)**:
   - En empresas iniciales o equipos compactos, un mismo `Empleado` puede fungir como `encargado_id` de múltiples `DominioArea`s sin violar la integridad referencial.
3. **Regla Invariante Contable (`MovimientoContable` y `Contabilidad`)**:
   - Tipos admitidos: `Ingreso` / `Salida`.
   - Categorías admitidas: `Operativo`, `Nómina`, `Impuestos`, `SaaS_Tech`, `Proveedores`, `Capital`.
   - **Prohibición de conciliación sin soporte:** Ningún `MovimientoContable` puede pasar a estado `Conciliado` si `documento_soporte_id` es nulo o vacío.
   - **Recálculo automático:** Cada movimiento recalcula `caja_disponible`, `burn_rate_mensual`, `runway_meses`, proyección `30/60/90` días y concentración de ingresos por cliente (disparando alerta si algún cliente supera `35%`).
   - **Oportunidad de registro:** Todo ingreso o salida debe registrarse en un plazo `< 24` horas.
4. **Separación `InventarioDigital` vs `CuentaAcceso`**:
   - `InventarioDigital` agrupa activos creativos, código, releases y dominios.
   - `CuentaAcceso` gobierna seguridad y costos SaaS (`correo_propietario` funcional obligatorio, `tiene_2fa`, `costo_mensual_saas`, `revocarAcceso` en `< 24h` ante offboarding y auditoría de SaaS sprawl `> 30d`).
5. **Cadena de Relevo 3 Niveles (`Proyecto` → `Actividad` → `Tarea`)**:
   - Toda `Tarea` conecta explícitamente `ejecutor_id`, `revisor_qa_id`, `entregar_a_id` y `accion_ia_post_entrega` contra instancias de `Actor` (`Empleado` o `AgenteIA`) bajo control de `src/workflows/handoff.py`.

## 3. Activación Modular por Nicho Económico

| Nicho / Blueprint | Clases Activas Clave | Módulos Extendidos (`08+`) | Reglas Críticas Activadas |
| :--- | :--- | :--- | :--- |
| **Servicios y Consultoría** | `Cliente`, `Proyecto`, `Contabilidad`, `InventarioDigital`, `CuentaAcceso` | `08_Proyectos_y_ANS`, `09_SG_SST_y_Calidad` | Concentración >35%, soporte contable, Cero Papel, Habeas Data |
| **Comercio y E-commerce** | `InventarioFisico`, `Proveedor`, `Cliente`, `Contabilidad`, `CanalComunicacion` | `08_Catalogo_SKU_y_Precios`, `09_Inventario_y_Logistica` | Punto de reorden SKU, `proveedor_plan_b`, empaques circulares |
| **Manufactura y Agro** | `InventarioFisico`, `Proveedor`, `Empleado` (SG-SST), `Contabilidad` | `08_Ingenieria_BOM_y_Planta`, `09_Sostenibilidad_y_Residuos` | Trazabilidad por `lote_trazabilidad`, huella hídrica/energética |
| **Tecnología y SaaS** | `InventarioDigital`, `CuentaAcceso`, `AgenteIA`, `IdentidadMarca`, `TicketCambio` | `08_Ingenieria_Repositorios_GitHub`, `09_Cloud_Hosting_y_Seguridad` | 2FA obligatorio, SaaS sprawl >30d, Green Hosting, CI/CD HITL |
| **Salud y Educación** | `DominioArea`, `Documento`, `Empleado`, `Cliente`, `Contabilidad` | `08_Habilitacion_REPS_y_Protocolos`, `09_Gestion_Riesgo_Clinico_y_Academico` | Custodia reforzada de datos sensibles, bioseguridad, cartera >30/60d |
