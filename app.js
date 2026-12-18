"use strict";
const $ = (id) => document.getElementById(id);
const paths = {
  inbox: "M3 14l3-10h12l3 10v6H3z M3 14h5l2 3h4l2-3h5",
  clock: "M12 3a9 9 0 1 1-9 9 M12 7v5l3 2 M3 4v5h5 M3 9a10 10 0 0 1 9-6",
  flag: "M5 21V4c5-4 10 4 15 0v10c-5 4-10-4-15 0",
  eye: "M2 12Q12-4 22 12Q12 28 2 12 M15 12a3 3 0 1 1-6 0a3 3 0 1 1 6 0",
  bolt: "M14 2 4 14h7l-1 8 10-12h-7z",
  check: "m5 12 4 4L20 5",
  mute: "M4 4l16 16M6 17H3l3-4V9M8 5a6 6 0 0 1 10 4v4l3 4M10 20q2 2 4 0",
  moon: "M20 15A9 9 0 1 1 9 4a8 8 0 0 0 11 11z",
  help: "M21 12a9 9 0 1 1-18 0a9 9 0 1 1 18 0M9 9a3 3 0 1 1 5 2l-2 2v1 M12 17h.01",
  lock: "M5 10h14v11H5zM8 10V7a4 4 0 1 1 8 0v3 M12 14v3",
  menu: "M3 6h18M3 12h18M3 18h18",
  undo: "M4 11h10a6 6 0 0 1 6 6v2 M9 6l-5 5 5 5",
  download: "M12 3v12M7 10l5 5 5-5 M4 16v4h16v-4",
  stack: "M2 7l10-5 10 5-10 5zM2 12l10 5 10-5 M2 17l10 5 10-5",
  edit: "m4 16-1 5 5-1L21 7l-4-4z M14 6l4 4",
  search: "M17 10a7 7 0 1 1-14 0a7 7 0 1 1 14 0m-2 5 6 6",
  user: "M15 21v-2a6 5 0 0 0-12 0v2M13 7a4 4 0 1 1-8 0a4 4 0 1 1 8 0 M19 8v6m-3-3h6",
  shield: "M12 2 4 5v6q0 7 8 11 8-4 8-11V5z M12 7v5m0 4h.01",
  mail: "M3 5h18v14H3z M3 6l9 7 9-7",
  ticket: "M2 5h20v5a2 2 0 0 0 0 4v5H2v-5a2 2 0 0 0 0-4z M15 5v3m0 3v2m0 3v3",
  copy: "M8 8h12v13H8z M4 16V3h12",
  close: "M5 5l14 14M19 5 5 19",
};
document.querySelectorAll("[data-icon]").forEach((el) => {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(svg.namespaceURI, "path");
  path.setAttribute("d", paths[el.dataset.icon]);
  svg.append(path);
  el.append(svg);
});

const workspace = document.querySelector(".workspace");
const labels = {
  HUMAN: "Escalated",
  REVIEW: "Needs review",
  AUTO: "Auto eligible",
  SKIP: "No reply",
  DONE: "Approved",
};
const codes = {
  AUTO_SEND: "AUTO",
  DRAFT_FOR_REVIEW: "REVIEW",
  ESCALATE_HUMAN: "HUMAN",
  NO_REPLY: "SKIP",
};
const dateText = (stamp) =>
  new Date(stamp).toLocaleString("en-GB", {
    timeZone: "Asia/Kolkata",
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    year: "numeric",
  }) + " IST";
const selected = new Set(),
  opened = new Map();
let cases = [],
  visible = [],
  current,
  assigned = [],
  started,
  replay,
  viewed,
  editing = false;
function node(tag, text, cls) {
  const el = document.createElement(tag);
  if (text) el.textContent = text;
  if (cls) el.className = cls;
  return el;
}
function highlight(el, text, match) {
  const at = match ? text.toLowerCase().indexOf(match.toLowerCase()) : -1;
  if (at < 0) el.textContent = text;
  else
    el.replaceChildren(
      text.slice(0, at),
      node("mark", text.slice(at, at + match.length)),
      text.slice(at + match.length),
    );
}
function group(data) {
  const messages = new Map(data.inbox.map((m) => [m.id, m]));
  const tickets = new Map(
    data.open_tickets_export.tickets.map((t) => [t.ticket, t]),
  );
  const groups = new Map();
  for (const row of data.results) {
    const id = row.case_id;
    if (!groups.has(id)) groups.set(id, []);
    groups.get(id).push({ ...row, mail: messages.get(row.id) });
  }
  return [...groups].map(([id, rows]) => {
    const top = [...rows].sort((a, b) =>
      a.priority.localeCompare(b.priority),
    )[0];
    const draft = rows.at(-1).draft_reply || "";
    const code = codes[top.route];
    return {
      id,
      rows,
      top,
      ticket: tickets.get(id),
      age: Date.parse(rows[0].received),
      text: JSON.stringify(rows).toLowerCase(),
      spent: 0,
      initial: code,
      state: {
        draft,
        code,
        team: "Unassigned",
        urgent: false,
        edited: false,
        changed: false,
        time: null,
      },
    };
  });
}
function priority(c) {
  return c.state.urgent ? "P0" : c.top.priority;
}
function metrics() {
  const done = cases.filter((c) => c.state.time !== null);
  $("rate").textContent = done.length
    ? Math.round(
        (100 * done.filter((c) => c.state.changed || c.state.edited).length) /
          done.length,
      ) + "%"
    : "—";
  $("duration").textContent = done.length
    ? Math.round(
        done.reduce((s, c) => s + c.state.time, 0) / done.length / 1000,
      ) + "s"
    : "—";
  $("missed").textContent = cases.filter((c) => c.state.urgent).length;
  $("progress").textContent = done.length + " / " + cases.length;
  $("total").textContent = cases.length;
  document.querySelectorAll("[data-view]").forEach((b) => {
    b.querySelector("span").textContent = cases.filter(
      (c) => c.state.code === b.dataset.view,
    ).length;
    b.classList.toggle("chosen", $("route").value === b.dataset.view);
  });
  $("inbox").classList.toggle("chosen", !$("route").value);
  synced();
}
function tick() {
  if (!current) return;
  const minutes = current.state.urgent ? 15 : current.top.sla_minutes;
  const delta =
    current.age + minutes * 60000 - (replay + performance.now() - started);
  const seconds = Math.ceil(Math.abs(delta) / 1000);
  $("timer").classList.toggle(
    "late",
    !!minutes && delta < 0 && current.state.code !== "DONE",
  );
  $("timer").textContent =
    current.state.code === "DONE"
      ? "Reviewed"
      : !minutes
        ? "No response due"
        : "SLA · " +
          Math.floor(seconds / 60) +
          "m " +
          (seconds % 60) +
          "s " +
          (delta < 0 ? "overdue" : "left");
}
function account() {
  if (current && !document.hidden) current.spent += performance.now() - viewed;
  viewed = performance.now();
}
function selection() {
  $("all").checked = !!visible.length && visible.every((c) => selected.has(c));
  $("all").indeterminate = selected.size > 0 && !$("all").checked;
  $("selected").textContent = selected.size + " selected";
  $("bulk").hidden = !selected.size;
}
function queue() {
  const list = $("list");
  const previousScroll = list.scrollTop;
  list.replaceChildren();
  $("count").textContent = visible.length + " / " + cases.length;
  for (const c of visible) {
    const row = node("div", null, "row" + (current === c ? " active" : ""));
    const check = node("input");
    check.type = "checkbox";
    check.checked = selected.has(c);
    check.setAttribute("aria-label", "Select " + c.id);
    check.onchange = () => {
      check.checked ? selected.add(c) : selected.delete(c);
      selection();
    };
    const b = node("button");
    b.setAttribute("aria-current", String(current === c));
    const meta = node("span", null, "line");
    meta.append(
      node(
        "span",
        priority(c) + " · " + labels[c.state.code],
        "badge " + priority(c) + " " + c.state.code,
      ),
      node("small", dateText(c.age).split(", ").at(-1)),
    );
    b.append(
      meta,
      node("strong", c.rows[0].mail.subject),
      node(
        "small",
        c.id +
          " · " +
          c.rows.length +
          (c.rows.length === 1 ? " email" : " emails") +
          (c.state.team === "Unassigned" ? "" : " · " + c.state.team),
      ),
    );
    b.onclick = () => {
      account();
      current = c;
      sessionStorage.setItem("case", c.id);
      draw();
      $("review").focus({ preventScroll: true });
      $("review").scrollTop = 0;
      if (innerWidth < 900) $("review").scrollIntoView();
    };
    row.append(check, b);
    list.append(row);
  }
  if (!visible.length) {
    const empty = node("div", "No cases match these filters.", "empty");
    const reset = node("button", "Clear filters");
    reset.onclick = () => {
      for (const key of filters) $(key).value = "";
      filter();
    };
    empty.append(reset);
    list.append(empty);
  }
  selection();
  list.scrollTop = previousScroll;
}
function review() {
  $("review").hidden = !current;
  if (!current) return;
  const { top, rows, ticket, state, id } = current;
  const skip = current.initial === "SKIP";
  $("changes").textContent = historyFor(current).length || "";
  $("editTools").hidden = true;
  $("case").textContent =
    id +
    " · " +
    priority(current) +
    " · " +
    rows.length +
    (rows.length === 1 ? " email" : " emails");
  $("review").dataset.priority = priority(current);
  $("subject").textContent = rows[0].mail.subject;
  $("state").textContent = labels[state.code] + " · " + state.team;
  highlight(
    $("reason"),
    (state.changed ? "Manual escalation · " : "") +
      top.reason +
      (rows.some((r) => r.secure_handling)
        ? " · Secure handling required"
        : ""),
    top.matched_phrase,
  );
  $("history").replaceChildren();
  rows.forEach((r, i) => {
    const d = node("details"),
      m = r.mail;
    d.open = opened.get(m.id) ?? (i === rows.length - 1 || r.priority === "P0");
    d.ontoggle = () => opened.set(m.id, d.open);
    const summary = node(
      "summary",
      m.id + " · " + dateText(r.received) + " · " + m.sender,
    );
    const body = node("p"),
      subject = node("strong");
    highlight(subject, m.subject, top.matched_phrase);
    highlight(body, m.body, top.matched_phrase);
    d.append(summary);
    if (rows.length > 1) d.append(subject);
    d.append(body);
    $("history").append(d);
  });
  $("ticket").replaceChildren();
  const fields = ticket
    ? {
        Ticket: ticket.ticket,
        Product: ticket.product,
        Status: ticket.status.replaceAll("_", " "),
        Visit: ticket.visit_date || "Not set",
        Slot: ticket.slot || "Not set",
      }
    : { Match: "No matching ticket" };
  for (const [key, value] of Object.entries(fields)) {
    const field = node("div");
    field.append(node("dt", key), node("dd", value));
    $("ticket").append(field);
  }
  $("draft").value = state.draft;
  $("ticket").classList.toggle("unmatched", !ticket);
  $("draft").placeholder = skip
    ? "No reply needed"
    : "No automatic reply. Edit to prepare a staff response.";
  $("validation").textContent = state.edited
    ? "Edited · human review only"
    : rows.at(-1).validator_result === "PASS"
      ? "Template checked"
      : "Staff review";
  $("approve").disabled =
    skip || !state.draft.trim() || ["HUMAN", "DONE"].includes(state.code);
  $("edit").disabled = skip;
  $("copy").disabled = !state.draft;
  $("escalate").disabled = state.code === "HUMAN";
  $("urgent").checked = state.urgent;
  $("urgent").disabled = top.priority === "P0" || state.urgent;
  $("draft").readOnly = true;
  editing = false;
  tick();
}
function draw() {
  queue();
  review();
  metrics();
}
const filters = ["search", "route", "priority"];
function filter() {
  account();
  if (!saved) return;
  const params = new URLSearchParams();
  for (const key of filters) if ($(key).value) params.set(key, $(key).value);
  history.replaceState(
    null,
    "",
    location.pathname + (params.size ? "?" + params : ""),
  );
  visible = cases
    .filter(
      (c) =>
        (!$("route").value || $("route").value === c.state.code) &&
        (!$("priority").value || priority(c) === $("priority").value) &&
        c.text.includes($("search").value.trim().toLowerCase()),
    )
    .sort((a, b) => priority(a).localeCompare(priority(b)) || a.age - b.age);
  for (const c of selected) if (!visible.includes(c)) selected.delete(c);
  if (!visible.includes(current)) current = visible[0];
  if (current) sessionStorage.setItem("case", current.id);
  draw();
}
let saved,
  saveError = false,
  chain = Promise.resolve(),
  timer,
  syncing = 0,
  conflict = false;
const pending = new Map();
const actionNames = {
  approve: "Approved",
  edit: "Edited draft",
  assign: "Assigned",
  escalate: "Escalated",
  urgent: "Flagged urgent",
  undo: "Undid action",
};
let messageTimer;
function notify(text, error = false) {
  clearTimeout(messageTimer);
  const el = $("notice");
  el.classList.toggle("problem", error);
  el.hidden = false;
  el.textContent = text;
  if (!error) messageTimer = setTimeout(() => (el.hidden = true), 3300);
}
function synced() {
  $("sync").textContent = conflict
    ? "Reload needed"
    : syncing
      ? "Saving…"
      : pending.size
        ? "Unsaved draft"
        : saveError
          ? "Save failed"
          : "All saved";
  $("sync").classList.toggle(
    "warning",
    !!(conflict || pending.size || syncing || saveError),
  );
  $("undo").disabled = !saved?.canUndo || !!syncing || conflict;
}
function restore(data) {
  saved = data;
  for (const c of cases) {
    c.state = { ...data.states[c.id] };
    if (pending.has(c.id)) {
      c.state.draft = pending.get(c.id);
      c.state.edited = true;
      c.state.time = null;
      if (c.state.code !== "HUMAN") c.state.code = "REVIEW";
    }
  }
}
function post(action, targets, extra = {}) {
  account();
  const ids = targets.map((c) => c.id);
  const ms = Math.min(86400000, Math.round(targets[0]?.spent || 0));
  syncing++;
  synced();
  chain = chain
    .then(async () => {
      if (conflict) return;
      if (action !== "edit" && ids.some((id) => pending.has(id))) return;
      if (action === "edit" && saved.states[ids[0]].draft === extra.draft) {
        if (pending.get(ids[0]) === extra.draft) pending.delete(ids[0]);
        restore(saved);
        if (current?.id === ids[0] && !pending.has(current.id)) {
          $("validation").textContent = "No changes";
          if (!pending.size) $("notice").hidden = true;
          if (editing) {
            review();
            $("edit").click();
          }
        }
        return;
      }
      const response = await fetch("./reviews", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Kelvin-Review": "1" },
        body: JSON.stringify({
          version: saved.version,
          action,
          cases: ids,
          ms,
          ...extra,
        }),
      });
      if (!response.ok) {
        if ([403, 409].includes(response.status)) conflict = true;
        const failure = await response.json().catch(() => ({}));
        throw Error(
          failure.error || "Save failed. Check your connection and retry.",
        );
      }
      const data = await response.json();
      if (action === "edit" && pending.get(ids[0]) === extra.draft)
        pending.delete(ids[0]);
      saveError = false;
      restore(data);
      if (action === "edit" && editing && current?.id === ids[0]) {
        metrics();
        queue();
        $("changes").textContent = historyFor(current).length || "";
        $("validation").textContent = pending.has(current.id)
          ? "Editing…"
          : "Draft saved";
        $("notice").hidden = true;
      } else {
        selected.clear();
        filter();
        if (action !== "edit")
          notify(actionNames[action] + " · Saved to activity log");
      }
    })
    .catch((err) => {
      saveError = true;
      notify(err.message || "Could not save. Retry.", true);
      if (conflict) {
        const refresh = node("button", "Reload");
        refresh.onclick = () => location.reload();
        $("notice").append(" ", refresh);
      }
      if (current) $("urgent").checked = current.state.urgent;
    })
    .finally(() => {
      syncing--;
      synced();
    });
  return chain;
}
function flush() {
  clearTimeout(timer);
  for (const c of cases)
    if (pending.has(c.id)) post("edit", [c], { draft: pending.get(c.id) });
  return chain;
}
function act(action, targets, extra) {
  flush();
  return post(action, targets, extra);
}
function assign(targets) {
  assigned = targets;
  $("assignment").returnValue = "";
  $("assignment").showModal();
}
$("assignment").onclose = () => {
  if ($("assignment").returnValue === "save")
    act("assign", assigned, { team: $("team").value });
};
$("assign").onclick = () => assign([current]);
$("bulkAssign").onclick = () => assign([...selected]);
$("bulkX").onclick = () => act("escalate", [...selected]);
$("escalate").onclick = () => act("escalate", [current]);
$("urgent").onchange = () => act("urgent", [current]);
$("approve").onclick = () => act("approve", [current]);
$("edit").onclick = () => {
  editing = true;
  $("editTools").hidden = false;
  $("draft").readOnly = false;
  $("draft").focus();
};
$("save").onclick = async () => {
  const item = current;
  await flush();
  if (!conflict && !pending.has(item.id) && item === current) {
    review();
    notify("Draft saved");
  }
};
$("draft").oninput = () => {
  const s = current.state;
  s.draft = $("draft").value;
  pending.set(current.id, s.draft);
  s.edited = true;
  s.time = null;
  if (s.code !== "HUMAN") s.code = "REVIEW";
  $("state").textContent = labels[s.code] + " · " + s.team;
  $("validation").textContent = "Editing…";
  $("approve").disabled = !s.draft.trim() || s.code === "HUMAN";
  $("copy").disabled = !s.draft;
  clearTimeout(timer);
  timer = setTimeout(flush, 750);
  queue();
  metrics();
  synced();
};
$("undo").onclick = () => act("undo", []);
window.addEventListener("beforeunload", (event) => {
  if (syncing || pending.size) {
    event.preventDefault();
    event.returnValue = true;
  }
});
document.addEventListener("visibilitychange", () => {
  viewed = performance.now();
  if (document.hidden) flush();
});
function historyFor(item) {
  return saved.audit.filter((e) => !item || e.cases.includes(item.id));
}
function openLog(item) {
  if (!saved) return;
  const entries = historyFor(item).reverse();
  $("logTitle").textContent = item
    ? "Case history · " + item.id
    : "Activity log";
  $("logInfo").textContent =
    "This browser · " + entries.length + " saved actions · India time";
  $("events").replaceChildren();
  if (!entries.length)
    $("events").append(node("li", "Saved review actions will appear here."));
  for (const event of entries) {
    const li = node("li");
    li.append(
      node("small", "#" + event.revision + " · " + dateText(event.at)),
      node(
        "strong",
        actionNames[event.action] +
          (event.team ? " to " + event.team : "") +
          (event.target ? " #" + event.target : ""),
      ),
      node("p", event.cases.join(", ")),
    );
    if (event.action === "edit") {
      const details = node("details");
      details.append(
        node("summary", "View saved draft"),
        node("p", event.draft || "Empty draft"),
      );
      li.append(details);
    }
    $("events").append(li);
  }
  $("audit").showModal();
}
$("caseAudit").onclick = () => openLog(current);
$("showAudit").onclick = () => openLog();
$("about").onclick = () => $("guide").showModal();
document
  .querySelectorAll(".close")
  .forEach((b) => (b.onclick = () => b.closest("dialog").close()));
$("menu").onclick = () =>
  $("menu").setAttribute(
    "aria-expanded",
    document.body.classList.toggle("menuOpen"),
  );
$("sidebar").addEventListener("click", (e) => {
  if (e.target.closest("button")) {
    document.body.classList.remove("menuOpen");
    $("menu").setAttribute("aria-expanded", "false");
  }
});
$("inbox").onclick = () => {
  for (const id of filters) $(id).value = "";
  filter();
};
document.querySelectorAll("[data-view]").forEach(
  (b) =>
    (b.onclick = () => {
      $("route").value = b.dataset.view;
      filter();
    }),
);
$("copy").onclick = async () => {
  try {
    await navigator.clipboard.writeText($("draft").value);
    notify("Draft copied.");
  } catch {
    $("draft").select();
    notify("Copy the selected draft manually.");
  }
};
$("all").onchange = () => {
  selected.clear();
  if ($("all").checked) visible.forEach((c) => selected.add(c));
  queue();
};
$("back").onclick = () => document.querySelector(".active button")?.focus();
$("theme").onclick = () =>
  setTheme(!document.documentElement.classList.contains("dark"));
function setTheme(dark) {
  document.documentElement.classList.toggle("dark", dark);
  $("theme").setAttribute("aria-pressed", String(dark));
  localStorage.setItem("theme", dark ? "dark" : "light");
}
setTheme(
  localStorage.getItem("theme")
    ? localStorage.getItem("theme") === "dark"
    : matchMedia("(prefers-color-scheme:dark)").matches,
);
document.addEventListener("keydown", (e) => {
  if (
    !$("keys").checked ||
    !current ||
    e.repeat ||
    e.ctrlKey ||
    e.metaKey ||
    e.altKey ||
    document.querySelector("dialog[open]") ||
    e.target.matches("input,textarea,select")
  )
    return;
  const action = { a: "approve", e: "edit", x: "escalate" }[
    e.key.toLowerCase()
  ];
  if (action) {
    e.preventDefault();
    $(action).click();
  }
});
document.querySelector("form").onsubmit = (e) => e.preventDefault();
for (const key of filters) {
  $(key).value = new URLSearchParams(location.search).get(key) || "";
  $(key).oninput = filter;
}
async function load() {
  $("loading").hidden = false;
  $("error").hidden = true;
  try {
    const [response, journal] = await Promise.all([
      fetch("./snapshot.json"),
      fetch("./reviews"),
    ]);
    if (!response.ok || !journal.ok) throw Error();
    const data = await response.json();
    cases = group(data);
    restore(await journal.json());
    current = cases.find((c) => c.id === sessionStorage.getItem("case"));
    replay = Math.max(
      ...cases.flatMap((c) => c.rows.map((r) => Date.parse(r.received))),
    );
    started = viewed = performance.now();
    $("snapshot").textContent = dateText(
      data.open_tickets_export.exported_at,
    ).split(",")[0];
    $("sampleInfo").textContent =
      dateText(data.open_tickets_export.exported_at) +
      " snapshot · " +
      data.results.length +
      " emails";
    workspace.hidden = false;
    filter();
  } catch {
    workspace.hidden = true;
    $("error").hidden = false;
  } finally {
    $("loading").hidden = true;
  }
}
$("retry").onclick = load;
setInterval(tick, 1000);
load();
