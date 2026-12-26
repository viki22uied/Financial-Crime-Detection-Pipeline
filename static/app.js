"use strict";
const $ = (id) => document.getElementById(id);
const NAMES = { new: "New", investigating: "In work", escalated: "Escalated", dismissed: "Dismissed" };
const SOURCES = { bank: "Bank payments", bitcoin: "Bitcoin", online_payments: "Online payments", mobile_money: "Mobile money" };
const state = { status: "new", source: "", q: "", page: 1, open: null };

// All text goes in as text, never as HTML, because account names come from files.
function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter((c) => c !== null && c !== undefined));
  return node;
}
const money = (amount, currency) => amount === null || amount === undefined ? "Not known"
  : `${amount.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: currency === "Bitcoin" ? 6 : 2 })} ${currency || ""}`.trim();
const when = (text) => (text || "").replace(/(\d)T(\d)/, "$1 $2").replace("+00:00", " UTC");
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
  $("login").hidden = false;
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
  $("login").hidden = true;
  $("work").hidden = false;
  emptyDetail();
  list();
}

function emptyDetail() {
  state.open = null;
  $("detail").replaceChildren(el("p", { className: "soft", textContent: "Select an alert to see its details." }));
}

async function list() {
  const query = new URLSearchParams({ status: state.status, source: state.source, q: state.q, page: state.page });
  let data;
  try { data = await api(`/alerts?${query}`); } catch (problem) { $("list-error").textContent = problem.message; return; }
  $("list-error").textContent = "";
  $("tabs").replaceChildren(...Object.entries(NAMES).map(([status, name]) => {
    const tab = el("button", { textContent: `${name} (${data.counts.status[status].toLocaleString("en-US")})`,
      onclick: () => { Object.assign(state, { status, page: 1 }); list(); } });
    tab.setAttribute("aria-pressed", status === state.status);
    return tab;
  }));
  const select = $("search").source;
  select.replaceChildren(el("option", { value: "", textContent: "All sources" }),
    ...Object.keys(data.counts.source).map((s) => el("option", { value: s, textContent: SOURCES[s] || s })));
  select.value = state.source;
  $("alerts").replaceChildren(...data.alerts.map((a) => {
    const row = el("button", { onclick: () => open(a.id) },
      el("span", { className: `level ${a.level}`, textContent: `${a.level} ${Math.floor(a.score * 100)}` }),
      el("span", { className: "money", textContent: money(a.amount, a.currency) }),
      el("span", { className: "who", textContent: parties(a), title: parties(a) }),
      el("span", { className: "soft", textContent: when(a.happened_at) }));
    row.dataset.id = a.id;
    row.setAttribute("aria-current", a.id === state.open);
    return el("li", {}, row);
  }));
  if (!data.alerts.length) $("alerts").append(el("li", { className: "soft", textContent: "There are no alerts here." }));
  $("page").textContent = `Page ${data.page} of ${data.pages}`;
  $("back").disabled = data.page <= 1;
  $("next").disabled = data.page >= data.pages;
}
$("back").addEventListener("click", () => { state.page--; list(); });
$("next").addEventListener("click", () => { state.page++; list(); });
$("search").addEventListener("submit", (event) => {
  event.preventDefault();
  Object.assign(state, { q: event.target.q.value.trim(), source: event.target.source.value, page: 1 });
  list();
});
$("search").source.addEventListener("change", () => $("search").requestSubmit());

async function open(id) {
  state.open = id;
  for (const row of $("alerts").querySelectorAll("button")) row.setAttribute("aria-current", row.dataset.id === id);
  try {
    const alert = await api(`/alerts/${id}`);
    if (state.open === id) show(alert);
  } catch (problem) { $("detail").replaceChildren(el("p", { className: "error", textContent: problem.message })); }
}

function table(heads, rows) {
  const number = (i) => (heads[i].startsWith("Amount") ? "number" : "");
  return el("div", { className: "table" }, el("table", {},
    el("thead", {}, el("tr", {}, ...heads.map((h, i) => el("th", { textContent: h, className: number(i) })))),
    el("tbody", {}, ...rows.map(({ cells, className = "" }) =>
      el("tr", { className }, ...cells.map((c, i) => el("td", { className: number(i) }, c)))))));
}

function show(a) {
  const facts = [["Status", NAMES[a.status]], ["Model score", `${(a.score * 100).toFixed(1)} of 100`],
    ["Source", SOURCES[a.source] || a.source], ["Time", when(a.happened_at)],
    ...(a.sender ? [["Sender", a.sender], ["Receiver", a.receiver]] : []),
    ["Amount", money(a.amount, a.currency)],
    ...(a.amount_usd !== null && a.currency !== "US Dollar" ? [["In dollars", money(a.amount_usd, "US Dollar")]] : []),
    [a.source === "bank" ? "Line in the file" : "Reference", a.ref]];
  const parts = [
    el("h2", { textContent: parties(a) }),
    el("div", { className: `level ${a.level}`, textContent: `${a.level} risk` }),
    el("dl", { className: "facts" }, ...facts.flatMap(([k, v]) => [el("dt", { textContent: k }), el("dd", { textContent: v })])),
    el("h3", { textContent: "Facts about this payment" }),
    a.reasons.length ? el("ul", { className: "plain" }, ...a.reasons.map((r) => el("li", { textContent: r })))
      : el("p", { className: "soft", textContent: "Only the model selected this payment. No rule agrees with it." }),
    decision(a),
  ];
  if (a.source === "bitcoin") {
    parts.push(el("h3", { textContent: "Linked transactions" }), a.related.length
      ? table(["From", "To"], a.related.map((r) => ({ cells: [r.sender, r.receiver] })))
      : el("p", { className: "soft", textContent: "There are no linked transactions." }));
  } else {
    parts.push(el("h3", { textContent: "Earlier payments of these accounts" }),
      table(["Time", "Sender", "Receiver", "Amount"], [...a.related.map((r) => ({ r })), { r: a, className: "this" }].map(
        ({ r, className }) => ({ className, cells: [when(r.happened_at), r.sender, r.receiver, money(r.amount, r.currency)] }))));
  }
  if (a.same_accounts.length) {
    parts.push(el("h3", { textContent: "Other alerts of these accounts" }),
      table(["Time", "Payment", "Amount", "Risk", "Status"], a.same_accounts.map((o) => ({ cells: [when(o.happened_at),
        el("button", { textContent: parties(o), onclick: () => open(o.id) }), money(o.amount, o.currency), o.level, NAMES[o.status]] }))));
  }
  parts.push(el("h3", { textContent: "Record" }), a.history.length
    ? table(["Time", "User", "Change", "Note"], a.history.map((h) => ({ cells: [when(h.at), h.user,
      `${NAMES[h.old_status]} to ${NAMES[h.new_status]}`, h.note] })))
    : el("p", { className: "soft", textContent: "No decision yet." }));
  $("detail").replaceChildren(...parts);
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
  return el("div", { className: "decide" },
    el("label", {}, "Note (necessary to escalate or dismiss)", note), error, el("div", { className: "buttons" }, ...buttons));
}

if (sessionStorage.getItem("token")) start(); else showLogin();
