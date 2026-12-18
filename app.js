"use strict";
const $ = (id) => document.getElementById(id);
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
  opened = new Map(),
  undo = [];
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
  $("undo").disabled = !undo.length;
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
        "badge " + priority(c),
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
      draw();
      $("review").focus();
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
}
function review() {
  $("review").hidden = !current;
  if (!current) return;
  const { top, rows, ticket, state, id } = current;
  const skip = current.initial === "SKIP";
  $("case").textContent =
    id +
    " · " +
    priority(current) +
    " · " +
    rows.length +
    (rows.length === 1 ? " email" : " emails");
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
  draw();
}
function save(targets) {
  undo.push(targets.map((c) => [c, { ...c.state }]));
  if (undo.length > 50) undo.shift();
}
function act(targets, action, fn) {
  account();
  save(targets);
  for (const c of targets) fn(c.state, c);
  selected.clear();
  $("notice").textContent =
    action + " · " + targets.length + " case(s). Delivery disabled.";
  filter();
}
function escalate(targets, urgent = false) {
  act(targets, "Escalated", (s, c) => {
    s.code = "HUMAN";
    s.urgent ||= urgent;
    s.changed = c.initial !== "HUMAN" || s.urgent;
    s.time = c.spent;
  });
}
function assign(targets) {
  assigned = targets;
  $("assignment").returnValue = "";
  $("assignment").showModal();
}
$("assignment").onclose = () => {
  if ($("assignment").returnValue === "save")
    act(assigned, "Assigned", (s) => (s.team = $("team").value));
};
$("assign").onclick = () => assign([current]);
$("bulkAssign").onclick = () => assign([...selected]);
$("bulkX").onclick = () => escalate([...selected]);
$("escalate").onclick = () => escalate([current]);
$("urgent").onchange = () => escalate([current], true);
$("approve").onclick = () =>
  act([current], "Approved locally", (s, c) => {
    s.code = "DONE";
    s.time = c.spent;
  });
$("edit").onclick = () => {
  $("draft").readOnly = false;
  $("draft").focus();
};
$("draft").oninput = () => {
  if (!editing) save([current]);
  editing = true;
  const s = current.state;
  s.draft = $("draft").value;
  s.edited = true;
  s.time = null;
  if (s.code !== "HUMAN") s.code = "REVIEW";
  $("state").textContent = labels[s.code] + " · " + s.team;
  $("validation").textContent = "Edited · human review only";
  $("approve").disabled = !s.draft.trim() || s.code === "HUMAN";
  $("copy").disabled = !s.draft;
  queue();
  metrics();
};
$("undo").onclick = () => {
  const previous = undo.pop();
  for (const [c, state] of previous) c.state = state;
  current = previous[0][0];
  $("notice").textContent = "Last action undone.";
  filter();
};
$("copy").onclick = async () => {
  try {
    await navigator.clipboard.writeText($("draft").value);
    $("notice").textContent = "Draft copied.";
  } catch {
    $("draft").select();
    $("notice").textContent = "Copy the selected draft manually.";
  }
};
$("all").onchange = () => {
  selected.clear();
  if ($("all").checked) visible.forEach((c) => selected.add(c));
  queue();
};
$("back").onclick = () => document.querySelector(".active button")?.focus();
$("theme").onclick = () =>
  $("theme").setAttribute(
    "aria-pressed",
    document.documentElement.classList.toggle("dark"),
  );
if (matchMedia("(prefers-color-scheme:dark)").matches) $("theme").click();
document.addEventListener("keydown", (e) => {
  if (
    !$("keys").checked ||
    !current ||
    e.repeat ||
    e.ctrlKey ||
    e.metaKey ||
    e.altKey ||
    $("assignment").open ||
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
    const response = await fetch("./snapshot.json");
    if (!response.ok) throw Error();
    const data = await response.json();
    cases = group(data);
    replay = Math.max(
      ...cases.flatMap((c) => c.rows.map((r) => Date.parse(r.received))),
    );
    started = viewed = performance.now();
    $("snapshot").textContent =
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
