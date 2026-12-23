const $ = (id) => document.getElementById(id);
const chat = $("chat"), question = $("question"), send = $("send"), choose = $("choose"), picker = $("file");
let docId = null, history = [], busy = false;

function add(kind, text) {
  $("empty")?.remove();
  const box = document.createElement("div");
  box.className = "message " + kind;
  box.textContent = text; // textContent, so nothing from a file can run as HTML
  chat.append(box);
  chat.scrollTop = chat.scrollHeight;
  return box;
}

function setBusy(value) {
  busy = value;
  choose.disabled = value;
  question.disabled = send.disabled = value || !docId;
}

async function post(url, options) {
  let response;
  try {
    response = await fetch(url, { method: "POST", ...options });
  } catch {
    throw new Error("The app is not responding. Is it still running?");
  }
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.error || "Something went wrong.");
  return body;
}

async function upload(file) {
  if (!file || busy) return;
  setBusy(true);
  const status = add("info", `Reading ${file.name}…`);
  try {
    const data = new FormData();
    data.append("file", file);
    const doc = await post("/api/upload", { body: data });
    docId = doc.id;
    history = [];
    $("file-name").textContent = $("file-name").title = doc.name;
    choose.textContent = "Change file";
    question.placeholder = "Ask about this file";
    status.textContent = `${doc.name} is ready (${doc.words.toLocaleString()} words). Ask a question.`;
  } catch (error) {
    status.className = "message error";
    status.textContent = error.message;
  }
  picker.value = "";
  setBusy(false);
  question.focus();
}

$("form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const text = question.value.trim();
  if (!text || busy || !docId) return;
  add("user", text);
  question.value = "";
  setBusy(true);
  const reply = add("bot", "Looking…");
  try {
    const result = await post("/api/ask", {
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: docId, question: text, history: history.slice(-6) }),
    });
    reply.textContent = result.answer;
    for (const passage of result.passages || []) {
      const quote = document.createElement("blockquote");
      if (passage.label) {
        const label = document.createElement("strong");
        label.textContent = passage.label;
        quote.append(label);
      }
      quote.append(passage.text);
      reply.append(quote);
    }
    history.push({ role: "user", content: text }, { role: "assistant", content: result.answer });
  } catch (error) {
    reply.className = "message error";
    reply.textContent = error.message;
    question.value = text;
  }
  setBusy(false);
  reply.scrollIntoView({ block: "nearest" });
  question.focus();
});

choose.addEventListener("click", () => picker.click());
picker.addEventListener("change", () => upload(picker.files[0]));
for (const type of ["dragover", "dragleave", "drop"]) {
  document.addEventListener(type, (event) => {
    event.preventDefault();
    chat.classList.toggle("dragging", type === "dragover");
    if (type === "drop") upload(event.dataTransfer.files[0]);
  });
}
