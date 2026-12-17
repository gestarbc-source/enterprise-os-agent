# Blueprint del Hub Ejecutivo en Notion — Enterprise-OS v2.1

**Propósito:** Proveer una interfaz visual de lectura humana rápida en Notion conectada al ecosistema **Google Drive/Sheets + GitHub + WhatsApp 3 Capas**, manteniendo cero datos confidenciales o credenciales en el repositorio de código.

> **Nota operativa:** Una vez conectado el plugin MCP de **Notion** en Antigravity e iniciada la sesión con las herramientas Notion MCP activas, ejecute este blueprint para materializar la página raíz **"Hub Ejecutivo Enterprise-OS — [Nombre_Empresa]"** con las tres secciones abajo especificadas.

---

## 1. Calendario Maestro (Base de Datos Notion)

**Nombre sugerido:** `Calendario Maestro — [Nombre_Empresa]`  
**Vistas recomendadas:** *Calendario Mensual* + *Tabla Próximos 30 Días*

### Propiedades de la Base de Datos
| Propiedad | Tipo Notion | Opciones / Formato |
| :--- | :--- | :--- |
| `Evento` | Title | Nombre del hito, obligación o publicación |
| `Fecha` | Date | Fecha inicio/vencimiento (con recordatorio 30d/60d) |
| `Categoria` | Select | `Legal/CCB`, `Impuestos/Fiscal`, `Contabilidad`, `Proyecto`, `Canal_Publico_WA`, `Redes_Sociales` |
| `Prioridad` | Select | `Crítica (Rojo)`, `Preventiva (Ámbar)`, `Operativa (Verde)` |
| `Responsable` | Text / Person | Rol funcional o `Enterprise-OS Agent` |
| `Estado` | Status | `Programado`, `Alerta Activa`, `Completado` |
| `Enlace_Drive` | URL | Enlace directo a la carpeta o soporte en Google Drive |

### Registros Base de Arranque (Plantilla Agnóstica)
1. **Alerta Preventiva CCB (60 días desde expedición)** — `Legal/CCB` — `Preventiva (Ámbar)`
2. **Bloqueo Bancario CCB (90 días desde expedición)** — `Legal/CCB` — `Crítica (Rojo)`
3. **Cierre y Conciliación Contable Mensual (Soportes 100%)** — `Contabilidad` — `Crítica (Rojo)`
4. **Auditoría Mensual de SaaS Sprawl (>30 días sin uso) y 2FA** — `Proyecto` — `Preventiva (Ámbar)`
5. **Calendario de Publicaciones — Capa 3 Canal Público WhatsApp** — `Canal_Publico_WA` — `Operativa (Verde)`

---

## 2. Tablero de Proyectos y Relevos (Vista Kanban Notion)

**Nombre sugerido:** `Proyectos y Relevos Humano ↔ IA`  
**Vistas recomendadas:** *Kanban por `Estado`* (`Pendiente`, `En Progreso`, `En Revisión QA`, `Devuelto`, `Completado`) + *Tabla Cadena de Relevo*

### Propiedades de la Base de Datos
| Propiedad | Tipo Notion | Valores / Reglas |
| :--- | :--- | :--- |
| `Nombre_Iniciativa` | Title | `ID_Item` + título de Proyecto, Actividad o Tarea |
| `ID_Item` | Text | `PRJ-XX`, `ACT-XX-YY`, `TAR-XX-YY-Z` |
| `Tipo_Nivel` | Select | `Proyecto`, `Actividad`, `Tarea` |
| `Estado` | Select (Kanban) | `Pendiente`, `En Progreso`, `En Revisión QA`, `Devuelto`, `Completado` |
| `Tipo_Ejecucion` | Select | `Humano`, `Máquina IA` |
| `Ejecutor` | Text | ID o nombre del ejecutor (`EMP-*` o `IA-CHIEF-STAFF`) |
| `Revisor_QA` | Text | Quien audita el entregable antes de cerrar |
| `Entregar_A` | Text | Siguiente responsable en recibir el relevo |
| `Accion_IA_Post_Entrega` | Text | Regla automática ejecutada por `handoff.py` al aprobar QA |
| `Dominio_Drive` | Select | `00_Contexto_Corporativo` .. `07_Operacion_Comercial_y_KPIs` + `08/09` |
| `Avance_Pct` | Number (%) | `0%` a `100%` |
| `Notas_y_Dependencias` | Text | Observaciones de QA o bloqueos |

---

## 3. Wiki Operativa y SOPs (Documentación No Técnica)

Organizada en 5 subpáginas de lectura rápida dentro del Hub (lo que **no** pertenece al código de GitHub):

### 3.1 Resumen de Reglas de Negocio y Contabilidad (<24h)
- **Single Source of Truth:** Todo dato faltante se marca `[Pendiente / Brecha]`.
- **Nomenclatura Drive:** `[Area]_[Tipo]_[Desc]_[YYYY-MM-DD]_v[N].[ext]`.
- **Cruce Obligatorio:** Coincidencia carácter por carácter entre `CCB ↔ RUT ↔ Banca`.
- **Regla Contable Invariante:** Registrar todo ingreso o salida en `< 24` horas. Ningún `MovimientoContable` pasa a `Conciliado` sin `documento_soporte_id`.
- **Umbrales de Alerta:** Concentración de un cliente `> 35%`, Runway `< 3` meses (`ROJO`) / `< 6` meses (`AMBAR`), Cartera `> 30d` (alerta) / `> 60d` (bloqueo).

### 3.2 Mapa de Stakeholders y Continuidad (Plan B)
- **Clientes:** `% facturación mensual`, tasa de retención, mora en días, consentimiento Habeas Data vigente y enlace único a su grupo aislado en WhatsApp Capa 2.
- **Proveedores Críticos:** Categoría de insumo, SLA y **`proveedor_plan_b` obligatorio** para evitar "factor bus".

### 3.3 Inventario Físico/Digital y Cuentas de Acceso (2FA)
- **Inventario Físico** *(Comercio / Manufactura / Salud)*: SKU, stock actual, punto de reorden, bodega y lote.
- **Inventario Digital:** Repositorios, activos de marca (`design_tokens.json`) y releases estables.
- **Cuentas de Acceso (`CuentaAcceso`):** Plataforma, correo funcional propietario (`admin@`, `infra@`, `dev@`, `facturacion@`, `soporte@`), estado `2FA` obligatorio, costo mensual SaaS y protocolo de offboarding `< 24` horas.

### 3.4 Protocolo de WhatsApp en 3 Capas Aisladas
1. **Capa 1 — Comunidad Interna (`[Nombre_Empresa] — Operación`):** Exclusiva para equipo interno y alertas de relevos `IA ↔ Humano`. **Cero externos.**
2. **Capa 2 — Foráneos Aislados (`[Nombre_Empresa] x [Cliente/Proveedor]`):** Un grupo o chat individual por cada tercero. **Prohibido mezclar clientes en una comunidad compartida.**
3. **Capa 3 — Canal Público (`[Nombre_Empresa] — Oficial`):** Únicamente piezas ya aprobadas; **prohibido publicar finanzas internas, tickets CHG o datos de clientes.**

### 3.5 Directorio de Enlaces Canónicos (Drive, Sheets y GitHub)
| Recurso | Rol | Enlace |
| :--- | :--- | :--- |
| Carpeta Raíz Empresa (Google Drive) | Repositorio documental oficial | `[URL_DRIVE_EMPRESA]` |
| Plantilla Maestra (`00_PLANTILLA_BASE_Enterprise_OS`) | Línea base multisectorial anonimizada | `[URL_DRIVE_PLANTILLA_BASE]` |
| Hoja Maestra (`Registro_Proyectos_y_Tareas` / Contabilidad / CHG) | Motor tabular de KPIs y bitácoras | `[URL_GOOGLE_SHEETS]` |
| Repositorio GitHub (`enterprise-os-agent`) | Código, tokens, workflows CI/CD | `[URL_GITHUB_REPO]` |
| Tablero Directivo Web (Cloudflare / Hostinger) | Visualización ejecutiva en producción | `[URL_DASHBOARD_WEB]` |
