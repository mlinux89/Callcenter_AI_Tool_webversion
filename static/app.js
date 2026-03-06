// ============================================================
//  MLinux AI Tool - Frontend JavaScript
// ============================================================

let currentUser = null;
let chatInterval = null;
let lastChatLen = 0;
let moveShiftList = [];
let loeList = [];
let ticketsData = [];        // current tickets rows
let selectedTickets = [];    // SNs of selected tickets
let tktSortCol = -1, tktSortAsc = true;
let allMonths = [];

// ============================================================
// Utility
// ============================================================
function apiUrl(path) { return path; }

async function apiFetch(url, options = {}) {
  const res = await fetch(url, {
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  });
  if (res.status === 401) { showLoginPage(); return null; }
  return res;
}

function setStatus(msg) {
  const el = document.getElementById('status-msg');
  if (el) el.textContent = msg;
}

function toast(msg, type = 'info', duration = 4000) {
  const c = document.getElementById('toast-container');
  const t = document.createElement('div');
  t.className = `toast ${type}`;
  t.appendChild(document.createTextNode(msg));
  // Progress bar
  const bar = document.createElement('span');
  bar.className = 'toast-bar';
  bar.style.animationDuration = `${duration}ms`;
  t.appendChild(bar);
  c.appendChild(t);
  setTimeout(() => {
    t.classList.add('removing');
    setTimeout(() => t.remove(), 300);
  }, duration);
}

function fmtDate(dateInput) {
  // Returns dd/mm/yyyy from HTML date input value (yyyy-mm-dd)
  if (!dateInput) return '';
  const parts = dateInput.split('-');
  if (parts.length === 3) return `${parts[2]}/${parts[1]}/${parts[0]}`;
  return dateInput;
}

function toInputDate(ddmmyyyy) {
  // dd/mm/yyyy -> yyyy-mm-dd for HTML input[type=date]
  if (!ddmmyyyy) return '';
  const parts = ddmmyyyy.split('/');
  if (parts.length === 3) return `${parts[2]}-${parts[1]}-${parts[0]}`;
  return ddmmyyyy;
}

function todayInputDate() {
  return new Date().toISOString().split('T')[0];
}

function debounce(fn, delay = 500) {
  let t;
  return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), delay); };
}

// ============================================================
// Login / Logout
// ============================================================
let pendingCitrix = '';

document.addEventListener('keypress', (e) => {
  if (e.key === 'Enter' && document.getElementById('login-page').style.display !== 'none' &&
      !document.getElementById('login-page').classList.contains('hidden')) {
    if (document.getElementById('login-step2').style.display === 'none') doLookup();
    else doLogin();
  }
});

async function doLookup() {
  const citrix = document.getElementById('citrix-input').value.trim();
  const errEl = document.getElementById('login-error');
  errEl.textContent = '';
  if (!citrix) { errEl.textContent = 'Please enter your Citrix ID'; return; }
  const res = await fetch('/api/user-lookup', {
    method: 'POST', credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ citrix_id: citrix })
  });
  const data = await res.json();
  if (!res.ok) { errEl.textContent = data.detail || 'User not found'; return; }
  pendingCitrix = citrix;
  document.getElementById('login-welcome-text').textContent = `Welcome, ${data.fullname}`;
  document.getElementById('citrix-display').value = citrix;
  document.getElementById('login-step1').style.display = 'none';
  document.getElementById('login-step2').style.display = 'block';
}

function loginBack() {
  document.getElementById('login-step1').style.display = 'block';
  document.getElementById('login-step2').style.display = 'none';
  document.getElementById('login-error').textContent = '';
  pendingCitrix = '';
}

async function doLogin() {
  const citrix = pendingCitrix || document.getElementById('citrix-input').value.trim();
  const errEl = document.getElementById('login-error');
  errEl.textContent = '';
  if (!citrix) { errEl.textContent = 'Please enter your Citrix ID'; return; }

  const res = await fetch('/api/login', {
    method: 'POST', credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ citrix_id: citrix })
  });
  const data = await res.json();
  if (res.status === 423) {
    document.getElementById('login-page').style.display = 'none';
    document.getElementById('maintenance-page').style.display = 'flex';
    return;
  }
  if (!res.ok) { errEl.textContent = data.detail || 'Login failed'; return; }

  currentUser = data;
  showAppPage();
}

async function doLogout() {
  await apiFetch('/api/logout', { method: 'POST' });
  clearInterval(chatInterval);
  currentUser = null;
  showLoginPage();
}

function showLoginPage() {
  pendingCitrix = '';
  document.getElementById('citrix-input').value = '';
  document.getElementById('login-step1').style.display = 'block';
  document.getElementById('login-step2').style.display = 'none';
  document.getElementById('login-error').textContent = '';
  document.getElementById('login-page').style.display = 'flex';
  document.getElementById('app-page').style.display = 'none';
}

async function showAppPage() {
  document.getElementById('login-page').style.display = 'none';
  document.getElementById('app-page').style.display = 'flex';

  // Set user info
  const userBadge = document.getElementById('user-badge');
  const sidebarUser = document.getElementById('sidebar-user');
  userBadge.textContent = `${currentUser.fullname} [${currentUser.title}]`;
  sidebarUser.textContent = `${currentUser.fullname} (${currentUser.title})`;
  document.getElementById('sidebar-name-text').textContent = currentUser.fullname;

  // Role-based access control (mirrors main.py logic exactly)
  const title = currentUser.title;

  // Reset all controlled elements to default hidden/shown state
  document.getElementById('btn-settings').classList.add('hidden');
  document.getElementById('tkt-actions').classList.add('hidden');
  document.querySelectorAll('.wf-only').forEach(el => el.classList.add('hidden'));
  document.getElementById('tab-swap').classList.remove('hidden');
  document.getElementById('tab-move').classList.remove('hidden');
  document.getElementById('tab-loe').classList.remove('hidden');
  document.getElementById('tab-absent').classList.remove('hidden');
  document.getElementById('tab-adherence').classList.remove('hidden');
  // Restore Planner schedule option if removed before
  const schType = document.getElementById('sch-type');
  if (!schType.querySelector('option[value="Planner"]')) {
    const opt = document.createElement('option');
    opt.value = 'Planner'; opt.textContent = 'Planner Schedule';
    schType.insertBefore(opt, schType.firstChild);
  }

  if (title === 'Admin') {
    // Full access
    document.getElementById('btn-settings').classList.remove('hidden');
    document.getElementById('tkt-actions').classList.remove('hidden');
    document.querySelectorAll('.wf-only').forEach(el => el.classList.remove('hidden'));
  } else if (title === 'WF') {
    // No Settings, can approve/reject, can update shift, full schedule types
    document.getElementById('tkt-actions').classList.remove('hidden');
    document.querySelectorAll('.wf-only').forEach(el => el.classList.remove('hidden'));
  } else if (title === 'OP/TR') {
    // No Settings, no approve/reject, no Update Shift, no Planner schedule
    const plannerOpt = schType.querySelector('option[value="Planner"]');
    if (plannerOpt) plannerOpt.remove();
    schType.value = 'Updated';
  }
  // Other: no Settings, no approve/reject, no Update Shift, no Swap, no Move,
  //        no LOE, no Absent, no Adherence, no Planner schedule — History only
  if (title === 'Other') {
    document.getElementById('tab-swap').classList.add('hidden');
    document.getElementById('tab-move').classList.add('hidden');
    document.getElementById('tab-loe').classList.add('hidden');
    document.getElementById('tab-absent').classList.add('hidden');
    document.getElementById('tab-adherence').classList.add('hidden');
    const plannerOpt = schType.querySelector('option[value="Planner"]');
    if (plannerOpt) plannerOpt.remove();
    schType.value = 'Updated';
    // Force History as the active sub-tab (req-swap is active by default in HTML)
    document.querySelectorAll('#page-requests .tab-content').forEach(c => c.classList.remove('active'));
    document.getElementById('req-history').classList.add('active');
    document.querySelectorAll('#req-tabs .tab-btn').forEach(b => b.classList.remove('active'));
    document.getElementById('tab-history').classList.add('active');
  }

  await loadMonths();
  await checkFreeze();
  loadProcessPage();
  await loadSchLobs();
  await loadMoveshiftList();
  await loadLoeList();
  startChatPolling();

  showPage('process');
}

// ============================================================
// App init checks
// ============================================================
async function checkFreeze() {
  const res = await apiFetch('/api/freeze-status');
  if (!res) return;
  const data = await res.json();
  const badge = document.getElementById('freeze-badge');
  if (data.frozen) {
    badge.classList.add('visible');
    setStatus('Application is FROZEN for non-Admin users');
  } else {
    badge.classList.remove('visible');
  }
}

async function loadMonths() {
  const res = await apiFetch('/api/months');
  if (!res) return;
  allMonths = await res.json();

  // Populate all month selects
  const selects = ['sch-month', 'hist-month', 'backup-month', 'upload-sch-month', 'hc-update-month'];
  selects.forEach(id => {
    const sel = document.getElementById(id);
    if (!sel) return;
    sel.innerHTML = '';
    allMonths.forEach(m => {
      const opt = document.createElement('option');
      opt.value = m; opt.textContent = m;
      sel.appendChild(opt);
    });
    // Default to current month
    const cur = new Date();
    const curMonth = cur.toLocaleDateString('en-GB', { month: 'short', year: '2-digit' }).replace(' ', '-');
    if (allMonths.includes(curMonth)) sel.value = curMonth;
    else if (allMonths.length) sel.value = allMonths[allMonths.length - 1];
  });

  // hist-month for tickets
  const hm = document.getElementById('hist-month');
  if (hm && hm.options.length) {
    hm.value = hm.options[hm.options.length - 1].value;
  }

  // Leaves page month dropdown
  populateLeavesMonth();
}

// ============================================================
// Navigation
// ============================================================
function showPage(name) {
  // Guard: Other users always land on History when opening Requests
  if (name === 'requests' && currentUser && currentUser.title === 'Other') {
    document.querySelectorAll('#page-requests .tab-content').forEach(c => c.classList.remove('active'));
    document.getElementById('req-history').classList.add('active');
    document.querySelectorAll('#req-tabs .tab-btn').forEach(b => b.classList.remove('active'));
    document.getElementById('tab-history').classList.add('active');
  }
  const current = document.querySelector('.page-section.active:not(.page-out)');
  const next = document.getElementById(`page-${name}`);
  document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
  document.getElementById(`btn-${name}`).classList.add('active');

  if (current && current !== next) {
    current.classList.add('page-out');
    setTimeout(() => {
      current.classList.remove('active', 'page-out');
      next.classList.add('active');
      if (name === 'chat') loadChat();
    }, 110);
  } else {
    next.classList.add('active');
    if (name === 'chat') loadChat();
  }
}

// ============================================================
// Process Page
// ============================================================
function loadProcessPage() {
  const el = document.getElementById('process-content');
  el.innerHTML = `
<style>
  .proc-card { background: rgba(255,255,255,0.07); border-left: 5px solid #5500ff; border-radius: 8px; padding: 15px; margin-bottom: 15px; box-shadow: 0 2px 10px rgba(0,0,0,0.35); }
  .proc-cat { color: #a78bfa; font-size: 14pt; font-weight: bold; text-transform: uppercase; margin-bottom: 8px; display: block; }
  .proc-content { color: #cfd8e8; font-size: 10pt; line-height: 1.6; }
  .proc-hl { color: #ff6b6b; font-weight: bold; }
</style>
<div class="proc-card">
  <span class="proc-cat">🤰 Maternity Leave</span>
  <div class="proc-content">Eligible for <span class="proc-hl">4 months</span> after 10 months of hiring. Requires HR approval, otherwise unpaid.</div>
</div>
<div class="proc-card" style="border-left-color:#00c853;">
  <span class="proc-cat" style="color:#4dd07a;">📅 Annual Leave</span>
  <div class="proc-content">Eligible after <span class="proc-hl">3 months</span> from hiring date. Starts from the first day of the month.</div>
</div>
<div class="proc-card" style="border-left-color:#ffab00;">
  <span class="proc-cat" style="color:#ffc94d;">💍 Marriage Leave</span>
  <div class="proc-content">Eligible for <span class="proc-hl">5 days</span> only. Extra days will be deducted from your Annual credit.</div>
</div>
<div class="proc-card" style="border-left-color:#2979ff;">
  <span class="proc-cat" style="color:#5c9eff;">🎫 Schedule &amp; Tickets</span>
  <div class="proc-content">
    <b>Planning:</b> Pre-publish requests.<br>
    <b>RTM:</b> Post-publish requests.<br>
    <span class="proc-hl">Note:</span> Absent requests must be created within 3 days.
  </div>
</div>
<div class="proc-card" style="border-left-color:#f44336;">
  <span class="proc-cat" style="color:#ff6b6b;">⚡ Overtime Rules</span>
  <div class="proc-content">Updates via WF app. Approval required from: <i>1. WF Team, 2. Budget Team, 3. Client.</i></div>
</div>
<div class="proc-card" style="border-left: 1px dashed rgba(255,255,255,0.25); background:rgba(255,255,255,0.03);">
  <span class="proc-cat" style="color:#9aa0ac;">🔑 Access Request</span>
  <div class="proc-content">No access? Email the WF team for grant. Notifications sent via personal email.</div>
</div>`;
}

// ============================================================
// Schedule Page
// ============================================================
async function loadSchLobs() {
  const res = await apiFetch('/api/schedule/lobs');
  if (!res) return;
  const lobs = await res.json();
  const sel = document.getElementById('sch-lob-list');
  sel.innerHTML = '';
  lobs.forEach(l => {
    const opt = document.createElement('option');
    opt.value = l; opt.textContent = l;
    sel.appendChild(opt);
  });
  // Size fits all items — no scroll needed
  sel.size = lobs.length || 1;
  // Select all by default
  Array.from(sel.options).forEach(o => o.selected = true);
}

function onSchViewChange() {
  const view = document.getElementById('sch-view').value;
  document.getElementById('sch-month-grp').classList.toggle('hidden', view !== 'MTD');
  document.getElementById('sch-date-grp').classList.toggle('hidden', view === 'MTD');
  if (view !== 'MTD') {
    document.getElementById('sch-date')._flatpickr.setDate(todayInputDate());
  }
}

async function generateSchedule() {
  const sel = document.getElementById('sch-lob-list');
  const lobs = Array.from(sel.selectedOptions).map(o => o.value);
  if (!lobs.length) { toast('Please select at least one LOB', 'error'); return; }

  const view = document.getElementById('sch-view').value;
  const style = document.getElementById('sch-style').value;
  const type = document.getElementById('sch-type').value;
  const month = document.getElementById('sch-month').value;
  const dateVal = document.getElementById('sch-date').value;

  setStatus('Generating schedule...');
  const res = await apiFetch('/api/schedule', {
    method: 'POST',
    body: JSON.stringify({
      lobs, view_type: view, style, sch_type: type,
      month, date: fmtDate(dateVal)
    })
  });
  if (!res) return;
  if (!res.ok) {
    const err = await res.json();
    toast(err.detail || 'Error generating schedule', 'error');
    setStatus('Error');
    return;
  }

  // Download the CSV
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `Roster_${new Date().toISOString().replace(/[:.]/g, '-')}.csv`;
  a.click();
  URL.revokeObjectURL(url);
  toast('Schedule downloaded!', 'success');
  setStatus('Schedule downloaded');
}

// ============================================================
// Requests - Tab switching
// ============================================================
function showReqTab(name) {
  const current = document.querySelector('.tab-content.active:not(.tab-out)');
  const next = document.getElementById(`req-${name}`);
  if (!next) return;
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  // find the tab button that called showReqTab(name)
  document.querySelectorAll('.tab-btn').forEach(b => {
    if (b.getAttribute('onclick') === `showReqTab('${name}')`) b.classList.add('active');
  });
  if (current && current !== next) {
    current.classList.add('tab-out');
    setTimeout(() => {
      current.classList.remove('active', 'tab-out');
      next.classList.add('active');
      // Set today as default date for all date inputs in the active tab
      next.querySelectorAll('input[type=date]').forEach(d => { if (!d.value) d.value = todayInputDate(); });
    }, 90);
  } else {
    next.classList.add('active');
    next.querySelectorAll('input[type=date]').forEach(d => { if (!d.value) d.value = todayInputDate(); });
  }
}

// ============================================================
// Agent loading helpers
// ============================================================

async function loadAgent(loginId, dateVal) {
  if (!loginId || loginId.length < 4 || !dateVal) return null;
  const dateFormatted = fmtDate(dateVal);
  const res = await apiFetch(`/api/agent/${encodeURIComponent(loginId)}?date=${encodeURIComponent(dateFormatted)}`);
  if (!res || !res.ok) return null;
  const data = await res.json();
  if (data.error) return null;
  return data;
}

function renderShiftGrid(containerId, shifts, startDate) {
  const el = document.getElementById(containerId);
  if (!el) return;
  el.innerHTML = '';
  const base = new Date(startDate + 'T00:00:00');
  shifts.forEach((s, i) => {
    const d = new Date(base);
    d.setDate(base.getDate() + i);
    const dayLabel = d.toLocaleDateString('en-GB', { weekday: 'short', day: '2-digit', month: 'short' });
    const div = document.createElement('div');
    div.className = 'shift-cell';
    div.innerHTML = `<div class="day-label">${dayLabel}</div><div class="shift-val">${s || '-'}</div>`;
    el.appendChild(div);
  });
}

// ---- SWAP SHIFT agents ----
const loadSwapAgent1 = debounce(async () => {
  const login = document.getElementById('swap-login1').value.trim();
  const dateVal = document.getElementById('swap-date').value;
  const info = await loadAgent(login, dateVal);
  const box = document.getElementById('swap-agent1-info');
  if (info) {
    document.getElementById('s1-name').textContent = info.name;
    document.getElementById('s1-lob').textContent = info.lob;
    document.getElementById('s1-tl').textContent = info.tl;
    document.getElementById('s1-batch').textContent = info.batch;
    box.style.display = 'grid';
    renderShiftGrid('swap-shifts1', info.shifts_5days || [], dateVal);
  } else { box.style.display = 'none'; document.getElementById('swap-shifts1').innerHTML = ''; }
}, 600);

const loadSwapAgent2 = debounce(async () => {
  const login = document.getElementById('swap-login2').value.trim();
  const dateVal = document.getElementById('swap-date').value;
  const info = await loadAgent(login, dateVal);
  const box = document.getElementById('swap-agent2-info');
  if (info) {
    document.getElementById('s2-name').textContent = info.name;
    document.getElementById('s2-lob').textContent = info.lob;
    document.getElementById('s2-tl').textContent = info.tl;
    document.getElementById('s2-batch').textContent = info.batch;
    box.style.display = 'grid';
    renderShiftGrid('swap-shifts2', info.shifts_5days || [], dateVal);
  } else { box.style.display = 'none'; document.getElementById('swap-shifts2').innerHTML = ''; }
}, 600);

async function submitSwap() {
  const date = document.getElementById('swap-date').value;
  const login1 = document.getElementById('swap-login1').value.trim();
  const login2 = document.getElementById('swap-login2').value.trim();
  const comment = 'Mahmoud Linux';
  if (!date || !login1 || !login2) { toast('Fill date and both login IDs', 'error'); return; }

  setStatus('Submitting swap...');
  const res = await apiFetch('/api/tickets/swap', {
    method: 'POST',
    body: JSON.stringify({ date: fmtDate(date), login1, login2, comment })
  });
  if (!res) return;
  const data = await res.json();
  if (!res.ok) { toast(data.detail || 'Error', 'error'); setStatus('Error'); return; }
  toast(data.message, 'success');
  setStatus(data.message);
  loadSwapAgent1();
  loadSwapAgent2();
}

// ---- MOVE SHIFT ----
function onMoveTypeChange() {
  const type = document.getElementById('move-type').value;
  document.getElementById('move-date2-grp').classList.toggle('hidden', type !== 'Move OFF');
  document.getElementById('move-shift-grp').classList.toggle('hidden', type === 'Move OFF');
  // Remove OFF from New Shift list unless "Move OFF" is selected
  const sel = document.getElementById('move-newshift');
  if (sel) {
    sel.innerHTML = '';
    moveShiftList.forEach(s => {
      if (s === 'OFF' && type !== 'Move OFF') return;
      const opt = document.createElement('option');
      opt.value = s; opt.textContent = s;
      sel.appendChild(opt);
    });
  }
}

const loadMoveAgent = debounce(async () => {
  const login = document.getElementById('move-login1').value.trim();
  const dateVal = document.getElementById('move-date').value;
  const info = await loadAgent(login, dateVal);
  const box = document.getElementById('move-agent-info');
  if (info) {
    document.getElementById('m-name').textContent = info.name;
    document.getElementById('m-lob').textContent = info.lob;
    document.getElementById('m-shift').textContent = info.shift;
    document.getElementById('m-tl').textContent = info.tl;
    box.style.display = 'grid';
  } else { box.style.display = 'none'; }
}, 600);

async function submitMove() {
  const date = document.getElementById('move-date').value;
  const date2 = document.getElementById('move-date2').value;
  const login1 = document.getElementById('move-login1').value.trim();
  const type = document.getElementById('move-type').value;
  const newShift = document.getElementById('move-newshift').value;
  const comment = 'Mahmoud Linux';
  if (!date || !login1) { toast('Fill date and login ID', 'error'); return; }

  const payload = {
    date: fmtDate(date), date2: fmtDate(date2), login1, comment,
    is_move_off: type === 'Move OFF',
    new_shift: newShift
  };
  setStatus('Submitting move request...');
  const res = await apiFetch('/api/tickets/move', { method: 'POST', body: JSON.stringify(payload) });
  if (!res) return;
  const data = await res.json();
  if (!res.ok) { toast(data.detail || 'Error', 'error'); setStatus('Error'); return; }
  toast(data.message, 'success');
  setStatus(data.message);
  loadMoveAgent();
}

// ---- LOE ----
const loadLoeAgent = debounce(async () => {
  const login = document.getElementById('loe-login1').value.trim();
  const dateVal = document.getElementById('loe-date').value;
  const info = await loadAgent(login, dateVal);
  const box = document.getElementById('loe-agent-info');
  if (info) {
    document.getElementById('loe-name').textContent = info.name;
    document.getElementById('loe-lob').textContent = info.lob;
    document.getElementById('loe-shift').textContent = info.shift;
    box.style.display = 'grid';
  } else { box.style.display = 'none'; }
}, 600);

async function loadLoeList() {
  const res = await apiFetch('/api/tickets/loe-list');
  if (!res) return;
  loeList = await res.json();
  const sel = document.getElementById('loe-type');
  if (!sel) return;
  sel.innerHTML = '';
  loeList.forEach(l => {
    const opt = document.createElement('option');
    opt.value = l; opt.textContent = l;
    sel.appendChild(opt);
  });
}

async function submitLoe() {
  const date = document.getElementById('loe-date').value;
  const login1 = document.getElementById('loe-login1').value.trim();
  const loe_type = document.getElementById('loe-type').value;
  const comment = 'Mahmoud Linux';
  if (!date || !login1) { toast('Fill date and login ID', 'error'); return; }

  setStatus('Submitting LOE...');
  const res = await apiFetch('/api/tickets/loe', {
    method: 'POST',
    body: JSON.stringify({ date: fmtDate(date), login1, loe_type, comment })
  });
  if (!res) return;
  const data = await res.json();
  if (!res.ok) { toast(data.detail || 'Error', 'error'); setStatus('Error'); return; }
  toast(data.message, 'success');
  setStatus(data.message);
}

// ---- ABSENT ----
const loadAbsAgent = debounce(async () => {
  const login = document.getElementById('abs-login1').value.trim();
  const dateVal = document.getElementById('abs-date').value;
  const info = await loadAgent(login, dateVal);
  const box = document.getElementById('abs-agent-info');
  if (info) {
    document.getElementById('abs-name').textContent = info.name;
    document.getElementById('abs-lob').textContent = info.lob;
    document.getElementById('abs-shift').textContent = info.shift;
    box.style.display = 'grid';
  } else { box.style.display = 'none'; }
}, 600);

async function submitAbsent() {
  const date = document.getElementById('abs-date').value;
  const login1 = document.getElementById('abs-login1').value.trim();
  const absent_type = document.getElementById('abs-type').value;
  const comment = 'Mahmoud Linux';
  if (!date || !login1) { toast('Fill date and login ID', 'error'); return; }

  setStatus('Submitting absent justification...');
  const res = await apiFetch('/api/tickets/absent', {
    method: 'POST',
    body: JSON.stringify({ date: fmtDate(date), login1, absent_type, comment })
  });
  if (!res) return;
  const data = await res.json();
  if (!res.ok) { toast(data.detail || 'Error', 'error'); setStatus('Error'); return; }
  toast(data.message, 'success');
  setStatus(data.message);
}

// ---- ADHERENCE ----
function onAdhTypeChange() {
  const isAuxBreak = document.getElementById('adh-type').value === 'Aux Break';
  document.getElementById('adh-to-grp').classList.toggle('hidden', !isAuxBreak);
}

const loadAdhAgent = debounce(async () => {
  const login = document.getElementById('adh-login1').value.trim();
  const dateVal = document.getElementById('adh-date').value;
  const info = await loadAgent(login, dateVal);
  const box = document.getElementById('adh-agent-info');
  if (info) {
    document.getElementById('adh-name').textContent = info.name;
    document.getElementById('adh-lob').textContent = info.lob;
    document.getElementById('adh-shift').textContent = info.shift;
    box.style.display = 'grid';
  } else { box.style.display = 'none'; }
}, 600);

async function submitAdherence() {
  const date = document.getElementById('adh-date').value;
  const login1 = document.getElementById('adh-login1').value.trim();
  const consider_type = document.getElementById('adh-type').value;
  const from = document.getElementById('adh-from').value;
  const to = document.getElementById('adh-to').value;
  const comment = 'Mahmoud Linux';
  if (!date || !login1) { toast('Fill date and login ID', 'error'); return; }

  setStatus('Submitting adherence...');
  const res = await apiFetch('/api/tickets/adherence', {
    method: 'POST',
    body: JSON.stringify({ date: fmtDate(date), login1, consider_type, duration_from: from, duration_to: to, comment })
  });
  if (!res) return;
  const data = await res.json();
  if (!res.ok) { toast(data.detail || 'Error', 'error'); setStatus('Error'); return; }
  toast(data.message, 'success');
  setStatus(data.message);
}

// ---- UPDATE SHIFT (WF only) — spreadsheet table ----
function makeUpdRow(date = '', login = '', shift = '', status = '') {
  const tr = document.createElement('tr');
  tr.innerHTML = `
    <td><input class="upd-cell" type="text" placeholder="dd/mm/yyyy" value="${date}"/></td>
    <td><input class="upd-cell" type="text" placeholder="Login ID"   value="${login}"/></td>
    <td><input class="upd-cell" type="text" placeholder="New Shift"  value="${shift}"/></td>
    <td class="upd-status">${status}</td>`;
  return tr;
}

function initUpdTable() {
  const tbody = document.getElementById('upd-tbody');
  if (!tbody) return;
  tbody.innerHTML = '';
  for (let i = 0; i < 20; i++) tbody.appendChild(makeUpdRow());
}

function updClear() {
  initUpdTable();
  toast('Table cleared', 'success');
}

async function updCopy() {
  const rows = document.querySelectorAll('#upd-tbody tr');
  let text = 'Date\tLogin ID\tNew Shift\tStatus\n';
  rows.forEach(tr => {
    const inputs = tr.querySelectorAll('input.upd-cell');
    const status = tr.querySelector('.upd-status').textContent.trim();
    text += Array.from(inputs).map(c => c.value).join('\t') + '\t' + status + '\n';
  });
  try {
    await navigator.clipboard.writeText(text);
    toast('Table copied to clipboard', 'success');
  } catch { toast('Copy failed', 'error'); }
}

async function updPaste() {
  try {
    const text = await navigator.clipboard.readText();
    const lines = text.trim().split('\n');
    // Skip header row if present
    const dataLines = lines[0].toLowerCase().startsWith('date') ? lines.slice(1) : lines;
    const tbody = document.getElementById('upd-tbody');
    tbody.innerHTML = '';
    dataLines.forEach(line => {
      const cols = line.split('\t');
      tbody.appendChild(makeUpdRow(
        (cols[0] || '').trim(),
        (cols[1] || '').trim(),
        (cols[2] || '').trim()
      ));
    });
    // Pad to at least 20 rows
    while (tbody.children.length < 20) tbody.appendChild(makeUpdRow());
    toast('Pasted from clipboard', 'success');
  } catch { toast('Paste failed — allow clipboard access in browser', 'error'); }
}

async function updUpdate() {
  const rows = document.querySelectorAll('#upd-tbody tr');
  setStatus('Processing updates...');
  let processed = 0;
  for (const tr of rows) {
    const inputs = tr.querySelectorAll('input.upd-cell');
    const date  = inputs[0].value.trim();
    const login = inputs[1].value.trim();
    const shift = inputs[2].value.trim();
    const statusCell = tr.querySelector('.upd-status');
    if (!date || !login || !shift) continue;
    processed++;
    try {
      const res = await apiFetch('/api/tickets/update-shift', {
        method: 'POST',
        body: JSON.stringify({ date, login1: login, new_shift: shift, comment: 'Linux' })
      });
      const data = await res.json();
      if (!res.ok) {
        statusCell.textContent = data.detail || 'Error';
        statusCell.className = 'upd-status upd-err';
      } else {
        statusCell.textContent = 'Done';
        statusCell.className = 'upd-status upd-done';
      }
    } catch {
      statusCell.textContent = 'Error';
      statusCell.className = 'upd-status upd-err';
    }
  }
  const msg = processed ? `Processed ${processed} rows` : 'No rows to update';
  setStatus(msg);
  toast(msg, 'success');
}

// ---- SHIFT REFERENCE POPUP ----
const ALLOWED_SHIFTS = [
  "OFF", "Annual", "Comp", "P.sick", "Training Support", "Operation Support",
  "Floor Support", "SME", "Loan", "Marriage", "Maternity", "Paternity",
  "Support", "HR Support", "WF support", "Transfer", "Training Shadowing",
  "23:30", "23:00", "22:30", "22:00", "21:30", "21:00", "20:30", "20:00",
  "19:30", "19:00", "18:30", "18:00", "17:30", "17:00", "16:30", "16:00",
  "15:30", "15:00", "14:30", "14:00", "13:30", "13:00", "12:30", "12:00",
  "11:30", "11:00", "10:30", "10:00", "0:00", "0:30", "1:00", "1:30",
  "2:00", "2:30", "3:00", "3:30", "4:00", "4:30", "5:00", "5:30",
  "6:00", "6:30", "7:00", "7:30", "8:00", "8:30", "9:00", "9:30",
  "00:00", "00:30", "01:00", "01:30", "02:00", "02:30", "03:00", "03:30",
  "04:00", "04:30", "05:00", "05:30", "06:00", "06:30", "07:00", "07:30",
  "08:00", "08:30", "09:00", "09:30", "Military"
];

function openShiftRef() {
  const grid = document.getElementById('shift-ref-grid');
  grid.innerHTML = '';
  ALLOWED_SHIFTS.forEach(s => {
    const btn = document.createElement('button');
    btn.className = 'shift-ref-item';
    btn.textContent = s;
    btn.title = 'Click to copy';
    btn.onclick = async () => {
      try {
        await navigator.clipboard.writeText(s);
        btn.classList.add('shift-ref-copied');
        setTimeout(() => btn.classList.remove('shift-ref-copied'), 900);
        toast(`Copied: ${s}`, 'success');
      } catch { toast('Copy failed', 'error'); }
    };
    grid.appendChild(btn);
  });
  document.getElementById('shift-ref-modal').style.display = 'flex';
}

function closeShiftRef(e) {
  if (e && e.target !== document.getElementById('shift-ref-modal')) return;
  document.getElementById('shift-ref-modal').style.display = 'none';
}

// ---- MOVE SHIFT LIST ----
async function loadMoveshiftList() {
  const res = await apiFetch('/api/tickets/move-shift-list');
  if (!res) return;
  moveShiftList = await res.json();
  // Trigger type change to populate with correct filter (default is "Move Shift", so OFF excluded)
  onMoveTypeChange();
}

// ============================================================
// Tickets History
// ============================================================
async function loadTickets() {
  const month = document.getElementById('hist-month').value;
  const status = document.getElementById('hist-status').value;
  const loginid = document.getElementById('hist-loginid').value.trim();
  if (!month) { toast('Select month', 'error'); return; }

  setStatus('Loading tickets...');
  const params = new URLSearchParams({ month, tkttype: status });
  if (loginid) params.append('loginid', loginid);

  const res = await apiFetch(`/api/tickets?${params}`);
  if (!res) return;
  if (!res.ok) { const e = await res.json(); toast(e.detail || 'Error', 'error'); return; }
  const data = await res.json();
  ticketsData = data.rows || [];
  selectedTickets = [];
  tktSortCol = -1; tktSortAsc = true;
  renderTickets(data.headers, ticketsData);
  updateTktSortIndicators();
  setStatus(`${ticketsData.length} tickets loaded`);
}

function renderTickets(headers, rows) {
  const tbody = document.getElementById('tkt-body');
  tbody.innerHTML = '';
  if (!rows.length) {
    tbody.innerHTML = '<tr><td colspan="17" class="text-muted" style="text-align:center;padding:16px;">No tickets found</td></tr>';
    document.getElementById('tkt-count').textContent = '';
    return;
  }

  rows.forEach((row, i) => {
    const tr = document.createElement('tr');
    const sn = row[16]; // SN column
    tr.setAttribute('data-sn', sn);
    tr.setAttribute('data-idx', i);

    // Checkbox
    const tdChk = document.createElement('td');
    const chk = document.createElement('input');
    chk.type = 'checkbox';
    chk.onchange = () => toggleTicketSelect(sn, chk.checked);
    tdChk.appendChild(chk);
    tr.appendChild(tdChk);

    // Data cols (skip SN col 16 at end but show resolution=col15)
    row.slice(0, 16).forEach((cell, ci) => {
      const td = document.createElement('td');
      if (ci === 15) {
        // Resolution badge
        const badge = document.createElement('span');
        const res = String(cell).toLowerCase();
        badge.className = `badge badge-${res === 'pending' ? 'pending' : res === 'done' ? 'done' : 'rejected'}`;
        badge.textContent = cell;
        td.appendChild(badge);
      } else {
        td.textContent = cell;
      }
      tr.appendChild(td);
    });

    tr.classList.add('row-in');
    tr.style.animationDelay = `${i * 0.028}s`;
    tbody.appendChild(tr);
  });

  document.getElementById('tkt-count').textContent = `${rows.length} ticket(s)`;
  document.getElementById('select-all-chk').checked = false;
}

async function copyTickets() {
  if (!ticketsData || !ticketsData.length) { toast('No tickets to copy', 'error'); return; }
  const headers = ['Date','Category','Item','Q','Request Time','Request By','ACD 1','Old Shift 1','New Shift 1','ACD 2','Old Shift 2','New Shift 2','WFM Time','WFM By','Comment','Resolution'];
  const lines = [headers.join('\t')];
  ticketsData.forEach(row => lines.push(row.slice(0, 16).join('\t')));
  try {
    await navigator.clipboard.writeText(lines.join('\n'));
    toast(`Copied ${ticketsData.length} ticket(s) to clipboard`, 'success');
  } catch { toast('Copy failed — allow clipboard access in browser', 'error'); }
}

// col type map: 'date'=dd/mm/yyyy, 'datetime'=dd-mm-yyyy HH:MM:SS, 'int', default=str
const TKT_COL_TYPE = { 0:'date', 4:'datetime', 6:'int', 12:'datetime' };

function tktSortVal(val, col) {
  const s = String(val ?? '').trim();
  try {
    const t = TKT_COL_TYPE[col];
    if (t === 'date') {
      const [d, m, y] = s.split('/');
      const ts = Date.parse(`${y}-${m}-${d}`);
      return isNaN(ts) ? -Infinity : ts;
    }
    if (t === 'datetime') {
      const [datePart, timePart = ''] = s.split(' ');
      const [dd, mm, yy] = datePart.split('-');
      const ts = Date.parse(`${yy}-${mm}-${dd}T${timePart.substring(0, 8) || '00:00:00'}`);
      return isNaN(ts) ? -Infinity : ts;
    }
    if (t === 'int') { const n = parseInt(s); return isNaN(n) ? -Infinity : n; }
  } catch {}
  return (s === '-' ? '' : s).toLowerCase();
}

function sortTickets(col) {
  if (!ticketsData || !ticketsData.length) return;
  tktSortAsc = (tktSortCol === col) ? !tktSortAsc : true;
  tktSortCol = col;
  ticketsData.sort((a, b) => {
    const va = tktSortVal(a[col], col), vb = tktSortVal(b[col], col);
    if (va < vb) return tktSortAsc ? -1 : 1;
    if (va > vb) return tktSortAsc ? 1 : -1;
    return 0;
  });
  renderTickets(null, ticketsData);
  updateTktSortIndicators();
}

function updateTktSortIndicators() {
  document.querySelectorAll('#tkt-table th[data-col]').forEach(th => {
    const col = parseInt(th.getAttribute('data-col'));
    const arrow = th.querySelector('.sort-arrow');
    if (col === tktSortCol) {
      if (arrow) arrow.textContent = tktSortAsc ? ' ↑' : ' ↓';
      else { const sp = document.createElement('span'); sp.className = 'sort-arrow'; sp.textContent = tktSortAsc ? ' ↑' : ' ↓'; th.appendChild(sp); }
      th.classList.add('tkt-th-active');
    } else {
      if (arrow) arrow.remove();
      th.classList.remove('tkt-th-active');
    }
  });
}

function toggleTicketSelect(sn, checked) {
  if (checked) { if (!selectedTickets.includes(sn)) selectedTickets.push(sn); }
  else { selectedTickets = selectedTickets.filter(s => s !== sn); }
}

function toggleSelectAll() {
  const checked = document.getElementById('select-all-chk').checked;
  document.querySelectorAll('#tkt-body input[type=checkbox]').forEach(chk => {
    chk.checked = checked;
    const sn = chk.closest('tr').getAttribute('data-sn');
    if (checked) { if (!selectedTickets.includes(sn)) selectedTickets.push(sn); }
    else { selectedTickets = selectedTickets.filter(s => s !== sn); }
  });
}

async function approveSelected() {
  if (!selectedTickets.length) { toast('Select at least one ticket', 'error'); return; }
  const month = document.getElementById('hist-month').value;
  const commentExtra = document.getElementById('tkt-comment').value.trim();
  let count = 0;
  for (const sn of selectedTickets) {
    const rowIdx = ticketsData.findIndex(r => r[16] === sn);
    if (rowIdx < 0) continue;
    const row = ticketsData[rowIdx];
    const resolution = row[15]; // current resolution
    const category = row[1];
    const item = row[2];
    const dateVal = row[0]; // decoded date dd-mm-yyyy (already decoded by server)
    const acd1 = row[6];
    const new_shift1 = row[8];

    const res = await apiFetch('/api/tickets/approve', {
      method: 'PUT',
      body: JSON.stringify({ month, sn, resolution, comment: commentExtra, category, item, date_val: dateVal.replace(/\//g, '-'), acd1, new_shift1 })
    });
    if (res && res.ok) count++;
    else if (res) { const e = await res.json(); toast(e.detail || 'Error approving ticket', 'error'); }
  }
  toast(`${count} ticket(s) approved`, 'success');
  setStatus(`${count} ticket(s) approved`);
  selectedTickets = [];
  await loadTickets();
}

async function rejectSelected() {
  if (!selectedTickets.length) { toast('Select at least one ticket', 'error'); return; }
  const month = document.getElementById('hist-month').value;
  const commentExtra = document.getElementById('tkt-comment').value.trim();
  let count = 0;
  for (const sn of selectedTickets) {
    const rowIdx = ticketsData.findIndex(r => r[16] === sn);
    if (rowIdx < 0) continue;
    const row = ticketsData[rowIdx];
    const resolution = row[15];
    const res = await apiFetch('/api/tickets/reject', {
      method: 'PUT',
      body: JSON.stringify({ month, sn, resolution, comment: commentExtra })
    });
    if (res && res.ok) count++;
    else if (res) { const e = await res.json(); toast(e.detail || 'Error rejecting ticket', 'error'); }
  }
  toast(`${count} ticket(s) rejected`, 'error');
  setStatus(`${count} ticket(s) rejected`);
  selectedTickets = [];
  await loadTickets();
}

// ============================================================
// Leaves — mirrors showleavesreport() + leavesreports() from main.py
// ============================================================

// Populate the month dropdown on the Leaves page (called after allMonths loaded)
function populateLeavesMonth() {
  const sel = document.getElementById('leaves-month');
  if (!sel) return;
  sel.innerHTML = '';
  allMonths.forEach(m => {
    const opt = document.createElement('option');
    opt.value = m; opt.textContent = m;
    sel.appendChild(opt);
  });
  // default to latest month
  if (allMonths.length) sel.value = allMonths[allMonths.length - 1];
}

// mirrors showleavesreport(): toggle visible controls based on report type
function onLeaveTypeChange() {
  const type      = document.getElementById('leaves-report-type').value;
  const statusGrp = document.getElementById('leaves-status-grp');
  const monthGrp  = document.getElementById('leaves-month-grp');
  const genGrp    = document.getElementById('leaves-generate-grp');

  if (!type) {
    statusGrp.classList.add('hidden');
    monthGrp.classList.add('hidden');
    genGrp.classList.add('hidden');
    return;
  }

  // HC List → show listtypestatus, hide listmonthabsent
  // Others  → show listmonthabsent, hide listtypestatus
  if (type === 'HC List') {
    statusGrp.classList.remove('hidden');
    monthGrp.classList.add('hidden');
  } else {
    statusGrp.classList.add('hidden');
    monthGrp.classList.remove('hidden');
  }
  genGrp.classList.remove('hidden');
}

// mirrors leavesreports() from main.py
async function leavesreports() {
  const type = document.getElementById('leaves-report-type').value;
  if (!type) { toast('Choose a report type first', 'error'); return; }

  if (type === 'HC List') {
    const status = document.getElementById('leaves-status').value;
    setStatus(`Downloading HC ${status} list...`);
    const res = await apiFetch(`/api/leaves/hc-list?status=${encodeURIComponent(status)}`);
    if (!res) return;
    if (!res.ok) { const e = await res.json(); toast(e.detail || 'File not found', 'error'); setStatus('Error'); return; }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = `HC ${status} list.csv`; a.click();
    URL.revokeObjectURL(url);
    if (status === 'Active') toast('Active list shows only the latest month uploaded by Leave Admin team', 'info');
    toast(`HC ${status} list downloaded`, 'success');
    setStatus(`HC ${status} list downloaded`);

  } else {
    const month = document.getElementById('leaves-month').value;
    if (!month) { toast('Select a month first', 'error'); return; }
    setStatus(`Downloading ${type}...`);
    const res = await apiFetch(`/api/leaves/report?month=${encodeURIComponent(month)}&report_type=${encodeURIComponent(type)}`);
    if (!res) return;
    if (!res.ok) { const e = await res.json(); toast(e.detail || 'File not found', 'error'); setStatus('Error'); return; }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = `${type}.xlsx`; a.click();
    URL.revokeObjectURL(url);
    toast(`${type} downloaded`, 'success');
    setStatus(`${type} downloaded`);
  }
}

// ============================================================
// Chat
// ============================================================
function startChatPolling() {
  chatInterval = setInterval(loadChat, 3000);
}

async function loadChat() {
  const chatPage = document.getElementById('page-chat');
  if (!chatPage || !chatPage.classList.contains('active')) return;

  const res = await apiFetch('/api/chat');
  if (!res || !res.ok) return;
  const messages = await res.json();

  if (messages.length === lastChatLen) return; // no new messages
  lastChatLen = messages.length;

  const container = document.getElementById('chat-messages');
  container.innerHTML = '';
  messages.forEach(m => {
    const div = document.createElement('div');
    div.className = `chat-msg ${m.is_bot ? 'bot' : 'user'}`;
    div.textContent = m.text;
    container.appendChild(div);
  });
  container.scrollTop = container.scrollHeight;
}

async function sendChat() {
  const input = document.getElementById('chat-input');
  const msg = input.value.trim();
  if (!msg) return;
  input.value = '';

  const res = await apiFetch('/api/chat', {
    method: 'POST',
    body: JSON.stringify({ message: msg })
  });
  if (!res || !res.ok) { toast('Error sending message', 'error'); return; }
  lastChatLen = 0; // force reload
  await loadChat();
}

function chatKeyPress(e) {
  if (e.key === 'Enter') sendChat();
}

// ============================================================
// Settings
// ============================================================
async function freezeApp() {
  const res = await apiFetch('/api/settings/freeze', { method: 'POST' });
  if (!res) return;
  const data = await res.json();
  if (!res.ok) { toast(data.detail || 'Error', 'error'); return; }
  toast(data.message, 'success');
  await checkFreeze();
}

async function unfreezeApp() {
  const res = await apiFetch('/api/settings/freeze', { method: 'DELETE' });
  if (!res) return;
  const data = await res.json();
  toast(data.message, 'success');
  await checkFreeze();
}

async function createNewMonth() {
  const month = document.getElementById('new-month-input').value.trim();
  if (!month) { toast('Enter month name (e.g. Apr-25)', 'error'); return; }
  const res = await apiFetch('/api/settings/new-month', {
    method: 'POST', body: JSON.stringify({ month })
  });
  if (!res) return;
  const data = await res.json();
  if (!res.ok) { toast(data.detail || 'Error', 'error'); return; }
  toast(data.message, 'success');
  await loadMonths();
}

async function backupMonth() {
  const month = document.getElementById('backup-month').value;
  if (!month) { toast('Select month', 'error'); return; }
  setStatus('Backing up...');
  const res = await apiFetch('/api/settings/backup', {
    method: 'POST', body: JSON.stringify({ month })
  });
  if (!res) return;
  const data = await res.json();
  if (!res.ok) { toast(data.detail || 'Error', 'error'); setStatus('Error'); return; }
  toast(data.message, 'success');
  setStatus(data.message);
}

async function uploadSchedule() {
  const month = document.getElementById('upload-sch-month').value;
  const fileInput = document.getElementById('upload-sch-file');
  if (!month || !fileInput.files.length) { toast('Select month and file', 'error'); return; }

  setStatus('Uploading schedule...');
  const formData = new FormData();
  formData.append('file', fileInput.files[0]);

  const res = await fetch(`/api/settings/upload-schedule?month=${encodeURIComponent(month)}`, {
    method: 'POST', credentials: 'include', body: formData
  });
  const data = await res.json();
  if (!res.ok) { toast(data.detail || 'Error', 'error'); setStatus('Error'); return; }
  toast(data.message, 'success');
  setStatus(data.message);
}

async function updateHC() {
  const month = document.getElementById('hc-update-month').value;
  const fileInput = document.getElementById('hc-update-file');
  if (!month || !fileInput.files.length) { toast('Select month and xlsx file', 'error'); return; }

  setStatus('Updating HC...');
  const formData = new FormData();
  formData.append('file', fileInput.files[0]);

  const res = await fetch(`/api/settings/update-hc?month=${encodeURIComponent(month)}`, {
    method: 'POST', credentials: 'include', body: formData
  });
  const data = await res.json();
  if (!res.ok) { toast(data.detail || 'Error', 'error'); setStatus('Error'); return; }
  toast(data.message, 'success');
  setStatus(data.message);
}

// ============================================================
// Users Management Modal
// ============================================================
let usersColumns = [];

async function openUsersModal() {
  const res = await apiFetch('/api/settings/users');
  if (!res) return;
  const data = await res.json();
  if (!res.ok) { toast(data.detail || 'Error loading users', 'error'); return; }

  usersColumns = data.columns;

  // Build header
  const thead = document.getElementById('users-thead');
  thead.innerHTML = '<tr>' +
    usersColumns.map(c => `<th>${c}</th>`).join('') +
    '<th style="width:40px;"></th></tr>';

  // Build body
  const tbody = document.getElementById('users-tbody');
  tbody.innerHTML = '';
  data.rows.forEach(row => appendUserRow(row));

  document.getElementById('users-modal').style.display = 'flex';
}

function appendUserRow(values = []) {
  const tbody = document.getElementById('users-tbody');
  const tr = document.createElement('tr');
  usersColumns.forEach((col, i) => {
    const td = document.createElement('td');
    if (col === 'Access') {
      const sel = document.createElement('select');
      sel.className = 'users-cell-select';
      ['Admin', 'WF', 'OP/TR', 'Other'].forEach(opt => {
        const o = document.createElement('option');
        o.value = opt; o.textContent = opt;
        if ((values[i] || '') === opt) o.selected = true;
        sel.appendChild(o);
      });
      td.appendChild(sel);
    } else {
      const inp = document.createElement('input');
      inp.type = 'text';
      inp.className = 'users-cell-input';
      inp.value = values[i] !== undefined ? values[i] : '';
      td.appendChild(inp);
    }
    tr.appendChild(td);
  });
  // Delete row button
  const tdDel = document.createElement('td');
  const btnDel = document.createElement('button');
  btnDel.textContent = '✕';
  btnDel.className = 'btn btn-danger btn-sm';
  btnDel.style.cssText = 'padding:2px 7px;font-size:.75rem;';
  btnDel.onclick = () => tr.remove();
  tdDel.appendChild(btnDel);
  tr.appendChild(tdDel);
  tr.classList.add('row-in');
  tr.style.animationDelay = `${document.getElementById('users-tbody').children.length * 0.025}s`;
  tbody.appendChild(tr);
}

function addUserRow() {
  appendUserRow(usersColumns.map(() => ''));
}

function closeUsersModal(e) {
  if (e && e.target !== document.getElementById('users-modal')) return;
  document.getElementById('users-modal').style.display = 'none';
}

function showInfo() {
  document.getElementById('info-modal').classList.remove('hidden');
}
function closeInfo() {
  document.getElementById('info-modal').classList.add('hidden');
}

async function saveUsers() {
  const tbody = document.getElementById('users-tbody');
  const rows = [];
  tbody.querySelectorAll('tr').forEach(tr => {
    const cells = tr.querySelectorAll('td');
    const row = [];
    for (let i = 0; i < usersColumns.length; i++) {
      const inp = cells[i].querySelector('input, select');
      row.push(inp ? inp.value.trim() : '');
    }
    if (row.some(v => v !== '')) rows.push(row);
  });

  const res = await apiFetch('/api/settings/users', {
    method: 'POST',
    body: JSON.stringify({ columns: usersColumns, rows })
  });
  if (!res) return;
  const data = await res.json();
  if (!res.ok) { toast(data.detail || 'Save failed', 'error'); return; }
  toast(data.message, 'success');
  document.getElementById('users-modal').style.display = 'none';
}

// ============================================================
// Attendance Analysis
// ============================================================
async function runAttendance() {
  const dateVal = document.getElementById('att-date').value;
  if (!dateVal) { toast('Select a date', 'error'); return; }

  // Convert yyyy-mm-dd → dd-mm-yyyy for the API
  const parts = dateVal.split('-');
  const ddmmyyyy = `${parts[2]}-${parts[1]}-${parts[0]}`;

  setStatus('Generating Attendance Analysis...');
  const res = await apiFetch('/api/settings/run-attendance', {
    method: 'POST',
    body: JSON.stringify({ date: ddmmyyyy })
  });
  if (!res) return;
  if (!res.ok) {
    const e = await res.json();
    toast(e.detail || 'Error generating attendance', 'error');
    setStatus('Error');
    return;
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `Attendance Analysis ${ddmmyyyy}.xlsx`;
  a.click();
  URL.revokeObjectURL(url);
  toast('Attendance Analysis downloaded!', 'success');
  setStatus('Attendance Analysis downloaded');
}

// ============================================================
// Figma-inspired micro-interaction animations
// ============================================================
(function initAnimations() {

  // 1. Cursor glow spotlight — follows mouse with RAF smoothing
  const glow = document.createElement('div');
  glow.id = 'cursor-glow';
  document.body.appendChild(glow);
  let mouseX = -999, mouseY = -999;
  document.addEventListener('mousemove', e => { mouseX = e.clientX; mouseY = e.clientY; });
  (function trackMouse() {
    glow.style.left = mouseX + 'px';
    glow.style.top  = mouseY + 'px';
    requestAnimationFrame(trackMouse);
  })();

  // 2. Button ripple on click
  document.addEventListener('click', e => {
    const btn = e.target.closest('.btn');
    if (!btn) return;
    const rect = btn.getBoundingClientRect();
    const size = Math.max(rect.width, rect.height);
    const wave = document.createElement('span');
    wave.className = 'ripple-wave';
    wave.style.cssText = `width:${size}px;height:${size}px;left:${e.clientX - rect.left - size / 2}px;top:${e.clientY - rect.top - size / 2}px`;
    btn.appendChild(wave);
    wave.addEventListener('animationend', () => wave.remove(), { once: true });
  }, true);

  // 3. Nav button active icon re-trigger bounce on page switch
  const origShowPage = window.showPage;
  window.showPage = function(name) {
    origShowPage(name);
    const btn = document.getElementById(`btn-${name}`);
    if (btn) {
      const icon = btn.querySelector('.nav-icon');
      if (icon) {
        icon.style.animation = 'none';
        void icon.offsetWidth;
        icon.style.animation = '';
      }
    }
  };

  // 4. Stagger agent info items when shown
  const origLoadAgent = window.loadAgent;
  // Observe agent info boxes appearing and stagger their children
  const agentObserver = new MutationObserver(mutations => {
    mutations.forEach(m => {
      if (m.type === 'attributes' && m.attributeName === 'style') {
        const box = m.target;
        if (box.classList.contains('agent-info-box') && box.style.display !== 'none') {
          Array.from(box.children).forEach((item, i) => {
            item.style.animation = 'none';
            void item.offsetWidth;
            item.style.animation = `cardEnter 0.28s cubic-bezier(.22,.68,0,1.12) ${i * 0.05}s both`;
          });
        }
      }
    });
  });
  document.querySelectorAll('.agent-info-box').forEach(box => {
    agentObserver.observe(box, { attributes: true, attributeFilter: ['style'] });
  });

  // 5. Smooth number counter for status messages that contain numbers
  function animateCounter(el, target, suffix = '') {
    const start = 0;
    const duration = 600;
    const startTime = performance.now();
    function update(now) {
      const progress = Math.min((now - startTime) / duration, 1);
      const ease = 1 - Math.pow(1 - progress, 3);
      el.textContent = Math.round(start + (target - start) * ease) + suffix;
      if (progress < 1) requestAnimationFrame(update);
    }
    requestAnimationFrame(update);
  }

  // 6. Tab switch: restart the indicator animation
  const origShowReqTab = window.showReqTab;
  window.showReqTab = function(name) {
    origShowReqTab(name);
    // re-trigger tab active animation
    document.querySelectorAll('.tab-btn.active').forEach(btn => {
      btn.style.animation = 'none';
      void btn.offsetWidth;
      btn.style.animation = '';
    });
  };

})();

// ============================================================
// Flatpickr date pickers
// ============================================================
function initDatePickers() {
  const today = todayInputDate(); // yyyy-mm-dd

  // Map of input id → onChange callback
  const callbacks = {
    'swap-date':  () => { loadSwapAgent1(); loadSwapAgent2(); },
    'move-date':  () => loadMoveAgent(),
    'loe-date':   () => loadLoeAgent(),
    'abs-date':   () => loadAbsAgent(),
    'adh-date':   () => loadAdhAgent(),
  };

  document.querySelectorAll('input.datepicker').forEach(el => {
    const cb = callbacks[el.id];
    flatpickr(el, {
      dateFormat: 'Y-m-d',       // internal value stays yyyy-mm-dd (fmtDate compatible)
      altInput: true,            // show user-friendly format in a separate visible input
      altFormat: 'd/m/Y',        // display as dd/mm/yyyy
      defaultDate: today,
      disableMobile: true,
      onChange: cb ? [cb] : [],
    });
  });
}

// ============================================================
// Auto-check session on load
// ============================================================
window.addEventListener('DOMContentLoaded', async () => {
  initDatePickers();
  initUpdTable();
  // Try to restore session
  const res = await fetch('/api/me', { credentials: 'include' });
  if (res.ok) {
    currentUser = await res.json();
    await showAppPage();
  } else {
    // Auto-detect system user and trigger lookup
    try {
      const sr = await fetch('/api/system-user');
      if (sr.ok) {
        const sd = await sr.json();
        if (sd.citrix) {
          document.getElementById('citrix-input').value = sd.citrix;
          await doLookup();
        }
      }
    } catch {}
  }
});
