const SAMPLE_SCENARIO = {
  nodes: ["Hospital", "Central Junction", "North Junction", "Incident Site"],
  roads: [
    { id: "RD-01", source: "Hospital", target: "Central Junction", travel_time_minutes: 3.5 },
    { id: "RD-02", source: "Central Junction", target: "Incident Site", travel_time_minutes: 5 },
    { id: "RD-03", source: "Hospital", target: "North Junction", travel_time_minutes: 4 },
    { id: "RD-04", source: "North Junction", target: "Incident Site", travel_time_minutes: 3.2,
      allowed_vehicle_types: ["ambulance", "fire", "rescue"] }
  ],
  requests: [
    { id: "AMB-001", origin: "Hospital", destination: "Incident Site", vehicle_type: "ambulance", emergency_level: 5 },
    { id: "FIRE-001", origin: "Hospital", destination: "Incident Site", vehicle_type: "fire", emergency_level: 4 },
    { id: "POL-001", origin: "Central Junction", destination: "Incident Site", vehicle_type: "police", emergency_level: 3 }
  ]
};

const state = { selectedId: null, revision: null, scenarios: [], token: sessionStorage.getItem("empire-api-token") || "" };
const byId = (id) => document.getElementById(id);
const nameInput = byId("scenario-name");
const jsonInput = byId("scenario-json");
const notice = byId("notice");

function setNotice(message, type = "") {
  notice.textContent = message;
  notice.className = type ? `notice ${type}` : "notice";
}

function setEditorScenario(scenario) {
  jsonInput.value = JSON.stringify(scenario, null, 2);
  updateMetrics(scenario);
}

function updateMetrics(scenario) {
  byId("metric-nodes").textContent = Array.isArray(scenario?.nodes) ? scenario.nodes.length : "—";
  byId("metric-roads").textContent = Array.isArray(scenario?.roads) ? scenario.roads.length : "—";
  byId("metric-requests").textContent = Array.isArray(scenario?.requests) ? scenario.requests.length : "—";
}

function authHeaders(extra = {}) {
  const headers = { Accept: "application/json", ...extra };
  if (state.token) headers.Authorization = `Bearer ${state.token}`;
  return headers;
}

async function api(path, options = {}) {
  const response = await fetch(path, { ...options, headers: authHeaders(options.headers || {}) });
  if (response.status === 204) return null;
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = typeof payload.error?.message === "string"
      ? payload.error.message
      : (typeof payload.detail === "string" ? payload.detail : `Request failed (${response.status})`);
    const error = new Error(detail);
    error.status = response.status;
    error.requestId = typeof payload.error?.request_id === "string" ? payload.error.request_id : "";
    throw error;
  }
  return payload;
}

function renderScenarioList() {
  const list = byId("scenario-list");
  list.replaceChildren();
  byId("metric-scenarios").textContent = state.scenarios.length;
  if (!state.scenarios.length) {
    const empty = document.createElement("p");
    empty.className = "muted";
    empty.textContent = "No saved scenarios. Create one to begin.";
    list.append(empty);
    return;
  }
  for (const scenario of state.scenarios) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "scenario-item" + (scenario.id === state.selectedId ? " selected" : "");
    const title = document.createElement("strong");
    title.textContent = scenario.name;
    const meta = document.createElement("small");
    meta.textContent = `Updated ${new Date(scenario.updated_at).toLocaleString()} · revision ${scenario.revision}`;
    button.append(title, meta);
    button.addEventListener("click", () => loadScenario(scenario.id));
    list.append(button);
  }
}

async function refreshScenarios() {
  const payload = await api("/api/v1/scenarios");
  state.scenarios = payload.items;
  renderScenarioList();
}

async function loadScenario(id) {
  try {
    const record = await api(`/api/v1/scenarios/${encodeURIComponent(id)}`);
    state.selectedId = record.id;
    state.revision = record.revision;
    nameInput.value = record.name;
    setEditorScenario(record.scenario);
    byId("editor-title").textContent = "Edit scenario";
    byId("delete-scenario").disabled = false;
    byId("export-csv").disabled = false;
    renderScenarioList();
    clearResults();
    setNotice("Scenario loaded from local storage.", "success");
  } catch (error) {
    setNotice(error.message, "error");
  }
}

function newScenario() {
  state.selectedId = null;
  state.revision = null;
  nameInput.value = "New scenario";
  setEditorScenario(SAMPLE_SCENARIO);
  byId("editor-title").textContent = "Create a scenario";
  byId("delete-scenario").disabled = true;
  byId("export-csv").disabled = true;
  renderScenarioList();
  clearResults();
  setNotice("New scenario ready. Edit the JSON and save it.");
}

function clearResults() {
  byId("result-summary").replaceChildren();
  const empty = document.createElement("div");
  empty.className = "empty-state";
  const title = document.createElement("strong");
  title.textContent = "No route plan yet";
  const body = document.createElement("p");
  body.textContent = "Save a scenario containing route requests, then select “Save & plan routes”.";
  empty.append(title, body);
  byId("result-summary").append(empty);
  const row = document.createElement("tr");
  const cell = document.createElement("td");
  cell.colSpan = 6;
  cell.className = "table-empty";
  cell.textContent = "Results will appear here.";
  row.append(cell);
  byId("results-body").replaceChildren(row);
}

function renderResults(result) {
  const summary = byId("result-summary");
  summary.replaceChildren();
  const metrics = [
    ["Total requests", result.summary.total],
    ["Planned", result.summary.planned],
    ["Unroutable", result.summary.unroutable]
  ];
  for (const [label, value] of metrics) {
    const chip = document.createElement("div");
    chip.className = "summary-chip";
    const strong = document.createElement("strong");
    strong.textContent = value;
    chip.append(strong, document.createTextNode(label));
    summary.append(chip);
  }
  const body = byId("results-body");
  body.replaceChildren();
  if (!result.plans.length) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 6;
    cell.className = "table-empty";
    cell.textContent = "This scenario contains no route requests.";
    row.append(cell);
    body.append(row);
    return;
  }
  for (const plan of result.plans) {
    const row = document.createElement("tr");
    const values = [
      plan.request_id,
      plan.vehicle_type,
      String(plan.priority_score),
      plan.status,
      plan.estimated_travel_time_minutes === null ? "Unavailable" : Number(plan.estimated_travel_time_minutes).toFixed(2),
    ];
    for (let index = 0; index < values.length; index += 1) {
      const cell = document.createElement("td");
      if (index === 3) {
        const pill = document.createElement("span");
        pill.className = `status-pill status-${plan.status}`;
        pill.textContent = plan.status;
        cell.append(pill);
      } else {
        cell.textContent = values[index];
      }
      row.append(cell);
    }
    const pathCell = document.createElement("td");
    pathCell.className = "route-path";
    pathCell.textContent = plan.path.length ? plan.path.join(" → ") : (plan.reason || "No feasible route");
    row.append(pathCell);
    body.append(row);
  }
}

async function saveScenario() {
  let scenario;
  try {
    scenario = JSON.parse(jsonInput.value);
  } catch (error) {
    throw new Error(`Invalid JSON: ${error.message}`);
  }
  if (!nameInput.value.trim()) throw new Error("Enter a scenario name.");
  const payload = {
    name: nameInput.value.trim(),
    scenario,
    ...(state.selectedId && Number.isInteger(state.revision)
      ? { expected_revision: state.revision }
      : {})
  };
  const record = state.selectedId
    ? await api(`/api/v1/scenarios/${encodeURIComponent(state.selectedId)}`, {
        method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload)
      })
    : await api("/api/v1/scenarios", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload)
      });
  state.selectedId = record.id;
  state.revision = record.revision;
  nameInput.value = record.name;
  byId("editor-title").textContent = "Edit scenario";
  byId("delete-scenario").disabled = false;
  byId("export-csv").disabled = false;
  await refreshScenarios();
  renderScenarioList();
  setNotice("Scenario saved to the local database.", "success");
  return record;
}

async function loadAuditHistory() {
  try {
    const result = await api("/api/v1/audit?limit=50&offset=0");
    const body = byId("audit-body");
    body.replaceChildren();
    if (!result.items.length) {
      const row = document.createElement("tr");
      const cell = document.createElement("td");
      cell.colSpan = 5;
      cell.className = "table-empty";
      cell.textContent = "No audit events have been recorded.";
      row.append(cell);
      body.append(row);
    } else {
      for (const event of result.items) {
        const row = document.createElement("tr");
        const values = [
          new Date(event.created_at).toLocaleString(),
          event.event_type,
          event.scenario_id || "—",
          event.outcome,
          event.request_id
        ];
        for (const value of values) {
          const cell = document.createElement("td");
          cell.textContent = String(value);
          row.append(cell);
        }
        body.append(row);
      }
    }
    byId("audit-panel").hidden = false;
    setNotice(`Loaded ${result.count} audit event(s).`, "success");
  } catch (error) {
    setNotice(error.message, "error");
  }
}

async function importScenarioFile(file) {
  if (!file) return;
  const maxBytes = 5 * 1024 * 1024;
  if (file.size > maxBytes) {
    setNotice("Import file exceeds the 5 MiB limit.", "error");
    return;
  }
  try {
    const content = await file.text();
    const record = await api("/api/v1/scenarios/import", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: content
    });
    state.selectedId = record.id;
    state.revision = record.revision;
    nameInput.value = record.name;
    setEditorScenario(record.scenario);
    byId("editor-title").textContent = "Imported scenario";
    byId("delete-scenario").disabled = false;
    byId("export-csv").disabled = false;
    byId("diagnostics-panel").hidden = true;
    await refreshScenarios();
    renderScenarioList();
    setNotice("Scenario imported and saved as a new record.", "success");
  } catch (error) {
    setNotice(error.message, "error");
  } finally {
    byId("scenario-import-file").value = "";
  }
}

async function analyzeScenario() {
  if (!state.selectedId) {
    setNotice("Save or select a scenario before running diagnostics.", "error");
    return;
  }
  const panel = byId("diagnostics-panel");
  const summary = byId("diagnostics-summary");
  const warnings = byId("diagnostics-warnings");
  try {
    const result = await api(
      `/api/v1/scenarios/${encodeURIComponent(state.selectedId)}/diagnostics`,
      { method: "POST" }
    );
    summary.replaceChildren();
    warnings.replaceChildren();
    const metrics = [
      ["Locations", result.network.nodes],
      ["Open roads", result.network.open_roads],
      ["Closed roads", result.network.closed_roads],
      ["Components", result.network.weakly_connected_components.length],
      ["Planned", result.requests.planned],
      ["Unroutable", result.requests.unroutable]
    ];
    for (const [label, value] of metrics) {
      const chip = document.createElement("div");
      chip.className = "summary-chip";
      const strong = document.createElement("strong");
      strong.textContent = String(value);
      chip.append(strong, document.createTextNode(label));
      summary.append(chip);
    }
    for (const warning of result.warnings) {
      const item = document.createElement("li");
      item.textContent = warning;
      warnings.append(item);
    }
    if (!result.warnings.length) {
      const item = document.createElement("li");
      item.textContent = "No structural warnings were found in this scenario.";
      warnings.append(item);
    }
    panel.hidden = false;
    setNotice("Network diagnostics completed using supplied scenario data only.", "success");
  } catch (error) {
    setNotice(error.message, "error");
  }
}

async function exportCsv() {
  if (!state.selectedId) {
    setNotice("Save or select a scenario before exporting.", "error");
    return;
  }
  try {
    const response = await fetch(
      `/api/v1/scenarios/${encodeURIComponent(state.selectedId)}/plan.csv`,
      { method: "POST", headers: authHeaders() }
    );
    if (!response.ok) {
      const payload = await response.json().catch(() => ({}));
      const message = payload.error?.message || payload.detail || `Export failed (${response.status})`;
      throw new Error(message);
    }
    const blob = await response.blob();
    const objectUrl = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = objectUrl;
    anchor.download = `empire-routes-${state.selectedId}.csv`;
    document.body.append(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(objectUrl);
    setNotice("Route report exported as CSV.", "success");
  } catch (error) {
    setNotice(error.message, "error");
  }
}

async function planScenario() {
  try {
    const record = await saveScenario();
    setNotice("Calculating routes…");
    const result = await api(`/api/v1/scenarios/${encodeURIComponent(record.id)}/plan`, { method: "POST" });
    renderResults(result);
    setNotice("Planning completed. No live traffic or dispatch services were used.", "success");
  } catch (error) {
    setNotice(error.message, "error");
  }
}

byId("scenario-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  try { await saveScenario(); } catch (error) { setNotice(error.message, "error"); }
});
byId("plan-scenario").addEventListener("click", planScenario);
byId("analyze-scenario").addEventListener("click", analyzeScenario);
byId("export-csv").addEventListener("click", exportCsv);
byId("new-scenario").addEventListener("click", newScenario);
byId("import-scenario").addEventListener("click", () => byId("scenario-import-file").click());
byId("show-audit").addEventListener("click", loadAuditHistory);
byId("close-audit").addEventListener("click", () => { byId("audit-panel").hidden = true; });
byId("scenario-import-file").addEventListener("change", (event) => {
  importScenarioFile(event.target.files?.[0]);
});
byId("load-example").addEventListener("click", () => setEditorScenario(SAMPLE_SCENARIO));
byId("delete-scenario").addEventListener("click", async () => {
  if (!state.selectedId || !window.confirm("Delete this saved scenario?")) return;
  try {
    await api(`/api/v1/scenarios/${encodeURIComponent(state.selectedId)}`, { method: "DELETE" });
    newScenario();
    await refreshScenarios();
    setNotice("Scenario deleted.", "success");
  } catch (error) {
    setNotice(error.message, "error");
  }
});
byId("save-token").addEventListener("click", async () => {
  state.token = byId("api-token").value.trim();
  if (state.token) sessionStorage.setItem("empire-api-token", state.token);
  else sessionStorage.removeItem("empire-api-token");
  try {
    await refreshScenarios();
    setNotice("API credentials applied for this browser session.", "success");
  } catch (error) {
    setNotice(error.message, "error");
  }
});
byId("api-token").value = state.token;
jsonInput.addEventListener("input", () => {
  try { updateMetrics(JSON.parse(jsonInput.value)); } catch { updateMetrics(null); }
});

setEditorScenario(SAMPLE_SCENARIO);
clearResults();
refreshScenarios().catch((error) => setNotice(error.message, "error"));
