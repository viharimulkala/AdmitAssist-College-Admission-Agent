/**
 * app.js
 * ------
 * AdmitAssist frontend logic.
 * Handles chat, comparison, personalised suggestions, and profile.
 */

const API_BASE = 'https://admitassist-college-admission-agent-1.onrender.com/';

// ── State ────────────────────────────────────────────────────────────────────
let isBusy = false;

// ── On page load ─────────────────────────────────────────────────────────────
window.addEventListener('DOMContentLoaded', () => {
  checkHealth();
});

async function checkHealth() {
  try {
    const res = await fetch(`${API_BASE}/`);
    if (!res.ok) return;
    const data = await res.json();
    if (data.demo_mode) {
      document.getElementById('demo-badge').classList.remove('hidden');
    }
    console.log(`AdmitAssist backend ready | KB chunks: ${data.kb_chunks_loaded} | demo_mode: ${data.demo_mode}`);
  } catch (e) {
    // Backend not running yet – show a gentle warning in chat
    appendMessage('assistant', buildErrorMsg(
      "⚠️ Cannot connect to the AdmitAssist backend at <code>localhost:8000</code>. " +
      "Please start the server first:<br><code>python backend/main.py</code>",
    ), []);
    console.warn('Backend health check failed:', e);
  }
}

// ── Tab switching ─────────────────────────────────────────────────────────────
function switchTab(name, btn) {
  // Deactivate all
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  document.querySelectorAll('.tab-panel').forEach(p => {
    p.classList.remove('active');
    p.classList.add('hidden');
  });
  // Activate target
  btn.classList.add('active');
  const panel = document.getElementById(`tab-${name}`);
  panel.classList.remove('hidden');
  panel.classList.add('active');
}python backend/main.py

// ── Profile helpers ───────────────────────────────────────────────────────────
function buildProfile() {
  const name            = document.getElementById('student-name').value.trim();
  const marks12th       = parseFloat(document.getElementById('marks-12th').value) || null;
  const jeeMainPct      = parseFloat(document.getElementById('jee-main-pct').value) || null;
  const jeeAdvRank      = parseInt(document.getElementById('jee-adv-rank').value) || null;
  const gateScore       = parseFloat(document.getElementById('gate-score').value) || null;
  const category        = document.getElementById('category').value || null;
  const preferredCourse = document.getElementById('preferred-course').value.trim() || null;
  const locationPref    = document.getElementById('location-pref').value.trim() || null;
  const budget          = parseInt(document.getElementById('budget').value) || null;
  const collegeType     = document.getElementById('college-type').value || null;

  const profile = {};
  if (name)            profile.name = name;
  if (marks12th)       profile.marks_12th = marks12th;
  if (jeeMainPct)      profile.jee_main_percentile = jeeMainPct;
  if (jeeAdvRank)      profile.jee_advanced_rank = jeeAdvRank;
  if (gateScore)       profile.gate_score = gateScore;
  if (category)        profile.category = category;
  if (preferredCourse) profile.preferred_course = preferredCourse;
  if (locationPref)    profile.location_preference = locationPref;
  if (budget)          profile.budget_inr = budget;
  if (collegeType && collegeType !== 'Any') profile.college_type_preference = collegeType;

  return Object.keys(profile).length > 0 ? profile : null;
}

function clearProfile() {
  document.querySelectorAll('#profile-form input, #profile-form select').forEach(el => {
    el.value = '';
  });
  document.getElementById('college-type').value = 'Any';
}

// ── Chat ──────────────────────────────────────────────────────────────────────
function handleChatKey(e) {
  if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
    e.preventDefault();
    sendChat();
  }
}

function quickQuery(text) {
  document.getElementById('chat-input').value = text;
  sendChat();
}

async function sendChat() {
  if (isBusy) return;
  const input = document.getElementById('chat-input');
  const query = input.value.trim();
  if (!query) return;

  input.value = '';
  appendMessage('student', escapeHtml(query), []);

  const profile = buildProfile();
  const payload = { query, top_k: 5 };
  if (profile) payload.profile = profile;

  await callAPI('/chat', payload, 'POST');
}

async function getPersonalisedSuggestions() {
  if (isBusy) return;
  const profile = buildProfile();
  if (!profile) {
    alert('Please fill in at least a few profile details (course, marks, or exam score) to get personalised suggestions.');
    return;
  }

  // Switch to chat tab to show the response
  const chatBtn = document.querySelector('.tab-btn');
  switchTab('chat', chatBtn);

  appendMessage('student', '🎯 Get personalised college suggestions for my profile', []);

  const payload = { profile };
  await callAPI('/suggest', payload, 'POST');
}

// ── Comparison ────────────────────────────────────────────────────────────────
async function runComparison() {
  const checkboxes = document.querySelectorAll('#college-checkboxes input[type="checkbox"]:checked');
  const selected   = Array.from(checkboxes).map(cb => cb.value);

  if (selected.length < 2) {
    alert('Please select at least 2 colleges to compare.');
    return;
  }

  const aspect  = document.getElementById('compare-aspect').value;
  const profile = buildProfile();

  const payload = { colleges: selected, aspect };
  if (profile) payload.profile = profile;

  const resultDiv = document.getElementById('compare-result');
  resultDiv.classList.remove('hidden');
  resultDiv.innerHTML = '<p>⏳ Retrieving comparison data…</p>';

  setLoading(true);
  try {
    const res = await fetch(`${API_BASE}/compare`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });

    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      resultDiv.innerHTML = `<p style="color:red">Error: ${err.detail || res.statusText}</p>`;
      return;
    }

    const data = await res.json();
    resultDiv.innerHTML = renderMarkdown(data.answer) + buildSourcesHtml(data.sources);
  } catch (e) {
    resultDiv.innerHTML = `<p style="color:red">Network error: ${e.message}. Is the backend running?</p>`;
  } finally {
    setLoading(false);
  }
}

// ── Core API caller ───────────────────────────────────────────────────────────
async function callAPI(endpoint, payload, method) {
  isBusy = true;
  setSendDisabled(true);
  const typingId = appendTypingIndicator();

  try {
    const res = await fetch(`${API_BASE}${endpoint}`, {
      method,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });

    removeTypingIndicator(typingId);

    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      appendMessage('assistant', buildErrorMsg(`API error (${res.status}): ${err.detail || res.statusText}`), [], true);
      return;
    }

    const data = await res.json();
    appendMessage('assistant', renderMarkdown(data.answer), data.sources || []);
  } catch (e) {
    removeTypingIndicator(typingId);
    appendMessage('assistant', buildErrorMsg(
      `Network error: ${escapeHtml(e.message)}<br>Make sure the backend is running: <code>python backend/main.py</code>`
    ), [], true);
  } finally {
    isBusy = false;
    setSendDisabled(false);
  }
}

// ── DOM helpers ───────────────────────────────────────────────────────────────
function appendMessage(role, htmlContent, sources, isError = false) {
  const container = document.getElementById('chat-messages');

  const isStudent = role === 'student';
  const msgDiv    = document.createElement('div');
  msgDiv.className = `message ${isStudent ? 'student-message' : 'assistant-message'}${isError ? ' error-message' : ''}`;

  const avatar = isStudent ? '🧑‍🎓' : '🤖';
  const name   = isStudent ? 'You' : 'AdmitAssist';

  const sourcesHtml = (!isStudent && sources && sources.length > 0)
    ? buildSourcesHtml(sources)
    : '';

  msgDiv.innerHTML = `
    <div class="msg-avatar">${avatar}</div>
    <div class="msg-body">
      <div class="msg-name">${name}</div>
      <div class="msg-text">${htmlContent}</div>
      ${sourcesHtml}
    </div>
  `;

  container.appendChild(msgDiv);
  container.scrollTop = container.scrollHeight;
  return msgDiv;
}

function appendTypingIndicator() {
  const container = document.getElementById('chat-messages');
  const id = 'typing-' + Date.now();
  const el = document.createElement('div');
  el.id = id;
  el.className = 'message assistant-message typing-indicator';
  el.innerHTML = `
    <div class="msg-avatar">🤖</div>
    <div class="msg-body">
      <div class="msg-name">AdmitAssist</div>
      <div class="msg-text"><span class="dot"></span><span class="dot"></span><span class="dot"></span></div>
    </div>
  `;
  container.appendChild(el);
  container.scrollTop = container.scrollHeight;
  return id;
}

function removeTypingIndicator(id) {
  const el = document.getElementById(id);
  if (el) el.remove();
}

function buildSourcesHtml(sources) {
  if (!sources || sources.length === 0) return '';
  const chips = sources.map(s => {
    const cls = `source-chip section-${(s.section || '').toLowerCase()}`;
    const label = [s.college_name, s.course_name, s.section]
      .filter(Boolean).join(' › ');
    return `<span class="${cls}" title="Score: ${s.score}">${escapeHtml(label)}</span>`;
  }).join('');
  return `
    <div class="sources-section">
      <div class="sources-title">📎 Sources from Knowledge Base</div>
      ${chips}
    </div>
  `;
}

function buildErrorMsg(html) {
  return `<p>${html}</p>`;
}

function setSendDisabled(disabled) {
  document.querySelector('.send-btn').disabled = disabled;
  document.querySelector('.btn-primary:not(.btn-full + .btn-primary)');
  // Also disable quick chips while busy
  document.querySelectorAll('.chip').forEach(c => c.disabled = disabled);
}

function setLoading(show) {
  document.getElementById('loading-overlay').classList.toggle('hidden', !show);
}

// ── Simple Markdown renderer ──────────────────────────────────────────────────
function renderMarkdown(text) {
  if (!text) return '';

  let html = escapeHtml(text);

  // Bold **text** or __text__
  html = html.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
  html = html.replace(/__(.*?)__/g, '<strong>$1</strong>');

  // Italic *text*
  html = html.replace(/\*(.*?)\*/g, '<em>$1</em>');

  // Inline code `code`
  html = html.replace(/`([^`]+)`/g, '<code>$1</code>');

  // Horizontal rule ---
  html = html.replace(/^---+$/gm, '<hr style="border:none;border-top:1px solid #e2e8f0;margin:10px 0;">');

  // Unordered list items
  html = html.replace(/^[\-\*] (.+)$/gm, '<li>$1</li>');
  html = html.replace(/(<li>.*<\/li>)/gs, '<ul>$1</ul>');
  // Collapse multiple consecutive <ul> tags
  html = html.replace(/<\/ul>\s*<ul>/g, '');

  // Numbered list
  html = html.replace(/^\d+\. (.+)$/gm, '<li>$1</li>');

  // Headers ### ## #
  html = html.replace(/^### (.+)$/gm, '<h4>$1</h4>');
  html = html.replace(/^## (.+)$/gm, '<h3>$1</h3>');
  html = html.replace(/^# (.+)$/gm, '<h2>$1</h2>');

  // Line breaks / paragraphs
  // Convert double newlines to paragraph breaks
  html = html.split(/\n\n+/).map(para => {
    const trimmed = para.trim();
    if (!trimmed) return '';
    if (trimmed.startsWith('<h') || trimmed.startsWith('<ul') || trimmed.startsWith('<hr') || trimmed.startsWith('<li')) {
      return trimmed;
    }
    return `<p>${trimmed.replace(/\n/g, '<br>')}</p>`;
  }).join('\n');

  return html;
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}
