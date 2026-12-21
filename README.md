# Enterprise-OS Agent v2.1 (Asistente Directivo IA Multisectorial)

Framework modular agnóstico al sector económico para constituir, auditar y operar empresas mediante gobernanza documental, modelo contable con soporte obligatorio, cadena de relevos **Humano ↔ Máquina IA**, aislamiento de **WhatsApp en 3 capas**, control de cambios **Human-in-the-Loop (HITL)**, sincronización con **Google Drive/Sheets + Notion** y tablero directivo web estático listo para **GitHub + Cloudflare / Hostinger**.

> **Regla de Privacidad y Aislamiento:** Este repositorio base no contiene datos reales de clientes ni credenciales. Toda parametrización usa variables de entorno (`.env`) y placeholders (`[Nombre_Empresa]`, `[Dominio]`, `[Correo_Principal]`).

---

## 1. Arquitectura del Repositorio v2.1

```text
enterprise-os-agent/
├── docs/
│   ├── diagrama_clases.md           # Diagrama UML Mermaid v2.1 (8..* DominioArea, Contabilidad, CuentaAcceso, Relevos)
│   └── notion_hub_blueprint.md      # Blueprint del Hub Ejecutivo en Notion (Calendario, Kanban Relevos, Wiki/SOPs)
├── config/
│   ├── business_rules.yaml          # Gobernanza, CCB 60/90d, CCB↔RUT↔Banca, Contabilidad <24h, WhatsApp 3 capas, ESG
│   ├── design_tokens.json           # Fuente única de estilo (HEX, tipografía, semáforos KPI Verde/Ámbar/Rojo)
│   └── blueprints/                  # 5 perfiles sectoriales parametrizables (con contabilidad_base y relevos)
│       ├── servicios.json
│       ├── comercio.json
│       ├── manufactura_agro.json
│       ├── tecnologia_saas.json
│       └── salud_educacion.json
├── skills/
│   ├── skill_gestor_cambios.md      # Especificación del motor de tickets CHG y promoción a plantilla
│   └── change_manager.py            # Motor CHG-YYYYMMDD-NNN, HITL, respaldos _v[N], propagación CSS y rollback
├── src/
│   ├── models/                      # Modelos de dominio v2.1 (Empresa, Actor, Contabilidad, Inventario, CuentaAcceso, Proyecto/Tarea)
│   ├── workflows/handoff.py         # Motor de relevos (Ejecutor -> Revisor_QA -> Entregar_A) + WhatsApp 3 Capas aisladas
│   ├── enterprise_agent.py          # Núcleo CLI: onboarding, contabilidad/runway, KPIs 6D, correos espejo y Google Sync
│   ├── google_workspace.py          # Conector Google Drive v3 / Sheets v4 (3 hojas maestras + fallback local)
│   └── sync_tokens.py               # Compilador/validador design_tokens.json -> web/css/tokens.css
├── web/
│   ├── index.html                   # Tablero Directivo Web v2.1 responsivo (HTML5 + CSS + JS puro)
│   ├── css/
│   │   ├── tokens.css               # Generado automáticamente desde config/design_tokens.json
│   │   └── dashboard.css
│   ├── js/dashboard.js
│   └── data/                        # Tokens y estado demo anonimizado para despliegue estático
├── tests/                           # Suite unitaria pytest (modelos, contabilidad, relevos, WhatsApp, agente, CHG, tokens)
├── .github/workflows/deploy.yml     # CI/CD con validación en dev/staging y aprobación manual HITL en main
├── .env.example
├── .gitignore
└── requirements.txt
```

---

## 2. Instalación Local

```bash
# 1. Crear y activar entorno virtual Python 3.11+
python3 -m venv .venv
source .venv/bin/activate

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. Configurar variables de entorno locales (opcional para APIs de Google/Notion/WhatsApp)
cp .env.example .env
```

---

## 3. Uso Operativo (CLI)

### 3.1 Sincronizar y validar Design Tokens
```bash
python src/sync_tokens.py
python src/sync_tokens.py --check
```

### 3.2 Onboarding de una Nueva Empresa desde Blueprint
```bash
python src/enterprise_agent.py onboard \
  --empresa "Mi Empresa Demo SAS" \
  --nicho servicios \
  --correo "contacto@miempresademo.co" \
  --jurisdiccion "Colombia"

# Modo asistente interactivo paso a paso:
python src/enterprise_agent.py onboard --interactive
```
Nichos disponibles (`--nicho`): `servicios`, `comercio`, `manufactura_agro`, `tecnologia_saas`, `salud_educacion`.

### 3.3 Registro y Conciliación Contable (`MovimientoContable` y Runway 30/60/90d)
```bash
# Registrar un ingreso con documento soporte y conciliar
python src/enterprise_agent.py accounting \
  --nicho servicios --tipo Ingreso --categoria Operativo \
  --monto 4500 --tercero "[Cliente_Nuevo]" \
  --soporte "FIN_FAC_005_2026-12-17_v1.pdf" --conciliar
```
*Regla invariante:* intentar conciliar sin `--soporte` rechaza la operación automáticamente para proteger la trazabilidad contable.

### 3.4 Validación Cruzada (CCB ↔ RUT ↔ Banca), Correos Espejo y Google Sync
```bash
python src/enterprise_agent.py validate --nicho servicios --ccb-dias 65 --runway 4.8
python src/enterprise_agent.py emails --correo "miempresa@gmail.com"
python src/enterprise_agent.py sync-sheets --nicho servicios
```

### 3.5 Motor de Cambios `CHG-YYYYMMDD-NNN` (`skill_gestor_cambios`)
```bash
# Cambio de Alto Impacto sobre tokens (bloqueado en 'En Revisión' hasta aprobación humana)
python skills/change_manager.py create \
  --tipo "Estilo/Marca" \
  --solicitante "Dirección General" \
  --antes "Primario #0F4C5C" \
  --despues "Actualizar primario y propagar CSS" \
  --archivos "config/design_tokens.json"

# Aprobar ticket Alto Impacto y promover mejora anonimizada a 00_PLANTILLA_BASE_Enterprise_OS
python skills/change_manager.py approve CHG-20261217-001 --aprobado-por "Dirección General"
python skills/change_manager.py promote CHG-20261217-001 --estado "Sí" --empresa "Mi Empresa Demo SAS"
```

### 3.6 Levantar el Tablero Directivo Web Localmente
```bash
python3 -m http.server 8080 --directory web
```
Luego abre `http://localhost:8080` en tu navegador.

### 3.7 Descubrimiento Estratégico e Informe Semestral (`analyze-strategy`)
```bash
# Extrae Stakeholders (Multi-Panel 2x2 por defecto), Problemas, Soluciones y genera DOCX/XLSX/HTML/MD/JSON
python src/enterprise_agent.py analyze-strategy \
  --source ruta/investigacion.zip \
  --context-json config/templates/contexto_estrategico_plantilla.json \
  --output-dir ruta/entregables_semestre

# Opcional: forzar un único cuadrante 2x2 por actor (--single-quadrant) o anonimizar (--anonymize)
python src/enterprise_agent.py analyze-strategy \
  --source ruta/investigacion.zip \
  --single-quadrant \
  --anonymize \
  --output-dir ruta/plantilla_anonimizada
```
Skills reutilizables para otras empresas:
- [skills/skill_inteligencia_estrategica.md](skills/skill_inteligencia_estrategica.md) (cuestionario de onboarding, prompt 6 paneles, regla Multi-Panel 2x2 y diff semestral).
- [skills/skill_generador_informes_corporativos.md](skills/skill_generador_informes_corporativos.md) (manual de marca con `design_tokens.json`, exportación DOCX/XLSX/HTML/PDF y publicación en Drive).
- [docs/metodologia_inteligencia_estrategica.md](docs/metodologia_inteligencia_estrategica.md).

### 3.8 Base de Datos SQL y Consultas Directivas (`db-sync` / `db-query`)
Incluye esquemas compatibles **SQLite 3.x** ([sql/schema_sqlite.sql](sql/schema_sqlite.sql)) para operación local en PC y **PostgreSQL 15+ con Row-Level Security (RLS)** ([sql/schema_postgres.sql](sql/schema_postgres.sql)) para producción multiempresa, más 6 consultas ejecutivas ([sql/queries_directivas.sql](sql/queries_directivas.sql)):

```bash
# 1) Crear/sincronizar BD SQLite local con roles de agente, stakeholders Multi-Panel, contabilidad y KPIs
python src/enterprise_agent.py db-sync \
  --db ./instances/mi_empresa/enterprise_os.db \
  --dataset ./ruta/DIR_REP_Dataset-Inteligencia-Estrategica.json \
  --nit "[NIT]" \
  --moneda COP \
  --export-summary ./instances/mi_empresa/sql_resumen_ejecutivo.json

# 2) Ejecutar consultas directivas (all | financiera | crecimiento | stakeholders | roles | ataque_100 | pilares)
python src/enterprise_agent.py db-query \
  --db ./instances/mi_empresa/enterprise_os.db \
  --query ataque_100
```

---

## 4. Integración con Google Drive / Sheets y Notion Hub

### Google Drive & Google Sheets API
1. Habilite **Google Drive API** y **Google Sheets API** en Google Cloud y cree una **Service Account**.
2. Comparta con la Service Account la carpeta raíz de Drive, la carpeta `00_PLANTILLA_BASE_Enterprise_OS` y la hoja de cálculo con las 3 pestañas:
   - `Registro_Proyectos_y_Tareas`
   - `Registro_Contable_Ingresos_Salidas`
   - `Historial_Cambios_y_Versiones`
3. Configure `.env` con `ENTERPRISE_OS_SYNC_MODE="google_api"` y ejecute `python src/enterprise_agent.py sync-sheets`.

### Notion Hub Ejecutivo
Siga la especificación de [docs/notion_hub_blueprint.md](docs/notion_hub_blueprint.md) con el plugin MCP de Notion conectado en Antigravity para crear:
1. **Calendario Maestro** (vencimientos CCB 60/90d, fiscales, hitos y publicaciones).
2. **Tablero Kanban de Proyectos y Relevos** (`Pendiente`, `En Progreso`, `En Revisión QA`, `Devuelto`, `Completado`).
3. **Wiki Operativa y SOPs** (reglas de negocio, contabilidad <24h, Plan B de proveedores, cuentas 2FA, WhatsApp 3 capas y enlaces a Drive/GitHub).

---

## 5. Despliegue en GitHub + Cloudflare Pages / Hostinger

El pipeline [.github/workflows/deploy.yml](.github/workflows/deploy.yml) valida `design_tokens.json` (`sync_tokens.py --check`), verifica anti-secretos, ejecuta `pytest -v` y exige aprobación manual en GitHub Environments (`environment: production`) para desplegar la rama `main`:
- **Cloudflare Pages:** cree un proyecto Pages, configure en GitHub `ENABLE_CLOUDFLARE = true` y los secretos `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_PROJECT_NAME`.
- **Hostinger:** cree una cuenta FTP/FTPS en hPanel, configure `ENABLE_HOSTINGER = true` y los secretos `HOSTINGER_FTP_SERVER`, `HOSTINGER_FTP_USERNAME`, `HOSTINGER_FTP_PASSWORD`, `HOSTINGER_TARGET_DIR`.
- **Cloudflare DNS + SSL:** apunte su dominio al servidor Hostinger en modo Proxied y active **SSL/TLS Full (strict)**.

---

## 6. Pruebas Automatizadas

```bash
source .venv/bin/activate
pytest -v
```
