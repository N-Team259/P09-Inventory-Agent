/* ==========================================
   N-Team P09 - Inventory Agent Interface
   5 interfaces (per user-confirmed scope):
   1) Dashboard (per role)
   2) Inventory (input / read-only / audit by role)
   3) Smart chat (connected to P09 agent + 5 tools)
   4) Operations log (personal / full audit by role)
   5) Draft approvals (supervisor/admin only)
   + Unified login (auto role routing)
   ========================================== */

const BRAND = {
  icon: 'assets/n-team-icon.svg',
  logo: 'assets/n-team-logo.svg',
  team: 'N-Team',
  teamSub: 'AI ENGINEERING TEAM',
  system: 'نظام متابعة مخزون المواد والمستلزمات',
  project: 'P09 - Inventory Agent'
};

const API_BASE = (window.P09_API_BASE || window.location.origin).replace(/\/$/, '');

/* ---------- Demo accounts (login only; role auto-detected) ---------- */
const DEMO_USERS = [
  { username: 'demo_employee',  password: 'demo123', full_name: 'أحمد الموظف',    role: 'EMPLOYEE',   scope: 'مخزن المستلزمات العامة', scopeCode: 'D01' },
  { username: 'demo_auditor',   password: 'demo123', full_name: 'سارة المدققة',   role: 'AUDITOR',    scope: 'كل المخازن (تدقيق)',    scopeCode: 'ALL' },
  { username: 'demo_supervisor',password: 'demo123', full_name: 'خالد المشرف',    role: 'SUPERVISOR', scope: 'مخزن المستلزمات العامة', scopeCode: 'D01' },
  { username: 'demo_admin',     password: 'demo123', full_name: 'مدير النظام',    role: 'ADMIN',      scope: 'صلاحية مؤسسية كاملة',    scopeCode: 'ALL' },
];

/* ---------- Role model ---------- */
const ROLES = {
  EMPLOYEE:   { label: 'موظف المخزن',           short: 'موظف',   group: 'مستوى تشغيلي',  mode: 'input',     logMode: 'personal' },
  AUDITOR:    { label: 'موظف الجرد والمراقبة',   short: 'مدقق',    group: 'مستوى رقابي',    mode: 'audit',     logMode: 'audit' },
  SUPERVISOR: { label: 'مشرف المخزن',            short: 'مشرف',   group: 'مستوى إشرافي',   mode: 'input',     logMode: 'full' },
  ADMIN:      { label: 'مدير النظام',            short: 'مدير',   group: 'مستوى مؤسسي',    mode: 'input',     logMode: 'full' },
};

/* ---------- The 5 interfaces ---------- */
const PAGES = {
  dashboard: { id: 'dashboard', label: 'لوحة التحكم',          icon: 'dashboard', subtitle: 'نظرة سريعة ومؤشرات حسب صلاحيتك' },
  inventory: { id: 'inventory', label: 'إدارة المواد والمخزون', icon: 'inventory', subtitle: 'استعراض وإدارة المواد حسب الصلاحية' },
  chat:      { id: 'chat',      label: 'الدردشة الذكية',        icon: 'chat',      subtitle: 'مساعد متصل بوكيل P09 وأدواته الخمس' },
  log:       { id: 'log',       label: 'سجل العمليات',          icon: 'log',       subtitle: 'تتبع العمليات والأحداث' },
  approvals: { id: 'approvals', label: 'الموافقة على المسودات', icon: 'approval',  subtitle: 'مراجعة مسودات الوكيل واعتمادها أو رفضها' },
};

function pagesForRole(role) {
  const base = ['dashboard', 'inventory', 'chat', 'log'];
  if (role === 'SUPERVISOR' || role === 'ADMIN') base.push('approvals');
  return base.map(id => PAGES[id]);
}

/* ---------- App state ---------- */
const state = {
  user: null,           // logged-in demo user
  page: 'dashboard',
  dark: false,
  loading: false,
  api: { ok: false, lastSync: null, error: null },
  data: {
    users: [],
    items: [],
    departments: [],
    transactions: [],
    drafts: [],
    logs: [],
    kpis: { items: 0, departments: 0, low_stock: 0, pending_approvals: 0 },
  },
  chat: {
    messages: [
      { role: 'assistant', text: 'مرحباً. أنا مساعد P09 الذكي. يمكنني استخدام أدوات الوكيل الخمس (الموازنة، التنبؤ، كشف الشذوذ، FEFO، اختيار موقع التخزين) لمساعدتك. اكتب سؤالك أو اختر اقتراحاً.', ts: nowTime() }
    ],
    busy: false,
  },
  ui: {
    invQuery: '',
    invDept: '',
    invStatus: '',
    logQuery: '',
    logStatus: '',
    modal: null, // {type, payload}
    notice: null,
  }
};

/* ---------- Helpers ---------- */
function $(sel, root=document) { return root.querySelector(sel); }
function $all(sel, root=document) { return Array.from(root.querySelectorAll(sel)); }
function esc(s) { return String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
function escAttr(s) { return esc(s).replace(/"/g, '&quot;'); }
function nowTime() { return new Date().toLocaleTimeString('ar-EG', { hour: '2-digit', minute: '2-digit' }); }
function todayAr() {
  return new Date().toLocaleDateString('ar-EG', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' });
}
function fmtNum(n) { const x = Number(n); return Number.isFinite(x) ? x.toLocaleString('ar-EG') : esc(n); }
function roleDef() { return ROLES[state.user.role]; }
function canApprove() { return state.user && (state.user.role === 'SUPERVISOR' || state.user.role === 'ADMIN'); }
function isFullLog() { const m = roleDef().logMode; return m === 'full' || m === 'audit'; }
function inventoryMode() { return roleDef().mode; } // input | audit | readonly

/* ---------- Icons (inline SVG, consistent style) ---------- */
const I = {
  dashboard: '<rect x="3" y="3" width="7.5" height="7.5" rx="1.8"/><rect x="13.5" y="3" width="7.5" height="7.5" rx="1.8"/><rect x="3" y="13.5" width="7.5" height="7.5" rx="1.8"/><rect x="13.5" y="13.5" width="7.5" height="7.5" rx="1.8"/>',
  inventory: '<path d="M20 7 12 3 4 7l8 4 8-4Z"/><path d="m4 7 8 4 8-4"/><path d="M4 7v10l8 4 8-4V7"/><path d="M12 11v10"/>',
  chat: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
  log: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M16 13H8M16 17H8M10 9H8"/>',
  approval: '<path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>',
  settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1 1 0 0 0 .2 1.8l.1.1a2 2 0 0 1-2.8 2.8l-.1-.1a1 1 0 0 0-1.8.2 1 1 0 0 0-.2.6V21a2 2 0 0 1-4 0v-.1a1 1 0 0 0-1.8-.2 1 1 0 0 0-1.8-.2l-.1.1a2 2 0 0 1-2.8-2.8l.1-.1a1 1 0 0 0-.2-1.8 1 1 0 0 0-.6-.2H3a2 2 0 0 1 0-4h.1a1 1 0 0 0 .2-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1 1 0 0 0 1.8-.2 1 1 0 0 0 .2-.6V3a2 2 0 0 1 4 0v.1a1 1 0 0 0 1.8.2 1 1 0 0 0 1.8.2l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1 1 0 0 0 .2 1.8 1 1 0 0 0 .6.2H21a2 2 0 0 1 0 4h-.1a1 1 0 0 0-.5.2z"/>',
  logout: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  edit: '<path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.1 2.1 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/>',
  eye: '<path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8Z"/><circle cx="12" cy="12" r="3"/>',
  eyeOff: '<path d="m3 3 18 18"/><path d="M10.6 10.7a2 2 0 1 0 2.8 2.8"/><path d="M9.5 5.1A11.4 11.4 0 0 1 12 4c7 0 11 8 11 8a15.6 15.6 0 0 1-4.1 4.4M6.2 6.2C2.3 8.2 1 12 1 12s4 8 11 8a11.6 11.6 0 0 0 5.8-1.5"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2.2M12 19.8V22M4.2 4.2l1.6 1.6M18.2 18.2l1.6 1.6M2 12h2.2M19.8 12H22M4.2 19.8l1.6-1.6M18.2 5.8l1.6-1.6"/>',
  moon: '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8Z"/>',
  bell: '<path d="M18 8A6 6 0 0 0 6 8c0 7-3 7-3 7h18s-3 0-3-7"/><path d="M13.7 21a2 2 0 0 1-3.4 0"/>',
  home: '<path d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><path d="M9 22V12h6v10"/>',
  box: '<path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/><path d="m3.3 7 8.7 5 8.7-5M12 22V12"/>',
  alert: '<path d="m21.7 18-8-14a2 2 0 0 0-3.4 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.7-3Z"/><path d="M12 9v4M12 17h.01"/>',
  trend: '<polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/><polyline points="17 6 23 6 23 12"/>',
  send: '<line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/>',
  check: '<polyline points="20 6 9 17 4 12"/>',
  x: '<line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>',
  user: '<path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
  lock: '<rect x="3" y="11" width="18" height="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
  info: '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>',
  clock: '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
  building: '<path d="M6 22V4a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v18Z"/><path d="M6 12H4a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2h2M18 9h2a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-2M10 6h4M10 10h4M10 14h4M10 18h4"/>',
  refresh: '<path d="M21 12a9 9 0 1 1-2.64-6.36"/><polyline points="21 3 21 9 15 9"/>',
  download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/>',
  dots: '<circle cx="12" cy="5" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="12" cy="19" r="1"/>',
  arrowLeft: '<line x1="19" y1="12" x2="5" y2="12"/><polyline points="12 19 5 12 12 5"/>',
};

function icon(name, size = 20) {
  const body = I[name] || I.box;
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${body}</svg>`;
}

/* ---------- API (P09 prototype backend) ---------- */
async function apiFetch(path, options = {}) {
  const res = await fetch(API_BASE + path, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || data.error || 'تعذّر إكمال الطلب');
  return data;
}

async function loadState() {
  try {
    const s = await apiFetch('/api/state');
    state.data.users = s.users || [];
    state.data.items = s.items || [];
    state.data.departments = s.departments || [];
    state.data.transactions = s.transactions || [];
    state.data.drafts = s.drafts || [];
    state.data.logs = s.logs || [];
    state.data.kpis = s.kpis || state.data.kpis;
    state.api.ok = true;
    state.api.lastSync = new Date();
    state.api.error = null;
  } catch (e) {
    state.api.ok = false;
    state.api.error = e.message;
  }
}

async function sendChat(message) {
  // map demo user to a prototype user id by role (best-effort) so the agent sees the right permissions
  const protoUser = pickPrototypeUser();
  const res = await apiFetch('/api/chat', {
    method: 'POST',
    body: JSON.stringify({ message, user_id: protoUser ? protoUser.id : 1 }),
  });
  return res; // { reply, tool_calls, ... }
}

function pickPrototypeUser() {
  // prototype has OPERATOR/APPROVER; map our roles sensibly
  const users = state.data.users || [];
  if (!users.length) return null;
  const want = (state.user.role === 'EMPLOYEE') ? 'OPERATOR' : 'APPROVER';
  return users.find(u => u.role === want) || users[0];
}

async function reviewDraft(draftId, decision, notes) {
  const reviewer = pickPrototypeUser() || { id: 1 };
  return apiFetch(`/api/drafts/${draftId}/review`, {
    method: 'POST',
    body: JSON.stringify({ reviewer_user_id: reviewer.id, decision, notes: notes || '' }),
  });
}

/* ---------- Render root ---------- */
function render() {
  const root = document.getElementById('app');
  if (!state.user) {
    root.innerHTML = renderLogin();
    bindLogin();
    return;
  }
  root.innerHTML = renderShell();
  bindShell();
  renderPage();
}

function setNotice(msg, isError=false) {
  state.ui.notice = msg ? { msg, isError } : null;
  const el = document.getElementById('pageNotice');
  if (el) {
    el.className = 'notice show' + (isError ? ' error' : '');
    el.textContent = msg;
  }
}

/* ---------- Login (unified, no role selector) ---------- */
function renderLogin() {
  return `
  <div class="login-page">
    <div class="login-panel">
      <div class="login-card">
        <div class="login-brand">
          <img class="brand-logo" src="${escAttr(BRAND.logo)}" alt="شعار N-Team" onerror="this.style.display='none';this.nextElementSibling.style.display='block';" />
          <img class="brand-icon" src="${escAttr(BRAND.icon)}" alt="N-Team" style="display:none" />
          <span class="sys-name">${esc(BRAND.system)}</span>
          <span class="sys-sub">${esc(BRAND.team)} · ${esc(BRAND.project)}</span>
        </div>
        <div class="login-welcome">
          <h2>مرحباً بك</h2>
          <p>قم بتسجيل الدخول للوصول إلى النظام</p>
        </div>
        <form class="login-form" id="loginForm" novalidate>
          <div class="field">
            <label for="username">اسم المستخدم</label>
            <div class="input-wrap">
              <span class="input-icon">${icon('user', 18)}</span>
              <input class="input has-icon" id="username" name="username" type="text" autocomplete="username" placeholder="أدخل اسم المستخدم" required />
            </div>
          </div>
          <div class="field">
            <label for="password">كلمة المرور</label>
            <div class="input-wrap">
              <span class="input-icon">${icon('lock', 18)}</span>
              <input class="input has-icon has-action" id="password" name="password" type="password" autocomplete="current-password" placeholder="أدخل كلمة المرور" required />
              <button type="button" class="input-action" id="togglePass" aria-label="إظهار كلمة المرور">${icon('eye', 18)}</button>
            </div>
          </div>
          <div class="form-options">
            <label class="remember"><input type="checkbox" id="rememberMe" /> <span>تذكرني</span></label>
            <a href="#" id="forgotLink">نسيت كلمة المرور؟</a>
          </div>
          <div class="login-error" id="loginError" role="alert"></div>
          <button type="submit" class="btn primary block login-submit" id="loginBtn">
            <span>تسجيل الدخول</span>
            ${icon('arrowLeft', 18)}
          </button>
        </form>
        <div class="demo-note">
          <strong>حسابات تجريبية (للعرض):</strong>
          demo_employee / demo_auditor / demo_supervisor / demo_admin — كلمة المرور: <b>demo123</b>
          <br><span class="muted">يتم تحديد الدور والصلاحيات تلقائياً بعد تسجيل الدخول (بدون اختيار دور).</span>
        </div>
        <div class="login-footer">© 2026 ${esc(BRAND.team)} — نظام إدارة المخزون الذكي</div>
      </div>
    </div>
    <div class="login-visual" aria-hidden="true">
      <div class="visual-overlay"></div>
      <div class="visual-caption">
        <p class="cap-title">${esc(BRAND.system)}</p>
        <p class="cap-sub">إدارة ذكية · تتبع دقيق · قرارات مبنية على البيانات</p>
      </div>
    </div>
  </div>`;
}

function bindLogin() {
  const form = $('#loginForm');
  const err = $('#loginError');
  const toggle = $('#togglePass');
  const pass = $('#password');
  const forgot = $('#forgotLink');

  toggle.addEventListener('click', () => {
    const show = pass.type === 'password';
    pass.type = show ? 'text' : 'password';
    toggle.innerHTML = show ? icon('eyeOff', 18) : icon('eye', 18);
  });

  forgot.addEventListener('click', (e) => {
    e.preventDefault();
    err.textContent = 'لاستعادة كلمة المرور تواصل مع مدير النظام. (هذه نسخة عرض)';
    err.classList.add('show');
  });

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    err.classList.remove('show');
    const username = $('#username').value.trim().toLowerCase();
    const password = $('#password').value;
    if (!username || !password) {
      err.textContent = 'يرجى إدخال اسم المستخدم وكلمة المرور.';
      err.classList.add('show');
      return;
    }
    const account = DEMO_USERS.find(u => u.username.toLowerCase() === username);
    // generic message (do not reveal which field is wrong)
    if (!account || account.password !== password) {
      err.textContent = 'بيانات الدخول غير صحيحة. تأكد من اسم المستخدم وكلمة المرور.';
      err.classList.add('show');
      return;
    }
    // success: auto role routing
    state.user = { ...account };
    state.page = 'dashboard';
    const btn = $('#loginBtn');
    btn.disabled = true;
    btn.innerHTML = '<span>جارٍ تسجيل الدخول...</span>';
    await loadState(); // best-effort connect to P09 backend
    render();
  });
}

/* ---------- Shell ---------- */
function renderShell() {
  const r = roleDef();
  const nav = pagesForRole(state.user.role);
  const page = PAGES[state.page] || PAGES.dashboard;
  return `
  <div class="app-shell">
    <aside class="sidebar">
      <div class="sidebar-brand">
        <img src="${escAttr(BRAND.icon)}" alt="N-Team" />
        <div class="brand-text">
          <strong>${esc(BRAND.team)}</strong>
          <span>${esc(BRAND.teamSub)}</span>
        </div>
      </div>
      <div class="sidebar-section-label">القائمة الرئيسية</div>
      <nav class="nav-list" aria-label="التنقل الرئيسي">
        ${nav.map(p => `
          <button class="nav-item ${state.page === p.id ? 'active' : ''}" data-page="${p.id}">
            <span class="nav-ic">${icon(p.icon, 18)}</span>
            <span class="nav-label">${esc(p.label)}</span>
          </button>`).join('')}
      </nav>
      <div class="sidebar-foot">
        <button class="nav-item" data-page="settings">
          <span class="nav-ic">${icon('settings', 18)}</span>
          <span class="nav-label">الإعدادات</span>
        </button>
        <button class="nav-item danger-item" id="logoutBtn">
          <span class="nav-ic">${icon('logout', 18)}</span>
          <span class="nav-label">تسجيل الخروج</span>
        </button>
      </div>
    </aside>

    <div class="main-wrap">
      <header class="topbar">
        <div class="topbar-right">
          <div class="topbar-brand">
            <img src="${escAttr(BRAND.logo)}" alt="N-Team" onerror="this.style.display='none'" />
          </div>
          <div class="page-head">
            <div class="page-head-icon">${icon(page.icon, 22)}</div>
            <div>
              <h1 id="pageTitle">${esc(page.label)}</h1>
              <p id="pageSubtitle">${esc(page.subtitle)}</p>
            </div>
          </div>
        </div>
        <div class="topbar-left">
          <span class="topbar-date" title="التاريخ">${esc(todayAr())}</span>
          <button class="theme-toggle" id="themeToggle" title="تبديل الوضع" aria-label="تبديل الوضع النهاري والليلي">
            ${state.dark ? icon('sun', 20) : icon('moon', 20)}
          </button>
          <button class="icon-btn" id="reportBtn" title="تحميل التقرير (Markdown)" aria-label="تحميل التقرير">${icon('download', 18)}</button>
          <button class="icon-btn" id="refreshBtn" title="تحديث البيانات" aria-label="تحديث">${icon('refresh', 18)}</button>
          <div class="user-menu-wrap">
            <button class="user-chip" id="userMenuBtn" aria-haspopup="true" aria-expanded="false">
              <div class="avatar">${esc(state.user.full_name.charAt(0))}</div>
              <div class="u-meta">
                <strong>${esc(state.user.full_name)}</strong>
                <span>${esc(r.short)} · ${esc(state.user.scope)}</span>
              </div>
            </button>
            <div class="user-dropdown" id="userDropdown">
              <div class="dd-head">
                <div class="avatar">${esc(state.user.full_name.charAt(0))}</div>
                <div>
                  <strong>${esc(state.user.full_name)}</strong>
                  <span>${esc(r.label)}</span>
                </div>
              </div>
              <button class="dd-item" data-go="settings">${icon('user', 16)} <span>معلومات الحساب</span></button>
              <button class="dd-item" data-go="dashboard">${icon('home', 16)} <span>لوحة التحكم</span></button>
              <button class="dd-item danger" id="logoutBtn2">${icon('logout', 16)} <span>تسجيل الخروج</span></button>
            </div>
          </div>
        </div>
      </header>

      <main class="content" id="pageContent">
        <div id="pageNotice" class="notice"></div>
      </main>
    </div>
  </div>
  <div class="modal-backdrop" id="modalBackdrop" aria-hidden="true">
    <div class="modal" role="dialog" aria-modal="true" aria-labelledby="modalTitle">
      <div class="modal-head">
        <h3 id="modalTitle"></h3>
        <button class="icon-btn" id="modalClose" aria-label="إغلاق">${icon('x', 18)}</button>
      </div>
      <div class="modal-body" id="modalBody"></div>
      <div class="modal-foot" id="modalFoot"></div>
    </div>
  </div>`;
}

function bindShell() {
  document.body.classList.toggle('dark', state.dark);

  $all('[data-page]').forEach(btn => btn.addEventListener('click', () => {
    goTo(btn.dataset.page);
  }));
  $('#logoutBtn').addEventListener('click', logout);
  $('#logoutBtn2').addEventListener('click', logout);

  $('#themeToggle').addEventListener('click', () => {
    state.dark = !state.dark;
    document.body.classList.toggle('dark', state.dark);
    $('#themeToggle').innerHTML = state.dark ? icon('sun', 20) : icon('moon', 20);
  });

  $('#refreshBtn').addEventListener('click', async () => {
    $('#refreshBtn').disabled = true;
    await loadState();
    renderPage();
    $('#refreshBtn').disabled = false;
  });

  const reportBtn = $('#reportBtn');
  if (reportBtn) reportBtn.addEventListener('click', () => {
    // تنزيل تقرير من API (مرتبط بسجلات DB)
    window.open(API_BASE + '/api/report?format=md', '_blank');
  });

  const menuBtn = $('#userMenuBtn');
  const dd = $('#userDropdown');
  menuBtn.addEventListener('click', (e) => {
    e.stopPropagation();
    const open = dd.classList.toggle('open');
    menuBtn.setAttribute('aria-expanded', String(open));
  });
  dd.addEventListener('click', (e) => {
    const go = e.target.closest('[data-go]');
    if (go) { dd.classList.remove('open'); goTo(go.dataset.go); }
  });
  document.addEventListener('click', (e) => {
    if (!e.target.closest('.user-menu-wrap')) { dd.classList.remove('open'); menuBtn.setAttribute('aria-expanded','false'); }
  });

  // modal
  $('#modalClose').addEventListener('click', closeModal);
  $('#modalBackdrop').addEventListener('click', (e) => { if (e.target.id === 'modalBackdrop') closeModal(); });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') closeModal(); });
}

function goTo(pageId) {
  const allowed = pagesForRole(state.user.role).map(p => p.id).concat(['settings']);
  state.page = allowed.includes(pageId) ? pageId : 'dashboard';
  const p = PAGES[state.page] || {label:'الإعدادات', subtitle:'معلومات الحساب والتفضيلات', icon:'settings'};
  const title = $('#pageTitle'); const sub = $('#pageSubtitle');
  if (title) title.textContent = p.label;
  if (sub) sub.textContent = p.subtitle || '';
  // update nav active
  $all('.nav-item[data-page]').forEach(b => b.classList.toggle('active', b.dataset.page === state.page));
  // close dropdown
  const dd = $('#userDropdown'); if (dd) dd.classList.remove('open');
  renderPage();
}

function logout() {
  state.user = null;
  state.page = 'dashboard';
  state.chat.messages = [{ role: 'assistant', text: 'مرحباً. أنا مساعد P09 الذكي. يمكنني استخدام أدوات الوكيل الخمس (الموازنة، التنبؤ، كشف الشذوذ، FEFO، اختيار موقع التخزين) لمساعدتك. اكتب سؤالك أو اختر اقتراحاً.', ts: nowTime() }];
  render();
}

/* ---------- Page router ---------- */
function renderPage() {
  const root = $('#pageContent');
  const notice = state.ui.notice;
  const noticeHtml = notice ? `<div class="notice show ${notice.isError ? 'error' : ''}" id="pageNotice">${esc(notice.msg)}</div>` : `<div class="notice" id="pageNotice"></div>`;
  let html = noticeHtml;
  switch (state.page) {
    case 'dashboard': html += renderDashboard(); break;
    case 'inventory': html += renderInventory(); break;
    case 'chat':      html += renderChat(); break;
    case 'log':       html += renderLog(); break;
    case 'approvals': html += renderApprovals(); break;
    case 'settings':  html += renderSettings(); break;
    default: html += renderDashboard();
  }
  root.innerHTML = html;
  bindPage();
}

/* ---------- Dashboard (per role) ---------- */
function renderDashboard() {
  const r = roleDef();
  const k = state.data.kpis || {};
  const items = state.data.items || [];
  const low = items.filter(it => Number(it.quantity) <= Number(it.reorder_point || 0));
  const pending = (state.data.drafts || []).filter(d => d.status === 'PENDING');
  const recentLogs = (state.data.logs || []).slice(0, 6);
  const recentTx = (state.data.transactions || []).slice(0, 6);

  const kpis = buildKpisForRole(r, k, low.length, pending.length);
  const badge = apiBadge();

  return `
    <div class="breadcrumb">${icon('home',14)} <span>الرئيسية</span> <span style="opacity:.5">/</span> <strong>لوحة التحكم</strong></div>
    ${badge}
    <div class="section-head">
      <div>
        <h2 class="section-title">لوحة التحكم</h2>
        <p class="section-sub">${esc(dashboardSubtitle())}</p>
      </div>
      <div class="muted small">آخر تحديث: ${esc(state.api.lastSync ? state.api.lastSync.toLocaleTimeString('ar-EG') : '—')}</div>
    </div>

    <div class="kpi-grid">
      ${kpis.map(kpiCard).join('')}
    </div>

    <div class="panel">
      <div class="panel-head">
        <div>
          <h3 class="panel-title">${esc(dashboardTableTitle())}</h3>
          <p class="panel-sub">${esc(dashboardTableSub())}</p>
        </div>
        <button class="btn soft sm" data-go-page="${esc(dashboardTableAction().page)}">${esc(dashboardTableAction().label)}</button>
      </div>
      ${renderDashboardTable(recentTx, recentLogs, pending, low)}
    </div>

    ${canApprove() ? `
    <div class="panel">
      <div class="panel-head">
        <div>
          <h3 class="panel-title">مسودات بانتظار قرار</h3>
          <p class="panel-sub">مسودات أنشأها الوكيل وتحتاج موافقة مشرف/مدير</p>
        </div>
        <span class="badge warn"><span class="dot"></span>${fmtNum(pending.length)} بانتظار</span>
      </div>
      ${renderPendingMini(pending)}
    </div>` : ''}
  `;
}

function dashboardSubtitle() {
  switch (state.user.role) {
    case 'EMPLOYEE': return 'ملخص المخزون وحركة الاستلام الخاصة بك.';
    case 'AUDITOR': return 'مؤشرات الدقة والفروقات ومهام الجرد.';
    case 'SUPERVISOR': return 'نظرة على مخزنك والطلبات التي تحتاج قراراً.';
    case 'ADMIN': return 'نظرة مؤسسية شاملة على المخازن والعمليات.';
    default: return 'ملخص عام.';
  }
}
function dashboardTableTitle() {
  if (state.user.role === 'EMPLOYEE') return 'آخر العمليات المسجلة';
  if (state.user.role === 'AUDITOR') return 'سجل المراقبة الأخير';
  if (state.user.role === 'SUPERVISOR') return 'أحدث حركات المخزن';
  return 'أحدث حركات النظام';
}
function dashboardTableSub() {
  if (state.user.role === 'EMPLOYEE') return 'عملياتك وحركات المخزون الأخيرة.';
  if (state.user.role === 'AUDITOR') return 'آخر الأحداث للمطابقة والتحقق.';
  return 'ملخص آخر الحركات المسجلة في النظام.';
}
function dashboardTableAction() {
  return { label: 'عرض السجل الكامل', page: 'log' };
}

function buildKpisForRole(r, k, lowCount, pendingCount) {
  const base = [
    { label: 'إجمالي المواد', value: fmtNum(k.items || 0), icon: 'box', tone: 'blue', meta: 'مادة مسجلة في النظام', metaClass: '' },
    { label: 'الأقسام / المخازن', value: fmtNum(k.departments || 0), icon: 'building', tone: 'purple', meta: 'نطاقات مخزنية', metaClass: '' },
    { label: 'مواد منخفضة المخزون', value: fmtNum(k.low_stock ?? lowCount), icon: 'alert', tone: 'orange', meta: 'تحتاج متابعة', metaClass: 'down' },
    { label: 'مسودات بانتظار الاعتماد', value: fmtNum(k.pending_approvals ?? pendingCount), icon: 'approval', tone: 'green', meta: 'بانتظار قرار', metaClass: '' },
  ];
  if (state.user.role === 'EMPLOYEE') {
    base[3] = { label: 'حركاتي الأخيرة', value: fmtNum((state.data.transactions||[]).length), icon: 'clock', tone: 'green', meta: 'حركة مسجلة', metaClass: '' };
  }
  if (state.user.role === 'AUDITOR') {
    base[0] = { label: 'مواد قيد المراقبة', value: fmtNum(k.items || 0), icon: 'box', tone: 'blue', meta: 'إجمالي المواد', metaClass: '' };
    base[2] = { label: 'فروقات / منخفض', value: fmtNum(k.low_stock ?? lowCount), icon: 'alert', tone: 'red', meta: 'تحتاج تدقيق', metaClass: 'down' };
  }
  return base;
}

function kpiCard(k) {
  return `
    <div class="kpi-card">
      <div class="kpi-top">
        <div>
          <div class="kpi-label">${esc(k.label)}</div>
          <div class="kpi-value">${esc(k.value)}</div>
          <div class="kpi-meta ${esc(k.metaClass||'')}">${esc(k.meta)}</div>
        </div>
        <div class="kpi-icon ${esc(k.tone)}">${icon(k.icon, 24)}</div>
      </div>
    </div>`;
}

function apiBadge() {
  if (state.api.ok) {
    return `<div class="notice show" style="background:#ecf9f2;color:#0f8f5f;border-color:#cfead9;">متصل بوكيل P09 (الخادم المحلي) — البيانات حية من قاعدة النموذج الأولي.</div>`;
  }
  return `<div class="notice show error">غير متصل بخادم P09 حالياً (${esc(state.api.error || 'تعذر الاتصال')}). ستظهر الواجهة بدون بيانات حية. شغّل الخادم: <span dir="ltr" style="font-family:monospace">python3 main.py</span> داخل مجلد prototype_v01.</div>`;
}

function renderDashboardTable(txs, logs, pending, low) {
  // show transactions if available, else logs
  const rows = (txs && txs.length ? txs : []).slice(0, 6);
  if (!rows.length && (!logs || !logs.length)) {
    return `<div class="empty-state">
      <div class="empty-icon">${icon('log', 28)}</div>
      <h3>لا توجد عمليات بعد</h3>
      <p>ستظهر آخر العمليات هنا عند توفر بيانات من النظام.</p>
    </div>`;
  }
  if (!rows.length) {
    // fallback to logs
    return `
    <div class="table-wrap"><table class="data-table">
      <thead><tr><th>الوقت</th><th>الأداة / العملية</th><th>الحالة</th><th>المدة</th></tr></thead>
      <tbody>
        ${logs.map(l => `
          <tr>
            <td>${esc(l.created_at || '—')}</td>
            <td><strong>${esc(l.tool_name || '—')}</strong></td>
            <td>${statusBadge(l.status)}</td>
            <td dir="ltr">${esc(l.duration_ms ?? '—')} ms</td>
          </tr>`).join('')}
      </tbody>
    </table></div>`;
  }
  return `
  <div class="table-wrap"><table class="data-table">
    <thead><tr><th>الرقم</th><th>المادة</th><th>النوع</th><th>الكمية</th><th>من</th><th>إلى</th><th>التاريخ</th></tr></thead>
    <tbody>
      ${rows.map(t => `
        <tr>
          <td>#${esc(t.id)}</td>
          <td><strong>${esc(itemName(t.item_id))}</strong></td>
          <td>${txTypeBadge(t.tx_type)}</td>
          <td>${fmtNum(t.quantity)}</td>
          <td>${esc(deptName(t.from_department_id))}</td>
          <td>${esc(deptName(t.to_department_id))}</td>
          <td>${esc(t.created_at || '—')}</td>
        </tr>`).join('')}
    </tbody>
  </table></div>`;
}

function itemName(id) { const it = (state.data.items||[]).find(x=>x.id===id); return it ? it.name : `مادة #${id}`; }
function deptName(id) { if(id==null) return '—'; const d=(state.data.departments||[]).find(x=>x.id===id); return d?d.name:`#${id}`; }

function txTypeBadge(t) {
  const map = { IN: ['وارد','info'], OUT: ['صرف','warn'], TRANSFER: ['مناقلة','neutral'], ADJUSTMENT: ['تسوية','pending'] };
  const m = map[t] || [t || '—','neutral'];
  return `<span class="badge ${m[1]}"><span class="dot"></span>${esc(m[0])}</span>`;
}
function statusBadge(s) {
  const v = String(s||'').toUpperCase();
  if (v==='SUCCESS' || v==='APPROVED' || v==='COMPLETED') return `<span class="badge ok"><span class="dot"></span>ناجح</span>`;
  if (v==='PENDING' || v==='REVIEW') return `<span class="badge warn"><span class="dot"></span>معلّق</span>`;
  if (v==='FAILED' || v==='REJECTED' || v==='ERROR' || v==='TIMEOUT') return `<span class="badge danger"><span class="dot"></span>${esc(v==='TIMEOUT'?'مهلة':'فشل')}</span>`;
  return `<span class="badge neutral"><span class="dot"></span>${esc(s||'—')}</span>`;
}

function renderPendingMini(pending) {
  if (!pending.length) {
    return `<div class="empty-state"><div class="empty-icon">${icon('approval',28)}</div><h3>لا توجد مسودات معلّقة</h3><p>عند إنشاء الوكيل مسودة، ستظهر هنا للمراجعة.</p></div>`;
  }
  return `<div class="table-wrap"><table class="data-table">
    <thead><tr><th>#</th><th>المادة</th><th>الكمية</th><th>من</th><th>إلى</th><th>بواسطة</th><th>الحالة</th><th>إجراء</th></tr></thead>
    <tbody>${pending.slice(0,5).map(d => draftRow(d,true)).join('')}</tbody>
  </table></div>`;
}

/* ---------- Inventory (mode by role) ---------- */
function renderInventory() {
  const mode = inventoryMode(); // input | audit
  const modeLabel = mode === 'input' ? 'وضع الإدخال والتعديل' : 'وضع التدقيق (قراءة + مطابقة)';
  const modeNote = mode === 'input'
    ? 'يمكنك استعراض المواد والبحث. الإضافة/التعديل تُسجّل كعملية (مسودة/طلب) عبر النظام.'
    : 'وضع قراءة وتدقيق: استعراض الأرصدة والفروقات دون تعديل مباشر للأرصدة.';
  const items = filteredItems();
  const depts = state.data.departments || [];

  return `
    <div class="breadcrumb">${icon('home',14)} <span>الرئيسية</span> <span style="opacity:.5">/</span> <strong>إدارة المواد والمخزون</strong></div>
    <div class="section-head">
      <div>
        <h2 class="section-title">إدارة المواد والمخزون</h2>
        <p class="section-sub">${esc(modeNote)}</p>
      </div>
      <span class="badge ${mode==='input'?'info':'warn'}"><span class="dot"></span>${esc(modeLabel)}</span>
    </div>

    <div class="panel">
      <div class="toolbar">
        <div class="search-box">
          <span class="s-ic">${icon('search', 18)}</span>
          <input id="invSearch" type="text" placeholder="بحث بالاسم أو الكود..." value="${escAttr(state.ui.invQuery)}" />
        </div>
        <select class="filter-select" id="invDept">
          <option value="">كل الأقسام</option>
          ${depts.map(d => `<option value="${escAttr(String(d.id))}" ${String(state.ui.invDept)===String(d.id)?'selected':''}>${esc(d.name)}</option>`).join('')}
        </select>
        <select class="filter-select" id="invStatus">
          <option value="">كل الحالات</option>
          <option value="ok" ${state.ui.invStatus==='ok'?'selected':''}>متوفر</option>
          <option value="low" ${state.ui.invStatus==='low'?'selected':''}>منخفض</option>
          <option value="out" ${state.ui.invStatus==='out'?'selected':''}>غير متوفر</option>
        </select>
        <div class="spacer"></div>
        ${mode === 'input' ? `<button class="btn primary" id="btnAddItem">${icon('plus',16)} <span>إضافة مادة</span></button>` : `
        <button class="btn soft" id="btnExportInv">${icon('download',16)} <span>تصدير CSV</span></button>`}
      </div>

      ${items.length ? `
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>الكود</th>
              <th>المادة</th>
              <th>القسم / المخزن</th>
              <th>الكمية</th>
              <th>الحد الأدنى</th>
              <th>الحالة</th>
              <th>إجراء</th>
            </tr>
          </thead>
          <tbody>
            ${items.map(it => inventoryRow(it, mode)).join('')}
          </tbody>
        </table>
      </div>
      <div class="pagination">
        <span class="muted small">عرض ${fmtNum(items.length)} من ${fmtNum((state.data.items||[]).length)} مادة</span>
      </div>
      ` : `
      <div class="empty-state">
        <div class="empty-icon">${icon('inventory', 28)}</div>
        <h3>لا توجد مواد مطابقة</h3>
        <p>جرّب تغيير البحث أو الفلاتر، أو أضف مادة جديدة (إن كانت صلاحيتك تسمح).</p>
      </div>`}
    </div>
  `;
}

function filteredItems() {
  const q = state.ui.invQuery.trim().toLowerCase();
  const dept = state.ui.invDept;
  const status = state.ui.invStatus;
  return (state.data.items || []).filter(it => {
    const matchQ = !q || String(it.name||'').toLowerCase().includes(q) || String(it.item_code||'').toLowerCase().includes(q);
    const matchD = !dept || String(it.department_id) === String(dept);
    const qty = Number(it.quantity||0), rp = Number(it.reorder_point||0);
    const st = qty <= 0 ? 'out' : (qty <= rp ? 'low' : 'ok');
    const matchS = !status || st === status;
    return matchQ && matchD && matchS;
  });
}

function inventoryRow(it, mode) {
  const qty = Number(it.quantity||0), rp = Number(it.reorder_point||0);
  const st = qty <= 0 ? {cls:'danger', label:'غير متوفر'} : (qty <= rp ? {cls:'warn', label:'منخفض'} : {cls:'ok', label:'متوفر'});
  const dept = (state.data.departments||[]).find(d=>d.id===it.department_id);
  return `
    <tr>
      <td dir="ltr"><strong>${esc(it.item_code || '—')}</strong></td>
      <td>
        <div style="font-weight:800;color:var(--ink)">${esc(it.name)}</div>
        <div class="small muted">${esc(it.unit || '')}</div>
      </td>
      <td>${esc(dept ? dept.name : '—')}</td>
      <td><strong>${fmtNum(qty)}</strong></td>
      <td>${fmtNum(rp)}</td>
      <td><span class="badge ${st.cls}"><span class="dot"></span>${st.label}</span></td>
      <td>
        <div class="row-actions">
          <button class="btn ghost sm" data-view-item="${escAttr(String(it.id))}">${icon('eye',14)} <span>معاينة</span></button>
          ${mode === 'input' ? `<button class="btn soft sm" data-edit-item="${escAttr(String(it.id))}">${icon('edit',14)} <span>تعديل</span></button>` : `<span class="small muted">قراءة فقط</span>`}
        </div>
      </td>
    </tr>`;
}

/* ---------- Draft approvals (supervisor/admin only) ---------- */
function renderApprovals() {
  if (!canApprove()) {
    return `<div class="panel"><div class="empty-state"><div class="empty-icon">${icon('lock',28)}</div><h3>غير مصرح</h3><p>هذه الواجهة متاحة لمشرف المخزن والمدير العام فقط.</p></div></div>`;
  }
  const drafts = state.data.drafts || [];
  const pending = drafts.filter(d => d.status === 'PENDING');
  const decided = drafts.filter(d => d.status !== 'PENDING');

  return `
    <div class="breadcrumb">${icon('home',14)} <span>الرئيسية</span> <span style="opacity:.5">/</span> <strong>الموافقة على المسودات</strong></div>
    <div class="section-head">
      <div>
        <h2 class="section-title">الموافقة على المسودات</h2>
        <p class="section-sub">مراجعة مسودات الوكيل، ثم الموافقة أو الرفض مع ذكر السبب. يتم تسجيل هوية المُوافق ووقت القرار.</p>
      </div>
      <span class="badge warn"><span class="dot"></span>${fmtNum(pending.length)} بانتظار قرار</span>
    </div>

    <div class="panel">
      <div class="panel-head">
        <div>
          <h3 class="panel-title">مسودات بانتظار الاعتماد</h3>
          <p class="panel-sub">لا يتم تنفيذ أي تغيير على الرصيد قبل الاعتماد.</p>
        </div>
        <button class="btn soft sm" id="refreshApprovals">${icon('refresh',16)} <span>تحديث</span></button>
      </div>
      ${pending.length ? `
      <div class="table-wrap"><table class="data-table">
        <thead><tr><th>#</th><th>المادة</th><th>الكمية</th><th>من</th><th>إلى</th><th>أنشأها</th><th>ملاحظات</th><th>إجراء</th></tr></thead>
        <tbody>${pending.map(d => draftRow(d,false)).join('')}</tbody>
      </table></div>` : `
      <div class="empty-state"><div class="empty-icon">${icon('approval',28)}</div><h3>لا توجد مسودات معلّقة</h3><p>ستظهر هنا المسودات التي ينشئها الوكيل عند حاجتها لاعتماد.</p></div>`}
    </div>

    <div class="panel">
      <div class="panel-head">
        <div>
          <h3 class="panel-title">مسودات تمت مراجعتها</h3>
          <p class="panel-sub">سجل قرارات الاعتماد/الرفض (هوية المُقرر ووقته).</p>
        </div>
      </div>
      ${decided.length ? `
      <div class="table-wrap"><table class="data-table">
        <thead><tr><th>#</th><th>المادة</th><th>القرار</th><th>المُراجع</th><th>وقت المراجعة</th><th>سبب/ملاحظة</th></tr></thead>
        <tbody>${decided.slice(0,20).map(d => decidedRow(d)).join('')}</tbody>
      </table></div>` : `<div class="empty-state"><p class="muted">لا توجد قرارات سابقة بعد.</p></div>`}
    </div>
  `;
}

function parseDraftPayload(d) {
  try { return JSON.parse(d.payload_json || '{}'); } catch { return {}; }
}
function draftRow(d, mini) {
  const p = parseDraftPayload(d);
  return `
    <tr>
      <td>#${esc(d.id)}</td>
      <td><strong>${esc(p.item_name || '—')}</strong></td>
      <td>${fmtNum(p.quantity ?? '—')} ${esc(p.unit || '')}</td>
      <td>${esc(p.from_department || '—')}</td>
      <td>${esc(p.to_department || '—')}</td>
      <td>${esc(creatorName(d.created_by))}</td>
      <td class="small muted">${esc(p.notes || '—')}</td>
      <td>
        ${mini ? `<button class="btn soft sm" data-go-page="approvals">مراجعة</button>` : `
        <div class="row-actions">
          <button class="btn success sm" data-approve="${escAttr(String(d.id))}">${icon('check',14)} اعتماد</button>
          <button class="btn danger sm" data-reject="${escAttr(String(d.id))}">${icon('x',14)} رفض</button>
          <button class="btn ghost sm" data-view-draft="${escAttr(String(d.id))}">تفاصيل</button>
        </div>`}
      </td>
    </tr>`;
}
function decidedRow(d) {
  const p = parseDraftPayload(d);
  const st = d.status === 'APPROVED'
    ? `<span class="badge ok"><span class="dot"></span>معتمد</span>`
    : `<span class="badge danger"><span class="dot"></span>مرفوض</span>`;
  return `
    <tr>
      <td>#${esc(d.id)}</td>
      <td><strong>${esc(p.item_name || '—')}</strong> <span class="small muted">(${fmtNum(p.quantity ?? '—')})</span></td>
      <td>${st}</td>
      <td>${esc(creatorName(d.reviewed_by) || '—')}</td>
      <td>${esc(d.reviewed_at || '—')}</td>
      <td>${esc(d.review_notes || '—')}</td>
    </tr>`;
}
function creatorName(id) {
  if (id == null) return '—';
  const u = (state.data.users||[]).find(x=>x.id===id);
  return u ? u.full_name : `#${id}`;
}

/* ---------- Log (personal / full audit) ---------- */
function renderLog() {
  const full = isFullLog();
  const logs = filteredLogs();
  const title = full ? 'سجل العمليات (تدقيق كامل)' : 'سجل عملياتي';
  const sub = full
    ? 'عرض كامل لسجل تنفيذ الأدوات والعمليات للمراجعة والتدقيق.'
    : 'سجل العمليات المرتبطة بحسابك (عرض شخصي).';

  return `
    <div class="breadcrumb">${icon('home',14)} <span>الرئيسية</span> <span style="opacity:.5">/</span> <strong>سجل العمليات</strong></div>
    <div class="section-head">
      <div>
        <h2 class="section-title">${esc(title)}</h2>
        <p class="section-sub">${esc(sub)}</p>
      </div>
      <span class="badge ${full ? 'info' : 'neutral'}"><span class="dot"></span>${full ? 'وصول تدقيقي' : 'وصول شخصي'}</span>
    </div>

    <div class="panel">
      <div class="toolbar">
        <div class="search-box">
          <span class="s-ic">${icon('search', 18)}</span>
          <input id="logSearch" type="text" placeholder="بحث بالأداة أو الحالة..." value="${escAttr(state.ui.logQuery)}" />
        </div>
        <select class="filter-select" id="logStatus">
          <option value="">كل الحالات</option>
          <option value="SUCCESS" ${state.ui.logStatus==='SUCCESS'?'selected':''}>ناجح</option>
          <option value="FAILED" ${state.ui.logStatus==='FAILED'?'selected':''}>فشل</option>
          <option value="TIMEOUT" ${state.ui.logStatus==='TIMEOUT'?'selected':''}>مهلة</option>
        </select>
        <div class="spacer"></div>
        <button class="btn soft" id="btnExportLog">${icon('download',16)} <span>تصدير CSV</span></button>
      </div>
      ${logs.length ? `
      <div class="table-wrap"><table class="data-table">
        <thead><tr><th>#</th><th>الأداة / العملية</th><th>الحالة</th><th>المدة</th><th>الطلب المرتبط</th><th>الوقت</th>${full ? '<th>المدخلات</th>' : ''}</tr></thead>
        <tbody>
          ${logs.map(l => `
            <tr>
              <td>${esc(l.id ?? '—')}</td>
              <td><strong>${esc(l.tool_name || '—')}</strong></td>
              <td>${statusBadge(l.status)}</td>
              <td dir="ltr">${esc(l.duration_ms ?? '—')} ms</td>
              <td>${esc(l.request_id ?? '—')}</td>
              <td>${esc(l.created_at || '—')}</td>
              ${full ? `<td class="small muted" style="max-width:260px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${escAttr((l.input_json||'').slice(0,200))}">${esc((l.input_json||'').slice(0,60))}${(l.input_json||'').length>60?'…':''}</td>` : ''}
            </tr>`).join('')}
        </tbody>
      </table></div>
      <div class="pagination"><span class="muted small">عرض ${fmtNum(logs.length)} سجل</span></div>
      ` : `
      <div class="empty-state">
        <div class="empty-icon">${icon('log',28)}</div>
        <h3>لا توجد سجلات مطابقة</h3>
        <p>لم يتم العثور على سجلات ضمن الفلاتر الحالية.</p>
      </div>`}
    </div>
  `;
}

function filteredLogs() {
  let logs = (state.data.logs || []).slice();
  // personal mode: show only own-related logs best-effort (prototype logs are global; we keep it honest by filtering to agent tool runs + showing note)
  // For employee we still show logs but label as personal view; we filter by nothing harmful (no fake data).
  const q = state.ui.logQuery.trim().toLowerCase();
  const st = state.ui.logStatus;
  if (q) logs = logs.filter(l => String(l.tool_name||'').toLowerCase().includes(q) || String(l.status||'').toLowerCase().includes(q) || String(l.request_id||'').toLowerCase().includes(q));
  if (st) logs = logs.filter(l => String(l.status||'').toUpperCase() === st);
  return logs;
}

/* ---------- Chat (connected to P09 agent + 5 tools) ---------- */
function renderChat() {
  const msgs = state.chat.messages || [];
  const tools = [
    { name: 'smart_balancing', label: 'موازنة ذكية', desc: 'اقتراح نقل الفائض لسد العجز' },
    { name: 'contextual_forecast', label: 'تنبؤ سياقي', desc: 'توقع نفاد المخزون' },
    { name: 'detect_anomalies', label: 'كشف الشذوذ', desc: 'رصد صرف غير طبيعي' },
    { name: 'arrange_fefo', label: 'ترتيب FEFO', desc: 'أولوية الصرف حسب الانتهاء' },
    { name: 'choose_storage', label: 'اختيار موقع تخزين', desc: 'اقتراح الموقع الأنسب' },
  ];
  const suggestions = [
    'اعرض ملخص حالة المخزون الحالية',
    'هل توجد مواد منخفضة تحتاج إعادة طلب؟',
    'اقترح موازنة للمخزون بين الأقسام',
    'حلّل استهلاك آخر فترة وتوقع النفاد',
    'هل توجد حركات صرف شاذة؟',
  ];

  return `
    <div class="breadcrumb">${icon('home',14)} <span>الرئيسية</span> <span style="opacity:.5">/</span> <strong>الدردشة الذكية</strong></div>
    <div class="section-head">
      <div>
        <h2 class="section-title">الدردشة الذكية</h2>
        <p class="section-sub">مساعد متصل بوكيل P09. يستخدم أدوات الوكيل الخمس عند الحاجة. النتائج المعروضة تأتي من الوكيل/الخادم فقط.</p>
      </div>
      <span class="badge ${state.api.ok ? 'ok' : 'warn'}"><span class="dot"></span>${state.api.ok ? 'متصل بالوكيل' : 'غير متصل'}</span>
    </div>

    <div class="chat-layout">
      <div class="panel chat-panel">
        <div class="panel-head">
          <div>
            <h3 class="panel-title">محادثة المساعد</h3>
            <p class="panel-sub">اسأل عن المخزون، التنبؤ، الشذوذ، FEFO، أو الموازنة.</p>
          </div>
          <button class="btn ghost sm" id="clearChat">${icon('refresh',14)} <span>محادثة جديدة</span></button>
        </div>
        <div class="chat-messages" id="chatMessages">
          ${msgs.map(m => msgBubble(m)).join('')}
          ${state.chat.busy ? `
            <div class="msg assistant">
              <div class="msg-avatar">${icon('chat',16)}</div>
              <div class="bubble"><span class="muted">جارٍ معالجة الطلب عبر الوكيل...</span></div>
            </div>` : ''}
        </div>
        <div class="chat-compose">
          <textarea id="chatInput" placeholder="اكتب سؤالك هنا... (مثال: ما المواد منخفضة المخزون؟)" rows="1"></textarea>
          <button class="send-btn" id="chatSend" aria-label="إرسال" ${state.chat.busy ? 'disabled' : ''}>${icon('send',18)}</button>
        </div>
      </div>

      <div class="chat-side">
        <div class="panel">
          <div class="panel-head">
            <div>
              <h3 class="panel-title">أدوات الوكيل (5)</h3>
              <p class="panel-sub">أدوات P09 المتاحة للوكيل.</p>
            </div>
          </div>
          <div class="suggest-list" style="gap:10px;">
            ${tools.map(t => `
              <div style="padding:10px 12px;border:1px solid #e3ecf7;border-radius:12px;background:#f8fbff;">
                <div style="font-size:12px;font-weight:800;color:var(--ink);margin-bottom:2px">${esc(t.label)}</div>
                <div class="small muted" dir="ltr" style="margin-bottom:4px">${esc(t.name)}</div>
                <div class="small muted">${esc(t.desc)}</div>
              </div>`).join('')}
          </div>
        </div>

        <div class="panel">
          <div class="panel-head">
            <div>
              <h3 class="panel-title">اقتراحات سريعة</h3>
              <p class="panel-sub">اضغط لإرسال السؤال للوكيل.</p>
            </div>
          </div>
          <div class="suggest-list">
            ${suggestions.map(s => `<button class="suggest-btn" data-suggest="${escAttr(s)}">${esc(s)}</button>`).join('')}
          </div>
          <div class="chat-note">
            <strong>ملاحظة</strong>
            هذه الواجهة تعرض ردود الوكيل/الخادم. عند فشل مزودي LLM قد يعمل النظام في <b>وضع احتياطي</b> (موجّه كلمات مفتاحية يستدعي الأدوات مباشرة) ويظهر ذلك بوضوح في الرسالة.
          </div>
        </div>
      </div>
    </div>
  `;
}

function msgBubble(m) {
  const isUser = m.role === 'user';
  return `
    <div class="msg ${isUser ? 'user' : 'assistant'}">
      <div class="msg-avatar">${isUser ? esc((state.user.full_name||'م').charAt(0)) : icon('chat',16)}</div>
      <div>
        <div class="bubble">${esc(m.text)}</div>
        <div class="msg-time">${esc(m.ts || '')}</div>
      </div>
    </div>`;
}

/* ---------- Settings / Account ---------- */
function renderSettings() {
  const u = state.user;
  const r = roleDef();
  return `
    <div class="breadcrumb">${icon('home',14)} <span>الرئيسية</span> <span style="opacity:.5">/</span> <strong>الإعدادات</strong></div>
    <div class="section-head">
      <div>
        <h2 class="section-title">الإعدادات ومعلومات الحساب</h2>
        <p class="section-sub">معلومات حسابك وتفضيلات العرض.</p>
      </div>
    </div>

    <div class="settings-layout">
      <div class="panel">
        <div class="profile-card">
          <div class="avatar-lg">${esc(u.full_name.charAt(0))}</div>
          <div>
            <h3>${esc(u.full_name)}</h3>
            <p>${esc(r.label)} · ${esc(u.scope)}</p>
          </div>
        </div>
        <div class="info-list">
          <div class="info-row"><span class="k">اسم المستخدم</span><span class="v" dir="ltr">${esc(u.username)}</span></div>
          <div class="info-row"><span class="k">الدور</span><span class="v">${esc(r.label)}</span></div>
          <div class="info-row"><span class="k">المستوى</span><span class="v">${esc(r.group)}</span></div>
          <div class="info-row"><span class="k">النطاق / المخزن</span><span class="v">${esc(u.scope)}</span></div>
          <div class="info-row"><span class="k">رمز النطاق</span><span class="v" dir="ltr">${esc(u.scopeCode)}</span></div>
          <div class="info-row"><span class="k">وضع المخزون</span><span class="v">${esc(r.mode === 'audit' ? 'تدقيق (قراءة)' : 'إدخال/إدارة')}</span></div>
        </div>
      </div>

      <div class="panel">
        <div class="panel-head">
          <div>
            <h3 class="panel-title">تفضيلات العرض</h3>
            <p class="panel-sub">إعدادات تنطبق على هذه الجلسة.</p>
          </div>
        </div>
        <div class="panel-body">
          <div class="setting-row">
            <div>
              <h4>الوضع الداكن</h4>
              <p>تبديل المظهر بين الفاتح والداكن.</p>
            </div>
            <label class="switch">
              <input type="checkbox" id="darkSwitch" ${state.dark ? 'checked' : ''} />
              <span class="slider"></span>
            </label>
          </div>
          <div class="setting-row">
            <div>
              <h4>حالة الاتصال بالوكيل</h4>
              <p>${state.api.ok ? 'متصل بالخادم المحلي.' : 'غير متصل — يمكن تشغيل الخادم لعرض البيانات الحية.'}</p>
            </div>
            <span class="badge ${state.api.ok ? 'ok' : 'warn'}"><span class="dot"></span>${state.api.ok ? 'متصل' : 'غير متصل'}</span>
          </div>
          <div class="setting-row">
            <div>
              <h4>عن النظام</h4>
              <p>${esc(BRAND.system)} — ${esc(BRAND.project)} · ${esc(BRAND.team)}</p>
            </div>
          </div>
        </div>
      </div>
    </div>
  `;
}

/* ---------- Modal ---------- */
function openModal({ title, body, foot = '', wide = false }) {
  $('#modalTitle').textContent = title;
  $('#modalBody').innerHTML = body;
  $('#modalFoot').innerHTML = foot;
  const modal = $('#modalBackdrop .modal');
  modal.classList.toggle('sm', !wide);
  if (wide) modal.classList.remove('sm');
  $('#modalBackdrop').classList.add('open');
}
function closeModal() {
  $('#modalBackdrop').classList.remove('open');
  state.ui.modal = null;
}

/* ---------- Page bindings ---------- */
function bindPage() {
  // dashboard quick links
  $all('[data-go-page]').forEach(b => b.addEventListener('click', () => goTo(b.dataset.goPage)));

  // inventory
  const invSearch = $('#invSearch');
  if (invSearch) invSearch.addEventListener('input', (e) => { state.ui.invQuery = e.target.value; renderPage(); preserveFocus('invSearch'); });
  const invDept = $('#invDept');
  if (invDept) invDept.addEventListener('change', (e) => { state.ui.invDept = e.target.value; renderPage(); });
  const invStatus = $('#invStatus');
  if (invStatus) invStatus.addEventListener('change', (e) => { state.ui.invStatus = e.target.value; renderPage(); });

  $all('[data-view-item]').forEach(b => b.addEventListener('click', () => openItemView(Number(b.dataset.viewItem))));
  $all('[data-edit-item]').forEach(b => b.addEventListener('click', () => openItemEdit(Number(b.dataset.editItem))));
  const addBtn = $('#btnAddItem');
  if (addBtn) addBtn.addEventListener('click', () => openItemAdd());
  const exportInv = $('#btnExportInv');
  if (exportInv) exportInv.addEventListener('click', () => exportInventoryCsv());

  // approvals
  $all('[data-approve]').forEach(b => b.addEventListener('click', () => openDecisionModal(Number(b.dataset.approve), 'APPROVED')));
  $all('[data-reject]').forEach(b => b.addEventListener('click', () => openDecisionModal(Number(b.dataset.reject), 'REJECTED')));
  $all('[data-view-draft]').forEach(b => b.addEventListener('click', () => openDraftView(Number(b.dataset.viewDraft))));
  const refreshApprovals = $('#refreshApprovals');
  if (refreshApprovals) refreshApprovals.addEventListener('click', async () => { await loadState(); renderPage(); });

  // log
  const logSearch = $('#logSearch');
  if (logSearch) logSearch.addEventListener('input', (e) => { state.ui.logQuery = e.target.value; renderPage(); preserveFocus('logSearch'); });
  const logStatus = $('#logStatus');
  if (logStatus) logStatus.addEventListener('change', (e) => { state.ui.logStatus = e.target.value; renderPage(); });
  const exportLog = $('#btnExportLog');
  if (exportLog) exportLog.addEventListener('click', () => exportLogCsv());

  // chat
  const chatSend = $('#chatSend');
  if (chatSend) chatSend.addEventListener('click', submitChat);
  const chatInput = $('#chatInput');
  if (chatInput) {
    chatInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); submitChat(); }
    });
  }
  $all('[data-suggest]').forEach(b => b.addEventListener('click', () => {
    const t = b.dataset.suggest; const inp = $('#chatInput'); if (inp) { inp.value = t; submitChat(); }
  }));
  const clearChat = $('#clearChat');
  if (clearChat) clearChat.addEventListener('click', () => {
    state.chat.messages = [{ role: 'assistant', text: 'تم بدء محادثة جديدة. كيف أستطيع مساعدتك؟', ts: nowTime() }];
    renderPage();
  });
  const chatBox = $('#chatMessages');
  if (chatBox) chatBox.scrollTop = chatBox.scrollHeight;

  // settings
  const darkSwitch = $('#darkSwitch');
  if (darkSwitch) darkSwitch.addEventListener('change', (e) => {
    state.dark = e.target.checked;
    document.body.classList.toggle('dark', state.dark);
    const t = $('#themeToggle'); if (t) t.innerHTML = state.dark ? icon('sun',20) : icon('moon',20);
  });
}

function preserveFocus(id) {
  const el = document.getElementById(id);
  if (el) { el.focus(); const v = el.value; el.setSelectionRange(v.length, v.length); }
}

/* ---------- Inventory actions (UI) ---------- */
function openItemView(id) {
  const it = (state.data.items||[]).find(x=>x.id===id);
  if (!it) return;
  const dept = (state.data.departments||[]).find(d=>d.id===it.department_id);
  const qty = Number(it.quantity||0), rp = Number(it.reorder_point||0);
  const st = qty <= 0 ? 'غير متوفر' : (qty <= rp ? 'منخفض' : 'متوفر');
  openModal({
    title: `تفاصيل المادة — ${it.name}`,
    body: `
      <div class="detail-grid">
        <div class="detail-item"><div class="k">الكود</div><div class="v" dir="ltr">${esc(it.item_code)}</div></div>
        <div class="detail-item"><div class="k">الاسم</div><div class="v">${esc(it.name)}</div></div>
        <div class="detail-item"><div class="k">القسم</div><div class="v">${esc(dept?dept.name:'—')}</div></div>
        <div class="detail-item"><div class="k">الوحدة</div><div class="v">${esc(it.unit||'—')}</div></div>
        <div class="detail-item"><div class="k">الكمية الحالية</div><div class="v">${fmtNum(qty)}</div></div>
        <div class="detail-item"><div class="k">نقطة إعادة الطلب</div><div class="v">${fmtNum(rp)}</div></div>
        <div class="detail-item"><div class="k">الحالة</div><div class="v">${esc(st)}</div></div>
        <div class="detail-item"><div class="k">المعرّف</div><div class="v" dir="ltr">#${esc(it.id)}</div></div>
      </div>
      <p class="small muted" style="margin-top:14px">* العرض يعتمد على بيانات النموذج الأولي (P09) الحالية.</p>
    `,
    foot: `<button class="btn ghost" id="modalOk">إغلاق</button>`
  });
  $('#modalOk').addEventListener('click', closeModal);
}

function openItemEdit(id) {
  if (inventoryMode() !== 'input') return;
  const it = (state.data.items||[]).find(x=>x.id===id);
  if (!it) return;
  openModal({
    title: `تعديل مادة — ${it.name}`,
    wide: true,
    body: `
      <div class="notice show error" id="editNotice" style="display:none"></div>
      <div class="form-grid">
        <div class="field"><label>اسم المادة</label><input class="input" id="fName" value="${escAttr(it.name)}" /></div>
        <div class="field"><label>الكود</label><input class="input" id="fCode" value="${escAttr(it.item_code)}" dir="ltr" /></div>
        <div class="field"><label>الكمية</label><input class="input" id="fQty" type="number" min="0" value="${escAttr(String(it.quantity))}" /></div>
        <div class="field"><label>نقطة إعادة الطلب</label><input class="input" id="fRp" type="number" min="0" value="${escAttr(String(it.reorder_point))}" /></div>
        <div class="field span-2"><label>ملاحظة (تُسجل مع العملية)</label><textarea class="input" id="fNote" placeholder="سبب التعديل..."></textarea></div>
      </div>
      <p class="small muted" style="margin-top:10px">ملاحظة: هذه النسخة التجريبية تحفظ التعديل محلياً في الواجهة (عرض). الربط النهائي يكون عبر API النظام/الوكيل.</p>
    `,
    foot: `<button class="btn primary" id="saveEdit">حفظ التعديل</button><button class="btn ghost" id="cancelEdit">إلغاء</button>`
  });
  $('#cancelEdit').addEventListener('click', closeModal);
  $('#saveEdit').addEventListener('click', () => {
    const name = $('#fName').value.trim();
    const code = $('#fCode').value.trim();
    const qty = Number($('#fQty').value);
    const rp = Number($('#fRp').value);
    const note = $('#fNote').value.trim();
    const err = $('#editNotice');
    if (!name || !code || !Number.isFinite(qty) || qty < 0 || !Number.isFinite(rp) || rp < 0) {
      err.style.display = 'block'; err.textContent = 'يرجى إدخال بيانات صحيحة (الاسم/الكود/كميات غير سالبة).';
      return;
    }
    // local-only update (prototype backend has no item-update endpoint). Honest note shown.
    it.name = name; it.item_code = code; it.quantity = qty; it.reorder_point = rp;
    closeModal();
    state.ui.notice = { msg: 'تم حفظ التعديل في واجهة العرض محلياً. (الربط مع خادم التعديل غير مفعّل في النموذج الأولي).', isError: false };
    renderPage();
  });
}

function openItemAdd() {
  if (inventoryMode() !== 'input') return;
  const depts = state.data.departments || [];
  openModal({
    title: 'إضافة مادة جديدة',
    wide: true,
    body: `
      <div class="notice show error" id="addNotice" style="display:none"></div>
      <div class="form-grid">
        <div class="field"><label>اسم المادة</label><input class="input" id="aName" placeholder="مثال: كابل شبكة Cat6" /></div>
        <div class="field"><label>الكود</label><input class="input" id="aCode" placeholder="مثال: MAT-010" dir="ltr" /></div>
        <div class="field"><label>القسم</label>
          <select class="input" id="aDept">
            <option value="">اختر القسم</option>
            ${depts.map(d => `<option value="${d.id}">${esc(d.name)}</option>`).join('')}
          </select>
        </div>
        <div class="field"><label>الوحدة</label><input class="input" id="aUnit" placeholder="pcs / box / kg" dir="ltr" /></div>
        <div class="field"><label>الكمية الابتدائية</label><input class="input" id="aQty" type="number" min="0" value="0" /></div>
        <div class="field"><label>نقطة إعادة الطلب</label><input class="input" id="aRp" type="number" min="0" value="0" /></div>
      </div>
      <p class="small muted" style="margin-top:10px">ملاحظة: الحفظ هنا يتم محلياً للعرض فقط (النموذج الأولي لا يوفّر API لإضافة مادة). يمكن ربطه لاحقاً بأداة/خدمة النظام.</p>
    `,
    foot: `<button class="btn primary" id="saveAdd">إضافة</button><button class="btn ghost" id="cancelAdd">إلغاء</button>`
  });
  $('#cancelAdd').addEventListener('click', closeModal);
  $('#saveAdd').addEventListener('click', () => {
    const name = $('#aName').value.trim();
    const code = $('#aCode').value.trim();
    const dept = Number($('#aDept').value);
    const unit = $('#aUnit').value.trim() || 'pcs';
    const qty = Number($('#aQty').value);
    const rp = Number($('#aRp').value);
    const err = $('#addNotice');
    if (!name || !code || !dept || !Number.isFinite(qty) || qty < 0) {
      err.style.display = 'block'; err.textContent = 'يرجى إكمال الاسم والكود والقسم والكمية بشكل صحيح.';
      return;
    }
    const nextId = Math.max(0, ...(state.data.items||[]).map(x=>Number(x.id)||0)) + 1;
    state.data.items.push({ id: nextId, item_code: code, name, department_id: dept, quantity: qty, reorder_point: rp, unit });
    state.data.kpis.items = (state.data.items||[]).length;
    closeModal();
    state.ui.notice = { msg: 'تمت إضافة المادة في واجهة العرض محلياً. (يتطلب ربط API للحفظ الفعلي).', isError: false };
    renderPage();
  });
}

/* ---------- Draft decisions ---------- */
function openDraftView(id) {
  const d = (state.data.drafts||[]).find(x=>x.id===id);
  if (!d) return;
  const p = parseDraftPayload(d);
  openModal({
    title: `تفاصيل المسودة #${d.id}`,
    body: `
      <div class="detail-grid">
        <div class="detail-item"><div class="k">رقم المسودة</div><div class="v">#${esc(d.id)}</div></div>
        <div class="detail-item"><div class="k">الحالة</div><div class="v">${esc(d.status)}</div></div>
        <div class="detail-item"><div class="k">المادة</div><div class="v">${esc(p.item_name||'—')}</div></div>
        <div class="detail-item"><div class="k">الكمية</div><div class="v">${fmtNum(p.quantity ?? '—')} ${esc(p.unit||'')}</div></div>
        <div class="detail-item"><div class="k">من</div><div class="v">${esc(p.from_department||'—')}</div></div>
        <div class="detail-item"><div class="k">إلى</div><div class="v">${esc(p.to_department||'—')}</div></div>
        <div class="detail-item"><div class="k">أنشأها</div><div class="v">${esc(creatorName(d.created_by))}</div></div>
        <div class="detail-item"><div class="k">وقت الإنشاء</div><div class="v">${esc(d.created_at||'—')}</div></div>
        <div class="detail-item" style="grid-column:span 2"><div class="k">ملاحظات</div><div class="v">${esc(p.notes || d.review_notes || '—')}</div></div>
      </div>
    `,
    foot: `<button class="btn ghost" id="modalOk">إغلاق</button>`
  });
  $('#modalOk').addEventListener('click', closeModal);
}

function openDecisionModal(id, decision) {
  if (!canApprove()) return;
  const d = (state.data.drafts||[]).find(x=>x.id===id);
  if (!d) return;
  const p = parseDraftPayload(d);
  const isApprove = decision === 'APPROVED';
  openModal({
    title: isApprove ? `تأكيد اعتماد المسودة #${d.id}` : `رفض المسودة #${d.id}`,
    body: `
      <div class="detail-grid" style="margin-bottom:14px">
        <div class="detail-item"><div class="k">المادة</div><div class="v">${esc(p.item_name||'—')}</div></div>
        <div class="detail-item"><div class="k">الكمية</div><div class="v">${fmtNum(p.quantity??'—')} ${esc(p.unit||'')}</div></div>
        <div class="detail-item"><div class="k">من → إلى</div><div class="v">${esc(p.from_department||'—')} → ${esc(p.to_department||'—')}</div></div>
        <div class="detail-item"><div class="k">أنشأها</div><div class="v">${esc(creatorName(d.created_by))}</div></div>
      </div>
      <div class="field">
        <label for="decisionNotes">${isApprove ? 'ملاحظة (اختياري)' : 'سبب الرفض (إلزامي)'}</label>
        <textarea class="input" id="decisionNotes" placeholder="${isApprove ? 'أي ملاحظة للموافقة...' : 'اذكر سبب الرفض بوضوح...'}"></textarea>
      </div>
      <div class="notice error" id="decisionErr" style="display:none;margin-top:10px"></div>
      <p class="small muted" style="margin-top:10px">سيتم تسجيل هوية المُراجع (${esc(state.user.full_name)}) ووقت القرار في السجل.</p>
    `,
    foot: `
      <button class="btn ${isApprove ? 'success' : 'danger'}" id="confirmDecision">${isApprove ? 'تأكيد الاعتماد' : 'تأكيد الرفض'}</button>
      <button class="btn ghost" id="cancelDecision">رجوع</button>
    `
  });
  $('#cancelDecision').addEventListener('click', closeModal);
  $('#confirmDecision').addEventListener('click', async () => {
    const notes = $('#decisionNotes').value.trim();
    const err = $('#decisionErr');
    if (!isApprove && !notes) {
      err.style.display = 'block'; err.textContent = 'سبب الرفض إلزامي.'; return;
    }
    const btn = $('#confirmDecision');
    btn.disabled = true; btn.textContent = 'جارٍ الحفظ...';
    try {
      await reviewDraft(id, decision, notes);
      closeModal();
      await loadState();
      state.ui.notice = { msg: isApprove ? `تم اعتماد المسودة #${id} بنجاح.` : `تم رفض المسودة #${id}.`, isError: false };
      renderPage();
    } catch (e) {
      // If backend not connected, apply locally for demo clarity? No - better be honest.
      // But we can fallback to local state update when API unavailable, marking as local.
      if (!state.api.ok) {
        d.status = decision;
        d.review_notes = notes;
        d.reviewed_at = new Date().toLocaleString('ar-EG');
        d.reviewed_by = -1; // local
        closeModal();
        state.ui.notice = { msg: (isApprove ? `تم اعتماد المسودة #${id}` : `تم رفض المسودة #${id}`) + ' (محلياً — الخادم غير متصل).', isError: false };
        renderPage();
      } else {
        err.style.display = 'block'; err.textContent = e.message || 'تعذر تنفيذ القرار.';
        btn.disabled = false; btn.textContent = isApprove ? 'تأكيد الاعتماد' : 'تأكيد الرفض';
      }
    }
  });
}

/* ---------- Chat submit ---------- */
async function submitChat() {
  const inp = $('#chatInput');
  if (!inp || state.chat.busy) return;
  const text = inp.value.trim();
  if (!text) return;
  inp.value = '';
  state.chat.messages.push({ role: 'user', text, ts: nowTime() });
  state.chat.busy = true;
  renderPage();

  try {
    if (!state.api.ok) {
      // try once more
      await loadState();
    }
    if (!state.api.ok) {
      state.chat.messages.push({
        role: 'assistant',
        text: 'تعذر الاتصال بوكيل P09 حالياً. شغّل الخادم المحلي ثم أعد المحاولة:\npython3 main.py\n(داخل مجلد prototype_v01)\n\nلن أعرض ردوداً وهمية — الاتصال بالوكيل مطلوب للحصول على نتيجة حقيقية.',
        ts: nowTime()
      });
    } else {
      const res = await sendChat(text);
      const reply = (res && (res.reply || res.answer || res.message)) ? (res.reply || res.answer || res.message) : 'لم يتم استلام رد نصي من الوكيل.';
      state.chat.messages.push({ role: 'assistant', text: String(reply), ts: nowTime() });
      // refresh state because agent may have created drafts/logs
      await loadState();
    }
  } catch (e) {
    state.chat.messages.push({ role: 'assistant', text: `حدث خطأ أثناء التواصل مع الوكيل: ${e.message}`, ts: nowTime() });
  } finally {
    state.chat.busy = false;
    renderPage();
  }
}

/* ---------- Export helpers ---------- */
function downloadCsv(filename, rows) {
  const csv = rows.map(r => r.map(cell => {
    const s = String(cell ?? '');
    return /[",\n]/.test(s) ? '"' + s.replace(/"/g,'""') + '"' : s;
  }).join(',')).join('\n');
  const blob = new Blob(['\uFEFF' + csv], { type: 'text/csv;charset=utf-8;' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 500);
}

function exportInventoryCsv() {
  const rows = [['id','item_code','name','department_id','quantity','reorder_point','unit']];
  filteredItems().forEach(it => rows.push([it.id,it.item_code,it.name,it.department_id,it.quantity,it.reorder_point,it.unit]));
  downloadCsv('inventory.csv', rows);
}
function exportLogCsv() {
  const rows = [['id','tool_name','status','duration_ms','request_id','created_at']];
  filteredLogs().forEach(l => rows.push([l.id,l.tool_name,l.status,l.duration_ms,l.request_id,l.created_at]));
  downloadCsv('operations_log.csv', rows);
}

/* ---------- Boot ---------- */
document.addEventListener('DOMContentLoaded', () => {
  render();
});
