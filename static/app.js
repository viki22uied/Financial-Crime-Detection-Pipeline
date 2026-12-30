"use strict";
const $ = (id) => document.getElementById(id);
const NAMES = { new: "New", investigating: "In work", escalated: "Escalated", dismissed: "Dismissed" };
const SOURCES = { bank: "Bank payments", bitcoin: "Bitcoin", online_payments: "Online payments", mobile_money: "Mobile money" };
const RISKS = { CRITICAL: "Critical", HIGH: "High", MEDIUM: "Medium", LOW: "Low" };
const wide = matchMedia("(min-width: 801px)");
const state = { status: "new", source: "", risk: "", q: "", page: 1, open: null };

// All text goes in as text, never as HTML, because account names come from files.
function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter((c) => c !== null && c !== undefined));
  return node;
}
const money = (amount, currency) => amount === null || amount === undefined ? "Not known"
  : `${amount.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: currency === "Bitcoin" ? 6 : 2 })} ${currency || ""}`.trim();
const when = (text) => (text || "").replace(/(\d)T(\d)/, "$1 $2").replace("+00:00", " UTC");
const fact = (text) => text.replace(/^Rule: (.)/, (_, first) => first.toUpperCase());
const parties = (a) => a.sender ? `${a.sender} to ${a.receiver}` : `Transaction ${a.ref}`;

async function api(path, options = {}) {
  const response = await fetch("/api/v1" + path, { ...options, headers: {
    "Content-Type": "application/json", Authorization: `Bearer ${sessionStorage.getItem("token") || ""}` } });
  const body = await response.json().catch(() => ({}));
  if (response.status === 401 && path !== "/auth/login") showLogin();
  if (!response.ok) throw new Error(body.error || "The server did not answer correctly. Try again.");
  return body;
}

function showLogin() {
  sessionStorage.removeItem("token");
  $("work").hidden = true;
  $("login-page").hidden = false;
  $("detail").replaceChildren();
  $("login").username.focus();
}

$("login").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.target, error = form.querySelector(".error");
  error.textContent = "";
  try {
    const body = await api("/auth/login", { method: "POST",
      body: JSON.stringify({ username: form.username.value, password: form.password.value }) });
    sessionStorage.setItem("token", body.token);
    form.reset();
    start();
  } catch (problem) { error.textContent = problem.message; }
});
$("logout").addEventListener("click", showLogin);

function start() {
  $("login-page").hidden = true;
  $("work").hidden = false;
  emptyDetail();
  list();
}

function emptyDetail() {
  state.open = null;
  $("work").classList.remove("reading");
  $("detail").replaceChildren(el("p", { className: "soft", textContent: "Select an alert to see its details." }));
}

// A new filter starts at page 1 and closes the open alert.
function filter(change) {
  Object.assign(state, { page: 1 }, change);
  emptyDetail();
  list();
}

async function list() {
  const query = new URLSearchParams({ status: state.status, source: state.source, risk: state.risk, q: state.q, page: state.page });
  let data;
  try { data = await api(`/alerts?${query}`); } catch (problem) { $("list-error").textContent = problem.message; return; }
  $("list-error").textContent = "";
  $("tabs").replaceChildren(...Object.entries(NAMES).map(([status, name]) => {
    const tab = el("button", { textContent: `${name} (${data.counts.status[status].toLocaleString("en-US")})`,
      onclick: () => filter({ status }) });
    tab.setAttribute("aria-pressed", status === state.status);
    return tab;
  }));
  const select = $("search").source;
  select.replaceChildren(el("option", { value: "", textContent: "All sources" }),
    ...Object.keys(data.counts.source).map((s) => el("option", { value: s, textContent: SOURCES[s] || s })));
  select.value = state.source;
  const all = Object.values(data.levels).reduce((a, b) => a + b, 0);
  $("risks").replaceChildren(...[["", "All", all], ...Object.entries(RISKS).map(([risk, name]) => [risk, name, data.levels[risk] || 0])]
    .filter(([risk, , count]) => count || !risk || risk === state.risk)
    .map(([risk, name, count]) => {
      const button = el("button", { type: "button", className: risk, onclick: () => filter({ risk }) },
        el("b", { textContent: count.toLocaleString("en-US") }), name);
      button.setAttribute("aria-pressed", risk === state.risk);
      return button;
    }));
  $("alerts").replaceChildren(...data.alerts.map((a) => {
    const why = a.reasons.find((r) => !r.startsWith("Payment type")) || a.reasons[0] || "";
    const row = el("button", { className: a.level, onclick: () => open(a.id) },
      el("span", { className: a.sender ? "link" : "link one" }),
      el("span", { className: "who", textContent: a.sender || `Transaction ${a.ref}` }),
      el("span", { className: "right", textContent: money(a.amount, a.currency) }),
      el("span", { className: "who", textContent: a.receiver || "" }),
      el("span", { className: "right soft", textContent: when(a.happened_at) }),
      el("span", { className: "why" }, el("span", { className: "points", textContent: `${RISKS[a.level]} ${Math.floor(a.score * 100)}` }), `, ${fact(why)}`));
    row.dataset.id = a.id;
    row.setAttribute("aria-current", a.id === state.open);
    return el("li", {}, row);
  }));
  if (!data.alerts.length) $("alerts").append(el("li", { className: "soft", textContent: "There are no alerts here." }));
  $("page").textContent = `Page ${data.page} of ${data.pages}`;
  $("back").disabled = data.page <= 1;
  $("next").disabled = data.page >= data.pages;
  if (wide.matches && !state.open && data.alerts.length) open(data.alerts[0].id);
}
$("back").addEventListener("click", () => filter({ page: state.page - 1 }));
$("next").addEventListener("click", () => filter({ page: state.page + 1 }));
$("search").addEventListener("submit", (event) => {
  event.preventDefault();
  filter({ q: event.target.q.value.trim(), source: event.target.source.value });
});
$("search").source.addEventListener("change", () => $("search").requestSubmit());

async function open(id) {
  state.open = id;
  $("work").classList.add("reading");
  for (const row of $("alerts").querySelectorAll("button")) row.setAttribute("aria-current", row.dataset.id === id);
  try {
    const alert = await api(`/alerts/${id}`);
    if (state.open !== id) return;
    show(alert);
    if (!wide.matches) scrollTo(0, 0);
  } catch (problem) { $("detail").replaceChildren(el("p", { className: "error", textContent: problem.message })); }
}

function table(heads, rows) {
  const kind = (i) => ({ Amount: "number", Sender: "account", Receiver: "account", From: "account", To: "account", Payment: "account" })[heads[i]] || "";
  return el("div", { className: "table" }, el("table", {},
    el("thead", {}, el("tr", {}, ...heads.map((h, i) => el("th", { textContent: h, className: kind(i) === "number" ? "number" : "" })))),
    el("tbody", {}, ...rows.map(({ cells, className = "" }) =>
      el("tr", { className }, ...cells.map((c, i) => el("td", { className: kind(i) }, c)))))));
}

function svg(tag, props = {}, ...children) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(props)) node.setAttribute(name, value);
  node.append(...children);
  return node;
}

// Sort the other accounts of an alert: "left" knows the sender, "right" knows the receiver, "both" knows the two.
function neighbours(a) {
  const single = !a.sender || a.sender === a.receiver;
  const from = a.sender || `Transaction ${a.ref}`, to = single ? null : a.receiver;
  const others = new Map();
  let again = 0, back = 0;
  for (const p of [...a.related].reverse()) {
    if (p.sender === from && p.receiver === to) { again++; continue; }
    if (p.sender === to && p.receiver === from) { back++; continue; }
    const paid = p.receiver === from || p.receiver === to;  // the other account paid one of the two
    const name = paid ? p.sender : p.receiver;
    if (name === from || name === to) continue;
    const end = paid ? p.receiver : p.sender;
    const other = others.get(name) || { name, links: new Map(), payments: [] };
    other.links.set(`${end}|${paid}`, { end, paid });
    other.payments.push({ ...p, paid });
    others.set(name, other);
  }
  const sides = { left: [], right: [], both: [] };
  for (const other of others.values()) {
    const links = [...other.links.values()];
    const right = single ? !links[0].paid : links[0].end === to;
    sides[!single && new Set(links.map((l) => l.end)).size > 1 ? "both" : right ? "right" : "left"].push(other);
  }
  return { from, to, again, back, sides };
}

function describe({ payments }) {
  const paid = payments.filter((p) => p.paid).length, got = payments.length - paid;
  if (payments.length === 1) return payments[0].amount === undefined ? "" : `${paid ? "paid" : "got"} ${money(payments[0].amount, payments[0].currency)}`;
  return [paid && `paid ${paid}x`, got && `got ${got}x`].filter(Boolean).join(", ");
}

const SIDE = 5, STEP = 46, EDGE = 196;
function drawTrail(a, width) {
  const { from, to, again, back, sides } = neighbours(a);
  const W = Math.max(680, width);
  const column = (side) => side.length > SIDE ? [...side.slice(0, SIDE), { more: side.length - SIDE }] : side;
  const left = column(sides.left), right = column(sides.right), both = sides.both.slice(0, 2);
  const half = Math.max(left.length, right.length) * STEP / 2;
  const y = Math.max(half + 4, 60);
  const H = y + Math.max(half + 4, both.length ? 160 : back ? 88 : 40);
  const x1 = to ? EDGE + (W - 2 * EDGE) * .26 : W / 2, x2 = to ? W - x1 : x1;
  const at = (end) => (end === to ? x2 : x1);
  const lines = svg("g", { class: "thin" }), dots = svg("g", { class: "dots" }), words = svg("g");
  const say = (x, top, text, anchor, className = "") => {
    const node = svg("text", { x, y: top, "text-anchor": anchor, class: className }, text.length > 26 ? `${text.slice(0, 25)}…` : text);
    node.append(svg("title", {}, text));
    words.append(node);
  };
  const line = (d, forward) => lines.append(svg("path", { d, [forward ? "marker-end" : "marker-start"]: "url(#tip)" }));

  for (const [side, x, sign] of [[left, EDGE, 1], [right, W - EDGE, -1]]) side.forEach((other, i) => {
    const top = y + (i - (side.length - 1) / 2) * STEP, anchor = sign > 0 ? "end" : "start";
    if (other.more) { say(x - sign * 12, top + 4, `${other.more} more below`, anchor, "note"); return; }
    dots.append(svg("circle", { cx: x, cy: top, r: 5 }));
    const note = describe(other);
    say(x - sign * 12, top + (note ? -2 : 4), other.name, anchor);
    if (note) say(x - sign * 12, top + 14, note, anchor, "note");
    for (const { end, paid } of other.links.values()) {
      const goal = at(end) - sign * 15, start = x + sign * 9, middle = (start + goal) / 2;
      line(`M${start} ${top}C${middle} ${top} ${middle} ${y} ${goal} ${y}`, paid);
    }
  });
  both.forEach((other, i) => {
    const x = W / 2 + (i - (both.length - 1) / 2) * 180, top = y + 116;
    dots.append(svg("circle", { cx: x, cy: top, r: 5 }));
    say(x, top + 22, other.name, "middle");
    say(x, top + 38, describe(other), "middle", "note");
    for (const { end, paid } of other.links.values()) {
      const sign = at(end) < x ? -1 : 1;
      line(`M${x + sign * 9} ${top}C${at(end)} ${top} ${at(end)} ${top} ${at(end)} ${y + 15}`, paid);
    }
  });
  if (sides.both.length > 2) say(W / 2, y + 100, `${sides.both.length - 2} more below`, "middle", "note");
  if (back) {
    line(`M${x2 - 4} ${y + 15}C${x2 - 12} ${y + 64} ${x1 + 12} ${y + 64} ${x1 + 4} ${y + 15}`, true);
    say(W / 2, y + 70, `receiver paid sender ${back}x before`, "middle", "note");
  }
  if (again) say(W / 2, y + 22, `also paid ${again}x before`, "middle", "note");
  say(x1, y - 24, from, "middle");
  if (to) { say(x1, y - 40, "Sender", "middle", "note"); say(x2, y - 24, to, "middle"); say(x2, y - 40, "Receiver", "middle", "note"); }
  const ends = svg("g", { class: "ends" }, svg("circle", { cx: x1, cy: y, r: 10 }));
  if (to) ends.append(svg("circle", { cx: x2, cy: y, r: 10 }));
  const tip = svg("marker", { id: "tip", viewBox: "0 0 8 8", refX: 6, refY: 4, markerWidth: 8, markerHeight: 8, markerUnits: "userSpaceOnUse", orient: "auto-start-reverse" },
    svg("path", { d: "M0 0L8 4L0 8Z", class: "tip" }));
  return svg("svg", { width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": `Map of the money. ${parties(a)}. The tables below show the same payments.` },
  svg("defs", {}, tip), lines, ...(to ? [svg("path", { class: "thread", pathLength: 1, d: `M${x1} ${y}L${x2} ${y}` })] : []), dots, ends, words);
}

function trail(a) {
  const box = el("div", { className: "trail", tabIndex: 0 });
  let drawn = 0;
  new ResizeObserver(() => {
    const width = Math.min(box.clientWidth, 1040);
    if (!width || width === drawn) return;
    drawn = width;
    box.replaceChildren(drawTrail(a, width));
    box.scrollLeft = (box.scrollWidth - box.clientWidth) / 2;
  }).observe(box);
  return box;
}

function show(a) {
  const amount = money(a.amount, "").trim();
  const facts = [["Status", NAMES[a.status]],
    ...(a.sender ? [["Sender", a.sender], ["Receiver", a.receiver]] : []),
    ...(a.amount_usd !== null && a.currency !== "US Dollar" ? [["In dollars", money(a.amount_usd, "US Dollar")]] : []),
    [a.source === "bank" ? "Line in the file" : "Reference", a.ref]];
  const reasons = a.reasons.map(fact);
  const board = el("div", { className: `board ${a.level}` },
    el("button", { className: "to-list quiet", textContent: "Back to the list", onclick: emptyDetail }),
    el("div", { className: "top" },
      el("div", {},
        el("h2", {}, a.amount === null ? "Amount not known" : a.currency === "Bitcoin" ? a.amount.toLocaleString("en-US", { maximumFractionDigits: 6 }) : amount, " ",
          el("span", { textContent: a.amount === null ? "" : a.currency })),
        el("div", { className: "soft", textContent: `${SOURCES[a.source] || a.source}, ${when(a.happened_at)}` })),
      el("div", { className: "score" }, el("b", { textContent: `${RISKS[a.level]} risk` }),
        el("span", { className: "soft", textContent: `Model score ${(a.score * 100).toFixed(1)} of 100` }))),
    trail(a));
  const full = (title, body) => el("section", { className: "full" }, el("h3", { textContent: title }), body);
  const body = el("div", { className: "case" },
    el("section", {}, el("h3", { textContent: "What stands out" }),
      reasons.length ? el("ul", { className: "reasons" }, ...reasons.map((r) => el("li", { textContent: r })))
        : el("p", { className: "soft", textContent: "Only the model selected this payment. No rule agrees with it." }),
      el("dl", { className: "facts" }, ...facts.flatMap(([k, v]) => [el("dt", { textContent: k }), el("dd", { textContent: v })]))),
    decision(a));
  if (a.source === "bitcoin") {
    body.append(full("Linked transactions", a.related.length
      ? table(["From", "To"], a.related.map((r) => ({ cells: [r.sender, r.receiver] })))
      : el("p", { className: "soft", textContent: "There are no linked transactions." })));
  } else {
    body.append(full("Earlier payments of these accounts",
      table(["Time", "Sender", "Receiver", "Amount"], [...a.related.map((r) => ({ r })), { r: a, className: "this" }].map(
        ({ r, className }) => ({ className, cells: [when(r.happened_at), r.sender, r.receiver, money(r.amount, r.currency)] })))));
  }
  if (a.same_accounts.length) {
    body.append(full("Other alerts of these accounts",
      table(["Time", "Payment", "Risk", "Status", "Amount"], a.same_accounts.map((o) => ({ cells: [when(o.happened_at),
        el("button", { textContent: parties(o), onclick: () => open(o.id) }), RISKS[o.level], NAMES[o.status], money(o.amount, o.currency)] })))));
  }
  body.append(full("Record", a.history.length
    ? table(["Time", "User", "Change", "Note"], a.history.map((h) => ({ cells: [when(h.at), h.user,
      `${NAMES[h.old_status]} to ${NAMES[h.new_status]}`, h.note] })))
    : el("p", { className: "soft", textContent: "No decision yet" })));
  $("detail").replaceChildren(board, body);
  $("detail").scrollTop = 0;
}

function decision(a) {
  const note = el("textarea", { name: "note", maxLength: 2000 });
  const error = el("p", { className: "error" });
  error.setAttribute("role", "alert");
  const buttons = [["investigating", "Start work"], ["escalated", "Escalate"], ["dismissed", "Dismiss"], ["new", "Open again"]]
    .filter(([status]) => status !== a.status && !(status === "investigating" && a.status !== "new"))
    .map(([status, text]) => el("button", { type: "button", textContent: text, className: status === "escalated" ? "main" : "",
      onclick: async () => {
        for (const b of buttons) b.disabled = true;
        try {
          const changed = await api(`/alerts/${a.id}/decision`, { method: "POST", body: JSON.stringify({ status, note: note.value }) });
          if (state.open === a.id) show(changed);
          list();
        } catch (problem) { error.textContent = problem.message; for (const b of buttons) b.disabled = false; }
      } }));
  return el("section", { className: "decide" }, el("h3", { textContent: "Your decision" }),
    el("label", {}, "Write a note to escalate or dismiss", note), error, el("div", { className: "buttons" }, ...buttons));
}

if (sessionStorage.getItem("token")) start(); else showLogin();
