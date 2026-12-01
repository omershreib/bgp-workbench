"use strict";

const byId = (id) => document.getElementById(id);
const kinds = { A: "Announcement", W: "Withdrawal", R: "RIB entry" };
const statuses = {
  running: "Running", completed: "Completed", failed: "Failed", cancelled: "Cancelled",
  timed_out: "Timed out", limited: "Row limit reached", interrupted: "Interrupted",
};
const inputs = ["prefixes", "match", "mode", "hours", "minutes", "start", "end", "records", "transit", "collectors", "peers", "max_rows"];
const defaults = {
  prefixes: "", match: "exact", mode: "relative", hours: 24, minutes: 15, start: "", end: "",
  records: "updates", transit: "", collectors: "", peers: "", max_rows: 30000,
  projects: ["routeviews", "ris"],
};
let favorite = null;
let view = { id: null, bucket: null, offset: 0, request: 0 };
let latestRun = null;
let polling;
let favoriteAction;
const filterInputs = { from: "filter-from", through: "filter-through", prefix: "filter-prefix",
  origin: "filter-origin", collector: "filter-collector", kind: "kind" };
const collectorCap = Number(byId("collectors").dataset.cap);

async function api(url, method = "GET", body = {}) {
  const options = method === "GET" ? {} : {
    method, body: JSON.stringify(body), headers: { "Content-Type": "application/json" },
  };
  const result = await fetch(url, options);
  const data = await result.json();
  if (!result.ok) {
    const error = new Error(data.error || "The request failed.");
    error.status = result.status;
    throw error;
  }
  return data;
}

const dateText = (value) => value.replace("T", " ").replace(/\.000000Z$/, "Z");
const number = (value) => value.toLocaleString();
const projectBoxes = () => document.querySelectorAll("input[name=project]");

function feedback(message = "", error = false, id = "feedback") {
  const target = byId(id);
  target.textContent = message;
  target.hidden = !message;
  target.classList.toggle("error", error);
}

function timeMode() {
  const mode = byId("mode").value;
  const fixed = mode === "fixed";
  const live = mode === "live";
  byId("fixed-fields").hidden = !fixed;
  byId("relative-fields").hidden = mode !== "relative";
  byId("live-fields").hidden = !live;
  byId("live-note").hidden = !live;
  byId("archive-sources").hidden = live;
  byId("archive-records").hidden = live;
  byId("start").required = fixed;
  byId("end").required = fixed;
  byId("hours").required = mode === "relative";
  byId("hours").disabled = mode !== "relative";
  byId("minutes").required = live;
  byId("minutes").disabled = !live;
  byId("run-caption").textContent = live ? "Start stream" : "Run query";
  byId("collectors").placeholder = live ? "rrc00, rrc25" : "route-views2, rrc00";
  byId("collector-hint").textContent = collectorCap
    ? `Enter 1–${collectorCap} explicit ${live ? "RIS Live " : ""}collector names for this host.`
    : live ? "Leave blank to use all RIS Live collectors." : "Leave blank to use all selected sources.";
}

function fillForm(settings, saved = null) {
  const values = { ...defaults, ...settings };
  for (const key of inputs) {
    byId(key).value = typeof values[key] === "string" && ["start", "end"].includes(key)
      ? values[key].replace(/Z$/, "") : values[key];
  }
  for (const box of projectBoxes()) {
    box.checked = (values.mode === "live" ? defaults.projects : values.projects).includes(box.value);
  }
  document.querySelector(".advanced").open = Boolean(collectorCap || values.transit || values.collectors || values.peers || values.max_rows !== defaults.max_rows);
  timeMode();
  setFavorite(saved);
  feedback();
}

function setFavorite(saved) {
  favorite = saved;
  byId("editing").textContent = saved ? `Editing ${saved.name}` : "";
  byId("save").textContent = saved ? "Update favorite" : "Save favorite";
  byId("save-copy").hidden = !saved;
  byId("delete-favorite").hidden = !saved;
  markLibrarySelection();
}

function readForm() {
  const values = Object.fromEntries(inputs.map((key) => [key, byId(key).value]));
  values.projects = values.mode === "live" ? ["ris-live"]
    : [...projectBoxes()].filter((box) => box.checked).map((box) => box.value);
  return values;
}

function markLibrarySelection() {
  for (const button of byId("favorites").querySelectorAll("button")) {
    button.setAttribute("aria-current", String(button.dataset.id === String(favorite?.id)));
  }
  for (const button of byId("history").querySelectorAll("button")) {
    button.setAttribute("aria-current", String(button.dataset.id === view.id));
  }
}

function libraryItem(id, title, summary, onClick) {
  const button = document.createElement("button");
  button.type = "button";
  button.dataset.id = id;
  const label = document.createElement("strong");
  label.textContent = title;
  const small = document.createElement("small");
  small.textContent = summary;
  button.append(label, small);
  button.addEventListener("click", onClick);
  return button;
}

async function refreshLibrary() {
  try {
    const data = await api("/api/library");
    const favorites = byId("favorites");
    const history = byId("history");
    favorites.replaceChildren(...data.favorites.map((item) => {
      const timing = { relative: `Last ${item.query.hours} h`, fixed: "Fixed UTC window",
        live: `RIS Live · ${item.query.minutes} min` }[item.query.mode];
      return libraryItem(item.id, item.name, timing, () => fillForm(item.query, item));
    }));
    history.replaceChildren(...data.runs.map((item) =>
      libraryItem(item.id, item.label, `${dateText(item.created)} · ${statuses[item.status]}`, () => {
        fillForm(item.query);
        showRun(item.id);
      })
    ));
    for (const [element, message] of [[favorites, "No saved favorites."], [history, "No queries run yet."]]) {
      if (!element.children.length) {
        const paragraph = document.createElement("p");
        paragraph.textContent = message;
        element.append(paragraph);
      }
    }
    markLibrarySelection();
  } catch (error) {
    feedback(error.message, true);
  }
}

function openFavorite(action) {
  if (!byId("query").reportValidity()) return;
  favoriteAction = action;
  byId("favorite-name").value = action === "update" ? favorite.name : "";
  byId("favorite-title").textContent = action === "update" ? "Update favorite" : "Save favorite";
  byId("confirm-favorite").textContent = byId("favorite-title").textContent;
  feedback("", false, "favorite-error");
  byId("favorite-dialog").showModal();
}

byId("favorite-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const updating = favoriteAction === "update";
  const url = updating ? `/api/favorites/${favorite.id}` : "/api/favorites";
  byId("confirm-favorite").disabled = true;
  try {
    const saved = await api(url, updating ? "PUT" : "POST",
      { name: byId("favorite-name").value, query: readForm() });
    byId("favorite-dialog").close();
    fillForm(saved.query, saved);
    feedback(`Saved “${saved.name}”.`);
    await refreshLibrary();
  } catch (error) {
    feedback(error.message, true, "favorite-error");
  } finally {
    byId("confirm-favorite").disabled = false;
  }
});

byId("save").addEventListener("click", () => openFavorite(favorite ? "update" : "new"));
byId("save-copy").addEventListener("click", () => openFavorite("new"));
byId("dismiss-favorite").addEventListener("click", () => byId("favorite-dialog").close());
byId("delete-favorite").addEventListener("click", async () => {
  if (!favorite || !window.confirm(`Delete the favorite “${favorite.name}”?`)) return;
  try {
    await api(`/api/favorites/${favorite.id}`, "DELETE");
    setFavorite(null);
    feedback("Favorite deleted.");
    await refreshLibrary();
  } catch (error) {
    feedback(error.message, true);
  }
});

byId("new-query").addEventListener("click", () => {
  fillForm(defaults);
  byId("prefixes").focus();
});
byId("mode").addEventListener("change", timeMode);
byId("example").addEventListener("click", () => {
  fillForm({
    prefixes: "1.0.0.0/24", mode: "fixed", records: "ribs",
    start: "2015-10-20T02:00:00Z", end: "2015-10-20T02:00:02Z",
    projects: ["routeviews"], collectors: "route-views.sfmix",
  });
  feedback("Example loaded. Select Run query to fetch observations.");
});

byId("query").addEventListener("submit", async (event) => {
  event.preventDefault();
  feedback();
  byId("run").disabled = true;
  try {
    const { id } = await api("/api/runs", "POST", { query: readForm(), label: favorite?.name || "" });
    await showRun(id);
    await refreshLibrary();
  } catch (error) {
    feedback(error.message, true);
    byId("run").disabled = false;
  }
});

async function showRun(id) {
  view = { id, bucket: null, offset: 0, request: 0, sort: "time", direction: "desc", filters: {} };
  byId("evidence-filters").reset();
  feedback("", false, "filter-feedback");
  byId("result-body").hidden = true;
  byId("result-actions").hidden = true;
  byId("empty-results").hidden = false;
  byId("empty-results").querySelector("p").textContent = "Loading run…";
  latestRun = null;
  markLibrarySelection();
  await loadResults();
}

async function loadResults(previousFilters) {
  window.clearTimeout(polling);
  if (!view.id) return;
  const snapshot = view;
  const serial = ++view.request;
  const params = new URLSearchParams({ ...view.filters, offset: view.offset,
    sort: view.sort, direction: view.direction });
  if (view.bucket !== null) params.set("bucket", view.bucket);
  try {
    const data = await api(`/api/runs/${view.id}?${params}`);
    if (snapshot !== view || serial !== view.request) return;
    const wasRunning = latestRun?.status === "running";
    latestRun = data.run;
    renderResults(data);
    if (latestRun.status === "running") {
      polling = window.setTimeout(loadResults, 2500);
    } else if (wasRunning) {
      await refreshLibrary();
    }
  } catch (error) {
    if (snapshot !== view || serial !== view.request) return;
    feedback(error.message, true, latestRun ? "filter-feedback" : "feedback");
    byId("run").disabled = latestRun?.status === "running";
    if (previousFilters && error.status === 400) {
      view.filters = previousFilters;
      polling = window.setTimeout(loadResults, 300);
      return;
    }
    if (!latestRun) byId("empty-results").querySelector("p").textContent = "Could not load this run.";
    if (latestRun?.status === "running") polling = window.setTimeout(loadResults, 3000);
  }
}

function renderResults(data) {
  const { run, totals, bins, rows, count } = data;
  const active = run.status === "running";
  byId("run").disabled = active;
  byId("empty-results").hidden = true;
  byId("result-body").hidden = false;
  byId("result-actions").hidden = false;
  byId("cancel").hidden = !active;
  byId("cancel").textContent = run.query.mode === "live" ? "Stop stream" : "Cancel run";
  if (!active) byId("cancel").disabled = false;
  byId("export").hidden = active;
  byId("export").href = `/api/runs/${run.id}/results.csv`;
  byId("export-prefixes").hidden = active;
  byId("export-prefixes").href = `/api/runs/${run.id}/prefixes.csv`;
  byId("path-note").hidden = !run.query.transit;
  byId("run-label").textContent = run.label;
  byId("run-status").textContent = active && run.query.mode === "live" ? "Streaming" : statuses[run.status];
  byId("run-status").dataset.status = run.status;
  const start = dateText(run.query.start);
  const end = dateText(run.query.end);
  byId("window").textContent = run.query.mode === "live"
    ? `RIS Live · ${start} → ${end} (scheduled)` : `${start} → ${end}`;
  byId("axis-start").textContent = start;
  byId("axis-end").textContent = end;
  byId("command-label").textContent = run.query.mode === "live" ? "RIS Live command" : "BGPReader command";
  byId("command").textContent = run.command;
  const diagnostics = byId("diagnostics");
  if (byId("message").textContent !== run.message) diagnostics.open = run.status !== "completed";
  diagnostics.hidden = !run.message;
  byId("message").textContent = run.message;
  for (const [kind, count] of Object.entries(totals)) byId(`count-${kind}`).textContent = number(count);
  for (const button of document.querySelectorAll("[data-sort]")) {
    const selected = button.dataset.sort === view.sort;
    const header = button.closest("th");
    if (selected) header.setAttribute("aria-sort", view.direction === "asc" ? "ascending" : "descending");
    else header.removeAttribute("aria-sort");
    button.querySelector("span").textContent = selected ? (view.direction === "asc" ? " ↑" : " ↓") : " ↕";
  }
  renderChart(bins);
  renderTable(rows, count, active);
}

function filterBucket(index) {
  view.bucket = view.bucket === index ? null : index;
  view.offset = 0;
  loadResults();
}

function renderChart(bins) {
  const chart = byId("chart");
  const peak = Math.max(1, ...bins.map(({ A, W, R }) => A + W + R));
  const focus = document.activeElement?.dataset.bucket;
  chart.style.gridTemplateColumns = `repeat(${bins.length}, minmax(0, 1fr))`;
  chart.replaceChildren(...bins.map((bin, index) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "bucket";
    button.dataset.bucket = index;
    button.setAttribute("aria-pressed", String(view.bucket === index));
    button.title = `${dateText(bin.start)} to before ${dateText(bin.end)} · ${bin.A} announcements, ${bin.W} withdrawals, ${bin.R} RIB entries`;
    button.setAttribute("aria-label", button.title);
    button.addEventListener("click", () => filterBucket(index));
    for (const kind of Object.keys(kinds)) {
      if (!bin[kind]) continue;
      const segment = document.createElement("span");
      segment.className = `segment ${kind}`;
      segment.style.height = `${bin[kind] * 100 / peak}%`;
      button.append(segment);
    }
    return button;
  }));
  if (focus !== undefined && chart.children[Number(focus)]) chart.children[Number(focus)].focus({ preventScroll: true });
  const selected = view.bucket === null ? null : bins[view.bucket];
  byId("clear-bucket").hidden = !selected;
  byId("bucket-label").textContent = selected ? `${dateText(selected.start)} to before ${dateText(selected.end)}` : "";
}

function renderTable(rows, count, active) {
  const body = byId("observations");
  body.replaceChildren(...rows.map((row) => {
    const tr = document.createElement("tr");
    const fields = [dateText(row.utc), kinds[row.kind], row.prefix, row.origin, row.collector, row.peer_asn, row.as_path];
    for (const value of fields) tr.insertCell().textContent = value || "—";
    const communities = tr.insertCell();
    communities.className = "community-cell";
    const notes = row.community_notes;
    if (notes.length) {
      const codes = document.createElement("span");
      codes.textContent = notes.slice(0, 3).map((note) => note.code).join(" ");
      if (notes.length > 3) codes.textContent += ` +${notes.length - 3}`;
      const remark = document.createElement("small");
      const known = notes.find((note) => note.category !== "Unknown");
      remark.textContent = known ? `${known.code} · ${known.remark}` : "Meaning undocumented";
      communities.append(codes, remark);
    } else {
      communities.textContent = "—";
    }
    const details = document.createElement("button");
    details.type = "button";
    details.className = "button quiet compact";
    details.textContent = "Details";
    details.addEventListener("click", () => showObservation(row));
    tr.insertCell().append(details);
    return tr;
  }));
  if (!rows.length) {
    const cell = body.insertRow().insertCell();
    cell.colSpan = 9;
    cell.className = "empty-cell";
    cell.textContent = active ? "Waiting for matching observations…" : "No observations match this view.";
  }
  byId("page-info").textContent = rows.length
    ? `${number(view.offset + 1)}–${number(view.offset + rows.length)} of ${number(count)} observations`
    : "0 observations";
  byId("previous").disabled = view.offset === 0;
  byId("next").disabled = view.offset + 50 >= count;
}

function showObservation(row) {
  const labels = {
    utc: "Time (UTC)", kind: "Observation", project: "Project", collector: "Collector",
    router_name: "Router name", router_ip: "Router IP", peer_asn: "Peer ASN",
    peer_ip: "Peer IP", prefix: "Prefix", next_hop: "Next hop", as_path: "AS path",
    origin: "Origin", communities: "Communities",
  };
  const fields = byId("observation-fields");
  fields.replaceChildren();
  for (const [field, label] of Object.entries(labels)) {
    const title = document.createElement("dt");
    const value = document.createElement("dd");
    title.textContent = label;
    value.textContent = field === "kind" ? kinds[row.kind] : row[field] || "—";
    fields.append(title, value);
  }
  const notes = byId("community-notes");
  notes.replaceChildren();
  byId("community-details").hidden = !row.community_notes.length;
  for (const { code, category, remark, source } of row.community_notes) {
    const item = document.createElement("li");
    const label = document.createElement("strong");
    label.textContent = `${code} · ${category}`;
    item.append(label, document.createTextNode(` ${remark}`));
    if (source) {
      const link = document.createElement("a");
      link.href = source;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = "Source";
      item.append(" ", link);
    }
    notes.append(item);
  }
  byId("observation-dialog").showModal();
}

byId("evidence-filters").addEventListener("submit", (event) => {
  event.preventDefault();
  feedback("", false, "filter-feedback");
  const previousFilters = view.filters;
  view.filters = Object.fromEntries(Object.entries(filterInputs)
    .map(([name, id]) => [name, byId(id).value]).filter(([, value]) => Boolean(value)));
  view.offset = 0;
  loadResults(previousFilters);
});
byId("reset-filters").addEventListener("click", () => {
  byId("evidence-filters").reset();
  feedback("", false, "filter-feedback");
  view.filters = {};
  view.bucket = null;
  view.offset = 0;
  loadResults();
});
for (const button of document.querySelectorAll("[data-sort]")) {
  button.addEventListener("click", () => {
    const sort = button.dataset.sort;
    view.direction = view.sort === sort && view.direction === "asc" ? "desc" : "asc";
    view.sort = sort;
    view.offset = 0;
    loadResults();
  });
}
byId("clear-bucket").addEventListener("click", () => filterBucket(view.bucket));
byId("previous").addEventListener("click", () => { view.offset -= 50; loadResults(); });
byId("next").addEventListener("click", () => { view.offset += 50; loadResults(); });
byId("copy-command").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(latestRun.command);
    byId("copy-command").textContent = "Copied";
    window.setTimeout(() => { byId("copy-command").textContent = "Copy command"; }, 1500);
  } catch {
    document.querySelector("details.command").open = true;
  }
});
byId("cancel").addEventListener("click", async () => {
  if (!latestRun) return;
  byId("cancel").disabled = true;
  try {
    await api(`/api/runs/${latestRun.id}/cancel`, "POST");
    await loadResults();
  } catch (error) {
    feedback(error.message, true);
    byId("cancel").disabled = false;
  }
});

timeMode();
refreshLibrary();
