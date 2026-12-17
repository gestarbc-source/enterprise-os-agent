/**
 * Enterprise-OS Agent v2.1 — Controlador del Tablero Directivo Web (Vanilla JS)
 * Renderiza:
 * 1) 6 Pilares de KPIs con semáforos Verde/Ámbar/Rojo
 * 2) Mapa Espejo de Correos Funcionales (dominio propio vs alias +)
 * 3) Contabilidad: Ingresos, Salidas, Caja Disponible, Burn Rate, Runway 30/60/90d y conciliación con soporte
 * 4) Radar SVG de Sustentabilidad y Sostenibilidad ESG
 * 5) Cadena de Relevos Kanban (Ejecutor -> Revisor_QA -> Entregar_A + Accion_IA_Post_Entrega) y WhatsApp 3 Capas
 * 6) Registro interactivo de Tickets CHG con flujo Human-in-the-Loop
 */

(function () {
  "use strict";

  const FALLBACK_STATE = {
    meta: {
      empresa: "[Nombre_Empresa]",
      active_nicho: "servicios",
      correo_principal: "contacto@[Dominio]",
      version_framework: "2.1.0",
    },
    whatsapp_capas: [
      {
        capa_id: "capa_1",
        nombre: "[Nombre_Empresa] — Operación (Comunidad Interna)",
        participantes: "Solo Empleados y Agente IA (cero externos)",
        grupos: ["Avisos_y_KPIs", "Relevos_IA_y_Tareas", "Operacion_y_Proyectos", "Soporte_Tech_y_Cambios"],
        regla_seguridad: "Prohibido acceso a clientes/proveedores; guarda alertas QA y CHG.",
      },
      {
        capa_id: "capa_2",
        nombre: "[Nombre_Empresa] x [Cliente/Proveedor]",
        participantes: "Equipo asignado + 1 único tercero por grupo",
        grupos: ["[Nombre_Empresa] x [Stakeholder]"],
        regla_seguridad: "Aislamiento total; nunca mezclar clientes entre sí.",
      },
      {
        capa_id: "capa_3",
        nombre: "[Nombre_Empresa] — Canal Oficial",
        participantes: "Público general (números ocultos)",
        grupos: ["[Nombre_Empresa] — Canal Oficial"],
        regla_seguridad: "Solo contenido aprobado; cero datos internos o financieros.",
      },
    ],
    nichos: {
      servicios: {
        nicho_id: "servicios",
        nombre_nicho: "Servicios y Consultoría",
        codigos_ciiu: ["7020", "6920"],
        indice_salud_global_pct: 91.5,
        indicadores: [
          { dimension: "Identidad & Marca", nombre: "Activos Digitales, Web y Correos", actual: 80, meta: 90, unidad: "%", cumplimiento_pct: 88.9, semaforo: "AMBAR", metrica_sectorial: "Portafolio B2B" },
          { dimension: "Legal & Cumplimiento", nombre: "Formalización CCB, RUT y Contratos ANS", actual: 85, meta: 100, unidad: "%", cumplimiento_pct: 85.0, semaforo: "AMBAR", metrica_sectorial: "Cruce CCB↔RUT↔Banca" },
          { dimension: "Financiero & Runway", nombre: "Runway de Caja Disponible", actual: 6.75, meta: 6.0, unidad: "meses", cumplimiento_pct: 100.0, semaforo: "VERDE", metrica_sectorial: "Margen por proyecto: 34%" },
          { dimension: "Sostenibilidad ESG", nombre: "Cero Papel, Habeas Data y SG-SST", actual: 88, meta: 85, unidad: "%", cumplimiento_pct: 100.0, semaforo: "VERDE", metrica_sectorial: "Firma electrónica 100%" },
          { dimension: "Inventario & Activos", nombre: "Disponibilidad de Licencias", actual: 96, meta: 95, unidad: "%", cumplimiento_pct: 100.0, semaforo: "VERDE", metrica_sectorial: "Retención clientes: 92%" },
          { dimension: "Costos & SaaS", nombre: "Desviación Presupuestal y SaaS", actual: 3.8, meta: 5.0, unidad: "%", cumplimiento_pct: 100.0, semaforo: "VERDE", metrica_sectorial: "Auditoría SaaS >30d" },
        ],
        contabilidad: {
          moneda: "USD",
          saldo_inicial_caja: 12000,
          proyeccion_30_60_90: {
            "30d": { saldo_proyectado: 27500, semaforo: "VERDE" },
            "60d": { saldo_proyectado: 26050, semaforo: "VERDE" },
            "90d": { saldo_proyectado: 22400, semaforo: "VERDE" },
          },
          movimientos: [
            { id_movimiento: "MOV-202612-001", fecha: "2026-12-05", tipo: "Ingreso", categoria: "Operativo", monto: 9500, tercero: "[Cliente_A]", documento_soporte_id: "FIN_FAC_001_v1.pdf", estado_conciliacion: "Conciliado" },
            { id_movimiento: "MOV-202612-002", fecha: "2026-12-08", tipo: "Ingreso", categoria: "Operativo", monto: 6800, tercero: "[Cliente_B]", documento_soporte_id: "FIN_FAC_002_v1.pdf", estado_conciliacion: "Conciliado" },
            { id_movimiento: "MOV-202612-003", fecha: "2026-12-10", tipo: "Salida", categoria: "Nómina", monto: 3200, tercero: "[Equipo_Consultor]", documento_soporte_id: "THU_FAC_Nomina_v1.pdf", estado_conciliacion: "Conciliado" },
            { id_movimiento: "MOV-202612-004", fecha: "2026-12-14", tipo: "Salida", categoria: "SaaS_Tech", monto: 450, tercero: "[Proveedor_Cloud]", documento_soporte_id: "", estado_conciliacion: "Pendiente" },
          ],
        },
        radar_metricas: {
          diversificacion_clientes: 72,
          runway_liquidez: 82,
          salud_cartera: 88,
          continuidad_sops: 85,
          eficiencia_saas: 90,
          cero_papel_digital: 94,
          bienestar_sgsst: 86,
          etica_datos_ia: 92,
        },
        radar_alertas: [],
        reglas_esg: [
          "Protocolo Cero Papel y firma electrónica legal",
          "Cumplimiento 100% SG-SST y balance de cargas",
          "Protección de datos personales (Habeas Data)",
          "Disposición certificada de RAEE",
        ],
        tareas: [],
      },
    },
    tickets_chg: [],
  };

  const PUBLIC_PROVIDERS = new Set([
    "gmail.com",
    "outlook.com",
    "hotmail.com",
    "live.com",
    "yahoo.com",
    "proton.me",
    "icloud.com",
  ]);

  const ROLES_CORREO = [
    { id: "admin", herramienta: "Google Workspace / Notion" },
    { id: "infra", herramienta: "Hostinger & Cloudflare" },
    { id: "dev", herramienta: "GitHub & CI/CD" },
    { id: "facturacion", herramienta: "Banca & Contabilidad" },
    { id: "soporte", herramienta: "WhatsApp 3 Capas & CRM" },
  ];

  const RADAR_LABELS = [
    ["diversificacion_clientes", "Diversificación"],
    ["runway_liquidez", "Runway"],
    ["salud_cartera", "Cartera"],
    ["continuidad_sops", "SOPs / Backups"],
    ["eficiencia_saas", "Eficiencia SaaS"],
    ["cero_papel_digital", "Cero Papel"],
    ["bienestar_sgsst", "SG-SST"],
    ["etica_datos_ia", "Ética IA / Datos"],
  ];

  let appState = null;
  let activeNicho = "servicios";
  let kpiFilter = "ALL";
  let taskFilter = "ALL";
  let handoffEvents = [];

  function escapeHtml(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function semaforoClass(semaforo) {
    if (semaforo === "VERDE") return "semaforo-verde";
    if (semaforo === "AMBAR") return "semaforo-ambar";
    return "semaforo-rojo";
  }

  function formatMoney(amount) {
    return Number(amount || 0).toLocaleString("en-US", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    });
  }

  async function loadDashboardState() {
    try {
      const response = await fetch("data/dashboard_state.json", { cache: "no-store" });
      if (response.ok) {
        appState = await response.json();
      } else {
        appState = structuredClone(FALLBACK_STATE);
      }
    } catch (_err) {
      appState = structuredClone(FALLBACK_STATE);
    }

    activeNicho = appState.meta?.active_nicho || "servicios";
    const selector = document.getElementById("sector-selector");
    if (selector && appState.nichos[activeNicho]) {
      selector.value = activeNicho;
    }

    const emailInput = document.getElementById("primary-email-input");
    if (emailInput && appState.meta?.correo_principal) {
      emailInput.value = appState.meta.correo_principal;
    }

    renderAll();
  }

  function computeEmailMirror(primaryEmail, forceAlias) {
    const clean = (primaryEmail || "contacto@[Dominio]").trim();
    const parts = clean.split("@");
    if (parts.length !== 2 || !parts[0] || !parts[1]) {
      return [];
    }
    const base = parts[0].split("+")[0];
    const domain = parts[1];
    const isAlias = forceAlias || PUBLIC_PROVIDERS.has(domain.toLowerCase()) || domain.startsWith("[");

    return ROLES_CORREO.map((item) => ({
      rol: item.id,
      herramienta: item.herramienta,
      correo: isAlias ? `${base}+${item.id}@${domain}` : `${item.id}@${domain}`,
      modo: isAlias ? "Alias +" : "Dominio Propio",
    }));
  }

  function renderEmailMirror() {
    const emailInput = document.getElementById("primary-email-input");
    const forceAlias = document.getElementById("force-alias-toggle")?.checked || false;
    const rows = computeEmailMirror(emailInput ? emailInput.value : "contacto@[Dominio]", forceAlias);
    const grid = document.getElementById("email-mirror-grid");
    if (!grid) return;

    grid.innerHTML = rows
      .map(
        (r) => `
      <div class="email-chip">
        <div class="email-chip-role">
          <span>${escapeHtml(r.rol)}@</span>
          <span>${escapeHtml(r.modo)}</span>
        </div>
        <div class="email-chip-addr">${escapeHtml(r.correo)}</div>
        <div class="panel-desc">${escapeHtml(r.herramienta)}</div>
      </div>`
      )
      .join("");
  }

  function renderKpis(nichoData) {
    const grid = document.getElementById("kpi-grid");
    if (!grid || !nichoData) return;

    const items = (nichoData.indicadores || []).filter(
      (k) => kpiFilter === "ALL" || k.semaforo === kpiFilter
    );

    if (!items.length) {
      grid.innerHTML = `<div class="panel">No hay indicadores en estado <strong>${escapeHtml(kpiFilter)}</strong> para este nicho.</div>`;
      return;
    }

    grid.innerHTML = items
      .map((kpi) => {
        const pct = Math.max(0, Math.min(100, Math.round(kpi.cumplimiento_pct || 0)));
        const metaPrefix = kpi.inverso ? "máx " : "meta ";
        return `
        <article class="kpi-card">
          <div class="kpi-card-top">
            <div>
              <div class="kpi-dim">${escapeHtml(kpi.dimension)}</div>
              <h3 class="kpi-name">${escapeHtml(kpi.nombre)}</h3>
            </div>
            <span class="semaforo-pill ${semaforoClass(kpi.semaforo)}">${escapeHtml(kpi.semaforo)}</span>
          </div>
          <div class="kpi-metrics-row">
            <span class="kpi-actual">${escapeHtml(kpi.actual)}${escapeHtml(kpi.unidad)}</span>
            <span class="kpi-meta">${metaPrefix}${escapeHtml(kpi.meta)}${escapeHtml(kpi.unidad)} · ${pct}%</span>
          </div>
          <div class="progress-track">
            <div class="progress-fill ${escapeHtml(kpi.semaforo)}" style="width: ${pct}%"></div>
          </div>
          <div class="kpi-foot">${escapeHtml(kpi.metrica_sectorial || "Monitoreo activo Enterprise-OS")}</div>
        </article>`;
      })
      .join("");
  }

  function recalculateAccounting(contData) {
    const movimientos = contData.movimientos || [];
    const saldoInicial = Number(contData.saldo_inicial_caja || 0);
    const totalIngresos = movimientos
      .filter((m) => m.tipo === "Ingreso")
      .reduce((acc, m) => acc + Number(m.monto || 0), 0);
    const totalSalidas = movimientos
      .filter((m) => m.tipo === "Salida")
      .reduce((acc, m) => acc + Number(m.monto || 0), 0);
    const cajaDisponible = saldoInicial + totalIngresos - totalSalidas;

    const burnRate = movimientos
      .filter((m) => m.tipo === "Salida" && m.categoria !== "Capital")
      .reduce((acc, m) => acc + Number(m.monto || 0), 0);
    const runway = burnRate > 0 ? cajaDisponible / burnRate : 12.0;

    // Concentración clientes (>35%)
    const ingresosOperativos = movimientos.filter((m) => m.tipo === "Ingreso" && m.categoria !== "Capital");
    const totalIngOp = ingresosOperativos.reduce((acc, m) => acc + Number(m.monto || 0), 0);
    const porCliente = {};
    ingresosOperativos.forEach((m) => {
      porCliente[m.tercero] = (porCliente[m.tercero] || 0) + Number(m.monto || 0);
    });

    const alertas = [];
    if (runway < 3.0) {
      alertas.push({
        area: "Runway Crítico",
        nivel: "ROJO",
        detalle: `Runway actual de ${runway.toFixed(2)} meses (< 3.0 meses). Activar plan de liquidez.`,
      });
    } else if (runway < 6.0) {
      alertas.push({
        area: "Runway Preventivo",
        nivel: "AMBAR",
        detalle: `Runway de ${runway.toFixed(2)} meses (meta >= 6.0 meses).`,
      });
    }

    if (totalIngOp > 0) {
      Object.entries(porCliente).forEach(([cli, val]) => {
        const pct = (val / totalIngOp) * 100;
        if (pct > 35.0) {
          alertas.push({
            area: "Concentración de Cliente (>35%)",
            nivel: "ROJO",
            detalle: `${cli} concentra ${pct.toFixed(1)}% de ingresos operativos (máximo permitido: 35%).`,
          });
        }
      });
    }

    const sinSoporte = movimientos.filter((m) => !(m.documento_soporte_id || "").trim());
    if (sinSoporte.length) {
      alertas.push({
        area: "Soporte Documental Obligatorio",
        nivel: "AMBAR",
        detalle: `${sinSoporte.length} movimiento(s) sin documento_soporte_id (${sinSoporte.map((s) => s.id_movimiento).join(", ")}) bloqueados para Conciliado.`,
      });
    }

    return {
      totalIngresos,
      totalSalidas,
      cajaDisponible,
      burnRate,
      runway,
      alertas,
    };
  }

  function renderAccounting(nichoData) {
    const cont = nichoData?.contabilidad;
    const summaryGrid = document.getElementById("accounting-summary-grid");
    const alertsEl = document.getElementById("accounting-alerts");
    const projEl = document.getElementById("liquidity-projection-grid");
    const tbody = document.getElementById("accounting-table-body");
    if (!cont || !summaryGrid || !alertsEl || !projEl || !tbody) return;

    const calc = recalculateAccounting(cont);
    const moneda = cont.moneda || "USD";
    const conciliados = (cont.movimientos || []).filter((m) => m.estado_conciliacion === "Conciliado").length;

    summaryGrid.innerHTML = `
      <div class="stat-card">
        <div class="stat-label">Ingresos Registrados</div>
        <div class="stat-value">${moneda} ${formatMoney(calc.totalIngresos)}</div>
        <div class="stat-sub">Facturación y aportes</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">Salidas Registradas</div>
        <div class="stat-value">${moneda} ${formatMoney(calc.totalSalidas)}</div>
        <div class="stat-sub">Burn rate mensual: ${moneda} ${formatMoney(calc.burnRate)}</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">Caja Disponible</div>
        <div class="stat-value">${moneda} ${formatMoney(calc.cajaDisponible)}</div>
        <div class="stat-sub">Saldo inicial + neto movimientos</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">Runway Estimado</div>
        <div class="stat-value">${calc.runway.toFixed(2)} m</div>
        <div class="stat-sub">Conciliados: ${conciliados}/${(cont.movimientos || []).length}</div>
      </div>
    `;

    alertsEl.innerHTML = calc.alertas.length
      ? calc.alertas
          .map(
            (a) => `
          <div class="alert-item ${semaforoClass(a.nivel)}">
            <strong>${escapeHtml(a.area)} · ${escapeHtml(a.nivel)}</strong>
            ${escapeHtml(a.detalle)}
          </div>`
          )
          .join("")
      : `<div class="alert-item semaforo-verde"><strong>Contabilidad Saludable</strong>Runway, concentración (&le;35%) y soportes documentales en regla.</div>`;

    const proj = cont.proyeccion_30_60_90 || {};
    projEl.innerHTML = ["30d", "60d", "90d"]
      .map((hor) => {
        const item = proj[hor] || { saldo_proyectado: calc.cajaDisponible, semaforo: "VERDE" };
        return `
        <div class="projection-card">
          <div>
            <div class="stat-label">Proyección Liquidez ${hor}</div>
            <div class="mono"><strong>${moneda} ${formatMoney(item.saldo_proyectado)}</strong></div>
          </div>
          <span class="semaforo-pill ${semaforoClass(item.semaforo)}">${escapeHtml(item.semaforo)}</span>
        </div>`;
      })
      .join("");

    tbody.innerHTML = (cont.movimientos || [])
      .map((mov) => {
        const isConciliado = mov.estado_conciliacion === "Conciliado";
        const badgeCls = isConciliado ? "semaforo-verde" : "semaforo-ambar";
        const soporteVal = mov.documento_soporte_id || "";
        return `
        <tr>
          <td class="mono">${escapeHtml(mov.id_movimiento)}</td>
          <td class="mono">${escapeHtml(mov.fecha)}</td>
          <td>
            <strong>${escapeHtml(mov.tipo)}</strong>
            <div class="panel-desc">${escapeHtml(mov.categoria)}</div>
          </td>
          <td>${escapeHtml(mov.tercero)}</td>
          <td class="mono">${moneda} ${formatMoney(mov.monto)}</td>
          <td>
            ${
              soporteVal
                ? `<span class="mono">${escapeHtml(soporteVal)}</span>`
                : `<input type="text" class="inline-input" data-soporte-input="${escapeHtml(mov.id_movimiento)}" placeholder="ID soporte requerido..." />`
            }
          </td>
          <td>
            <span class="semaforo-pill ${badgeCls}">${escapeHtml(mov.estado_conciliacion)}</span>
            ${
              !isConciliado
                ? `<div class="action-row"><button type="button" class="btn btn-approve" data-conciliar-mov="${escapeHtml(mov.id_movimiento)}">Conciliar</button></div>`
                : ""
            }
          </td>
        </tr>`;
      })
      .join("");
  }

  function renderRadarSvg(nichoData) {
    const svg = document.getElementById("sustainability-radar-svg");
    if (!svg || !nichoData) return;

    const metrics = nichoData.radar_metricas || {};
    const cx = 210;
    const cy = 170;
    const maxRadius = 112;
    const count = RADAR_LABELS.length;
    const angleStep = (Math.PI * 2) / count;

    const pointAt = (index, pctValue) => {
      const angle = -Math.PI / 2 + index * angleStep;
      const r = (Math.max(0, Math.min(100, pctValue)) / 100) * maxRadius;
      return [cx + r * Math.cos(angle), cy + r * Math.sin(angle)];
    };

    const rings = [25, 50, 75, 100]
      .map((level) => {
        const pts = RADAR_LABELS.map((_, idx) => pointAt(idx, level).map((n) => n.toFixed(1)).join(",")).join(" ");
        const stroke = level === 75 ? "#D97706" : "#CBD5E1";
        const dash = level === 75 ? 'stroke-dasharray="4 3"' : "";
        return `<polygon points="${pts}" fill="none" stroke="${stroke}" stroke-width="${level === 75 ? 1.4 : 1}" ${dash} />`;
      })
      .join("");

    const axes = RADAR_LABELS.map((_, idx) => {
      const [x, y] = pointAt(idx, 100);
      return `<line x1="${cx}" y1="${cy}" x2="${x.toFixed(1)}" y2="${y.toFixed(1)}" stroke="#E2E8F0" stroke-width="1" />`;
    }).join("");

    const dataPts = RADAR_LABELS.map(([key], idx) => {
      const val = Number(metrics[key] ?? 75);
      return pointAt(idx, val).map((n) => n.toFixed(1)).join(",");
    }).join(" ");

    const dataDots = RADAR_LABELS.map(([key], idx) => {
      const val = Number(metrics[key] ?? 75);
      const [x, y] = pointAt(idx, val);
      return `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="4" fill="#0F4C5C" stroke="#FFFFFF" stroke-width="1.5" />`;
    }).join("");

    const labels = RADAR_LABELS.map(([key, label], idx) => {
      const val = Number(metrics[key] ?? 75);
      const [x, y] = pointAt(idx, 121);
      const anchor = Math.abs(x - cx) < 12 ? "middle" : x > cx ? "start" : "end";
      return `
        <text x="${x.toFixed(1)}" y="${y.toFixed(1)}" text-anchor="${anchor}" font-size="11" font-weight="600" fill="#334155">
          ${escapeHtml(label)} (${val}%)
        </text>`;
    }).join("");

    svg.innerHTML = `
      ${rings}
      ${axes}
      <polygon points="${dataPts}" fill="rgba(15, 76, 92, 0.22)" stroke="#0F4C5C" stroke-width="2.2" />
      ${dataDots}
      ${labels}
    `;
  }

  function renderAlertsAndEsg(nichoData) {
    const alertsEl = document.getElementById("risk-alerts-list");
    const esgEl = document.getElementById("esg-checklist");
    if (!alertsEl || !esgEl || !nichoData) return;

    const alertas = nichoData.radar_alertas || [];
    if (!alertas.length) {
      alertsEl.innerHTML = `
        <div class="alert-item semaforo-verde">
          <strong>Sin Brechas Críticas</strong>
          Concentración (&le;35%), runway (&ge;6m) y cartera (&le;30d) dentro de parámetros seguros.
        </div>`;
    } else {
      alertsEl.innerHTML = alertas
        .map(
          (a) => `
        <div class="alert-item ${semaforoClass(a.nivel)}">
          <strong>${escapeHtml(a.area)} · ${escapeHtml(a.nivel)}</strong>
          ${escapeHtml(a.detalle)}
        </div>`
        )
        .join("");
    }

    esgEl.innerHTML = (nichoData.reglas_esg || [])
      .map((rule) => `<li>${escapeHtml(rule)}</li>`)
      .join("");
  }

  function renderTasksAndWhatsApp(nichoData) {
    const tbody = document.getElementById("tasks-table-body");
    const summaryEl = document.getElementById("execution-split-summary");
    const waGrid = document.getElementById("whatsapp-layers-grid");
    const logEl = document.getElementById("handoff-log-list");
    if (!tbody || !nichoData) return;

    const allTasks = nichoData.tareas || [];
    const humanCount = allTasks.filter((t) => t.Tipo_Ejecucion === "Humano").length;
    const aiCount = allTasks.filter((t) => t.Tipo_Ejecucion === "Máquina IA").length;

    if (summaryEl) {
      summaryEl.innerHTML = `
        <span class="exec-badge exec-humano">Humano: ${humanCount}</span>
        <span class="exec-badge exec-ia">Máquina IA: ${aiCount}</span>
      `;
    }

    const filtered = allTasks.filter((t) => taskFilter === "ALL" || t.Estado === taskFilter);

    tbody.innerHTML = filtered
      .map((task) => {
        const isIa = task.Tipo_Ejecucion === "Máquina IA";
        const execClass = isIa ? "exec-ia" : "exec-humano";
        const stateBadge =
          task.Estado === "Completado"
            ? "semaforo-verde"
            : task.Estado === "Devuelto"
            ? "semaforo-rojo"
            : "semaforo-ambar";

        return `
        <tr>
          <td class="mono">
            <strong>${escapeHtml(task.ID_Item)}</strong>
            <div class="panel-desc">${escapeHtml(task.Tipo_Nivel)}</div>
          </td>
          <td>
            <strong>${escapeHtml(task.Nombre_Iniciativa)}</strong>
            <div class="panel-desc"><strong>IA Post-Entrega:</strong> ${escapeHtml(task.Accion_IA_Post_Entrega || "N/A")}</div>
          </td>
          <td class="mono">
            ${escapeHtml(task.Ejecutor_ID || task.Responsable)} → ${escapeHtml(task.Revisor_QA_ID || "QA")} → ${escapeHtml(task.Entregar_A_ID || "Siguiente")}
          </td>
          <td><span class="exec-badge ${execClass}">${escapeHtml(task.Tipo_Ejecucion)}</span></td>
          <td class="mono">${escapeHtml(task["Avance_%"])}%</td>
          <td>
            <span class="semaforo-pill ${stateBadge}">${escapeHtml(task.Estado)}</span>
            <div class="action-row">
              ${
                task.Estado === "Pendiente" || task.Estado === "En Progreso" || task.Estado === "Devuelto"
                  ? `<button type="button" class="btn btn-approve" data-handoff-qa="${escapeHtml(task.ID_Item)}">Entregar QA</button>`
                  : ""
              }
              ${
                task.Estado === "En Revisión QA"
                  ? `<button type="button" class="btn btn-approve" data-handoff-approve="${escapeHtml(task.ID_Item)}">Aprobar Relevo</button>
                     <button type="button" class="btn btn-warn" data-handoff-return="${escapeHtml(task.ID_Item)}">Devolver</button>`
                  : ""
              }
            </div>
          </td>
        </tr>`;
      })
      .join("");

    if (waGrid) {
      const capas = appState.whatsapp_capas || FALLBACK_STATE.whatsapp_capas;
      waGrid.innerHTML = capas
        .map(
          (c) => `
        <div class="wa-card">
          <div class="wa-card-title">${escapeHtml(c.nombre)}</div>
          <div class="panel-desc"><strong>Participantes:</strong> ${escapeHtml(c.participantes)}</div>
          <div class="panel-desc"><strong>Grupos:</strong> ${escapeHtml((c.grupos || []).join(", "))}</div>
          <div class="panel-desc"><strong>Regla:</strong> ${escapeHtml(c.regla_seguridad)}</div>
        </div>`
        )
        .join("");
    }

    if (logEl) {
      logEl.innerHTML = handoffEvents
        .slice(0, 4)
        .map((msg) => `<div class="handoff-event">${escapeHtml(msg)}</div>`)
        .join("");
    }
  }

  function renderTickets() {
    const tbody = document.getElementById("chg-table-body");
    if (!tbody || !appState) return;

    const tickets = appState.tickets_chg || [];
    tbody.innerHTML = tickets
      .map((t) => {
        const isReview = t.estado === "En Revisión";
        const impactCls = t.nivel_impacto === "Alto" ? "semaforo-ambar" : "semaforo-verde";
        const stateCls = t.estado === "Ejecutado" ? "semaforo-verde" : isReview ? "semaforo-ambar" : "semaforo-rojo";

        return `
        <tr>
          <td class="mono"><strong>${escapeHtml(t.chg_id)}</strong></td>
          <td>${escapeHtml(t.tipo_cambio)}</td>
          <td><span class="semaforo-pill ${impactCls}">${escapeHtml(t.nivel_impacto)}</span></td>
          <td>
            <div><strong>Antes:</strong> ${escapeHtml(t.descripcion_antes)}</div>
            <div><strong>Después:</strong> ${escapeHtml(t.descripcion_despues)}</div>
          </td>
          <td class="mono">${escapeHtml(t.ruta_respaldo_historial)}</td>
          <td>
            <span class="semaforo-pill ${stateCls}">${escapeHtml(t.estado)}</span>
            <div class="panel-desc">${escapeHtml(t.aprobado_por)}</div>
            ${
              isReview
                ? `<button type="button" class="btn btn-approve" data-approve-chg="${escapeHtml(t.chg_id)}">Aprobar (HITL)</button>`
                : ""
            }
          </td>
          <td>
            <select class="promo-select" data-promo-chg="${escapeHtml(t.chg_id)}" aria-label="Promover a plantilla">
              <option value="Pendiente" ${t.promover_a_plantilla === "Pendiente" ? "selected" : ""}>Pendiente</option>
              <option value="Sí" ${t.promover_a_plantilla === "Sí" ? "selected" : ""}>Sí</option>
              <option value="No" ${t.promover_a_plantilla === "No" ? "selected" : ""}>No</option>
            </select>
          </td>
        </tr>`;
      })
      .join("");
  }

  function renderTokenSwatches() {
    const bar = document.getElementById("token-swatch-bar");
    if (!bar) return;
    const styles = getComputedStyle(document.documentElement);
    const tokens = [
      ["--eos-color-primary", "Primary"],
      ["--kpi-verde-color", "Verde"],
      ["--kpi-ambar-color", "Ámbar"],
      ["--kpi-rojo-color", "Rojo"],
    ];
    bar.innerHTML = tokens
      .map(([cssVar, label]) => {
        const val = styles.getPropertyValue(cssVar).trim() || "#0F4C5C";
        return `
          <span class="swatch-chip">
            <span class="swatch-dot" style="background:${escapeHtml(val)}"></span>
            ${escapeHtml(label)}: ${escapeHtml(val)}
          </span>`;
      })
      .join("");
  }

  function renderAll() {
    if (!appState) return;
    const nichoData = appState.nichos[activeNicho] || Object.values(appState.nichos)[0];

    document.getElementById("company-title").textContent = appState.meta?.empresa || "[Nombre_Empresa]";
    document.getElementById("active-blueprint-label").textContent = nichoData?.nombre_nicho || activeNicho;
    document.getElementById("active-ciiu").textContent = (nichoData?.codigos_ciiu || []).join(", ");
    document.getElementById("global-health-score").textContent = `${nichoData?.indice_salud_global_pct ?? 0}%`;

    renderEmailMirror();
    renderKpis(nichoData);
    renderAccounting(nichoData);
    renderRadarSvg(nichoData);
    renderAlertsAndEsg(nichoData);
    renderTasksAndWhatsApp(nichoData);
    renderTickets();
    renderTokenSwatches();
  }

  function bindEvents() {
    document.getElementById("sector-selector")?.addEventListener("change", (ev) => {
      activeNicho = ev.target.value;
      renderAll();
    });

    document.getElementById("apply-email-btn")?.addEventListener("click", renderEmailMirror);
    document.getElementById("force-alias-toggle")?.addEventListener("change", renderEmailMirror);

    document.querySelectorAll("[data-kpi-filter]").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("[data-kpi-filter]").forEach((b) => b.classList.remove("is-active"));
        btn.classList.add("is-active");
        kpiFilter = btn.dataset.kpiFilter || "ALL";
        renderKpis(appState.nichos[activeNicho]);
      });
    });

    document.querySelectorAll("[data-task-filter]").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("[data-task-filter]").forEach((b) => b.classList.remove("is-active"));
        btn.classList.add("is-active");
        taskFilter = btn.dataset.taskFilter || "ALL";
        renderTasksAndWhatsApp(appState.nichos[activeNicho]);
      });
    });

    document.getElementById("accounting-form")?.addEventListener("submit", (ev) => {
      ev.preventDefault();
      const nichoData = appState.nichos[activeNicho];
      if (!nichoData?.contabilidad) return;

      const tipo = document.getElementById("mov-tipo").value;
      const categoria = document.getElementById("mov-categoria").value;
      const monto = Number(document.getElementById("mov-monto").value);
      const tercero = document.getElementById("mov-tercero").value.trim();
      const soporte = document.getElementById("mov-soporte").value.trim();
      const feedback = document.getElementById("accounting-feedback");
      if (feedback) feedback.hidden = true;

      const seq = String((nichoData.contabilidad.movimientos || []).length + 1).padStart(3, "0");
      nichoData.contabilidad.movimientos.unshift({
        id_movimiento: `MOV-${new Date().toISOString().slice(0, 7).replace("-", "")}-${seq}`,
        fecha: new Date().toISOString().slice(0, 10),
        tipo,
        categoria,
        monto,
        tercero,
        documento_soporte_id: soporte,
        estado_conciliacion: soporte ? "Conciliado" : "Pendiente",
      });

      document.getElementById("mov-monto").value = "";
      document.getElementById("mov-tercero").value = "";
      document.getElementById("mov-soporte").value = "";
      renderAccounting(nichoData);
    });

    document.getElementById("accounting-table-body")?.addEventListener("click", (ev) => {
      const btn = ev.target.closest("[data-conciliar-mov]");
      if (!btn) return;
      const movId = btn.dataset.conciliarMov;
      const nichoData = appState.nichos[activeNicho];
      const mov = (nichoData?.contabilidad?.movimientos || []).find((m) => m.id_movimiento === movId);
      const feedback = document.getElementById("accounting-feedback");
      if (!mov) return;

      const input = document.querySelector(`[data-soporte-input="${CSS.escape(movId)}"]`);
      const soporte = (input ? input.value : mov.documento_soporte_id || "").trim();
      if (!soporte) {
        if (feedback) {
          feedback.textContent = `Regla contable: ${movId} requiere un documento_soporte_id antes de pasar a Conciliado.`;
          feedback.hidden = false;
        }
        return;
      }

      if (feedback) feedback.hidden = true;
      mov.documento_soporte_id = soporte;
      mov.estado_conciliacion = "Conciliado";
      renderAccounting(nichoData);
    });

    document.getElementById("tasks-table-body")?.addEventListener("click", (ev) => {
      const nichoData = appState.nichos[activeNicho];
      const tasks = nichoData?.tareas || [];

      const qaBtn = ev.target.closest("[data-handoff-qa]");
      if (qaBtn) {
        const task = tasks.find((t) => t.ID_Item === qaBtn.dataset.handoffQa);
        if (task) {
          task.Estado = "En Revisión QA";
          task["Avance_%"] = Math.max(Number(task["Avance_%"] || 0), 85);
          handoffEvents.unshift(
            `[WhatsApp Capa 1 / Relevos_IA_y_Tareas] ${task.ID_Item} entregada por ${task.Ejecutor_ID} para revisión de ${task.Revisor_QA_ID}.`
          );
          renderTasksAndWhatsApp(nichoData);
        }
        return;
      }

      const appBtn = ev.target.closest("[data-handoff-approve]");
      if (appBtn) {
        const task = tasks.find((t) => t.ID_Item === appBtn.dataset.handoffApprove);
        if (task) {
          task.Estado = "Completado";
          task["Avance_%"] = 100;
          handoffEvents.unshift(
            `[WhatsApp Capa 1 / Relevos_IA_y_Tareas] ${task.ID_Item} aprobada por ${task.Revisor_QA_ID}. Acción IA: "${task.Accion_IA_Post_Entrega}" -> notificado a ${task.Entregar_A_ID}.`
          );
          renderTasksAndWhatsApp(nichoData);
        }
        return;
      }

      const retBtn = ev.target.closest("[data-handoff-return]");
      if (retBtn) {
        const task = tasks.find((t) => t.ID_Item === retBtn.dataset.handoffReturn);
        if (task) {
          task.Estado = "Devuelto";
          handoffEvents.unshift(
            `[WhatsApp Capa 1 / Relevos_IA_y_Tareas] ${task.ID_Item} devuelta por ${task.Revisor_QA_ID} hacia ${task.Ejecutor_ID} para ajuste.`
          );
          renderTasksAndWhatsApp(nichoData);
        }
      }
    });

    document.getElementById("chg-form")?.addEventListener("submit", (ev) => {
      ev.preventDefault();
      const tipo = document.getElementById("chg-tipo").value;
      const solicitante = document.getElementById("chg-solicitante").value.trim();
      const antes = document.getElementById("chg-antes").value.trim();
      const despues = document.getElementById("chg-despues").value.trim();
      const archivo = document.getElementById("chg-archivos").value.trim();

      const highTypes = new Set(["Regla", "Estilo/Marca", "Accesos/Usuarios"]);
      const isHigh =
        highTypes.has(tipo) ||
        /design_tokens|business_rules|main|hostinger|cloudflare/i.test(`${archivo} ${despues}`);

      const now = new Date();
      const ymd = now.toISOString().slice(0, 10).replace(/-/g, "");
      const seq = String((appState.tickets_chg || []).length + 1).padStart(3, "0");
      const chgId = `CHG-${ymd}-${seq}`;

      const newTicket = {
        chg_id: chgId,
        fecha_hora: now.toISOString(),
        tipo_cambio: tipo,
        solicitante,
        nivel_impacto: isHigh ? "Alto" : "Bajo",
        descripcion_antes: antes,
        descripcion_despues: despues,
        archivos_impactados: [archivo],
        ruta_respaldo_historial: isHigh
          ? "Pendiente de ejecución (bloqueado por HITL)"
          : `backups/99_Historial_Versiones/snapshot_v1_${now.toISOString().slice(0, 10)}.json`,
        aprobado_por: isHigh ? "Pendiente de Aprobación Humana" : "Automático (Política Bajo Impacto)",
        estado: isHigh ? "En Revisión" : "Ejecutado",
        promover_a_plantilla: "Pendiente",
      };

      appState.tickets_chg.unshift(newTicket);
      document.getElementById("chg-antes").value = "";
      document.getElementById("chg-despues").value = "";
      renderTickets();
    });

    document.getElementById("chg-table-body")?.addEventListener("click", (ev) => {
      const btn = ev.target.closest("[data-approve-chg]");
      if (!btn) return;
      const chgId = btn.dataset.approveChg;
      const ticket = (appState.tickets_chg || []).find((t) => t.chg_id === chgId);
      if (!ticket) return;
      const today = new Date().toISOString().slice(0, 10);
      ticket.estado = "Ejecutado";
      ticket.aprobado_por = "Dirección General (HITL Web)";
      ticket.ruta_respaldo_historial = `backups/99_Historial_Marca/respaldo_v1_${today}.json`;
      renderTickets();
    });

    document.getElementById("chg-table-body")?.addEventListener("change", (ev) => {
      const sel = ev.target.closest("[data-promo-chg]");
      if (!sel) return;
      const chgId = sel.dataset.promoChg;
      const ticket = (appState.tickets_chg || []).find((t) => t.chg_id === chgId);
      if (ticket) {
        ticket.promover_a_plantilla = sel.value;
      }
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    bindEvents();
    loadDashboardState();
  });
})();
