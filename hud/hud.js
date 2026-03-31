// memoize — HUD State Machine + WebSocket Client
// Source of truth: docs/superpowers/specs/2026-03-17-phase5-hud-design.md
// pywebview API: window.events.moved handled in backend/hud.py (Python side)

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

const STATE = { IDLE: 0, TIP: 1, TIP_HOVER: 2, LEVEL_UP_PEAK: 3, LEVEL_UP_SETTLE: 4 };
const MILESTONES = [3, 7, 15, 30, 50, 100];

// Punchline copy — rotated to avoid staleness
const PUNCHLINES_AMBER = ['YOU CAN DO BETTER.', "THERE'S A FASTER WAY.", 'COME ON.'];
const PUNCHLINES_RED   = ['SURE THIS IS RIGHT?', 'REALLY?', 'INTERESTING CHOICE.'];
let punchlineIdx = 0;

// ASCII texture chars for idle/peak/settle states
const ASCII_CHARS_IDLE  = '░▒·╌─│┼╎╴╶';
const ASCII_CHARS_PEAK  = '▲△▴▵▲▲';
const HIDDEN_CURSOR     = '█_░░';  // bottom-right of idle texture — delight detail

// ---------------------------------------------------------------------------
// State
// ---------------------------------------------------------------------------

let currentState = STATE.IDLE;
let currentTip   = null;
let currentStats = null;
let sessionLearned = 0;
let levelNum = 0;
let levelUpTimer1 = null;
let levelUpTimer2 = null;

// ---------------------------------------------------------------------------
// DOM refs
// ---------------------------------------------------------------------------

const body           = document.body;
const asciiBg        = document.getElementById('ascii-bg');
const tipCard        = document.getElementById('tip-card');
const typeBadge      = document.getElementById('type-badge');
const cmdRaw         = document.getElementById('cmd-raw');
const cmdDo          = document.getElementById('cmd-do');
const insteadSection = document.getElementById('instead-of-section');
const hoverSection   = document.getElementById('hover-section');
const explanation    = document.getElementById('explanation');
const cmdExample     = document.getElementById('cmd-example');
const flagsLine      = document.getElementById('flags-line');
const statsLine      = document.getElementById('stats-line');
const punchlineEl    = document.getElementById('punchline');
const dirPathEl      = document.getElementById('dir-path');
const levelUpOverlay = document.getElementById('level-up-overlay');
const levelNumEl     = document.getElementById('level-num');

// ---------------------------------------------------------------------------
// ASCII texture generation
// ---------------------------------------------------------------------------

function generateAscii(chars, rows, cols) {
  let out = '';
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      out += chars[Math.floor(Math.random() * chars.length)];
    }
    out += '\n';
  }
  return out;
}

function refreshAscii(chars) {
  // 210px / 7.5px char ≈ 28 cols; 164px / (7.5px * 1.2 line-height) ≈ 18 rows
  let content = generateAscii(chars, 18, 28);
  // Embed hidden cursor (█_░░) at bottom-right of idle texture — delight detail
  if (chars === ASCII_CHARS_IDLE) {
    const lines = content.split('\n');
    const lastIdx = lines.length - 2;  // last content row (final entry is empty after \n)
    if (lastIdx >= 0 && lines[lastIdx].length >= 4) {
      lines[lastIdx] = lines[lastIdx].slice(0, -4) + HIDDEN_CURSOR;
    }
    content = lines.join('\n');
  }
  asciiBg.textContent = content;
}

// Refresh ASCII texture on an interval for subtle animation effect
let asciiInterval = null;
function startAsciiRefresh(chars, intervalMs) {
  if (asciiInterval) clearInterval(asciiInterval);
  refreshAscii(chars);
  asciiInterval = setInterval(() => refreshAscii(chars), intervalMs);
}

// ---------------------------------------------------------------------------
// State machine
// ---------------------------------------------------------------------------

function setState(newState) {
  currentState = newState;

  // Update body data-state attribute for CSS-driven visibility
  const stateNames = ['idle', 'tip', 'tip-hover', 'level-up-peak', 'level-up-settle'];
  body.dataset.state = stateNames[newState];

  if (newState === STATE.IDLE) {
    startAsciiRefresh(ASCII_CHARS_IDLE, 4000);
    punchlineEl.textContent = 'JUST RELAXING...';
    punchlineEl.className = 'punchline';

  } else if (newState === STATE.TIP) {
    startAsciiRefresh(ASCII_CHARS_IDLE, 4000);
    populateTipCard();

  } else if (newState === STATE.TIP_HOVER) {
    // hover section visibility driven by CSS data-state selector
    populateTipCard();

  } else if (newState === STATE.LEVEL_UP_PEAK) {
    startAsciiRefresh(ASCII_CHARS_PEAK, 100);
    punchlineEl.textContent = 'SKILL GAINED.';
    punchlineEl.className = 'punchline amber';
    // Re-trigger drop-in animation by cloning the element to force animation restart
    const parent = levelNumEl.parentNode;
    const clone = levelNumEl.cloneNode(true);
    clone.textContent = String(levelNum);
    parent.replaceChild(clone, levelNumEl);

  } else if (newState === STATE.LEVEL_UP_SETTLE) {
    startAsciiRefresh(ASCII_CHARS_IDLE, 4000);
    punchlineEl.textContent = 'JUST RELAXING...';
    punchlineEl.className = 'punchline';
    // Warm ASCII settle color (overrides CSS transition temporarily)
    asciiBg.style.color = 'var(--ascii-settle)';
    // Add LVL echo — the thermal residue ghost
    let echo = document.getElementById('lvl-echo');
    if (!echo) {
      echo = document.createElement('span');
      echo.id = 'lvl-echo';
      echo.className = 'lvl-echo';
      body.appendChild(echo);
    }
    echo.textContent = `LVL ${levelNum}`;
  }
}

function populateTipCard() {
  if (!currentTip) return;

  // Determine tip type from reason field
  // reason contains the scorer explanation; use amber as default, red for mistakes
  const isMistake = currentTip.reason && currentTip.reason.toLowerCase().includes('mistake');
  const accentClass = isMistake ? 'red' : 'amber';

  typeBadge.textContent = isMistake ? '[!]' : '[~]';
  typeBadge.className = `type-badge ${accentClass}`;

  // DO command — the hero element
  cmdDo.textContent = currentTip.command;

  // INSTEAD OF — derive from reason if it contains a raw command reference
  // Pattern: reason may contain "instead of: <cmd>" or "instead of <cmd>"
  const insteadMatch = currentTip.reason && currentTip.reason.match(/instead of[:\s]+(.+)/i);
  if (insteadMatch) {
    cmdRaw.textContent = insteadMatch[1].trim();
    cmdRaw.className = `cmd-raw${isMistake ? ' mistake' : ''}`;
    insteadSection.style.display = '';
  } else {
    insteadSection.style.display = 'none';
  }

  // Explanation — prefer description (human "why") over raw scorer reason (HUD-04)
  explanation.textContent = currentTip.description || currentTip.reason || '';

  // Example usage (HUD-04)
  if (currentTip.example) {
    cmdExample.textContent = currentTip.example;
    cmdExample.style.display = '';
  } else {
    cmdExample.style.display = 'none';
  }

  // Flags reference (HUD-04)
  if (currentTip.flags) {
    flagsLine.textContent = currentTip.flags;
    flagsLine.style.display = '';
  } else {
    flagsLine.style.display = 'none';
  }

  // Punchline — rotated variant from the appropriate set
  const variants = isMistake ? PUNCHLINES_RED : PUNCHLINES_AMBER;
  punchlineEl.textContent = variants[punchlineIdx % variants.length];
  punchlineEl.className = `punchline ${accentClass}`;
}

// ---------------------------------------------------------------------------
// Stats
// ---------------------------------------------------------------------------

function updateStats(stats) {
  currentStats = stats;
  const { streak_days, learned_today } = stats;
  statsLine.textContent = `${streak_days}d streak · ${learned_today} learned today`;
}

// ---------------------------------------------------------------------------
// Mark learned
// ---------------------------------------------------------------------------

function onMarkLearned() {
  if (!currentTip) return;
  markLearned(currentTip.command);
  sessionLearned++;
  punchlineIdx++;

  // Check milestone — fire level-up if sessionLearned matches one
  if (MILESTONES.includes(sessionLearned)) {
    const milestoneLevel = MILESTONES.indexOf(sessionLearned) + 1;
    triggerLevelUp(milestoneLevel);
  } else {
    // No milestone: return to idle; next tip arrives on next WS push
    currentTip = null;
    setState(STATE.IDLE);
  }
}

function triggerLevelUp(lvl) {
  levelNum = lvl;
  currentTip = null;

  // Clear any pending level-up timers from previous animation
  if (levelUpTimer1) clearTimeout(levelUpTimer1);
  if (levelUpTimer2) clearTimeout(levelUpTimer2);

  // Check prefers-reduced-motion — skip directly to settle if set
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (reduced) {
    setState(STATE.LEVEL_UP_SETTLE);
    levelUpTimer1 = setTimeout(() => setState(STATE.IDLE), 800);
    return;
  }

  // Full animation timeline per design spec
  setState(STATE.LEVEL_UP_PEAK);           // 0ms: peak frame
  levelUpTimer1 = setTimeout(() => {
    setState(STATE.LEVEL_UP_SETTLE);       // 1400ms: settle
  }, 1400);
  levelUpTimer2 = setTimeout(() => {
    // 2800ms: full idle — remove echo, reset ascii color
    const echo = document.getElementById('lvl-echo');
    if (echo) echo.remove();
    asciiBg.style.color = '';
    setState(STATE.IDLE);
  }, 2800);
}

// ---------------------------------------------------------------------------
// WebSocket client
// ---------------------------------------------------------------------------

let ws = null;
let reconnectDelay = 500;

function connect() {
  // MEMOIZE_WS_PORT can be injected by pywebview if needed; default 8765
  const port = typeof MEMOIZE_WS_PORT !== 'undefined' ? MEMOIZE_WS_PORT : 8765;
  ws = new WebSocket(`ws://localhost:${port}`);
  ws.onopen = () => { reconnectDelay = 500; };
  ws.onmessage = (event) => {
    try {
      const msg = JSON.parse(event.data);
      if (msg.type === 'scored_commands') handleUpdate(msg);
    } catch (e) { /* ignore parse errors — malformed WS messages are silently dropped */ }
  };
  ws.onclose = () => {
    reconnectDelay = Math.min(reconnectDelay * 2, 30000);
    setTimeout(connect, reconnectDelay);
  };
  ws.onerror = () => { ws.close(); };
}

function markLearned(command) {
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify({ type: 'mark_learned', command }));
  }
}

function handleUpdate(msg) {
  if (msg.stats) updateStats(msg.stats);
  // Update dir-path from backend cwd (HUD-07: always reflects current directory)
  if (msg.cwd) {
    const home = msg.cwd.match(/^\/(?:home|Users)\/[^/]+/) || ['~'];
    dirPathEl.textContent = msg.cwd.replace(home[0], '~').replace(/(.{18}).*$/, '$1…');
  }
  if (msg.items && msg.items.length > 0) {
    currentTip = msg.items[0];   // always index 0 (locked decision — one tip at a time)
    setState(STATE.TIP);
  } else {
    currentTip = null;
    setState(STATE.IDLE);
  }
}

// ---------------------------------------------------------------------------
// Event listeners
// ---------------------------------------------------------------------------

tipCard.addEventListener('mouseenter', () => {
  if (currentState === STATE.TIP) setState(STATE.TIP_HOVER);
});

tipCard.addEventListener('mouseleave', () => {
  if (currentState === STATE.TIP_HOVER) setState(STATE.TIP);
});

tipCard.addEventListener('click', (e) => {
  e.stopPropagation();
  if (currentState === STATE.TIP || currentState === STATE.TIP_HOVER) {
    onMarkLearned();
  }
});

// ---------------------------------------------------------------------------
// Init
// ---------------------------------------------------------------------------

// Boot sequence — scan animation (HUD-02), then idle + connect
body.dataset.state = 'boot';
refreshAscii(ASCII_CHARS_IDLE);
setTimeout(() => {
  setState(STATE.IDLE);
  connect();
}, 500);
