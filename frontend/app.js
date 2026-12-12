const $ = (id) => document.getElementById(id);
let token = localStorage.getItem("rrp_token");
let user = null, rubric = [], submissions = [], currentId = null, scores = {};
const CIRC = 263.9;

function esc(s) { const d = document.createElement("div"); d.textContent = s ?? ""; return d.innerHTML; }
function initials(name) { return name.replace(/\s*\(.*\)/, "").split(/\s+/).slice(0, 2).map((w) => w[0]).join("").toUpperCase(); }
function hue(str) { let h = 0; for (const c of str) h = (h * 31 + c.charCodeAt(0)) % 360; return h; }
function avatar(name, cls = "") {
  return `<span class="avatar ${cls}" style="background:linear-gradient(135deg,hsl(${hue(name)} 70% 55%),hsl(${(hue(name) + 40) % 360} 70% 45%))">${esc(initials(name))}</span>`;
}
function toast(msg, isErr = false) {
  const t = $("toast"); t.textContent = msg; t.className = "toast show" + (isErr ? " err" : "");
  clearTimeout(toast.t); toast.t = setTimeout(() => (t.className = "toast"), 2800);
}

async function api(path, opts = {}) {
  const res = await fetch("/api" + path, {
    ...opts,
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: "Bearer " + token } : {}) },
    body: opts.body ? JSON.stringify(opts.body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    if (res.status === 401 && token) logout();
    let msg = data.detail || "Request failed";
    if (Array.isArray(msg)) msg = msg.map((e) => e.msg.replace(/^Value error, /, "")).join("; ");
    throw new Error(msg);
  }
  return data;
}

function show(view) {
  for (const v of ["login-view", "list-view", "detail-view"]) $(v).hidden = v !== view;
  $("topbar").hidden = false;
  window.scrollTo({ top: 0 });
}

function logout() {
  token = null; user = null; localStorage.removeItem("rrp_token");
  $("userbox").hidden = true; show("login-view");
}

async function boot() {
  if (!token) return show("login-view");
  try {
    user = await api("/me");
    rubric = await api("/rubric");
    const name = user.full_name.replace(/\s*\(.*\)/, "");
    $("whoami").textContent = name;
    $("role-pill").textContent = user.role;
    $("avatar").outerHTML = avatar(name).replace("<span", '<span id="avatar"');
    $("userbox").hidden = false;
    await loadList();
  } catch { logout(); }
}

document.querySelectorAll(".chip").forEach((c) => (c.onclick = () => {
  $("username").value = c.dataset.u; $("password").value = "demo123"; $("login-error").textContent = "";
}));

$("login-form").addEventListener("submit", async (e) => {
  e.preventDefault(); $("login-error").textContent = "";
  try {
    const r = await api("/login", { method: "POST", body: { username: $("username").value, password: $("password").value } });
    token = r.token; localStorage.setItem("rrp_token", token); $("password").value = "";
    await boot();
  } catch (err) { $("login-error").textContent = err.message; }
});
$("logout").onclick = logout;
$("back").onclick = loadList;
$("search").oninput = renderList; $("filter").onchange = renderList;

/* ---------- list ---------- */
async function loadList() {
  submissions = await api("/submissions");
  show("list-view"); renderStats(); renderList();
}

function renderStats() {
  const total = submissions.length;
  const mine = submissions.filter((s) => s.reviewed_by_me).length;
  const avgs = submissions.filter((s) => s.avg_total != null).map((s) => s.avg_total);
  const avg = avgs.length ? (avgs.reduce((a, b) => a + b, 0) / avgs.length).toFixed(1) : "–";
  $("stats").innerHTML = [
    [total, "Submissions"], [mine, "Reviewed by me", "accent"],
    [total - mine, "Waiting for me"], [avg, "Average score"],
  ].map(([v, l, c]) => `<div class="stat ${c || ""}"><b>${v}</b><span>${l}</span></div>`).join("");
}

function renderList() {
  const q = $("search").value.toLowerCase(), f = $("filter").value;
  const rows = submissions.filter((s) =>
    (s.title + s.author).toLowerCase().includes(q) &&
    (f === "all" || (f === "done" ? s.reviewed_by_me : !s.reviewed_by_me)));
  const box = $("submission-list");
  if (!submissions.length) { box.innerHTML = '<div class="empty"><span class="big">📭</span>No submissions yet. Nothing to review.</div>'; return; }
  if (!rows.length) { box.innerHTML = '<div class="empty"><span class="big">🔍</span>No submissions match your search or filter.</div>'; return; }
  box.innerHTML = rows.map((s, i) => `
    <div class="item" data-id="${s.id}" style="animation-delay:${i * 50}ms" tabindex="0" role="button">
      ${avatar(s.author)}
      <div class="info"><strong>${esc(s.title)}</strong>
        <div class="meta">${esc(s.author)} · submitted ${esc(s.submitted_at)} · ${s.review_count} review${s.review_count === 1 ? "" : "s"}</div></div>
      ${s.avg_total != null ? `<div class="score-pill">${s.avg_total}<small>avg / 100</small></div>` : ""}
      <span class="badge ${s.reviewed_by_me ? "done" : s.review_count ? "progress" : ""}">${s.reviewed_by_me ? "Reviewed by me" : s.review_count ? "In review" : "Pending"}</span>
    </div>`).join("");
  box.querySelectorAll(".item").forEach((el) => {
    el.onclick = () => openDetail(el.dataset.id);
    el.onkeydown = (e) => { if (e.key === "Enter") openDetail(el.dataset.id); };
  });
}

/* ---------- detail ---------- */
function computeTotal() {
  let t = 0;
  for (const c of rubric) t += ((scores[c.key] ?? 0) / c.max_score) * c.weight;
  $("total").textContent = t.toFixed(1);
  const ring = $("ring-fg");
  ring.style.strokeDashoffset = CIRC * (1 - t / 100);
  ring.style.stroke = t >= 80 ? "var(--ok)" : t >= 60 ? "var(--brand)" : t > 0 ? "var(--warn)" : "var(--brand)";
  const g = $("grade");
  g.textContent = t === 0 ? "Choose a score for each criterion" : t >= 80 ? "Excellent" : t >= 60 ? "Good" : t >= 40 ? "Needs improvement" : "Weak";
  g.style.color = t >= 80 ? "var(--ok)" : t >= 60 ? "var(--brand)" : t > 0 ? "var(--warn)" : "var(--muted)";
}

function renderCriteria() {
  $("criteria").innerHTML = rubric.map((c) => `
    <div class="crit" id="crit-${c.key}">
      <div class="crit-head"><span>${esc(c.label)}</span><span class="w">weight ${c.weight}%</span></div>
      <small>${esc(c.description)}</small>
      <div class="seg" role="group" aria-label="${esc(c.label)} score">
        ${Array.from({ length: c.max_score + 1 }, (_, n) =>
          `<button type="button" data-key="${c.key}" data-v="${n}" aria-pressed="${scores[c.key] === n}">${n}</button>`).join("")}
      </div>
    </div>`).join("");
  $("criteria").querySelectorAll(".seg button").forEach((b) => (b.onclick = () => {
    scores[b.dataset.key] = Number(b.dataset.v);
    b.parentElement.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", x === b));
    $("crit-" + b.dataset.key).classList.remove("invalid");
    computeTotal();
  }));
}

async function openDetail(id) {
  currentId = id;
  const s = await api("/submissions/" + id);
  $("d-title").textContent = s.title;
  $("d-meta").textContent = `${s.author} · submitted ${s.submitted_at}`;
  $("d-summary").textContent = s.summary;
  $("d-avatar").outerHTML = avatar(s.author, "lg").replace("<span", '<span id="d-avatar"');
  const isReviewer = user.role === "reviewer";
  $("review-form").hidden = !isReviewer; $("readonly-note").hidden = isReviewer;
  const mine = s.reviews.find((r) => r.mine);
  scores = {}; rubric.forEach((c) => (scores[c.key] = mine ? mine.scores[c.key] : null));
  renderCriteria();
  $("notes").value = mine ? mine.notes : "";
  $("notes-count").textContent = $("notes").value.length;
  $("review-error").textContent = "";
  computeTotal();
  $("reviews").innerHTML = s.reviews.length ? s.reviews.map((r) => `
    <div class="review">${avatar(r.reviewer)}
      <div class="body">
        <div class="review-top"><div><strong>${esc(r.reviewer.replace(/\s*\(.*\)/, ""))}</strong>${r.mine ? '<span class="you">You</span>' : ""}</div>
          <div class="score-pill">${r.total}<small>/ 100</small></div></div>
        <div class="minibars">${rubric.map((c) => `<div class="mini">${esc(c.label)} · ${r.scores[c.key]}/${c.max_score}
          <div class="bar"><i style="width:${(r.scores[c.key] / c.max_score) * 100}%"></i></div></div>`).join("")}</div>
        <div class="note">${esc(r.notes)}</div>
        <div class="meta" style="margin-top:6px">${esc(r.updated_at)}</div>
      </div></div>`).join("") : '<div class="empty"><span class="big">📝</span>No reviews yet.</div>';
  show("detail-view");
}

$("notes").addEventListener("input", () => ($("notes-count").textContent = $("notes").value.length));

$("review-form").addEventListener("submit", async (e) => {
  e.preventDefault(); $("review-error").textContent = "";
  for (const c of rubric) {
    const v = scores[c.key];
    if (v == null || !Number.isInteger(v) || v < 0 || v > c.max_score) {
      $("crit-" + c.key).classList.add("invalid");
      $("crit-" + c.key).scrollIntoView({ behavior: "smooth", block: "center" });
      return ($("review-error").textContent = `Please choose a score (0–${c.max_score}) for ${c.label}.`);
    }
  }
  const notes = $("notes").value.trim();
  if (notes.length < 10) return ($("review-error").textContent = "Reviewer notes must be at least 10 characters.");
  try {
    const r = await api(`/submissions/${currentId}/review`, { method: "POST", body: { scores, notes } });
    await openDetail(currentId);
    toast(`Review saved · ${r.total}/100`);
  } catch (err) { $("review-error").textContent = err.message; toast(err.message, true); }
});

boot();
