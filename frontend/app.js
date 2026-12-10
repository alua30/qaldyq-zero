// ================= Qaldyq Zero — frontend =================
// Сервер мекенжайы. Басқа серверге шығарсаңыз, осы мәнді өзгертіңіз.
const HOST = window.QZ_HOST || "http://localhost:8000";
const API = HOST + "/api";

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// ---------- Күй ----------
let token = localStorage.getItem("token");
let me = null;
let meta = null;
let coords = null;          // {lat, lon} — жақын маңды іздеу үшін
let unread = 0;
const offerCache = new Map(); // id -> offer (модальді терезе үшін)
const filters = { q: "", category: "", store: "", dtype: "", minP: "", maxP: "", free: false, radius: "", sort: "distance" };
let chatLog = [];           // {role, content, offers?, local?}
let chatDemo = false;

const catIc = (c, cls = "") => ic(CAT_ICON[c] || "bag", cls);
const typeIc = (t, cls = "") => ic(TYPE_ICON[t] || "store", cls);
// Сурет сілтемесі: интернеттегі (https://...) немесе серверге жүктелген (/uploads/...)
const imgSrc = (u) => (!u ? "" : /^https?:/.test(u) ? u : HOST + u);
const TYPE_BG = { store: "#e8f0fd", cafe: "#fff1e8", bakery: "#fff6dc", farmer: "#e6f4ec" };
const TYPE_FG = { store: "#2f6fd6", cafe: "#c2531a", bakery: "#9a6c00", farmer: "#1f7a4a" };
const STATUS = { available: ["Қолжетімді", ""], reserved: ["Броньдалған", "yel"], completed: ["Берілді", "blue"], expired: ["Мерзімі өтті", "gray"], cancelled: ["Бас тартылды", "gray"] };
const CLAIM_ST = { reserved: ["Броньдалған — барып алыңыз", "yel"], completed: ["Алынды", "blue"], cancelled: ["Бас тартылды", "gray"] };

// ---------- Көмекші функциялар ----------
async function api(path, opts = {}) {
  const headers = { ...(opts.headers || {}) };
  if (token) headers.Authorization = "Bearer " + token;
  let body = opts.body;
  if (opts.json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(opts.json);
  }
  let r;
  try {
    r = await fetch(API + path, { method: opts.method || "GET", headers, body });
  } catch (_) {
    throw new Error("Сервермен байланыс жоқ. Backend іске қосылғанын тексеріңіз.");
  }
  if (!r.ok) {
    let d = r.statusText;
    try {
      const j = await r.json();
      d = typeof j.detail === "string" ? j.detail : (j.detail || []).map((e) => (e.loc || []).slice(-1) + ": " + e.msg).join("; ");
    } catch (_) {}
    if (r.status === 401 && token) logout(true);
    throw new Error(d);
  }
  return r.json();
}

function toast(msg, err = false) {
  const t = $("#toast");
  t.innerHTML = ic(err ? "alert" : "check") + `<span>${esc(msg)}</span>`;
  t.className = "show" + (err ? " err" : "");
  clearTimeout(toast.t);
  toast.t = setTimeout(() => (t.className = ""), 3500);
}

const nf = new Intl.NumberFormat(LOCALE());
const money = (n) => (Number(n) === 0 ? "Тегін" : new Intl.NumberFormat(LOCALE()).format(Math.round(n)) + " ₸");
const cat = (c) => meta?.categories?.[c] || c;
const unitName = (u) => meta?.units?.[u] || u;
const orgType = (t) => meta?.donor_types?.[t] || meta?.receiver_types?.[t] || (t === "admin" ? "Әкімші" : t);
const shortAddr = (a) => String(a || "").replace(/^Астана,\s*/, "");
// 2GIS: дүкеннің өз беті болса — бірден соны ашамыз, әйтпесе мекенжай бойынша іздеу (карта дүкен нүктесінде)
const mapLink = (a, url, lat, lon) => url || `https://2gis.kz/astana/search/${encodeURIComponent(a || "")}${lat && lon ? `?m=${lon}%2C${lat}%2F17` : ""}`;
const discount = (o) => (o.old_price && o.old_price > o.price ? Math.round((1 - o.price / o.old_price) * 100) : 0);
const fmtDT = (s) => (s ? new Date(s).toLocaleString(LOCALE(), { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }) : "—");
const fmtD = (s) => new Date(s).toLocaleDateString(LOCALE());
const hhmm = (d) => d.toLocaleTimeString(LOCALE(), { hour: "2-digit", minute: "2-digit" });
const kmText = (km) => (km == null ? "" : km < 1 ? `${Math.round(km * 1000)} м` : `${km.toFixed(1)} км`);
const initials = (s) => String(s || "?").replace(/[«»"']/g, "").trim().split(/\s+/).slice(0, 2).map((w) => w[0]).join("").toUpperCase();

function pickupText(o) {
  const end = new Date(o.pickup_until), now = new Date();
  const hours = (end - now) / 36e5;
  const day = new Date(end); day.setHours(0, 0, 0, 0);
  const today = new Date(); today.setHours(0, 0, 0, 0);
  const dd = Math.round((day - today) / 864e5);
  const when = dd === 0 ? "бүгін" : dd === 1 ? "ертең" : end.toLocaleDateString(LOCALE(), { day: "2-digit", month: "2-digit" });
  const urgent = hours > 0 && hours <= 3;
  const left = urgent ? ` · ${hours < 1 ? Math.max(1, Math.round(hours * 60)) + " мин" : Math.round(hours) + " сағ"} қалды` : "";
  return { text: `${when} ${hhmm(end)} дейін${left}`, urgent };
}

function pic(o, cls = "pic") {
  // Иконка әрқашан фонда тұрады; сурет жүктелмесе (интернет жоқ т.б.) img өшіріледі де, иконка көрінеді
  return `<div class="${cls} c-${esc(o.category)}"><span class="ph">${catIc(o.category)}</span>${o.photo_url
    ? `<img src="${esc(imgSrc(o.photo_url))}" alt="${esc(o.title)}" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()">` : ""}`;
}

function go(v) { if (location.hash !== "#/" + v) location.hash = "#/" + v; else render(); }
const currentView = () => (location.hash.replace(/^#\/?/, "") || (me ? "catalog" : "home")).split("?")[0];

function logout(silent) {
  localStorage.removeItem("token");
  token = null; me = null; chatLog = [];
  if (!silent) toast("Сіз жүйеден шықтыңыз");
  go("home");
}

function myLocation(cb) {
  if (!navigator.geolocation) return toast("Браузер геолокацияны қолдамайды", true);
  navigator.geolocation.getCurrentPosition(
    (p) => cb({ lat: +p.coords.latitude.toFixed(5), lon: +p.coords.longitude.toFixed(5) }),
    () => toast("Геолокацияға рұқсат берілмеді", true),
    { timeout: 10000 }
  );
}

const loadingHtml = (t = "Жүктелуде…") => `<div class="loading"><div class="spinner"></div>${t}</div>`;
const emptyHtml = (icon, t, extra = "") => `<div class="empty"><span class="e">${ic(icon)}</span>${t}${extra}</div>`;

// ---------- Модаль ----------
function openModal(html) {
  const m = $("#modal");
  m.innerHTML = `<div class="box">${html}</div>`;
  m.hidden = false;
  document.body.style.overflow = "hidden";
}
function closeModal() {
  $("#modal").hidden = true;
  $("#modal").innerHTML = "";
  document.body.style.overflow = "";
}
$("#modal").addEventListener("click", (e) => { if (e.target.id === "modal" || e.target.closest("[data-close]")) closeModal(); });
document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeModal(); });

// ---------- Ұсыныс карточкасы ----------
function offerCard(o, { actions = null, statusTag = false } = {}) {
  offerCache.set(o.id, o);
  const d = discount(o), p = pickupText(o);
  const canClaim = me?.role === "receiver" && o.status === "available";
  const acts = actions ?? (canClaim ? `<button class="btn" data-claim="${o.id}">${ic("bag")} Брондау</button>` : "");
  const st = STATUS[o.status] || [o.status, "gray"];
  return `
  <article class="offer" data-open="${o.id}">
    ${pic(o)}
      <div class="tl"><span class="tag">${catIc(o.category)} ${esc(cat(o.category))}</span>${statusTag ? `<span class="tag ${st[1]}">${st[0]}</span>` : ""}</div>
      <div class="tr">${o.price === 0 ? '<span class="free">ТЕГІН</span>' : d ? `<span class="disc">−${d}%</span>` : ""}</div>
    </div>
    <div class="body">
      ${o.reason ? `<span class="reason">${ic("check")} ${esc(o.reason)}</span>` : ""}
      <h3>${esc(o.title)}</h3>
      <div class="store">${typeIc(o.donor_type)} ${esc(o.donor_name)}</div>
      ${o.donor_address ? `<div class="addr">${ic("pin")}<span>${esc(shortAddr(o.donor_address))}${o.distance_km != null ? ` · <b>${kmText(o.distance_km)}</b>` : ""}</span></div>` : ""}
      ${o.status === "available" || o.status === "reserved" ? `<div class="time ${p.urgent ? "urgent" : ""}">${ic("clock")} ${p.text}</div>` : ""}
      <div class="price-row">
        <span class="price ${o.price === 0 ? "free-t" : ""}">${money(o.price)}</span>
        ${d ? `<span class="old">${money(o.old_price)}</span>` : ""}
        <span class="qty">${o.quantity} ${esc(unitName(o.unit))}</span>
      </div>
      ${acts ? `<div class="acts">${acts}</div>` : ""}
    </div>
  </article>`;
}

function openOffer(id) {
  const o = offerCache.get(+id);
  if (!o) return;
  const d = discount(o), p = pickupText(o);
  const canClaim = me?.role === "receiver" && o.status === "available";
  const row = (icon, k, v) => `<span class="ii">${ic(icon)}</span><div><span class="k">${k}</span>${v}</div>`;
  openModal(`
    ${pic(o)}<button class="x" data-close title="Жабу">${ic("x")}</button></div>
    <div class="in">
      <div class="chips" style="margin-bottom:8px"><span class="tag">${catIc(o.category)} ${esc(cat(o.category))}</span>
        ${o.price === 0 ? `<span class="tag">${ic("gift")} Тегін</span>` : d ? `<span class="tag org">${ic("percent")} −${d}% жеңілдік</span>` : ""}</div>
      <h2>${esc(o.title)}</h2>
      ${o.description ? `<p class="mut" style="margin:0">${esc(o.description)}</p>` : ""}
      <div class="info">
        ${row("store", "Сатушы", `<b>${esc(o.donor_name)}</b> · ${esc(orgType(o.donor_type))}`)}
        ${o.donor_address ? row("pin", `Мекенжай${o.distance_km != null ? " · " + kmText(o.distance_km) + " сізден" : ""}`,
          `${esc(o.donor_address)}<br><a href="${mapLink(o.donor_address, o.donor_map_url, o.lat, o.lon)}" target="_blank" rel="noopener">2GIS картадан ашу ${ic("ext")}</a>`) : ""}
        ${row("clock", "Алып кету уақыты", `${o.pickup_from ? fmtDT(o.pickup_from) + " – " : ""}${fmtDT(o.pickup_until)} <span class="mut">(${p.text})</span>`)}
        ${row("box", "Саны", `${o.quantity} ${esc(unitName(o.unit))}`)}
        ${row("calendar", "Жарамдылық мерзімі (сатушы көрсеткен)", fmtD(o.expires_at))}
        ${row("snow", "Сақтау шарты", esc(o.storage_conditions))}
        ${o.donor_phone ? row("phone", "Телефон", `<a href="tel:${esc(o.donor_phone)}">${esc(o.donor_phone)}</a>`) : ""}
      </div>
      <div style="display:flex;align-items:center;gap:12px;border-top:1px solid var(--bd);padding-top:16px;flex-wrap:wrap">
        <div><span class="price ${o.price === 0 ? "free-t" : ""}" style="font-size:26px">${money(o.price)}</span> ${d ? `<span class="old">${money(o.old_price)}</span>` : ""}</div>
        <div style="margin-left:auto;display:flex;gap:8px">
          ${canClaim ? `<button class="btn big" data-claim="${o.id}">${ic("bag")} Брондау</button>` : ""}
          ${!me ? `<button class="btn big" data-go="register">Брондау үшін тіркеліңіз ${ic("arrow")}</button>` : ""}
        </div>
      </div>
      <p class="small mut" style="margin:12px 0 0;display:flex;gap:6px">${ic("shield")} Алған кезде өнімнің жарамдылық мерзімі мен күйін өзіңіз тексеріңіз.</p>
    </div>`);
}

async function claim(id, btn) {
  if (!confirm("Бұл өнімді броньдайсыз ба? Көрсетілген уақыт ішінде барып алуыңыз керек.")) return;
  if (btn) btn.disabled = true;
  try {
    await api(`/offers/${id}/claim`, { method: "POST" });
    closeModal();
    toast("Броньдалды! Мекенжай мен телефон «Брондарым» бөлімінде");
    render();
  } catch (e) { toast(e.message, true); if (btn) btn.disabled = false; }
}

// Ортақ басу өңдеушісі
document.addEventListener("click", (e) => {
  const c = e.target.closest("[data-claim]");
  if (c) { e.stopPropagation(); return claim(c.dataset.claim, c); }
  const g = e.target.closest("[data-go]");
  if (g) { e.preventDefault(); closeModal(); return go(g.dataset.go); }
  const s = e.target.closest("[data-store]");
  if (s) { e.stopPropagation(); Object.assign(filters, { store: s.dataset.store }); return go("catalog"); }
  if (e.target.closest("button, a, input, select, textarea, label")) return;
  const o = e.target.closest("[data-open]");
  if (o) openOffer(o.dataset.open);
});

// ---------- Header ----------
function tabsFor(role) {
  const common = [["catalog", "bag", "Өнімдер"], ["stores", "store", "Дүкендер"], ["assistant", "bot", "AI көмекші"]];
  if (role === "donor") return [...common, ["mine", "box", "Ұсыныстарым"], ["create", "plus", "Жаңа ұсыныс"], ["notifs", "bell", "Хабарламалар"], ["stats", "chart", "Статистика"]];
  if (role === "receiver") return [...common, ["claims", "receipt", "Брондарым"], ["notifs", "bell", "Хабарламалар"], ["stats", "chart", "Статистика"]];
  return [...common, ["stats", "chart", "Статистика"]];
}

const commons = (f, w = 1280) => `https://commons.wikimedia.org/wiki/Special:FilePath/${encodeURIComponent(f)}?width=${w}`;
const bgImg = (f, w) => `background-image:url('${commons(f, w)}')`;

// Тіл ауыстырғыш: жасыл батырмада ағымдағы тіл, астында қалған тілдер ашылады
const langSwitch = () => `<div class="lang-dd no-tr">
  <button class="lang-cur" type="button" aria-haspopup="true">${LANGS[LANG]}</button>
  <div class="lang-menu">${Object.entries(LANGS).filter(([k]) => k !== LANG).map(([k, l]) => `<button type="button" data-lang="${k}">${l}</button>`).join("")}</div>
</div>`;
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-lang]");
  if (b) { e.preventDefault(); return setLang(b.dataset.lang); }
  const cur = e.target.closest(".lang-cur");
  $$(".lang-dd.open").forEach((d) => { if (!cur || !d.contains(cur)) d.classList.remove("open"); });
  if (cur) cur.parentElement.classList.toggle("open");
});

function renderHeader(view) {
  const top = $("#top");
  const brand = `<div class="brand" data-go="${me ? "catalog" : "home"}"><span class="logo">${ic("leaf")}</span><div>Qaldyq <b>Zero</b><small>тағамды құтқару платформасы</small></div></div>`;
  const util = me
    ? `<a href="#/stores" class="hide-m"><span class="circ">${ic("pin")}</span>Дүкендер</a>
       <a href="#/assistant" class="hide-m"><span class="circ">${ic("chat")}</span>Көмекші</a>
       ${langSwitch()}
       <span class="sp"></span>
       <span class="who">${esc(me.org_name)} · <b>${esc(orgType(me.org_type))}</b></span>
       <button class="lnk" id="lo">${ic("logout")} Шығу</button>`
    : `<button class="lnk hide-m" data-scroll="offers"><span class="circ">${ic("bag")}</span>Бүгінгі өнімдер</button>
       <button class="lnk hide-m" data-scroll="faq"><span class="circ">${ic("info")}</span>Сұрақ-жауап</button>
       ${langSwitch()}
       <span class="sp"></span>
       <a href="#/login">${ic("login")} Жүйеге кіру</a>
       <a href="#/register"><span class="circ">${ic("plus")}</span>Тіркелу</a>`;
  let nav;
  if (me) {
    nav = tabsFor(me.role).map(([k, , l]) => `<button class="${view === k ? "on" : ""}" data-go="${k}">${l}${k === "notifs" && unread ? `<span class="badge">${unread}</span>` : ""}</button>`).join("");
  } else {
    nav = [["home", "Басты бет"], ["offers", "Өнімдер"], ["partners", "Дүкендер"], ["how", "Қалай жұмыс істейді"], ["faq", "Сұрақ-жауап"]]
      .map(([k, l]) => `<button class="${k === "home" && view === "home" ? "on" : ""}" ${k === "home" ? 'data-go="home"' : `data-scroll="${k}"`}>${l}</button>`).join("");
  }
  top.innerHTML = `<div class="util"><div class="wrap util-in">${util}</div></div>
    <div class="mainbar"><div class="wrap mainbar-in">${brand}<nav class="nav">${nav}</nav></div></div>`;
  const lo = $("#lo");
  if (lo) lo.onclick = () => logout();
}

function renderFooter() {
  const links = me
    ? tabsFor(me.role).map(([k, , l]) => `<button data-go="${k}">${l}</button>`)
    : [`<button data-go="home">Басты бет</button>`, `<button data-scroll="offers">Өнімдер</button>`, `<button data-scroll="partners">Дүкендер</button>`,
       `<button data-scroll="how">Қалай жұмыс істейді</button>`, `<button data-scroll="faq">Сұрақ-жауап</button>`, `<button data-go="register">Тіркелу</button>`];
  const cols = [[], [], []];
  links.forEach((l, i) => cols[i % 3].push(l));
  $("#foot").innerHTML = `<div class="wrap">
    <div class="foot-cols">${cols.map((c) => `<div>${c.join("")}</div>`).join("")}
      <div class="foot-org"><span class="circ">${ic("leaf")}</span><div><b>Qaldyq Zero</b><br>Астана қаласындағы дүкендер мен кафелердің артылған жарамды өнімдерін тұрғындар мен қайырымдылық қорларына жеткізу платформасы.</div></div>
    </div>
  </div>`;
}

// Басты беттегі бөлімдерге жылжу
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-scroll]");
  if (!b) return;
  e.preventDefault();
  const go2 = () => { const el = document.getElementById(b.dataset.scroll); if (el) window.scrollTo({ top: el.offsetTop - 110, behavior: "smooth" }); };
  if (currentView() !== "home" || me) { location.hash = "#/home"; setTimeout(go2, 400); } else go2();
});

// ---------- Негізгі render ----------
async function render() {
  closeModal();
  let view = currentView();
  const app = $("#app");
  const publicViews = ["home", "login", "register"];
  if (!me && !publicViews.includes(view)) { view = "home"; history.replaceState(null, "", "#/home"); }
  if (me && publicViews.includes(view)) { view = "catalog"; history.replaceState(null, "", "#/catalog"); }
  if (me) {
    const allowed = tabsFor(me.role).map((t) => t[0]);
    if (!allowed.includes(view)) { view = "catalog"; history.replaceState(null, "", "#/catalog"); }
    try { unread = (await api("/notifications/unread-count")).count; } catch (_) {}
    if (!me) return; // 401 болса logout болды
  }
  const authPage = view === "login" || view === "register";
  document.body.className = (me ? "" : "landing") + (authPage ? " auth-page" : "");
  app.className = view === "home" || view === "login" || view === "register" ? "wide" : "";
  document.title = { kk: "Qaldyq Zero — жарамды тағамды құтқару", ru: "Qaldyq Zero — спасение качественной еды", en: "Qaldyq Zero — rescuing good food" }[LANG];
  document.documentElement.lang = LANG;
  renderHeader(view);
  renderFooter();
  clearInterval(window._slider);
  window.scrollTo(0, 0);
  const fn = { home: renderHome, login: renderLogin, register: renderRegister, catalog: renderCatalog, stores: renderStores, assistant: renderAssistant,
    mine: renderMine, create: renderCreate, claims: renderClaims, notifs: renderNotifs, stats: renderStats }[view];
  app.innerHTML = loadingHtml();
  try { await fn(app); } catch (e) { app.innerHTML = `<div class="wrap" style="padding-top:30px"><div class="warn">${ic("alert")} ${esc(e.message)}</div></div>`; }
}

async function init() {
  try { meta = await (await fetch(API + "/meta")).json(); } catch (_) { meta = null; }
  if (!meta) {
    $("#app").innerHTML = `<div class="wrap" style="padding-top:40px"><div class="warn">${ic("alert")} Серверге қосылу мүмкін болмады (${esc(API)}). <code>docker compose up --build</code> іске қосылғанын тексеріңіз.</div></div>`;
    return;
  }
  if (token) {
    try { me = await api("/auth/me"); } catch (_) { token = null; me = null; localStorage.removeItem("token"); }
  }
  if (me) coords = { lat: me.lat, lon: me.lon };
  window.addEventListener("hashchange", render);
  render();
}

// ================= Басты бет =================
const SLIDES = [
  { img: "Vegetable_harvest.jpg", t: 'Тағамды <span class="gr">құтқар</span>', p: "Дүкендер мен кафелердің бүгін сатылмай қалған жарамды өнімдері — жеңілдікпен немесе тегін" },
  { img: "Weißbrot-1.jpg", t: 'Арзан. <span class="gr">Жақын.</span>', p: "Астананың барлық аудандарындағы наубайхана, кафе, дүкен және фермерлер бір жерде" },
  { img: "Urazmat-Plov.jpg", t: 'Қоқысқа <span class="gr">емес</span>', p: "Әр құтқарылған килограмм — үнемделген ақша және таза қала" },
];

const FAQ = [
  ["Өнімді қалай алуға болады?", "Тіркеліп, «Өнімдер» бөлімінен керегін таңдаңыз да, «Брондау» батырмасын басыңыз. Дүкеннің мекенжайы мен телефоны «Брондарым» бөлімінде шығады. Көрсетілген уақыт ішінде барып алыңыз."],
  ["Төлем қалай жасалады?", "Сайтта төлем жасалмайды. Ақылы өнімнің ақысын алған кезде дүкенде тікелей төлейсіз. Тегін өнімдер ақысыз беріледі."],
  ["Жеткізу бар ма?", "Жоқ, өнімді дүкеннен өзіңіз алып кетесіз. Сайт ең жақын дүкендерді қашықтығымен көрсетеді."],
  ["Өнімдердің сапасына кім жауап береді?", "Жарамдылық мерзімі мен сақтау шартын дүкен өзі көрсетеді және жариялау кезінде қауіпсіздікті растайды. Мерзімі өткен ұсыныстар автоматты түрде жасырылады. Алған кезде өнімді өзіңіз де тексеріңіз."],
  ["Дүкен немесе кафе қалай қосылады?", "«Тіркелу» бетінде «Дүкен / кафе» рөлін таңдаңыз. Содан кейін өнімнің суретін жүктеп немесе бір сөйлеммен сипаттап, бірнеше секундта жариялай аласыз."],
];

async function renderHome(app) {
  let s = { available_offers: 0, stores: 0, saved_kg_estimate: 0, preview: [], top_stores: [] };
  try { s = await api("/public/summary"); } catch (_) {}
  s.preview.forEach((o) => offerCache.set(o.id, o));
  const photoCard = (o) => {
    const d = discount(o), p = pickupText(o);
    return `<div class="photo-card" data-open="${o.id}">${pic(o)}</div>
      <span class="flag">${o.price === 0 ? '<span class="free">ТЕГІН</span>' : d ? `<span class="disc">−${d}%</span>` : ""}</span>
      <div class="cap"><h3>${esc(o.title)}</h3><div class="meta"><span>${esc(o.donor_name)}</span></div><span class="line"></span>
        <div class="meta"><b>${money(o.price)}</b>${d ? `<s>${money(o.old_price)}</s>` : ""}<span>${p.text}</span></div></div></div>`;
  };
  const sideItem = (st, i) => `<a class="side-item" href="${mapLink(st.address, st.map_url, st.lat, st.lon)}" target="_blank" rel="noopener">
      <div class="tile ${i % 2 ? "l" : ""}">${typeIc(st.org_type)}</div>
      <div><div class="d">${st.offers_count} өнім${st.free_count ? ` · ${st.free_count} тегін` : ""}</div><h4>${esc(st.org_name)}</h4><div class="s">${esc(shortAddr(st.address))}</div></div></a>`;
  app.innerHTML = `
  <section class="hero">
    ${SLIDES.map((sl, i) => `<div class="slide ${i === 0 ? "on" : ""}" style="${bgImg(sl.img)}"><div class="slide-in">
      <h1>${sl.t}</h1><span class="line"></span><p>${sl.p}</p>
      <div><button class="btn big" data-go="register">Тіркелу ${ic("longr")}</button></div></div></div>`).join("")}
    <div class="slide-nav"><button id="sp" aria-label="Алдыңғы">${ic("longl")}</button><span id="sc">01<small>/0${SLIDES.length}</small></span><button id="sn" aria-label="Келесі">${ic("longr")}</button></div>
  </section>

  <section class="section"><div class="wrap">
    <div class="numbers">
      <div><b>${s.available_offers}</b><span>өнім қазір қолжетімді</span></div>
      <div><b>${s.stores}</b><span>серіктес дүкен, кафе және наубайхана</span></div>
      <div><b>${s.saved_kg_estimate}</b><span>кг тағам құтқарылды</span></div>
      <div><b>5</b><span>Астана ауданы қамтылған</span></div>
    </div>
  </div></section>

  <section class="section gray" id="offers"><div class="wrap press">
    <div>
      <h2 class="sec-title">Бүгінгі ұсыныстар</h2>
      ${s.preview.length ? `<div class="photo-grid">${s.preview.slice(0, 4).map(photoCard).join("")}</div>` : `<p>Қазір қолжетімді ұсыныс жоқ.</p>`}
      <div class="press all"><button class="more" data-go="register">Барлық өнімдер ${ic("longr")}</button></div>
    </div>
    <div id="partners">
      <h2 class="sec-title">Серіктестер</h2>
      <div class="side-list">${s.top_stores.slice(0, 6).map(sideItem).join("") || '<p class="small">Серіктестер жоқ</p>'}</div>
      <p class="small mut" style="margin-top:12px">Дүкендер — Астанадағы нақты орындар. Өнімдер мен бағалар — демо мысал.</p>
    </div>
  </div></section>

  <section class="section" id="how"><div class="wrap">
    <h2 class="sec-title">Қалай жұмыс істейді</h2>
    <div class="steps">
      <div class="step"><div class="n">01</div><h3>Табыңыз</h3><p>Өнімдерді қашықтық, баға, санат және дүкен бойынша сүзіңіз. Әр дүкеннің мекенжайы көрсетілген.</p></div>
      <div class="step"><div class="n">02</div><h3>Брондаңыз</h3><p>Бір батырмамен брондаңыз — дүкенге хабарлама барады, сізге мекенжай мен телефон көрінеді.</p></div>
      <div class="step"><div class="n">03</div><h3>Алып кетіңіз</h3><p>Көрсетілген уақыт ішінде дүкенге барып, өнімді алыңыз. Төлем — орнында.</p></div>
    </div>
  </div></section>

  <section class="section gray"><div class="wrap partner">
    <div class="partner-card"><span class="big-i">${ic("user")}</span><h3>Тұрғындарға</h3><p>Нан, сүт, жеміс-көкөніс және дайын тағамды 50–70% арзан алыңыз.</p><button class="btn" data-go="register">Тіркелу</button></div>
    <div class="partner-card dark"><span class="big-i">${ic("store")}</span><h3>Дүкендер мен кафелерге</h3><p>Артылған өнімді тастамай, бірнеше секундта жариялаңыз. Жақын маңдағы алушылар бірден хабарлама алады.</p><button class="btn" data-go="register">Серіктес болу</button></div>
  </div></section>

  <section class="section" id="faq"><div class="wrap">
    <h2 class="sec-title">Жиі қойылатын сұрақтар</h2>
    <div class="faq">${FAQ.map(([q, a]) => `<details><summary>${ic("chevd")}${q}</summary><p>${a}</p></details>`).join("")}</div>
    <div class="faq-more"><button class="more" data-go="register">Басқа сұрақтар — сайттағы көмекшіден ${ic("chevr")}</button></div>
  </div></section>

  <section class="search-band" style="${bgImg("Shiny_red_apples.jpg")}"><div class="wrap">
    <h2 class="band-title">Өнімді <span class="gr">табу</span></h2><span class="line g"></span>
    <p>Өнімнің атын жазыңыз — нан, сүт, алма, палау</p>
    <form class="band-search" id="bs"><input id="bq" placeholder="Мысалы: нан"><button aria-label="Іздеу">${ic("search")}</button></form>
  </div></section>`;

  // Слайдер
  const slides = $$(".slide"); let cur = 0;
  const show = (n) => { cur = (n + slides.length) % slides.length; slides.forEach((x, i) => x.classList.toggle("on", i === cur)); $("#sc").innerHTML = `0${cur + 1}<small>/0${slides.length}</small>`; };
  $("#sp").onclick = () => { show(cur - 1); restart(); };
  $("#sn").onclick = () => { show(cur + 1); restart(); };
  const restart = () => { clearInterval(window._slider); window._slider = setInterval(() => show(cur + 1), 6000); };
  restart();
  $("#bs").onsubmit = (e) => { e.preventDefault(); filters.q = $("#bq").value.trim(); toast("Іздеу үшін жүйеге кіріңіз"); go("login"); };
}

function storeCard(st, publicMode = false) {
  return `
  <div class="card store-card">
    <div class="head">
      <div class="store-ic" style="background:${TYPE_BG[st.org_type] || "#eef1ef"};color:${TYPE_FG[st.org_type] || "var(--mut)"}">${typeIc(st.org_type)}</div>
      <div style="min-width:0"><h3>${esc(st.org_name)}</h3><span class="mut small">${esc(orgType(st.org_type))}${st.distance_km != null ? ` · ${kmText(st.distance_km)} сізден` : ""}</span></div>
    </div>
    ${st.address ? `<div class="addr-box">${ic("pin")}<div style="flex:1">${esc(shortAddr(st.address))}</div><a href="${mapLink(st.address, st.map_url, st.lat, st.lon)}" target="_blank" rel="noopener">Картада ${ic("ext")}</a></div>` : ""}
    <div class="facts">
      <span class="tag ${st.offers_count ? "" : "gray"}">${ic("bag")} ${st.offers_count ? `${st.offers_count} өнім бар` : "Қазір өнім жоқ"}</span>
      ${st.min_price != null && st.offers_count ? `<span class="tag org">${ic("tag")} ${st.min_price === 0 ? "тегін өнім бар" : money(st.min_price) + " бастап"}</span>` : ""}
      ${st.free_count ? `<span class="tag">${ic("gift")} ${st.free_count} тегін</span>` : ""}
      ${st.phone ? `<span class="tag gray">${ic("phone")} ${esc(st.phone)}</span>` : ""}
    </div>
    ${publicMode ? "" : `<button class="btn ${st.offers_count ? "" : "sec"}" data-store="${st.id}" ${st.offers_count ? "" : "disabled"}>Өнімдерін көру ${ic("arrow")}</button>`}
  </div>`;
}

// ================= Кіру =================
function authShell(inner) {
  const li = (icon, t) => `<li><span class="i-box">${ic(icon)}</span>${t}</li>`;
  return `<div class="auth-wrap">
    <div class="auth-side" style="${bgImg("Bunch_of_bananas_on_sale.jpg")}">
      <h2>Тағамды <span class="gr">құтқар</span></h2><span class="line"></span>
      <p>Астанадағы дүкендер мен кафелердің артылған жарамды өнімдері — жақын маңдағы тұрғындар мен қайырымдылық қорларына.</p>
      <ul>${li("tag", "Жеңілдікпен немесе тегін")}${li("pin", "Нақты мекенжай және қашықтық")}${li("chat", "Сайт бойынша көмекші")}${li("heart", "Қорларға басымдық")}</ul>
    </div>
    <div class="auth-main">
      <div class="auth-top">
        <div class="brand" data-go="home"><span class="logo">${ic("leaf")}</span><div>Qaldyq <b>Zero</b><small>тағамды құтқару платформасы</small></div></div>
        <div class="auth-top-r"><button class="more" data-go="home">${ic("longl")} Басты бет</button>${langSwitch()}</div>
      </div>
      <div class="auth-box">${inner}</div>
    </div>
  </div>`;
}

function afterAuth(res) {
  token = res.access_token; me = res.user;
  localStorage.setItem("token", token);
  coords = { lat: me.lat, lon: me.lon };
  toast(`Қош келдіңіз, ${me.org_name}!`);
  go("catalog");
}

async function renderLogin(app) {
  app.innerHTML = authShell(`
    <h2 class="sec-title">Жүйеге кіру</h2>
    <form id="f">
      <label class="l">Логин</label><div class="inp">${ic("user")}<input name="username" required minlength="3" autocomplete="username" placeholder="мысалы: aigerim"></div>
      <label class="l">Құпия сөз</label><div class="inp">${ic("shield")}<input name="password" type="password" required minlength="6" autocomplete="current-password" placeholder="••••••"></div>
      <button class="btn big w" style="margin-top:20px">${ic("login")} Кіру</button>
    </form>
    <p class="mut" style="text-align:center">Аккаунт жоқ па? <a href="#/register">Тіркелу</a></p>
    <div class="demo-acc"><b>Демо аккаунттар</b> (құпия сөз: demo123)<br>
      <button data-demo="buyer1">${ic("user")} Сатып алушы</button><button data-demo="charity1">${ic("heart")} Қор</button>
      <button data-demo="bakery1">${ic("wheat")} Наубайхана</button><button data-demo="store1">${ic("store")} Дүкен</button><button data-demo="cafe1">${ic("coffee")} Кафе</button>
    </div>`);
  const f = $("#f");
  $$("[data-demo]").forEach((b) => (b.onclick = () => { f.username.value = b.dataset.demo; f.password.value = "demo123"; f.requestSubmit(); }));
  f.onsubmit = async (e) => {
    e.preventDefault();
    const btn = f.querySelector("button.btn");
    btn.disabled = true;
    try { afterAuth(await api("/auth/login", { method: "POST", json: { username: f.username.value.trim(), password: f.password.value } })); }
    catch (err) { toast(err.message, true); btn.disabled = false; }
  };
}

// ================= Тіркелу =================
async function renderRegister(app) {
  let role = "buyer";
  let geo = null;
  const districts = meta.districts || {};
  const draw = () => {
    const biz = role === "business", charity = role === "charity";
    app.innerHTML = authShell(`
      <h2 class="sec-title">Тіркелу</h2>
      <label class="l">Сіз кімсіз?</label>
      <div class="roles">
        <button type="button" class="role ${role === "buyer" ? "on" : ""}" data-role="buyer"><span class="e">${ic("user")}</span><b>Сатып алушы</b><span>арзан өнім алу</span></button>
        <button type="button" class="role ${charity ? "on" : ""}" data-role="charity"><span class="e">${ic("heart")}</span><b>Қайырымдылық</b><span>тегін алу</span></button>
        <button type="button" class="role ${biz ? "on" : ""}" data-role="business"><span class="e">${ic("store")}</span><b>Дүкен / кафе</b><span>өнім беру</span></button>
      </div>
      <form id="f" autocomplete="on">
        ${biz ? `<label class="l">Бизнес түрі</label><select name="org_type">${Object.entries(meta.donor_types).map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join("")}</select>` : ""}
        <label class="l">${biz ? "Дүкен / кафе атауы" : charity ? "Ұйым атауы" : "Атыңыз"}</label>
        <input name="org_name" required minlength="2" placeholder="${biz ? "мысалы: «Береке» дүкені" : charity ? "мысалы: «Мейірім» қоры" : "мысалы: Айгерім"}">
        <div class="row">
          <div><label class="l">Логин</label><input name="username" required minlength="3" pattern="[A-Za-z0-9_.\\-]+" title="Латын әріптері, сандар, _ . -" autocomplete="username" placeholder="latyn_harip"></div>
          <div><label class="l">Құпия сөз</label><input name="password" type="password" required minlength="6" autocomplete="new-password" placeholder="кемінде 6 таңба"></div>
        </div>
        <div class="row">
          <div><label class="l">Телефон</label><input name="phone" type="tel" placeholder="+7 7__ ___ __ __"></div>
          <div><label class="l">Email <span class="mut">(міндетті емес)</span></label><input name="email" type="email" placeholder="mail@example.com"></div>
        </div>
        <label class="l">Мекенжай</label>
        <div class="row">
          <div><select name="district" required>${Object.entries(districts).map(([k, d]) => `<option value="${k}">${esc(d.name)}</option>`).join("")}</select></div>
          <div><input name="street" required placeholder="Көше, үй (мысалы: Абай даңғылы, 10)"></div>
        </div>
        <div style="display:flex;align-items:center;gap:10px;margin-top:10px;flex-wrap:wrap">
          <button type="button" class="btn sec sm" id="geo">${ic("nav")} Нақты орнымды анықтау</button>
          <span id="geoInfo" class="${geo ? "geo-ok" : "small mut"}">${geo ? ic("check") + " Орналасу анықталды" : "міндетті емес — қашықтықты дәлірек есептеу үшін"}</span>
        </div>
        ${charity ? `<label class="l">Қандай өнімдерді қабылдайсыз? <span class="mut">(бос қалса — барлығы)</span></label>
          <div class="chips">${Object.entries(meta.categories).filter(([k]) => k !== "raw_meat_fish").map(([k, v]) => `<label class="chip"><input type="checkbox" name="ac" value="${k}" hidden> ${catIc(k)} ${esc(v)}</label>`).join("")}</div>` : ""}
        <button class="btn big w" style="margin-top:22px">Тіркелу және кіру ${ic("arrow")}</button>
      </form>
      <p class="mut" style="text-align:center">Аккаунт бар ма? <a href="#/login">Кіру</a></p>`);
    $$("[data-role]").forEach((b) => (b.onclick = () => { role = b.dataset.role; draw(); }));
    $$(".chips label.chip").forEach((l) => l.querySelector("input").addEventListener("change", (e) => l.classList.toggle("on", e.target.checked)));
    $("#geo").onclick = () => myLocation((c) => { geo = c; $("#geoInfo").className = "geo-ok"; $("#geoInfo").innerHTML = ic("check") + " Орналасу анықталды"; });
    const f = $("#f");
    f.onsubmit = async (e) => {
      e.preventDefault();
      const btn = f.querySelector("button.big");
      btn.disabled = true;
      const dist = districts[f.district.value] || { name: "", lat: 51.1694, lon: 71.4491 };
      // Аудан орталығынан сәл ығыстыру — бір аудандағы адамдардың қашықтығы бірдей болмауы үшін
      const jitter = () => (Math.random() - 0.5) * 0.012;
      const loc = geo || { lat: +(dist.lat + jitter()).toFixed(5), lon: +(dist.lon + jitter()).toFixed(5) };
      try {
        afterAuth(await api("/auth/register", { method: "POST", json: {
          username: f.username.value.trim(), password: f.password.value, org_name: f.org_name.value.trim(),
          org_type: role === "business" ? f.org_type.value : role,
          email: f.email.value.trim() || null, phone: f.phone.value.trim() || null,
          address: `Астана, ${dist.name}, ${f.street.value.trim()}`,
          lat: loc.lat, lon: loc.lon,
          accepted_categories: $$("input[name=ac]:checked", f).map((x) => x.value),
        } }));
      } catch (err) { toast(err.message, true); btn.disabled = false; }
    };
  };
  draw();
}

// ================= Каталог =================
let storesCache = null;
async function getStores() {
  const p = new URLSearchParams();
  if (coords) { p.set("lat", coords.lat); p.set("lon", coords.lon); }
  storesCache = await api("/stores?" + p);
  return storesCache;
}

function activeFilterCount() {
  const f = filters;
  return [f.q, f.category, f.store, f.dtype, f.minP, f.maxP, f.free, f.radius].filter(Boolean).length;
}

async function renderCatalog(app) {
  const stores = await getStores().catch(() => []);
  const cats = Object.entries(meta.categories).filter(([k]) => k !== "raw_meat_fish");
  const secT = (icon, t) => `<div class="sec-t">${ic(icon)} ${t}</div>`;
  app.innerHTML = `
  <div class="page-head">
    <div><h2>Өнімдер</h2><p>Жақын маңдағы жеңілдіктегі және тегін өнімдер</p></div>
    <button class="btn sec filter-toggle" id="ft">${ic("sliders")} Сүзгілер <span class="badge" id="fcount" ${activeFilterCount() ? "" : "hidden"}>${activeFilterCount()}</span></button>
  </div>
  <div class="catalog">
    <aside class="card filters" id="filters">
      <h3>Сүзгілер <button class="btn ghost sm" id="reset">Тазалау</button></h3>
      <div class="search" style="margin-top:10px">${ic("search")}<input id="fq" value="${esc(filters.q)}" placeholder="Нан, сүт, хлеб, дүкен атауы…"></div>

      ${secT("pin", "Орналасу")}
      <div class="loc"><span>${me.address ? esc(shortAddr(me.address)) : "Менің мекенжайым"}</span><button class="btn ghost sm" id="fg" title="GPS арқылы анықтау">${ic("nav")} GPS</button></div>
      <label class="l">Қашықтық</label>
      <div class="chips" id="fr">${[["", "Барлығы"], ["1", "1 км"], ["3", "3 км"], ["5", "5 км"], ["10", "10 км"]].map(([v, l]) => `<button class="chip ${filters.radius === v ? "on" : ""}" data-v="${v}">${l}</button>`).join("")}</div>

      ${secT("tag", "Баға")}
      <label class="switch"><input type="checkbox" id="ff" ${filters.free ? "checked" : ""}> Тек тегін өнімдер</label>
      <div class="row" style="margin-top:10px;grid-template-columns:1fr 1fr">
        <input id="fmin" type="number" min="0" placeholder="от ₸" value="${esc(filters.minP)}" ${filters.free ? "disabled" : ""}>
        <input id="fmax" type="number" min="0" placeholder="до ₸" value="${esc(filters.maxP)}" ${filters.free ? "disabled" : ""}>
      </div>
      <div class="chips" style="margin-top:8px" id="fquick">${[["500", "≤ 500 ₸"], ["1000", "≤ 1000 ₸"], ["2000", "≤ 2000 ₸"]].map(([v, l]) => `<button class="chip ${filters.maxP === v && !filters.minP ? "on" : ""}" data-v="${v}">${l}</button>`).join("")}</div>

      ${secT("box", "Санат")}
      <div class="chips" id="fc"><button class="chip ${!filters.category ? "on" : ""}" data-v="">Барлығы</button>${cats.map(([k, v]) => `<button class="chip ${filters.category === k ? "on" : ""}" data-v="${k}">${catIc(k)} ${esc(v)}</button>`).join("")}</div>

      ${secT("store", "Дүкен")}
      <div class="chips" id="fdt"><button class="chip ${!filters.dtype ? "on" : ""}" data-v="">Барлығы</button>${Object.entries(meta.donor_types).map(([k, v]) => `<button class="chip ${filters.dtype === k ? "on" : ""}" data-v="${k}">${typeIc(k)} ${esc(v)}</button>`).join("")}</div>
      <select id="fs" style="margin-top:10px"><option value="">Барлық дүкендер</option>${stores.map((s) => `<option value="${s.id}" ${String(filters.store) === String(s.id) ? "selected" : ""}>${esc(s.org_name)} (${s.offers_count})</option>`).join("")}</select>
    </aside>

    <section>
      <div id="reco"></div>
      <div class="toolbar">
        <div id="count" class="mut"></div>
        <label class="sort">${ic("sliders")}<select id="sort">
          ${[["distance", "Ең жақыны"], ["price", "Ең арзаны"], ["discount", "Үлкен жеңілдік"], ["pickup", "Тез алу керек"], ["new", "Жаңалары"]].map(([v, l]) => `<option value="${v}" ${filters.sort === v ? "selected" : ""}>${l}</option>`).join("")}
        </select></label>
      </div>
      <div id="list">${loadingHtml()}</div>
    </section>
  </div>`;

  const chipGroup = (id, key) => $$(`#${id} .chip`).forEach((b) => (b.onclick = () => {
    filters[key] = b.dataset.v;
    $$(`#${id} .chip`).forEach((x) => x.classList.toggle("on", x === b));
    load();
  }));
  chipGroup("fr", "radius");
  chipGroup("fc", "category");
  chipGroup("fdt", "dtype");
  $$("#fquick .chip").forEach((b) => (b.onclick = () => {
    const on = !b.classList.contains("on");
    filters.maxP = on ? b.dataset.v : ""; filters.minP = ""; filters.free = false;
    $("#fmax").value = filters.maxP; $("#fmin").value = ""; $("#ff").checked = false; $("#fmin").disabled = $("#fmax").disabled = false;
    $$("#fquick .chip").forEach((x) => x.classList.toggle("on", on && x === b));
    load();
  }));
  let tq;
  $("#fq").oninput = (e) => { clearTimeout(tq); tq = setTimeout(() => { filters.q = e.target.value.trim(); load(); }, 350); };
  $("#ff").onchange = (e) => { filters.free = e.target.checked; $("#fmin").disabled = $("#fmax").disabled = filters.free; load(); };
  const priceIn = () => { filters.minP = $("#fmin").value; filters.maxP = $("#fmax").value; $$("#fquick .chip").forEach((x) => x.classList.remove("on")); load(); };
  $("#fmin").onchange = priceIn; $("#fmax").onchange = priceIn;
  $("#fs").onchange = (e) => { filters.store = e.target.value; load(); };
  $("#sort").onchange = (e) => { filters.sort = e.target.value; load(); };
  $("#ft").onclick = () => $("#filters").classList.toggle("open");
  $("#reset").onclick = () => { Object.assign(filters, { q: "", category: "", store: "", dtype: "", minP: "", maxP: "", free: false, radius: "", sort: "distance" }); renderCatalog(app); };
  $("#fg").onclick = () => myLocation((c) => { coords = c; $(".loc span").textContent = "GPS бойынша орналасу"; toast("Орналасу жаңартылды"); load(); });

  async function loadReco() {
    const box = $("#reco");
    if (!box || me.role !== "receiver" || activeFilterCount()) { if (box) box.innerHTML = ""; return; }
    try {
      const p = new URLSearchParams({ limit: 6 });
      if (coords) { p.set("lat", coords.lat); p.set("lon", coords.lon); }
      const list = await api("/offers/recommended?" + p);
      box.innerHTML = list.length ? `<div class="reco"><div class="section-t"><h3>Сізге ұсынылады</h3><span class="mut small">жақын, жеңілдігі көп және тез алу керек өнімдер</span></div>
        <div class="reco-row">${list.map((o) => offerCard(o)).join("")}</div></div>` : "";
    } catch (_) { box.innerHTML = ""; }
  }

  let seq = 0;
  async function load() {
    const my = ++seq;
    const n = activeFilterCount();
    const fc = $("#fcount"); if (fc) { fc.textContent = n; fc.hidden = !n; }
    const p = new URLSearchParams({ sort: filters.sort });
    if (filters.q) p.set("q", filters.q);
    if (filters.category) p.set("category", filters.category);
    if (filters.store) p.set("donor_id", filters.store);
    if (filters.dtype) p.set("donor_type", filters.dtype);
    if (filters.free) p.set("free_only", "true");
    else {
      if (filters.minP !== "") p.set("min_price", filters.minP);
      if (filters.maxP !== "") p.set("max_price", filters.maxP);
    }
    if (coords) { p.set("lat", coords.lat); p.set("lon", coords.lon); if (filters.radius) p.set("radius_km", filters.radius); }
    try {
      const list = await api("/offers?" + p);
      if (my !== seq) return;
      $("#count").innerHTML = `Табылды: <b>${list.length}</b> өнім`;
      $("#list").innerHTML = list.length ? `<div class="grid">${list.map((o) => offerCard(o)).join("")}</div>`
        : emptyHtml("search", "Бұл сүзгілер бойынша өнім табылмады.", `<br><button class="btn sec" style="margin-top:14px" onclick="document.getElementById('reset').click()">Сүзгілерді тазалау</button>`);
      loadReco();
    } catch (e) { if (my === seq) $("#list").innerHTML = `<div class="warn">${ic("alert")} ${esc(e.message)}</div>`; }
  }
  await load();
}

// ================= Дүкендер =================
async function renderStores(app) {
  const list = await getStores();
  const withOffers = list.filter((s) => s.offers_count).length;
  app.innerHTML = `
    <div class="page-head"><div><h2>Дүкендер мен кафелер</h2><p>${list.length} серіктес · қазір ${withOffers} жерде өнім бар · жақыннан алысқа қарай</p></div>
      <div class="search" style="min-width:260px">${ic("search")}<input id="sq" placeholder="Атауы немесе мекенжайы…"></div></div>
    <div class="stores" id="sl"></div>`;
  const draw = (q = "") => {
    const ql = q.toLowerCase();
    const f = list.filter((s) => !ql || (s.org_name + " " + (s.address || "")).toLowerCase().includes(ql));
    $("#sl").innerHTML = f.length ? f.map((s) => storeCard(s)).join("") : emptyHtml("store", "Дүкен табылмады");
  };
  $("#sq").oninput = (e) => draw(e.target.value);
  draw();
}

// ================= AI көмекші =================
function suggestions() {
  if (me.role === "donor") return ["Өнімді қалай тез қосамын?", "Бронь келсе не істеймін?", "Қандай өнімдерді жариялауға болмайды?", "Нан бар ма?", "Қандай дүкендер бар?"];
  return ["Нан бар ма?", "Тегін өнімдер", "500 теңгеге дейін не бар?", "Ең үлкен жеңілдіктер", "Сүт өнімдері керек", "Жеміс-көкөніс", "Не пісіруге болады?", "Қалай брондаймын?", "Төлем қалай жасалады?", "Қандай дүкендер бар?"];
}

function linkRefs(text) {
  return esc(text).replace(/#(\d+)/g, (m, id) => (offerCache.has(+id) ? `<span class="ref" data-open="${id}">${m}</span>` : m));
}

function miniOffer(o) {
  offerCache.set(o.id, o);
  return `<div class="mini" data-open="${o.id}">${pic(o)}</div>
    <div class="t"><b>${esc(o.title)}</b><span class="mut">${esc(o.donor_name)} · ${esc(shortAddr(o.donor_address))}${o.distance_km != null ? " · " + kmText(o.distance_km) : ""}</span></div>
    <div class="p ${o.price === 0 ? "free-t" : ""}">${money(o.price)}</div></div>`;
}

function chatMsgHtml(m) {
  if (m.role === "user") return `<div class="msg me"><div class="bubble">${esc(m.content)}</div></div>`;
  if (m.local) m = { ...m, content: tr(m.content) };
  (m.offers || []).forEach((o) => offerCache.set(o.id, o));
  return `<div class="msg bot"><span class="bot-av">${ic("bot")}</span><div class="msg-col"><div class="bubble">${linkRefs(m.content)}</div>
    ${m.offers?.length ? `<div class="mini-offers">${m.offers.map(miniOffer).join("")}</div>` : ""}</div></div>`;
}

async function renderAssistant(app) {
  if (!chatLog.length) {
    chatLog.push({ role: "assistant", local: true, content: `Сәлем, ${me.org_name}! Мен Qaldyq Zero AI көмекшісімін.\nӨнім атын жазыңыз (мысалы: нан, сүт, алма, палау) — бірден тауып беремін. Сайт бойынша да сұраңыз: брондау, төлем, мекенжайлар, жеңілдіктер.` });
  }
  app.innerHTML = `
  <div class="chat">
    <div class="card chat-main">
      <div class="chat-head"><div class="bot-ic">${ic("bot")}</div><div><b>AI көмекші</b><div class="small mut">Сайт және өнімдер бойынша көмек${chatDemo ? ' · <span class="tag yel">демо режим</span>' : ""}</div></div>
        <button class="btn ghost sm" id="clr" style="margin-left:auto">${ic("trash")} Тазалау</button></div>
      <div class="chat-log" id="log">${chatLog.map(chatMsgHtml).join("")}</div>
      <form class="chat-input" id="cf">
        <textarea id="ci" placeholder="Сұрағыңызды жазыңыз… (Enter — жіберу)" maxlength="2000"></textarea>
        <button class="btn" id="send">${ic("send")} Жіберу</button>
      </form>
    </div>
    <aside class="chat-side">
      <div class="card">
        <h3>${ic("bulb")} Сұрап көріңіз</h3>
        <div class="chips">${suggestions().map((s) => `<button class="chip" data-q="${esc(s)}">${esc(s)}</button>`).join("")}</div>
      </div>
      <div class="card" style="margin-top:16px">
        <h3>${ic("info")} Білу маңызды</h3>
        <p class="small mut" style="margin:0">AI қазіргі өнімдер тізіміне сүйеніп жауап береді. Өнімнің жарамдылық мерзімін алған кезде өзіңіз тексеріңіз. Нөмірі бар өнімді (#12) немесе карточканы басып, толық ақпаратын көріңіз.</p>
      </div>
    </aside>
  </div>`;
  const log = $("#log"), ci = $("#ci"), cf = $("#cf");
  log.scrollTop = log.scrollHeight;
  const send = async (text) => {
    text = text.trim();
    if (!text || send.busy) return;
    send.busy = true;
    chatLog.push({ role: "user", content: text });
    log.insertAdjacentHTML("beforeend", chatMsgHtml(chatLog[chatLog.length - 1]) + `<div class="msg bot" id="typing"><span class="bot-av">${ic("bot")}</span><div class="bubble typing"><i></i><i></i><i></i></div></div>`);
    log.scrollTop = log.scrollHeight;
    ci.value = "";
    $("#send").disabled = true;
    try {
      const msgs = chatLog.filter((m) => !m.local).map((m) => ({ role: m.role, content: m.content.slice(0, 2000) })).slice(-20);
      const body = { messages: msgs, lang: LANG };
      if (coords) Object.assign(body, coords);
      const r = await api("/ai/chat", { method: "POST", json: body });
      if (chatDemo !== r.demo) { chatDemo = r.demo; }
      chatLog.push({ role: "assistant", content: r.reply, offers: r.offers });
    } catch (e) {
      chatLog.push({ role: "assistant", local: true, content: "Қате: " + e.message });
    }
    $("#typing")?.remove();
    log.insertAdjacentHTML("beforeend", chatMsgHtml(chatLog[chatLog.length - 1]));
    log.scrollTop = log.scrollHeight;
    $("#send").disabled = false;
    send.busy = false;
    ci.focus();
  };
  cf.onsubmit = (e) => { e.preventDefault(); send(ci.value); };
  ci.onkeydown = (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(ci.value); } };
  $$("[data-q]").forEach((b) => (b.onclick = () => send(b.textContent.trim())));
  $("#clr").onclick = () => { chatLog = []; renderAssistant(app); };
  ci.focus();
}

// ================= Беруші: менің ұсыныстарым =================
async function renderMine(app) {
  const list = await api("/offers/mine");
  const cnt = (s) => list.filter((o) => o.status === s).length;
  app.innerHTML = `
    <div class="page-head"><div><h2>Менің ұсыныстарым</h2><p>${cnt("available")} белсенді · ${cnt("reserved")} броньдалған · ${cnt("completed")} берілген</p></div>
      <button class="btn" data-go="create">${ic("plus")} Жаңа ұсыныс</button></div>
    ${list.length ? `<div class="grid">${list.map((o) => offerCard(o, { actions: mineActions(o), statusTag: true })).join("")}</div>`
      : emptyHtml("box", "Әзірге ұсыныс жоқ.", `<br><button class="btn" style="margin-top:14px" data-go="create">${ic("plus")} Алғашқы ұсынысты қосу</button>`)}`;
  $$("[data-confirm]", app).forEach((b) => (b.onclick = async (e) => {
    e.stopPropagation();
    if (!confirm("Өнім алушыға берілгенін растайсыз ба?")) return;
    try { await api(`/claims/${b.dataset.confirm}/confirm`, { method: "POST" }); toast("Беру расталды. Рақмет!"); render(); } catch (err) { toast(err.message, true); }
  }));
  $$("[data-cancel]", app).forEach((b) => (b.onclick = async (e) => {
    e.stopPropagation();
    if (!confirm("Ұсынысты жоясыз ба?")) return;
    try { await api(`/offers/${b.dataset.cancel}/cancel`, { method: "POST" }); toast("Ұсыныс жойылды"); render(); } catch (err) { toast(err.message, true); }
  }));
  $$("[data-rec]", app).forEach((b) => (b.onclick = (e) => { e.stopPropagation(); showRecipients(b.dataset.rec); }));
}

function mineActions(o) {
  let a = "";
  if (o.status === "reserved" && o.claim_id) {
    a += `<div class="status-line" style="width:100%">${ic("user")} Броньдаған: <b>${esc(o.claimed_by)}</b></div><button class="btn" data-confirm="${o.claim_id}">${ic("check")} Берілді</button>`;
  } else if (o.status === "completed") {
    a += `<div class="small mut">Алушы: <b>${esc(o.claimed_by || "—")}</b></div>`;
  }
  if (o.status === "available") a += `<button class="btn sec sm" data-rec="${o.id}">${ic("users")} Жақын алушылар</button>`;
  if (o.status === "available" || o.status === "reserved") a += `<button class="btn red sm" data-cancel="${o.id}">${ic("trash")} Жою</button>`;
  return a;
}

async function showRecipients(id) {
  try {
    const list = await api(`/offers/${id}/recipients?radius_km=15`);
    openModal(`<div class="in"><button class="x" data-close style="position:static;float:right">${ic("x")}</button>
      <h2>Жақын маңдағы алушылар</h2><p class="mut">15 км радиуста, сәйкестік рейтингі бойынша</p>
      ${list.length ? list.map((r) => `<div class="notif"><div class="store-ic sm">${typeIc(r.org_type)}</div><div style="flex:1">
        <b>${esc(r.org_name)}</b> <span class="tag gray">${esc(orgType(r.org_type))}</span> ${r.category_match ? `<span class="tag">${ic("check")} санат сәйкес</span>` : ""}
        <div class="small mut">${esc(shortAddr(r.address || ""))} · ${kmText(r.distance_km)} ${r.phone ? "· " + esc(r.phone) : ""}</div></div>
        <div class="tag blue">${r.score}</div></div>`).join("") : emptyHtml("users", "Жақын маңда алушылар табылмады")}</div>`);
  } catch (e) { toast(e.message, true); }
}

// ================= Беруші: жаңа ұсыныс =================
async function renderCreate(app) {
  let aiResult = null, photoUrl = null, mode = "text";
  const localDT = (d) => { const x = new Date(d); x.setMinutes(x.getMinutes() - x.getTimezoneOffset()); return x.toISOString().slice(0, 16); };
  const tomorrow = new Date(Date.now() + 864e5).toISOString().slice(0, 10);
  const cats = Object.entries(meta.categories).filter(([k]) => k !== "raw_meat_fish");
  app.innerHTML = `
  <div class="page-head"><div><h2>Жаңа ұсыныс</h2><p>Сурет жүктеңіз немесе өнімді бір сөйлеммен сипаттаңыз — форма өзі толады</p></div></div>
  <div class="create">
    <div>
      <div class="card ai-card">
        <h3>${ic("pen")} Жылдам толтыру</h3>
        <p class="small mut" style="margin:0">Бір сөйлеммен жазыңыз немесе сурет жүктеңіз — AI атауын, санатын, санын, бағасын толтырады. Сурет жүктемесеңіз, өнім атауына сай фото автоматты қойылады.</p>
        <div class="ai-tabs"><button class="on" data-m="text">${ic("pen")} Мәтінмен</button><button data-m="photo">${ic("camera")} Суретпен</button></div>
        <div id="m-text">
          <textarea id="aiText" rows="2" placeholder="Мысалы: 20 дана ақ нан, 150 ₸ орнына 300 ₸, 21:00 дейін алып кету"></textarea>
          <div class="chips" style="margin-top:8px">${["15 порция палау тегін, 20:00 дейін", "5 кг алма 300 тг орнына 700 тг", "12 круассан 200 ₸, бұрын 450 ₸, 22:00 дейін"].map((x) => `<button class="chip" data-ex="${esc(x)}">${esc(x)}</button>`).join("")}</div>
          <button class="btn" id="aiGo" style="margin-top:12px">${ic("check")} Толтыру</button>
        </div>
        <div id="m-photo" hidden>
          <label class="drop" for="photo"><div class="e">${ic("camera")}</div><b>Өнім суретін таңдаңыз</b><div class="small mut">JPG, PNG, WEBP · 8 МБ дейін</div></label>
          <input type="file" id="photo" accept="image/jpeg,image/png,image/webp" hidden>
        </div>
        <div id="aiBox"></div>
      </div>

      <form id="f" class="card" style="margin-top:18px">
        <h3>${ic("pen")} Өнім туралы</h3>
        <div class="row">
          <div><label class="l">Атауы *</label><input name="title" required placeholder="Мысалы: Ақ нан"></div>
          <div><label class="l">Санат</label><select name="category">${cats.map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join("")}</select></div>
        </div>
        <div class="row">
          <div><label class="l">Саны *</label><input name="quantity" type="number" step="any" min="0.1" required value="1"></div>
          <div><label class="l">Өлшем</label><select name="unit">${Object.entries(meta.units).map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join("")}</select></div>
        </div>
        <div class="row">
          <div><label class="l">Жаңа баға, ₸ <span class="mut">(0 = тегін)</span></label><input name="price" type="number" min="0" step="any" value="0"></div>
          <div><label class="l">Бұрынғы баға, ₸ <span class="mut">(жеңілдік үшін)</span></label><input name="old_price" type="number" min="0" step="any" placeholder="міндетті емес"></div>
        </div>
        <label class="l">Сипаттама</label><textarea name="description" rows="2" placeholder="Күйі, қаптамасы, ерекшелігі…"></textarea>
        <div class="row">
          <div><label class="l">Алу басталуы</label><input name="pickup_from" type="datetime-local" value="${localDT(Date.now())}"></div>
          <div><label class="l">Алу аяқталуы *</label><input name="pickup_until" type="datetime-local" required value="${localDT(Date.now() + 4 * 36e5)}"></div>
        </div>
        <div class="row">
          <div><label class="l">Жарамдылық мерзімі * <span class="mut">(өзіңіз)</span></label><input name="expires_at" type="date" required value="${tomorrow}"></div>
          <div><label class="l">Сақтау шарты * <span class="mut">(өзіңіз)</span></label><input name="storage_conditions" required placeholder="Тоңазытқышта +2…+6°C"></div>
        </div>
        <div class="addr-box" style="margin-top:14px">${ic("pin")}<div style="flex:1"><b>Алып кету мекенжайы</b><br>${esc(me.address || "Мекенжай көрсетілмеген")}</div></div>
        <div class="note">${ic("alert")} <span>AI тек <b>ұсыныс</b> береді. Жарамдылық мерзімін, сақтау шарттарын және қауіпсіздікті тек сіз растайсыз. Шикі ет пен балық жариялауға болмайды.</span></div>
        <label class="check"><input type="checkbox" name="safe"> Өнім қауіпсіз, жарамдылық мерзімі өтпеген және сақтау шарттары сақталған. Беру кезіндегі жауапкершілікті түсінемін.</label>
        <button class="btn big w" style="margin-top:16px">${ic("send")} Жариялау</button>
      </form>
    </div>
    <aside class="preview-side"><div class="section-t"><h3>${ic("eye")} Алдын ала көрініс</h3></div><div id="pv"></div>
      <p class="small mut">Сатып алушылар сіздің ұсынысыңызды осылай көреді.</p></aside>
  </div>`;
  const f = $("#f");
  const preview = () => {
    const o = {
      id: -1, title: f.title.value || "Өнім атауы", category: f.category.value, quantity: +f.quantity.value || 1, unit: f.unit.value,
      price: +f.price.value || 0, old_price: +f.old_price.value || null, photo_url: photoUrl, status: "available",
      pickup_until: f.pickup_until.value ? new Date(f.pickup_until.value).toISOString() : new Date().toISOString(),
      donor_name: me.org_name, donor_type: me.org_type, donor_address: me.address,
    };
    $("#pv").innerHTML = offerCard(o, { actions: "" }).replace('data-open="-1"', "");
  };
  f.addEventListener("input", preview);
  f.addEventListener("change", preview);
  preview();

  $$(".ai-tabs button").forEach((b) => (b.onclick = () => {
    mode = b.dataset.m;
    $$(".ai-tabs button").forEach((x) => x.classList.toggle("on", x === b));
    $("#m-text").hidden = mode !== "text"; $("#m-photo").hidden = mode !== "photo";
  }));
  $$("[data-ex]").forEach((b) => (b.onclick = () => { $("#aiText").value = b.dataset.ex; $("#aiGo").click(); }));

  const fill = (s) => {
    if (s.title || s.product_name) f.title.value = s.title || s.product_name;
    if (s.category && s.category !== "raw_meat_fish") f.category.value = s.category;
    if (s.quantity || s.estimated_quantity) f.quantity.value = s.quantity || s.estimated_quantity;
    if (s.unit) f.unit.value = s.unit;
    if (s.price != null) f.price.value = s.price;
    if (s.old_price) f.old_price.value = s.old_price;
    if (s.description) f.description.value = s.description;
    if (s.pickup_until) f.pickup_until.value = localDT(s.pickup_until);
    preview();
    f.storage_conditions.focus();
  };

  $("#aiGo").onclick = async () => {
    const text = $("#aiText").value.trim();
    if (text.length < 3) return toast("Өнім туралы бір сөйлем жазыңыз", true);
    const btn = $("#aiGo"); btn.disabled = true;
    $("#aiBox").innerHTML = `<div class="ai-res">${ic("hourglass")} AI талдап жатыр…</div>`;
    try {
      const s = await api("/ai/parse-offer", { method: "POST", json: { text } });
      aiResult = { source: "text", ...s };
      fill(s);
      $("#aiBox").innerHTML = `<div class="ai-res">${ic("check")} <b>Толтырылды${s.demo ? " (демо режим)" : ""}:</b> ${esc(s.title)} · ${s.quantity} ${esc(unitName(s.unit))} · ${money(s.price)}${s.old_price ? ` (бұрын ${money(s.old_price)})` : ""}${s.pickup_until ? ` · ${hhmm(new Date(s.pickup_until))} дейін` : ""}
        <div class="small mut">Тексеріп, жарамдылық мерзімі мен сақтау шартын енгізіңіз.</div></div>`;
    } catch (e) { $("#aiBox").innerHTML = ""; toast(e.message, true); }
    btn.disabled = false;
  };

  $("#photo").onchange = async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    const box = $("#aiBox");
    box.innerHTML = `<div class="ai-res">${ic("hourglass")} AI суретті талдап жатыр…</div>`;
    const fd = new FormData();
    fd.append("file", file);
    try {
      const r = await api("/offers/analyze", { method: "POST", body: fd });
      photoUrl = r.photo_url; aiResult = r.suggestion;
      const s = r.suggestion;
      fill(s);
      box.innerHTML = `
        <div class="ai-res" style="display:flex;gap:12px;align-items:center"><img src="${esc(imgSrc(photoUrl))}" style="width:80px;height:80px;object-fit:cover;border-radius:12px" alt="">
        <div>${ic("bot")} <b>AI ұсынысы${s.demo ? " (демо режим)" : ""}:</b> ${esc(s.product_name)} · ${esc(cat(s.category))} · ~${s.estimated_quantity} ${esc(unitName(s.unit))}
        <div class="small mut">Деректерді тексеріп, бағасын қойыңыз.</div></div></div>
        ${s.looks_unsafe ? `<div class="warn">${ic("alert")} AI өнімнің күмәнді күйін байқады: ${esc(s.safety_note || "көрінетін зақым бар")}. Мұқият тексеріңіз!</div>` : ""}`;
    } catch (err) { box.innerHTML = ""; toast(err.message, true); }
  };

  f.onsubmit = async (e) => {
    e.preventDefault();
    if (!f.safe.checked) return toast("Өнімнің қауіпсіздігін растаңыз", true);
    const btn = f.querySelector("button.big");
    btn.disabled = true;
    try {
      await api("/offers", { method: "POST", json: {
        title: f.title.value.trim(), category: f.category.value, description: f.description.value,
        quantity: +f.quantity.value, unit: f.unit.value, price: +f.price.value || 0,
        old_price: +f.old_price.value || null,
        pickup_from: f.pickup_from.value ? new Date(f.pickup_from.value).toISOString() : null,
        pickup_until: new Date(f.pickup_until.value).toISOString(),
        expires_at: f.expires_at.value, storage_conditions: f.storage_conditions.value.trim(),
        photo_url: photoUrl, ai_suggestion: aiResult, safety_confirmed: true,
      } });
      toast("Жарияланды! Жақын алушыларға хабарлама жіберілді");
      go("mine");
    } catch (err) { toast(err.message, true); btn.disabled = false; }
  };
}

// ================= Алушы: брондарым =================
async function renderClaims(app) {
  const list = await api("/claims/mine");
  const active = list.filter((c) => c.status === "reserved");
  app.innerHTML = `
    <div class="page-head"><div><h2>Брондарым</h2><p>${active.length} белсенді бронь · ${list.length - active.length} тарихта</p></div>
      <button class="btn sec" data-go="catalog">${ic("bag")} Өнімдерді қарау</button></div>
    ${list.length ? `<div class="grid">${list.map((c) => {
      const st = CLAIM_ST[c.status] || [c.status, "gray"];
      const o = { ...c.offer, status: c.status === "reserved" ? "reserved" : c.offer.status };
      const acts = `<div class="status-line" style="width:100%;${c.status === "reserved" ? "" : "background:#eef1ef;color:var(--mut)"}">${ic(c.status === "reserved" ? "clock" : "check")} ${st[0]}${c.status === "reserved" && o.donor_phone ? `<br>${ic("phone")} <a href="tel:${esc(o.donor_phone)}">${esc(o.donor_phone)}</a>` : ""}</div>
        ${c.status === "reserved" ? `${o.donor_address ? `<a class="btn sec sm" href="${mapLink(o.donor_address, o.donor_map_url, o.lat, o.lon)}" target="_blank" rel="noopener">${ic("route")} Маршрут</a>` : ""}<button class="btn red sm" data-cc="${c.id}">${ic("x")} Бас тарту</button>` : ""}`;
      return offerCard(o, { actions: acts });
    }).join("")}</div>` : emptyHtml("receipt", "Брондар жоқ. Өнімдер бөлімінен таңдаңыз.", `<br><button class="btn" style="margin-top:14px" data-go="catalog">Өнімдерге өту ${ic("arrow")}</button>`)}`;
  $$("[data-cc]", app).forEach((b) => (b.onclick = async (e) => {
    e.stopPropagation();
    if (!confirm("Бронды бас тартасыз ба?")) return;
    try { await api(`/claims/${b.dataset.cc}/cancel`, { method: "POST" }); toast("Бронь бас тартылды"); render(); } catch (err) { toast(err.message, true); }
  }));
}

// ================= Хабарламалар =================
async function renderNotifs(app) {
  const list = await api("/notifications");
  app.innerHTML = `
    <div class="page-head"><div><h2>Хабарламалар</h2><p>${unread ? unread + " оқылмаған" : "Барлығы оқылды"}</p></div>
      ${unread ? `<button class="btn sec" id="ra">${ic("check")} Барлығын оқылды деп белгілеу</button>` : ""}</div>
    <div class="card">${list.length ? list.map((n) => `<div class="notif ${n.is_read ? "" : "unread"}"><span class="n-ic">${ic("bell")}</span><div><div class="tx">${esc(n.text)}</div><div class="small mut">${fmtDT(n.created_at)}</div></div></div>`).join("")
      : emptyHtml("bell", "Хабарлама жоқ")}</div>`;
  const ra = $("#ra");
  if (ra) ra.onclick = async () => { await api("/notifications/read-all", { method: "POST" }); render(); };
}

// ================= Статистика =================
async function renderStats(app) {
  const s = await api("/stats");
  const cats = Object.entries(s.saved_by_category_kg);
  const days = Object.entries(s.offers_last_7_days).sort();
  const maxCat = Math.max(1, ...cats.map((x) => x[1]));
  const maxDay = Math.max(1, ...days.map((x) => x[1]));
  const bar = (label, v, max) => `<div class="bar"><span>${label}</span><div class="track"><i style="width:${(v / max) * 100}%"></i></div><b>${v}</b></div>`;
  const stat = (icon, val, label, cls = "") => `<div class="stat ${cls}"><span class="e">${ic(icon)}</span><b>${val}</b><span>${label}</span></div>`;
  app.innerHTML = `
    <div class="page-head"><div><h2>${s.scope === "own" ? "Менің статистикам" : "Жалпы статистика"}</h2><p>Бірге қанша тағамды құтқардық</p></div></div>
    <div class="stats">
      ${stat("globe", s.saved_kg_estimate + " кг", "құтқарылған тағам (шамамен)", "g")}
      ${stat("check", s.completed, "берілген ұсыныс", "b")}
      ${stat("bag", s.available, "қазір қолжетімді", "g")}
      ${stat("receipt", s.reserved, "броньдалған", "y")}
      ${stat("hourglass", s.expired, "мерзімі өтті", "gr")}
    </div>
    <div class="two">
      <div class="card"><h3>Санаттар бойынша (кг)</h3>${cats.map(([k, v]) => bar(`${catIc(k)} ${esc(cat(k))}`, v, maxCat)).join("") || '<p class="mut">Әзірге берілген өнім жоқ</p>'}</div>
      <div class="card"><h3>Соңғы 7 күндегі ұсыныстар</h3>${days.map(([d, n]) => bar(new Date(d).toLocaleDateString(LOCALE(), { day: "2-digit", month: "short" }), n, maxDay)).join("") || '<p class="mut">Деректер жоқ</p>'}
        <p class="small mut">Кг мәні дана/порцияны шамамен аударумен есептеледі (1 дана ≈ 0.3 кг).</p></div>
    </div>`;
}

init();
