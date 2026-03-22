/**
 * ExpenseIQ â€” Main JavaScript
 * Handles: sidebar, dark mode, notifications, Chart.js rendering
 */

'use strict';

// â”€â”€ Chart palette â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
const CATEGORY_COLOR_STORAGE_KEY = 'expenseiq.categoryChartColors';
const CATEGORY_BASE_COLORS = [
  '#2563eb', '#dc2626', '#16a34a', '#d97706', '#7c3aed', '#0f766e',
  '#c026d3', '#ea580c', '#1d4ed8', '#15803d', '#b91c1c', '#0369a1',
  '#9333ea', '#ca8a04', '#be123c', '#0d9488', '#4f46e5', '#65a30d',
  '#db2777', '#0891b2', '#a16207', '#059669', '#7e22ce', '#c2410c',
  '#3b82f6', '#ef4444', '#22c55e', '#f59e0b', '#8b5cf6', '#14b8a6',
  '#ec4899', '#f97316', '#84cc16', '#06b6d4', '#e11d48', '#10b981'
];

let dashboardExpenseChart = null;
let dashboardIncomeChart = null;

function normalizeCategoryKey(label) {
  return String(label || '').trim().toLowerCase();
}

function loadCategoryColorMap() {
  try {
    const raw = localStorage.getItem(CATEGORY_COLOR_STORAGE_KEY);
    if (!raw) return {};
    const parsed = JSON.parse(raw);
    return parsed && typeof parsed === 'object' ? parsed : {};
  } catch (_) {
    return {};
  }
}

function saveCategoryColorMap(colorMap) {
  try {
    localStorage.setItem(CATEGORY_COLOR_STORAGE_KEY, JSON.stringify(colorMap));
  } catch (_) {}
}

function hueDistance(a, b) {
  const diff = Math.abs(a - b) % 360;
  return diff > 180 ? 360 - diff : diff;
}

function parseHslColor(cssColor) {
  const match = String(cssColor).match(/hsl\(\s*([0-9.]+)\s+([0-9.]+)%\s+([0-9.]+)%\s*\)/i);
  if (!match) return null;
  return {
    hue: Number(match[1]),
    sat: Number(match[2]),
    light: Number(match[3]),
  };
}

function buildFallbackCategoryColor(index, usedColors) {
  const satSteps = [78, 72, 84, 68];
  const lightSteps = [46, 54, 40, 60];

  for (let attempt = 0; attempt < 48; attempt++) {
    const hue = (index * 67 + attempt * 29) % 360;
    const sat = satSteps[(index + attempt) % satSteps.length];
    const light = lightSteps[(index + attempt) % lightSteps.length];
    const candidate = { hue, sat, light };

    const isDistinct = usedColors.every(color => {
      const existing = parseHslColor(color);
      if (!existing) return true;
      return (
        hueDistance(candidate.hue, existing.hue) >= 26 ||
        Math.abs(candidate.sat - existing.sat) >= 10 ||
        Math.abs(candidate.light - existing.light) >= 12
      );
    });

    if (isDistinct) {
      return `hsl(${candidate.hue} ${candidate.sat}% ${candidate.light}%)`;
    }
  }

  const hue = (index * 73) % 360;
  return `hsl(${hue} 78% 48%)`;
}

function getCategoryColor(label) {
  const key = normalizeCategoryKey(label);
  if (!key) return CATEGORY_BASE_COLORS[0];

  const colorMap = loadCategoryColorMap();
  if (colorMap[key]) return colorMap[key];

  const usedColors = Object.values(colorMap);
  const nextColor = CATEGORY_BASE_COLORS.find(color => !usedColors.includes(color))
    || buildFallbackCategoryColor(usedColors.length, usedColors);

  colorMap[key] = nextColor;
  saveCategoryColorMap(colorMap);
  return nextColor;
}

function colorsForLabels(labels) {
  return labels.map(label => getCategoryColor(label));
}

// â”€â”€ Sidebar toggle â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
const sbToggle  = document.getElementById('sbToggle');
const sidebar   = document.getElementById('sidebar');
const sbOverlay = document.getElementById('sbOverlay');

if (sbToggle) {
  sbToggle.addEventListener('click', () => {
    sidebar.classList.toggle('open');
    sbOverlay.classList.toggle('show');
  });
}
if (sbOverlay) {
  sbOverlay.addEventListener('click', () => {
    sidebar.classList.remove('open');
    sbOverlay.classList.remove('show');
  });
}

// â”€â”€ Dark mode toggle â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
const darkToggle = document.getElementById('darkToggle');
if (darkToggle) {
  darkToggle.addEventListener('click', async () => {
    const html  = document.documentElement;
    const isDark = html.getAttribute('data-theme') === 'dark';
    const nextDark = !isDark;
    html.setAttribute('data-theme', nextDark ? 'dark' : 'light');
    const icon = darkToggle.querySelector('i');
    if (icon) icon.className = nextDark ? 'bi bi-sun-fill' : 'bi bi-moon-stars-fill';

    // Persist dark mode preference via settings form
    try {
      const fd = new FormData();
      fd.append('currency', 'INR');
      fd.append('dark_mode', nextDark ? 'on' : 'off');
      await fetch('/settings', { method: 'POST', body: fd });
    } catch (_) {}
  });
}

// â”€â”€ Password eye toggle â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
function togglePw(fieldId, btn) {
  const inp = document.getElementById(fieldId);
  if (!inp) return;
  const isText = inp.type === 'text';
  inp.type = isText ? 'password' : 'text';
  const icon = btn.querySelector('i');
  if (icon) icon.className = isText ? 'bi bi-eye' : 'bi bi-eye-slash';
}

// â”€â”€ Notifications â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
function escapeHtml(str) {
  return String(str)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

function setUnreadAlertCount(count) {
  const dot = document.getElementById('notifDot');
  if (dot) {
    if (count > 0) {
      dot.textContent = String(count);
      dot.classList.remove('d-none');
    } else {
      dot.classList.add('d-none');
    }
  }

  // Dashboard KPI (server-rendered number needs to update after AJAX reads)
  const kpi = document.getElementById('unreadAlertsCount');
  if (kpi) kpi.textContent = String(count);
}

let _unreadNotificationsCache = [];

async function loadNotifications() {
  try {
    const res  = await fetch('/api/notifications');
    const data = await res.json();
    const list = document.getElementById('notifList');
    if (!list) return;

    _unreadNotificationsCache = Array.isArray(data) ? data : [];
    setUnreadAlertCount(_unreadNotificationsCache.length);

    if (_unreadNotificationsCache.length) {
      list.innerHTML = `
        <li><h6 class="dropdown-header">Notifications</h6></li>
        ${_unreadNotificationsCache.map(n => `
          <li>
            <div class="dropdown-item d-flex justify-content-between align-items-start gap-2"
              data-notif-id="${n.id}"
              data-notif-type="${escapeHtml(n.type || 'info')}"
              data-notif-message="${escapeHtml(n.message || '')}">
              <button type="button" class="btn btn-link p-0 text-start text-decoration-none notif-item flex-grow-1">
                <div class="me-2">${escapeHtml(n.message || '')}</div>
                <small class="text-muted">${escapeHtml(n.created_at || '')}</small>
              </button>
              <button type="button" class="btn btn-sm btn-outline-primary notif-mark-read" data-notif-id="${n.id}">
                Mark as Read
              </button>
            </div>
          </li>
        `).join('')}
        <li><hr class="dropdown-divider"></li>
        <li><button type="button" class="dropdown-item text-center" id="notifMarkAll">Mark All as Read</button></li>
      `;

      list.querySelectorAll('.notif-item').forEach(btn => {
        btn.addEventListener('click', () => {
          const parent = btn.closest('[data-notif-id]');
          if (!parent) return;
          const type = parent.getAttribute('data-notif-type') || 'info';
          const message = parent.getAttribute('data-notif-message') || '';
          if (message) showFlash(message, type);
        });
      });

      list.querySelectorAll('.notif-mark-read').forEach(btn => {
        btn.addEventListener('click', async (e) => {
          e.preventDefault();
          e.stopPropagation();
          const id = Number(btn.getAttribute('data-notif-id'));
          if (!Number.isFinite(id)) return;
          await markRead(id);
          loadNotifications();
        });
      });

      const markAllBtn = list.querySelector('#notifMarkAll');
      if (markAllBtn) {
        markAllBtn.addEventListener('click', async (e) => {
          e.preventDefault();
          await markAllRead();
        });
      }
    } else {
      list.innerHTML = '<li><p class="dropdown-item-text notif-empty">No new alerts</p></li>';
    }
  } catch (_) {}
}

async function markRead(id) {
  try { await fetch(`/api/notifications/read/${id}`, { method: 'POST' }); } catch (_) {}
}

async function markAllRead() {
  try { await fetch('/api/notifications/read-all', { method: 'POST' }); } catch (_) {}
  loadNotifications();
}

// â”€â”€ Auto-dismiss flashes â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
function initFlashes() {
  document.querySelectorAll('.alert').forEach(el => {
    setTimeout(() => {
      try { new bootstrap.Alert(el).close(); } catch (_) {}
    }, 4500);
  });
}

// â”€â”€ Chart helpers â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
function cssVar(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || '#888';
}

const chartDefaults = () => ({
  color: cssVar('--txt'),
  gridColor: cssVar('--border'),
  font: 'Inter, sans-serif',
});

function normalizeCategorySeries(catLabels, catValues) {
  // Accept arrays or mapping objects; always return aligned arrays.
  let labels = Array.isArray(catLabels) ? catLabels.slice() : [];
  let values = [];

  if (!labels.length && catLabels && typeof catLabels === 'object' && !Array.isArray(catLabels)) {
    labels = Object.keys(catLabels);
  }

  if (Array.isArray(catValues)) {
    values = catValues.slice();
  } else if (catValues && typeof catValues === 'object') {
    values = labels.map(l => catValues[l]);
  }

  const pairs = labels.map((l, idx) => {
    const label = (l == null ? '' : String(l)).trim();
    let v = idx < values.length ? values[idx] : 0;
    if (v == null) v = 0;
    if (typeof v === 'string') v = v.replaceAll(',', '').trim();
    const n = Number(v);
    return { label, value: Number.isFinite(n) ? n : 0 };
  });

  // Keep every valid category label. Zero-value categories should remain in the
  // legend/data mapping instead of being dropped during normalization.
  const filtered = pairs.filter(p => p.label.length > 0);
  return {
    labels: filtered.map(p => p.label),
    values: filtered.map(p => p.value),
  };
}

function buildVisiblePieValues(values) {
  const numeric = values.map(v => {
    const n = Number(v);
    return Number.isFinite(n) ? n : 0;
  });
  const positive = numeric.filter(v => v > 0);
  const total = positive.reduce((sum, v) => sum + v, 0);
  if (!total || positive.length < 2) return numeric;

  const minRatio = Math.min(0.02, 0.8 / positive.length);
  const minVisible = total * minRatio;
  const adjusted = numeric.slice();
  let deficit = 0;
  let surplus = 0;

  adjusted.forEach((value, idx) => {
    if (value > 0 && value < minVisible) {
      deficit += (minVisible - value);
      adjusted[idx] = minVisible;
    } else if (value > minVisible) {
      surplus += (value - minVisible);
    }
  });

  if (deficit <= 0 || surplus <= 0) return adjusted;

  adjusted.forEach((value, idx) => {
    if (numeric[idx] > minVisible) {
      const available = numeric[idx] - minVisible;
      adjusted[idx] = value - (deficit * (available / surplus));
    }
  });

  return adjusted;
}

function buildCategoryChart(chartId, cats) {
  const d = chartDefaults();
  const el = document.getElementById(chartId);
  if (!el || !cats.labels.length) return null;

  const displayValues = buildVisiblePieValues(cats.values);
  return new Chart(el, {
    type: 'doughnut',
    data: {
      labels: cats.labels,
      datasets: [{
        data: displayValues,
        backgroundColor: colorsForLabels(cats.labels),
        borderWidth: 2,
        borderColor: cssVar('--card'),
      }],
    },
    options: {
      responsive: true, maintainAspectRatio: false,
      plugins: {
        legend: {
          position: 'right',
          labels: { color: d.color, font: { family: d.font, size: 12 }, boxWidth: 14, padding: 10 },
        },
        tooltip: {
          callbacks: {
            label: (ctx) => {
              const label = ctx.label || '';
              const v = Number(ctx.parsed);
              const total = cats.values.reduce((sum, item) => sum + (Number.isFinite(Number(item)) ? Number(item) : 0), 0);
              const pct = total > 0 ? (v / total) * 100 : 0;
              const formatted = Number.isFinite(v)
                ? v.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 4 })
                : '0.00';
              return `${label}: ₹${formatted} (${pct.toFixed(2)}%)`;
            },
          },
        },
      },
    },
  });
}

// Dashboard: expense + income category charts
function initDashboardCharts(expenseLabels, expenseValues, incomeLabels, incomeValues) {
  const expenseCats = normalizeCategorySeries(expenseLabels, expenseValues);
  const incomeCats = normalizeCategorySeries(incomeLabels, incomeValues);

  if (dashboardExpenseChart) dashboardExpenseChart.destroy();
  if (dashboardIncomeChart) dashboardIncomeChart.destroy();

  dashboardExpenseChart = buildCategoryChart('catChart', expenseCats);
  dashboardIncomeChart = buildCategoryChart('incomeCatChart', incomeCats);
}

// --- Manual vs Automatic Entry Switching ---
const dateManual = document.getElementById('date');
const dateAuto   = document.getElementById('date-auto');
const categoryField = document.getElementById('category');
const categoryHidden = document.getElementById('category-hidden');
const titleField = document.getElementById('title') || document.getElementById('source');
const entryForm = document.getElementById('expense-form') || document.getElementById('income-form');
let autoCategoryDetected = false;

if (dateManual && dateAuto) {
  dateManual.addEventListener('input', () => { dateAuto.value = dateManual.value; });
  dateAuto.addEventListener('input',   () => { dateManual.value = dateAuto.value; });
}

function getAutoCategoryPlaceholder() {
  if (!categoryField) return null;
  return categoryField.querySelector('option[data-auto-placeholder="true"]');
}

function clearAutoCategoryPlaceholder() {
  const placeholder = getAutoCategoryPlaceholder();
  if (placeholder) placeholder.remove();
}

function ensureCategoryOption(value) {
  if (!categoryField || !value) return null;
  const normalized = value.trim();
  if (!normalized) return null;

  let option = Array.from(categoryField.options).find(opt => opt.value === normalized);
  if (!option) {
    option = new Option(normalized, normalized);
    categoryField.add(option);
  }
  return option;
}

function setCategoryValue(value, placeholderText = '') {
  if (!categoryField) return;

  const normalized = typeof value === 'string' ? value.trim() : '';
  autoCategoryDetected = Boolean(normalized);
  if (normalized) {
    clearAutoCategoryPlaceholder();
    ensureCategoryOption(normalized);
    categoryField.value = normalized;
  } else {
    let placeholder = getAutoCategoryPlaceholder();
    if (!placeholder) {
      placeholder = new Option('', '');
      placeholder.dataset.autoPlaceholder = 'true';
      categoryField.add(placeholder, 0);
    }
    placeholder.text = placeholderText;
    categoryField.value = '';
  }

  syncCategorySubmissionValue();
}

function syncCategorySubmissionValue() {
  if (categoryField && categoryHidden) {
    categoryHidden.value = categoryField.value;
  }
}

function setCategoryAutoMode(isAuto) {
  if (!categoryField || !categoryHidden) return;

  if (!isAuto) {
    clearAutoCategoryPlaceholder();
    if (!categoryField.value && categoryField.options.length) {
      categoryField.value = categoryField.options[0].value;
    }
  }

  syncCategorySubmissionValue();
  categoryField.disabled = isAuto;
  categoryField.classList.toggle('bg-light', isAuto);
  categoryField.classList.toggle('text-muted', isAuto);
  categoryField.setAttribute('aria-disabled', isAuto ? 'true' : 'false');
  categoryHidden.disabled = !isAuto;
}

function setTitleAutoMode(isAuto) {
  if (!titleField) return;

  titleField.readOnly = isAuto;
  titleField.classList.toggle('bg-light', isAuto);
  titleField.classList.toggle('text-muted', isAuto);
  titleField.setAttribute('aria-readonly', isAuto ? 'true' : 'false');
}

if (categoryField && categoryHidden) {
  categoryField.addEventListener('change', syncCategorySubmissionValue);
  syncCategorySubmissionValue();
}

if (entryForm) {
  entryForm.addEventListener('submit', (e) => {
    const autoRadio = document.getElementById('mode-auto');
    const isAuto = Boolean(autoRadio && autoRadio.checked);
    if (!isAuto || !categoryHidden) return;

    if (!autoCategoryDetected || !categoryHidden.value.trim()) {
      e.preventDefault();
      const errorDiv = document.getElementById('ocr-error');
      const message = 'Category could not be detected. Please try scanning again.';
      if (errorDiv) {
        errorDiv.textContent = message;
        errorDiv.classList.remove('d-none');
      } else {
        alert(message);
      }
    }
  });
}

document.querySelectorAll('input[name="entry_mode"]').forEach(radio => {
  radio.addEventListener('change', (e) => {
    const isAuto = e.target.value === 'auto';
    const autoSection = document.getElementById('section-auto');
    const manualDateGroup = document.getElementById('manual-date-group');
    const amountField = document.getElementById('amount');
    
    if (autoSection) autoSection.classList.toggle('d-none', !isAuto);
    // Hide manual date when in auto mode to avoid duplication focus
    if (manualDateGroup) manualDateGroup.classList.toggle('d-none', isAuto);
    if (isAuto) autoCategoryDetected = false;
    setCategoryAutoMode(isAuto);
    setTitleAutoMode(isAuto);
    
    // Important: disabled inputs are not submitted with the form.
    // Use readonly so OCR-filled amount still saves on submit.
    if (amountField) {
      amountField.readOnly = isAuto;
      if (isAuto) {
        amountField.placeholder = "Auto-filling...";
      } else {
        amountField.placeholder = "";
      }
    }
  });
});

// --- OCR Receipt Extraction ---
function handleReceiptUpload(inputId, endpoint) {
  const receiptInput = document.getElementById(inputId);
  if (receiptInput) {
    receiptInput.addEventListener('change', async (e) => {
      const file = e.target.files[0];
      if (!file) return;

       const loading = document.getElementById('ocr-loading');
       const errorDiv = document.getElementById('ocr-error');
       
       const allowedExts = ['.jpg', '.jpeg', '.png', '.pdf', '.doc', '.docx'];
       const fileName = (file.name || '').toLowerCase();
       const ext = fileName.includes('.') ? fileName.slice(fileName.lastIndexOf('.')) : '';
       const mime = (file.type || '').toLowerCase();
       const isAllowedMime = mime.startsWith('image/') || mime === 'application/pdf' ||
         mime === 'application/msword' ||
         mime === 'application/vnd.openxmlformats-officedocument.wordprocessingml.document';
       const isAllowedByExt = allowedExts.includes(ext);
       if (!isAllowedMime && !isAllowedByExt) {
         e.target.value = ''; // Reset input
         errorDiv.textContent = 'Unsupported file format. Please upload PNG, JPG, JPEG, PDF, DOC, or DOCX.';
         errorDiv.classList.remove('d-none');
         return;
       }
      
      loading.classList.remove('d-none');
      errorDiv.classList.add('d-none');
      setCategoryValue('', 'Detecting category...');
      
      const formData = new FormData();
      formData.append('bill', file); // Updated to match backend 'bill'

      try {
        const res = await fetch(endpoint, {
          method: 'POST',
          body: formData
        });
        
        const data = await res.json();
        
        if (!res.ok) {
          throw new Error(data.error || 'Failed to extract data');
        }

        const extractedAmount = (data.total !== undefined && data.total !== null && data.total !== '')
          ? data.total
          : data.amount;
        const amountNum = extractedAmount === undefined || extractedAmount === null || extractedAmount === ''
          ? NaN
          : Number(extractedAmount);
        const hasAmount = Number.isFinite(amountNum) && amountNum > 0;
        const hasDate = typeof data.date === 'string' && data.date.trim().length > 0;
        if (!hasAmount) {
          throw new Error('Unable to extract total amount clearly.');
        }

        // Switch to auto mode so the UI reflects scanned values.
        const autoRadio = document.getElementById('mode-auto');
        if (autoRadio) {
          autoRadio.checked = true;
          autoRadio.dispatchEvent(new Event('change', { bubbles: true }));
        }

        // Auto-fill form fields
        if (inputId === 'expense-receipt-upload') {
          if (document.getElementById('title') && data.vendor) {
            document.getElementById('title').value = data.vendor;
          }
        } else if (inputId === 'income-receipt-upload') {
          if (document.getElementById('source') && data.vendor) {
            document.getElementById('source').value = data.vendor;
          }
        }
        
        const amountField = document.getElementById('amount');
        if (amountField) {
          amountField.value = amountNum;
          amountField.readOnly = true;
        }
        
        if (hasDate) {
          if (document.getElementById('date')) document.getElementById('date').value = data.date;
          if (document.getElementById('date-auto')) document.getElementById('date-auto').value = data.date;
        } else if (typeof showFlash === 'function') {
          showFlash('Could not detect date from document. Please verify or select it manually.', 'warning');
        }
        
        if (data.category && document.getElementById('category')) {
          setCategoryValue(data.category);
        } else {
          setCategoryValue('', 'Category not detected');
          throw new Error('Category could not be detected. Please try scanning again.');
        }
        
        if (data.extracted_text && document.getElementById('extracted_text')) {
          document.getElementById('extracted_text').value = data.extracted_text;
        }
        
        console.log("Extracted items:", data.items);
      } catch (err) {
        errorDiv.textContent = err.message;
        errorDiv.classList.remove('d-none');
        receiptInput.value = ''; // Reset input on error to enforce re-uploading
        setCategoryValue('', 'Category not detected');
        // Allow editing if OCR failed
        const amountField = document.getElementById('amount');
        if (amountField) amountField.readOnly = false;
      } finally {
        loading.classList.add('d-none');
      }
    });
  }
}

handleReceiptUpload('expense-receipt-upload', '/api/ocr/scan-expense-bill');
handleReceiptUpload('income-receipt-upload', '/api/ocr/scan-income-bill');

// Reports: same category pies as dashboard
function initReportCharts(expenseLabels, expenseValues, incomeLabels, incomeValues) {
  const expenseCats = normalizeCategorySeries(expenseLabels, expenseValues);
  const incomeCats = normalizeCategorySeries(incomeLabels, incomeValues);

  buildCategoryChart('catChart', expenseCats);
  buildCategoryChart('incomeCatChart', incomeCats);
}

// Yearly
function initYearlyCharts(monthLabels, monthExp, monthInc, expenseLabels, expenseValues, incomeLabels, incomeValues) {
  const d = chartDefaults();

  if (document.getElementById('yearChart')) {
    new Chart(document.getElementById('yearChart'), {
      type: 'bar',
      data: {
        labels: monthLabels,
        datasets: [
          { label: 'Expenses', data: monthExp, backgroundColor: 'rgba(239,68,68,.7)', borderRadius: 4 },
          { label: 'Income',   data: monthInc, backgroundColor: 'rgba(34,197,94,.7)',  borderRadius: 4 },
        ],
      },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { labels: { color: d.color, font: { family: d.font } } } },
        scales: {
          x: { ticks: { color: d.color }, grid: { display: false } },
          y: { ticks: { color: d.color, callback: v => '₹' + v }, grid: { color: d.gridColor } },
        },
      },
    });
  }

  initReportCharts(expenseLabels, expenseValues, incomeLabels, incomeValues);
}

// â”€â”€ Category Management â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
async function addCategory(type) {
  const input = document.getElementById(`new${type.charAt(0).toUpperCase() + type.slice(1)}Cat`);
  const name = input.value.trim();
  if (!name) return;

  try {
    const fd = new FormData();
    fd.append('name', name);
    fd.append('type', type);
    const res = await fetch('/settings/categories/add', { method: 'POST', body: fd });
    const data = await res.json();
    if (res.ok) {
      input.value = '';
      showFlash(data.message || 'Category added successfully.', 'success');
      // Add to list
      const list = document.querySelector(`.${type}-categories`);
      if (!list) return;
      const item = document.createElement('div');
      item.className = 'list-group-item d-flex justify-content-between align-items-center';
      if (data.default_restored) {
        item.innerHTML = `
          <span>${escapeHtml(data.name || name)}</span>
          <div class="d-flex align-items-center gap-2">
            <span class="badge bg-secondary rounded-pill">Default</span>
            <button type="button" class="btn btn-link text-danger p-0" title="Delete Category" onclick='deleteDefaultCategory(${JSON.stringify(data.name || name)}, "${type}", this)'>
              <i class="bi bi-trash"></i>
            </button>
          </div>
        `;
      } else {
        item.innerHTML = `
          <span>${escapeHtml(name)}</span>
          <button type="button" class="btn btn-link text-danger p-0" title="Delete Category" onclick="deleteCategory(${data.id}, '${type}', this)">
            <i class="bi bi-trash"></i>
          </button>
        `;
      }
      list.appendChild(item);
    } else {
      showFlash(data.message || 'Failed to add category.', 'danger');
    }
  } catch (e) {
    showFlash('Error adding category.', 'danger');
  }
}

async function deleteCategory(catId, type, btnEl) {
  if (!confirm('Delete this category?')) return;

  try {
    const res = await fetch(`/settings/categories/delete/${catId}`, { method: 'POST' });
    const data = await res.json();
    if (res.ok) {
      showFlash('Category deleted successfully.', 'success');
      // Remove from list
      if (btnEl) {
        const row = btnEl.closest('.list-group-item');
        if (row) row.remove();
        return;
      }
      const fallback = document.querySelector(`[data-cat-id="${catId}"]`);
      if (fallback) {
        const row = fallback.closest('.list-group-item');
        if (row) row.remove();
      }
    } else {
      showFlash(data.message || 'Failed to delete category.', 'danger');
    }
  } catch (e) {
    showFlash('Error deleting category.', 'danger');
  }
}

async function deleteDefaultCategory(name, type, btnEl) {
  if (!confirm('Delete this category?')) return;

  try {
    const fd = new FormData();
    fd.append('name', name);
    fd.append('type', type);
    const res = await fetch('/settings/categories/delete-default', { method: 'POST', body: fd });
    const data = await res.json();
    if (res.ok) {
      showFlash(data.message || 'Category deleted successfully.', 'success');
      if (btnEl) {
        const row = btnEl.closest('.list-group-item');
        if (row) row.remove();
      }
    } else {
      showFlash(data.message || 'Failed to delete category.', 'danger');
    }
  } catch (e) {
    showFlash('Error deleting category.', 'danger');
  }
}

function showFlash(message, type) {
  const flashWrap = document.querySelector('.flash-wrap');
  if (!flashWrap) return;
  const alert = document.createElement('div');
  alert.className = `alert alert-${type} alert-dismissible fade show`;
  alert.innerHTML = `${message}<button type="button" class="btn-close" data-bs-dismiss="alert"></button>`;
  flashWrap.appendChild(alert);
  setTimeout(() => alert.remove(), 4500);
}

// Load notifications on page load
document.addEventListener('DOMContentLoaded', loadNotifications);

