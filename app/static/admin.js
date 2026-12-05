// Team dashboard: conversations, leads, and the agency's own information the assistant answers from.
const view = document.getElementById("view");
const STATUS_LABEL = { bot: "Assistant", needs_human: "Needs you", human: "Team replying", closed: "Closed" };
const ROLE_LABEL = { guest: "Guest", bot: "Assistant", staff: "Team" };
let tab = "inbox";
let selected = null;
let timer = null;

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (k === "class") node.className = v;
    else if (k === "value") node.value = v;
    else node.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children.flat()) if (c !== null && c !== undefined && c !== false) node.append(c);
  return node;
}

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
  });
  if (res.status === 401) {
    location.href = "/admin/login";
    throw new Error("Please log in");
  }
  const data = res.headers.get("content-type")?.includes("json") ? await res.json() : null;
  if (!res.ok) throw new Error(data?.detail || `Error ${res.status}`);
  return data;
}

function when(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  const today = new Date().toDateString() === d.toDateString();
  return today ? d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
    : d.toLocaleDateString([], { day: "numeric", month: "short" }) + " " +
      d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

function badge(status) {
  return el("span", { class: `badge ${status}` }, STATUS_LABEL[status] || status);
}

// ------------------------------------------------------------------ conversations

async function showInbox() {
  const { conversations, counts } = await api("/api/conversations");
  const needs = document.getElementById("needs");
  needs.hidden = !counts.needs_human;
  needs.textContent = counts.needs_human || "";
  if (tab !== "inbox") return;

  const list = el("div", { class: "list" });
  if (!conversations.length) list.append(el("div", { class: "empty" }, "No conversations yet. Try the guest chat."));
  for (const c of conversations) {
    const name = c.contact_name || (c.channel === "whatsapp" ? `+${c.contact}` : `Website visitor ${c.id}`);
    list.append(el("div", { class: `item ${selected === c.id ? "on" : ""}`, onclick: () => { selected = c.id; refresh(); } },
      el("div", { class: "top" }, el("span", { class: "name" }, name), badge(c.status)),
      el("div", { class: "last" }, `${c.channel === "whatsapp" ? "WhatsApp" : "Web"} · ${when(c.updated_at)} · ${c.last_text || ""}`)));
  }

  const detail = el("div", { class: "detail" });
  if (selected) await fillDetail(detail, selected);
  else detail.append(el("div", { class: "empty" }, "Pick a conversation."));

  const keepDraft = document.getElementById("reply")?.value || "";
  view.replaceChildren(el("div", { class: "inbox" }, list, detail));
  const reply = document.getElementById("reply");
  if (reply && keepDraft) reply.value = keepDraft;
}

async function fillDetail(detail, id) {
  const { conversation: c, messages, lead } = await api(`/api/conversations/${id}`);
  const setStatus = async (status) => { await api(`/api/conversations/${id}`, { method: "PATCH", body: { status } }); refresh(); };
  const name = c.contact_name || (c.channel === "whatsapp" ? `+${c.contact}` : `Website visitor ${c.id}`);

  detail.append(el("div", { class: "head" },
    el("strong", {}, name), badge(c.status),
    c.channel === "whatsapp" ? el("span", { class: "muted" }, `+${c.contact}`) : null,
    el("div", { class: "actions" },
      c.status !== "bot" ? el("button", { onclick: () => setStatus("bot"), title: "The assistant answers again" }, "Hand back to assistant") : null,
      c.status === "bot" ? el("button", { onclick: () => setStatus("human"), title: "The assistant stops replying" }, "Take over") : null,
      c.status !== "closed" ? el("button", { onclick: () => setStatus("closed") }, "Close") : null)));

  if (c.status === "needs_human" && c.handoff_reason) detail.append(el("div", { class: "reason" }, "Why you're needed: ", c.handoff_reason));
  if (c.last_error) detail.append(el("div", { class: "reason" }, "Problem: ", c.last_error));

  const log = el("div", { class: "log" });
  for (const m of messages) {
    log.append(el("div", { class: `bubble ${m.role} admin-view` },
      el("span", { class: "who" }, `${ROLE_LABEL[m.role] || m.role} · ${when(m.created_at)}`), m.text));
  }
  detail.append(log);
  setTimeout(() => { log.scrollTop = log.scrollHeight; });

  if (lead) {
    const fields = [["Name", lead.name], ["Trek", lead.trek], ["Start date", lead.start_date], ["People", lead.group_size],
      ["WhatsApp", lead.whatsapp], ["Email", lead.email], ["Notes", lead.notes]];
    detail.append(el("div", { class: "leadbox" }, fields.filter(([, v]) => v).map(([k, v]) => el("div", {}, el("b", {}, k), v))));
  }

  const input = el("textarea", { id: "reply", rows: 2, placeholder: "Reply as the team (the assistant stops replying)", maxlength: 4000 });
  const error = el("div", { class: "error" });
  const sendReply = async (e) => {
    e.preventDefault();
    if (!input.value.trim()) return;
    try {
      await api(`/api/conversations/${id}/reply`, { method: "POST", body: { text: input.value } });
      input.value = "";
      refresh();
    } catch (err) {
      error.textContent = err.message;
    }
  };
  detail.append(el("form", { class: "composer", onsubmit: sendReply }, input, el("button", { class: "primary" }, "Send")), error);
}

// ------------------------------------------------------------------ leads

async function showLeads() {
  const leads = await api("/api/leads");
  const rows = leads.map((l) => el("tr", {},
    el("td", {}, when(l.created_at)),
    el("td", {}, l.name || "—"),
    el("td", {}, l.trek || "—"),
    el("td", {}, l.start_date || "—"),
    el("td", {}, l.group_size || "—"),
    el("td", {}, [l.whatsapp, l.email].filter(Boolean).join(" · ") || "—"),
    el("td", {}, l.notes || ""),
    el("td", {}, el("select", { onchange: (e) => api(`/api/leads/${l.id}`, { method: "PATCH", body: { status: e.target.value } }) },
      ["new", "contacted", "won", "lost"].map((s) => el("option", { value: s, selected: s === l.status }, s)))),
    el("td", {}, el("button", { onclick: () => { selected = l.conversation_id; switchTab("inbox"); } }, "Chat"))));
  view.replaceChildren(
    el("div", { class: "toolbar" }, el("h2", {}, "Leads"), el("a", { href: "/api/leads.csv" }, el("button", {}, "Download CSV"))),
    leads.length
      ? el("div", { class: "table-wrap" }, el("table", {},
          el("thead", {}, el("tr", {}, ["When", "Name", "Trek", "Start", "People", "Contact", "Notes", "Status", ""].map((h) => el("th", {}, h)))),
          el("tbody", {}, rows)))
      : el("div", { class: "empty" }, "No leads yet. When a guest shares booking details, they show up here."));
}

// ------------------------------------------------------------------ treks

const TREK_FIELDS = [
  ["name", "Trek name"], ["region", "Region"], ["days", "Length"], ["max_altitude", "Highest point"],
  ["difficulty", "Difficulty"], ["best_season", "Best season"], ["price", "Price (write it the way guests should hear it)", "wide"],
  ["includes", "Included", "wide", 3], ["excludes", "Not included", "wide", 3], ["itinerary", "Itinerary", "wide", 6],
  ["notes", "Notes for the assistant", "wide", 2],
];

function trekForm(trek, onDone) {
  const inputs = {};
  const fields = TREK_FIELDS.map(([key, label, wide, rows]) => {
    inputs[key] = rows ? el("textarea", { rows, value: trek[key] || "" }) : el("input", { value: trek[key] || "" });
    return el("label", { class: wide ? "wide" : "" }, label, inputs[key]);
  });
  const active = el("input", { type: "checkbox", checked: trek.active === undefined || trek.active === 1 });
  const msg = el("span", { class: "saved" });
  const save = async (e) => {
    e.preventDefault();
    const body = Object.fromEntries(Object.entries(inputs).map(([k, i]) => [k, i.value]));
    body.active = active.checked;
    try {
      await api(trek.id ? `/api/treks/${trek.id}` : "/api/treks", { method: trek.id ? "PUT" : "POST", body });
      onDone();
    } catch (err) {
      msg.textContent = err.message;
    }
  };
  return el("form", { class: "card form", onsubmit: save }, fields,
    el("label", { class: "check wide" }, active, "Offered now (the assistant only talks about treks that are on)"),
    el("div", { class: "row wide" }, el("button", { class: "primary" }, "Save"),
      el("button", { type: "button", onclick: onDone }, "Cancel"), msg));
}

async function showTreks(editing = null) {
  const treks = await api("/api/treks");
  const reload = () => showTreks();
  const cards = treks.map((t) => editing === t.id ? trekForm(t, reload) : el("div", { class: "card" },
    el("div", { class: "row" }, el("h3", {}, t.name), t.active ? null : el("span", { class: "badge closed" }, "Hidden"),
      el("span", { style: "margin-left:auto" }),
      el("button", { onclick: () => showTreks(t.id) }, "Edit"),
      el("button", { onclick: async () => { if (confirm(`Delete ${t.name}?`)) { await api(`/api/treks/${t.id}`, { method: "DELETE" }); reload(); } } }, "Delete")),
    el("div", { class: "muted" }, [t.days, t.max_altitude, t.difficulty].filter(Boolean).join(" · ")),
    el("div", {}, t.price)));
  view.replaceChildren(
    el("div", { class: "toolbar" }, el("h2", {}, "Treks & prices"),
      el("span", { class: "muted" }, "Changes are used by the assistant straight away."),
      el("button", { class: "primary", onclick: () => showTreks("new") }, "Add trek")),
    el("div", { class: "cards" }, editing === "new" ? trekForm({}, reload) : null, cards));
}

// ------------------------------------------------------------------ agency info + FAQ

const BUSINESS_FIELDS = [
  ["name", "Agency name"], ["office_hours", "Office hours"], ["location", "Location", "wide"],
  ["about", "About the agency", "wide", 3], ["contact", "How guests reach the team", "wide", 2],
  ["booking_process", "How booking works", "wide", 3], ["payment_policy", "Payment", "wide", 3],
  ["cancellation_policy", "Cancellation", "wide", 3], ["extra_info", "Anything else the assistant should know", "wide", 4],
];

async function showBusiness() {
  const [biz, faqs] = await Promise.all([api("/api/business"), api("/api/faqs")]);
  const inputs = {};
  const fields = BUSINESS_FIELDS.map(([key, label, wide, rows]) => {
    inputs[key] = rows ? el("textarea", { rows, value: biz[key] || "" }) : el("input", { value: biz[key] || "" });
    return el("label", { class: wide ? "wide" : "" }, label, inputs[key]);
  });
  const faqBox = el("div", { class: "cards" });
  const addFaq = (f = { question: "", answer: "" }) => faqBox.append(el("div", { class: "card form faq" },
    el("label", { class: "wide" }, "Question", el("input", { value: f.question, "data-k": "question" })),
    el("label", { class: "wide" }, "Answer", el("textarea", { rows: 2, value: f.answer, "data-k": "answer" })),
    el("div", { class: "wide" }, el("button", { type: "button", onclick: (e) => e.target.closest(".faq").remove() }, "Remove"))));
  faqs.forEach(addFaq);
  const msg = el("span", { class: "saved" });
  const save = async () => {
    try {
      await api("/api/business", { method: "PUT", body: Object.fromEntries(Object.entries(inputs).map(([k, i]) => [k, i.value])) });
      const list = [...faqBox.querySelectorAll(".faq")].map((card) => ({
        question: card.querySelector("[data-k=question]").value, answer: card.querySelector("[data-k=answer]").value }));
      await api("/api/faqs", { method: "PUT", body: list });
      msg.textContent = "Saved. The assistant uses this now.";
      loadInfo();
    } catch (err) {
      msg.textContent = err.message;
    }
  };
  view.replaceChildren(
    el("div", { class: "toolbar" }, el("h2", {}, "Agency info"), msg, el("button", { class: "primary", onclick: save }, "Save all")),
    el("div", { class: "card form" }, fields),
    el("div", { class: "toolbar", style: "margin-top:20px" }, el("h2", {}, "Frequent questions"),
      el("button", { onclick: () => addFaq() }, "Add question")),
    faqBox);
}

// ------------------------------------------------------------------ shell

function refresh() {
  const run = { inbox: showInbox, leads: showLeads, treks: showTreks, business: showBusiness }[tab];
  run().catch((err) => view.replaceChildren(el("div", { class: "empty" }, err.message)));
}

function switchTab(name) {
  tab = name;
  document.querySelectorAll("#tabs button").forEach((b) => b.classList.toggle("on", b.dataset.tab === name));
  refresh();
}

document.getElementById("tabs").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (b) switchTab(b.dataset.tab);
});
document.getElementById("logout").addEventListener("click", async () => {
  await api("/api/logout", { method: "POST" });
  location.href = "/admin/login";
});

async function loadInfo() {
  const info = await api("/api/info");
  document.getElementById("biz").textContent = info.business_name || "Team inbox";
  document.getElementById("mode").textContent = `AI ${info.ai === "gemini" ? "on" : "off"} · WhatsApp ${info.whatsapp ? "connected" : "not connected"}`;
  document.getElementById("logout").hidden = !info.admin_protected;
  const banners = document.getElementById("banners");
  banners.replaceChildren(
    info.ai !== "gemini" ? el("div", { class: "banner" }, "The AI is off (no GEMINI_API_KEY), so every message is passed to the team.") : "",
    !info.admin_protected ? el("div", { class: "banner" }, "No ADMIN_TOKEN is set, so anyone can open this page. Set one before putting it online.") : "");
}

loadInfo();
refresh();
// keep the inbox fresh, but don't redraw while someone is typing a reply
timer = setInterval(() => {
  const typing = document.activeElement && document.activeElement.id === "reply" && document.activeElement.value;
  if (tab === "inbox" && !typing) refresh();
}, 5000);
