const API = "/api";

// بيمنع إدخال HTML من المستخدم (حماية من XSS)
function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, c =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function fmt(iso) {
  return new Date(iso).toLocaleString("ar-EG", { dateStyle: "medium", timeStyle: "short" });
}

const STATUS_AR = { available: "متاح", booked: "محجوز" };
function badge(status) {
  return `<span class="badge ${esc(status)}">${esc(STATUS_AR[status] || status)}</span>`;
}

function getToken() { return localStorage.getItem("token"); }

// بيقرأ id المستخدم من جوه التوكن
function userId() {
  const p = getToken().split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
  return JSON.parse(atob(p)).user_id;
}

function logout() {
  localStorage.clear();
  location.href = "index.html";
}

// لو الصفحة مش للـ role ده يرجعه للوجين
function requireRole(role) {
  if (!getToken() || localStorage.getItem("role") !== role) {
    location.href = "index.html";
  }
}

// الدالة اللي بتكلم الـ API وتبعت التوكن في كل طلب
async function api(path, method = "GET", body = null) {
  const headers = { "Content-Type": "application/json" };
  if (getToken()) headers["Authorization"] = "Bearer " + getToken();
  const res = await fetch(API + path, {
    method,
    headers,
    body: body ? JSON.stringify(body) : null,
  });
  const data = await res.json().catch(() => ({}));
  if (res.status === 401 && path !== "/login") { logout(); }
  if (!res.ok) throw new Error(data.error || "حصل خطأ");
  return data;
}
