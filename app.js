// Set this to your deployed Python backend URL (no trailing slash).
const API_BASE = "https://YOUR-BACKEND-URL";
let token = localStorage.getItem("fflu_token") || "";
let mode = "login";
let activeSession = false;

const $ = (id) => document.getElementById(id);
const authView = $("authView"), dashboardView = $("dashboardView");

function setConnection(state, label) {
  const el = $("connection");
  el.className = "connection " + state;
  el.innerHTML = `<i></i> ${label}`;
}
function message(id, text, error=false) {
  const el = $(id); el.textContent = text; el.style.color = error ? "#ff8793" : "#65d5ff";
}
async function api(path, options={}) {
  if (!API_BASE || API_BASE.includes("YOUR-BACKEND-URL")) throw new Error("First set your backend URL in app.js.");
  const headers = {"Content-Type":"application/json", ...(options.headers || {})};
  if (token) headers.Authorization = `Bearer ${token}`;
  const response = await fetch(API_BASE + path, {...options, headers});
  let data = {};
  try { data = await response.json(); } catch {}
  if (!response.ok) throw new Error(data.error || data.message || `Request failed (${response.status})`);
  return data;
}
function showAuth() {
  authView.classList.remove("hidden"); dashboardView.classList.add("hidden");
  $("logoutBtn").classList.add("hidden"); setConnection("", "Not connected");
}
function showDashboard() {
  authView.classList.add("hidden"); dashboardView.classList.remove("hidden");
  $("logoutBtn").classList.remove("hidden"); $("userEmail").textContent = localStorage.getItem("fflu_email") || "player";
  setConnection("ok", "Backend connected");
}
function setMode(next) {
  mode = next;
  document.querySelectorAll(".tab").forEach(t => t.classList.toggle("active", t.dataset.tab === mode));
  $("authTitle").textContent = mode === "login" ? "Welcome back" : "Create your account";
  $("authSubtitle").textContent = mode === "login" ? "Sign in to open your dashboard." : "Register a separate FF LEVEL UP account.";
  $("authSubmit").innerHTML = mode === "login" ? 'Login <span>→</span>' : 'Create account <span>→</span>';
  $("password").autocomplete = mode === "login" ? "current-password" : "new-password";
  message("authMessage", "");
}
document.querySelectorAll(".tab").forEach(t => t.addEventListener("click", () => setMode(t.dataset.tab)));

$("authForm").addEventListener("submit", async e => {
  e.preventDefault(); message("authMessage", "Connecting...");
  try {
    const result = await api(mode === "login" ? "/api/login" : "/api/register", {
      method:"POST", body:JSON.stringify({email:$("email").value.trim(), password:$("password").value})
    });
    token = result.token; localStorage.setItem("fflu_token", token);
    localStorage.setItem("fflu_email", $("email").value.trim());
    showDashboard(); await loadDashboard();
  } catch(err) { message("authMessage", err.message, true); setConnection("error", "Connection failed"); }
});

async function loadDashboard() {
  try {
    const data = await api("/api/profile");
    const p = data.profile || data;
    $("uid").value = p.uid || "";
    $("level").value = p.level ?? "";
    $("xp").value = p.xp ?? "";
    $("levelValue").textContent = p.level ?? "—";
    $("xpValue").textContent = Number(p.xp || 0).toLocaleString("en-IN");
    await loadHistory();
    setConnection("ok", "Backend connected");
  } catch(err) { message("profileMessage", err.message, true); }
}
$("profileForm").addEventListener("submit", async e => {
  e.preventDefault(); message("profileMessage", "Saving...");
  try {
    const body = {uid:$("uid").value.trim(), level:Number($("level").value || 1), xp:Number($("xp").value || 0)};
    await api("/api/profile", {method:"PUT", body:JSON.stringify(body)});
    message("profileMessage", "Profile saved successfully.");
    $("levelValue").textContent = body.level; $("xpValue").textContent = body.xp.toLocaleString("en-IN");
  } catch(err) { message("profileMessage", err.message, true); }
});
async function loadHistory() {
  try {
    const data = await api("/api/sessions");
    const sessions = data.sessions || data;
    $("sessionCount").textContent = Array.isArray(sessions) ? sessions.length : 0;
    const rows = Array.isArray(sessions) ? sessions : [];
    $("historyBody").innerHTML = rows.length ? rows.map((s,i) => `<tr><td>#${rows.length-i}</td><td>${formatDate(s.started_at || s.start_time)}</td><td>${formatDate(s.ended_at || s.end_time)}</td><td><span class="tag">${s.ended_at || s.end_time ? "COMPLETED" : "ACTIVE"}</span></td></tr>`).join("") : '<tr><td colspan="4" class="empty">No sessions recorded yet.</td></tr>';
    activeSession = rows.some(s => !(s.ended_at || s.end_time));
    updateSessionUI();
  } catch(err) { message("sessionMessage", err.message, true); }
}
function formatDate(value) {
  if (!value) return "—";
  const d = new Date(value); return Number.isNaN(d.getTime()) ? String(value) : d.toLocaleString();
}
function updateSessionUI() {
  $("statusDot").classList.toggle("active", activeSession);
  $("sessionStatus").textContent = activeSession ? "Session in progress" : "No active session";
  $("sessionSince").textContent = activeSession ? "Remember to stop when you finish playing." : "Start a session to record it.";
  $("startBtn").disabled = activeSession; $("stopBtn").disabled = !activeSession;
}
$("startBtn").addEventListener("click", async () => {
  message("sessionMessage", "Starting session...");
  try { await api("/api/sessions/start", {method:"POST", body:JSON.stringify({})}); activeSession = true; updateSessionUI(); message("sessionMessage", "Session started."); await loadHistory(); }
  catch(err) { message("sessionMessage", err.message, true); }
});
$("stopBtn").addEventListener("click", async () => {
  message("sessionMessage", "Stopping session...");
  try { await api("/api/sessions/stop", {method:"POST", body:JSON.stringify({})}); activeSession = false; updateSessionUI(); message("sessionMessage", "Session stopped and saved."); await loadHistory(); }
  catch(err) { message("sessionMessage", err.message, true); }
});
$("refreshBtn").addEventListener("click", loadDashboard);
$("logoutBtn").addEventListener("click", () => {
  token = ""; localStorage.removeItem("fflu_token"); localStorage.removeItem("fflu_email"); showAuth();
});
(async function init() {
  if (token) { showDashboard(); await loadDashboard(); }
  else showAuth();
})();
