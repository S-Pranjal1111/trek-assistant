const log = document.getElementById("log");
const form = document.getElementById("form");
const input = document.getElementById("text");
const sendBtn = document.getElementById("send");
const chips = document.getElementById("chips");
const shown = new Set();
let lastId = 0;
let busy = false;

function newSessionId() {
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);
  return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
}

let sessionId;
try {
  sessionId = localStorage.getItem("ta_session") || newSessionId();
  localStorage.setItem("ta_session", sessionId);
} catch {
  sessionId = newSessionId();
}

function add(msg) {
  if (shown.has(msg.id)) return;
  shown.add(msg.id);
  lastId = Math.max(lastId, msg.id);
  const div = document.createElement("div");
  div.className = `bubble ${msg.role}`;
  if (msg.role === "staff") {
    const who = document.createElement("span");
    who.className = "who";
    who.textContent = "Team member";
    div.appendChild(who);
  }
  div.appendChild(document.createTextNode(msg.text));
  log.appendChild(div);
  log.scrollTop = log.scrollHeight;
  if (shown.size) chips.hidden = true;
}

function showTyping(on) {
  let t = document.getElementById("typing");
  if (on && !t) {
    t = document.createElement("div");
    t.id = "typing";
    t.className = "typing";
    t.textContent = "typing…";
    log.appendChild(t);
    log.scrollTop = log.scrollHeight;
  } else if (!on && t) {
    t.remove();
  }
}

async function send(text) {
  text = text.trim();
  if (!text || busy) return;
  busy = true;
  sendBtn.disabled = true;
  const temp = { id: -Date.now(), role: "guest", text };
  add(temp);
  input.value = "";
  showTyping(true);
  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: sessionId, text }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Something went wrong");
    // replace the temporary bubble with the stored messages
    [...log.querySelectorAll(".bubble")].forEach((b) => b.remove());
    shown.clear();
    data.messages.forEach(add);
  } catch (err) {
    add({ id: -Date.now() - 1, role: "bot", text: `Sorry, the message could not be sent (${err.message}). Please try again.` });
  } finally {
    showTyping(false);
    busy = false;
    sendBtn.disabled = false;
    input.focus();
  }
}

async function poll() {
  if (busy) return;
  try {
    const res = await fetch(`/api/chat/${sessionId}?after=${lastId}`);
    if (res.ok) (await res.json()).messages.forEach(add);
  } catch {}
}

form.addEventListener("submit", (e) => {
  e.preventDefault();
  send(input.value);
});
input.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    send(input.value);
  }
});
chips.addEventListener("click", (e) => {
  if (e.target.tagName === "BUTTON") send(e.target.textContent);
});

fetch("/api/info").then((r) => r.json()).then((info) => {
  if (info.business_name) {
    document.getElementById("biz").textContent = info.business_name;
    document.title = info.business_name;
  }
}).catch(() => {});

poll();
setInterval(poll, 4000);
