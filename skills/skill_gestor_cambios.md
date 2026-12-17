# Skill — Gestor de Cambios y Versionado (`skill_gestor_cambios`)

**Código:** `skill_gestor_cambios` | **Versión:** `1.0.0` | **Motor Python:** [change_manager.py](change_manager.py)

## 1. Propósito y Alcance
`skill_gestor_cambios` es el motor transaccional de gobernanza de **Enterprise-OS Agent**. Convierte cualquier solicitud de cambio (reglas de negocio, identidad visual/tokens, web, redes sociales, proyectos, clientes o accesos) en un **Ticket CHG** determinista, trazable, respaldado antes de mutar archivos y sincronizado con `Historial_Cambios_y_Versiones`.

## 2. Esquema del Ticket (`CHG-YYYYMMDD-NNN`)
| Campo | Tipo / Formato | Regla |
| :--- | :--- | :--- |
| `CHG_ID` | `CHG-YYYYMMDD-NNN` | Correlativo diario único (ej. `CHG-20261217-001`). |
| `Fecha_Hora` | ISO-8601 UTC | Marca temporal exacta de registro. |
| `Tipo_Cambio` | `Enum` | `Regla`, `Estilo/Marca`, `Web`, `Redes`, `Proyecto`, `Cliente`, `Accesos/Usuarios`. |
| `Solicitante` | `String` | Rol o usuario que origina el requerimiento. |
| `Nivel_Impacto` | `Enum` | `Bajo` (automático) o `Alto` (Human-in-the-Loop obligatorio). |
| `Descripcion_Antes` | `String` | Estado previo documentado. |
| `Descripcion_Despues` | `String` | Estado deseado resultante. |
| `Archivos_y_Sistemas_Impactados` | `Array<String>` | Rutas de configuración, código, marca o servicios Cloud. |
| `Ruta_Respaldo_Historial` | `String` | Ruta al snapshot `_v[N]_[YYYY-MM-DD].[ext]` con hash SHA-256 verificado. |
| `Aprobado_Por` | `String` | Automático (`Bajo`) o aprobador humano explícito (`Alto`). |
| `Estado` | `Enum` | `Abierto`, `En Revisión`, `Ejecutado`, `Archivado`, `Revertido`. |
| `Promover_a_Plantilla` | `Enum` | `Sí`, `No`, `Pendiente` (control de sincronización upstream). |

## 3. Matriz Human-in-the-Loop (HITL)
- **Bajo Impacto (Ejecución Automática):**
  - Borradores y copias de redes sociales (`Redes`).
  - Actualización de porcentajes de avance en tareas/proyectos (`Proyecto` sin cambio de alcance).
  - Pruebas y despliegues en ramas `dev` o `staging`.
  - Generación de snapshots de estructura.
- **Alto Impacto (Bloqueado en `En Revisión` hasta aprobación humana):**
  - Modificación de reglas en `config/business_rules.yaml` o `00_Contexto_Corporativo`.
  - Alteración de `config/design_tokens.json` (`Estilo/Marca`).
  - Despliegues directos a producción (`main`, Hostinger, Cloudflare).
  - Cambios de alcance contractual, precios o clientes (`Cliente`).
  - Altas, bajas o cambios de permisos y accesos (`Accesos/Usuarios`).

## 4. Flujo Operativo de 5 Fases
1. **Captura y Clasificación:** Genera `CHG-YYYYMMDD-NNN` y evalúa el `Nivel_Impacto` contra la matriz HITL.
2. **Gatekeeper de Aprobación:** Si es `Bajo`, procede de inmediato. Si es `Alto`, bloquea cualquier escritura y deja el ticket en `En Revisión` hasta confirmación explícita (`approve`).
3. **Respaldo Previo Obligatorio (`_v[N]`):** Antes de sobrescribir cualquier archivo existente, genera una copia versionada `[NombreOriginal]_v[N]_[YYYY-MM-DD].[ext]` en `backups/99_Historial_Reglas`, `backups/99_Historial_Marca` o `backups/99_Historial_Versiones`, verificando su hash SHA-256.
4. **Ejecución y Propagación Automática:** Si el ticket modifica `config/design_tokens.json`, valida los códigos HEX y ejecuta `src/sync_tokens.py` para regenerar automáticamente `web/css/tokens.css` y `web/data/tokens.json`.
5. **Bitácora Global y Promoción Anonimizada (`Promover_a_Plantilla`):**
   - Registra las 12 columnas en `Historial_Cambios_y_Versiones`.
   - Cuando `Promover_a_Plantilla = "Sí"`, reemplaza cualquier dato contextual (nombre real, dominio, correo, NIT, jurisdicción) por tokens agnósticos (`[Nombre_Empresa]`, `[Dominio]`, `[Correo_Principal]`, `[NIT]`, `[Jurisdiccion]`) y bloquea la promoción si detecta posibles secretos.

## 5. Uso por CLI
```bash
# Crear un ticket de Bajo Impacto (se respalda y ejecuta automáticamente)
python skills/change_manager.py create \
  --tipo Redes \
  --solicitante "Líder Marketing" \
  --antes "Sin grilla de contenidos diciembre" \
  --despues "Borrador de 4 publicaciones educativas" \
  --archivos "05_Activos_Digitales_y_Marca/02_Piezas_Creativas_y_Redes/plan.md"

# Crear un ticket de Alto Impacto para modificar design_tokens.json (queda En Revisión)
python skills/change_manager.py create \
  --tipo "Estilo/Marca" \
  --solicitante "Dirección General" \
  --antes "Color primario #0F4C5C" \
  --despues "Actualizar color primario a #134E4A" \
  --archivos "config/design_tokens.json"

# Aprobar ticket Alto Impacto y propagar tokens a web/css/tokens.css
python skills/change_manager.py approve CHG-20261217-002 \
  --aprobado-por "Dirección General" \
  --token-updates '{"colors":{"primary":"#134E4A"}}'

# Evaluar promoción anonimizada hacia la Plantilla Maestra
python skills/change_manager.py promote CHG-20261217-002 --estado "Sí"
```
