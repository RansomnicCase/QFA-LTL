import { GATE_NAMES, getCircuitSvg, getDialFraction, moveProbe, renderDial } from './diagrams.js';

const params = new URLSearchParams(location.search);
const API = '/api/v1';
const RUN_URL = params.get('api') || `${API}/runs`;
// Used until /api/v1/catalog answers, or if the server predates it.
let PRESETS = [
  { id: 'ghz', name: 'GHZ state', spec: 'F(prob(|111>) > 0.45)', metric: 'probability', target: '111' },
  { id: 'bv10', name: 'Bernstein–Vazirani', spec: 'G(prob(|1101101101>) > 0.5)', metric: 'probability', target: '1101101101' },
  { id: 'qpe', name: 'Phase estimation', spec: 'F(prob(|100>) > 0.1)', metric: 'parity', target: '100,010' },
  { id: 'stress7', name: 'Adversarial ansatz', spec: 'G(prob(|0000000>) > 0.1)', metric: 'expectation', target: '' },
];
let SCENARIOS = [];
const METRICS = { probability: 'Probability', parity: 'Parity', expectation: 'Expectation' };
const STRENGTH = { clear: 'Clear', moderate: 'Moderate', marginal: 'Marginal' };
const SAMPLE_QASM = `OPENQASM 2.0;
include "qelib1.inc";
qreg q[2];
creg c[2];
h q[0];
cx q[0], q[1];
measure q -> c;`;

const form = document.querySelector('#setup-form');
const fields = form.elements;
const settings = document.querySelector('#settings');
const runButton = form.querySelector('button[type="submit"]');
const runLabel = document.querySelector('#run-label');
const status = document.querySelector('#run-status');
const announce = document.querySelector('#announcement');
const readout = document.querySelector('#readout');
const footer = document.querySelector('#readout-footer');
const svg = document.querySelector('#dial-svg');
const report = document.querySelector('#report');
const explain = document.querySelector('#explain');
const demoList = document.querySelector('#demo-list');
const historyBody = document.querySelector('#history-body');
const historyMeta = document.querySelector('#history-meta');
const trace = document.querySelector('#trace-viewport');
const step = document.querySelector('#gate-step');
const backward = document.querySelector('#gate-back');
const forward = document.querySelector('#gate-next');
const gateCount = document.querySelector('#gate-count');
const fmt = new Intl.NumberFormat('en', { minimumFractionDigits: 4, maximumFractionDigits: 4 });
const fmtCount = new Intl.NumberFormat('en');
const fmtTime = new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });

let preset = PRESETS[0];
let diagrams;
let qasmDiagram = null;
let layer = 1;
let completed;
let completedInput;
let pending = false;
let domain = [0, 1];
let runError = '';
let savedNote = '';

function safe(value) {
  return String(value ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  })[char]);
}

function signed(value) {
  return (value > 0 ? '+' : '') + fmt.format(value);
}

function mode() {
  return fields.mode.value;
}

function getInput() {
  const m = mode();
  const shots = Number(fields.shots.value);
  const base = { backend: fields.backend.value, noise: Number(fields.noise.value) / 100, shots };
  if (m === 'qasm') {
    return {
      ...base,
      qasm: fields.qasm.value,
      name: fields.qasmName.value.trim() || 'Your circuit',
      spec: fields.spec.value.trim(),
      metric: fields.metric.value,
      target: fields.target.value.trim(),
    };
  }
  const custom = m === 'custom';
  return {
    ...base,
    circuit: preset.id,
    spec: custom ? fields.spec.value.trim() || preset.spec : preset.spec,
    metric: custom ? fields.metric.value : preset.metric,
    target: custom ? fields.target.value.trim() : preset.target,
  };
}

function setStatus(label, state) {
  status.textContent = label;
  status.dataset.state = state;
  status.dataset.label = label;
}

function updateContext() {
  const notice = document.querySelector('#setup-notice');
  if (!notice) return;
  const changed = completed && completedInput !== JSON.stringify(getInput());
  if (completed && !pending && !runError) {
    status.textContent = changed ? `${status.dataset.label} · previous run` : status.dataset.label;
  }
  notice.textContent = pending && completed ? 'Awaiting verifier. Showing the previous run.'
    : runError || (changed ? 'Setup changed. Showing the previous run.' : savedNote);
}

function paintComparator() {
  const input = getInput();
  const result = completed;
  const metric = METRICS[result?.metric ?? input.metric] ?? 'Probability';
  const value = result?.metric_value;
  const anchor = result?.threshold;
  const operator = result?.spec.match(/(<=|>=|<|>)\s*\d+(?:\.\d+)?\s*\)?\s*$/)?.[1];
  const criterion = operator ? `Pass when measured ${operator.startsWith('<') ? '≤' : '≥'} anchor.` : '';
  const margin = result?.explanation?.margin;
  domain = result
    ? [Math.min(result.metric === 'expectation' ? -1 : 0, Math.floor(value), Math.floor(anchor)), Math.max(1, Math.ceil(value), Math.ceil(anchor))]
    : [input.metric === 'expectation' ? -1 : 0, 1];

  renderDial(svg, ...domain, result);
  svg.setAttribute('aria-label', result
    ? `Measured ${metric.toLowerCase()} ${fmt.format(value)}. Adaptive anchor ${fmt.format(anchor)}.`
    : `${metric} scale from ${domain[0]} to ${domain[1]}. Awaiting measurement.`);

  const strength = margin?.strength && margin.standard_errors != null
    ? `<div class="dial-strength" data-strength="${safe(margin.strength)}" data-verdict="${safe(result.verdict)}">${safe(STRENGTH[margin.strength])} ${result.verdict} · ${margin.standard_errors.toFixed(1)} SE from anchor</div>`
    : '';
  readout.innerHTML = result ? `
    <div class="measured-caption">Measured ${safe(metric.toLowerCase())}</div>
    <strong class="dial-value">${fmt.format(value)}</strong>
    <div class="dial-delta">${signed(value - anchor)} <span>from anchor</span></div>
    ${strength}
  ` : `
    <img src="/static/mark.svg" width="32" height="32" alt="">
    <p class="idle-title">${pending ? 'Awaiting verifier' : 'Awaiting measurement'}</p>
    <p class="dial-delta">${safe(metric)} · ${domain[0]} to ${domain[1]} scale</p>
  `;

  footer.innerHTML = (result ? `
    <div class="result-keys">
      <div><span><i class="metric-dot"></i> Measured ${metric.toLowerCase()}</span><strong>${fmt.format(value)}</strong></div>
      <div><span><i class="anchor-diamond"></i> Adaptive anchor</span><strong>${fmt.format(anchor)}</strong></div>
      <div><span>Calibration loss</span><strong>${fmt.format(result.calibration_loss)}</strong></div>
    </div>
    <div class="probe-row"><label for="scale-probe">Scale probe</label><input type="range" id="scale-probe" min="0" max="100" value="50" aria-valuetext="${((domain[0] + domain[1]) / 2).toFixed(2)}"><output id="probe-value" for="scale-probe">—</output><span class="pass-criterion">${criterion}</span><a href="${result.explanation ? '#explain' : '#report'}">${result.explanation ? 'Why this verdict ↓' : 'Run evidence ↓'}</a></div>
  ` : `
    <div class="result-keys">
      <div><span><i class="metric-dot"></i> Measured ${safe(metric.toLowerCase())}</span><strong>—</strong></div>
      <div><span><i class="anchor-diamond"></i> Adaptive anchor</span><strong>—</strong></div>
      <div><span>Calibration loss</span><strong>—</strong></div>
    </div>
    <p class="empty-caption">A run places both readings on the same scale.</p>
  `) + '<p class="setup-notice" id="setup-notice"></p>';
  updateContext();

  // The idle dial has no probe or readings. A probe is an axis coordinate,
  // separate from the measurements displayed above it.
  const probe = document.querySelector('#scale-probe');
  if (probe) {
    probe.addEventListener('input', () => showProbe(Number(probe.value) / 100));
    probe.addEventListener('focus', () => showProbe(Number(probe.value) / 100));
    probe.addEventListener('blur', () => showProbe(null));
  }
}

function showProbe(fraction) {
  const probe = document.querySelector('#scale-probe');
  if (!probe) return;
  moveProbe(svg, fraction);
  const coordinate = fraction === null ? null : (domain[0] + fraction * (domain[1] - domain[0])).toFixed(2);
  document.querySelector('#probe-value').value = coordinate ?? '—';
  if (coordinate !== null) {
    probe.value = Math.round(fraction * 100);
    probe.setAttribute('aria-valuetext', coordinate);
  }
}

// ------------------------------------------------------------ circuit trace
function currentDiagram() {
  return mode() === 'qasm' ? qasmDiagram : diagrams?.[preset.id];
}

function currentName() {
  return mode() === 'qasm' ? (fields.qasmName.value.trim() || 'Your circuit') : preset.name;
}

function selectLayer(value, scroll = true) {
  const circuit = currentDiagram();
  if (!circuit) return;
  layer = Math.max(1, Math.min(circuit.layers.length, value));
  step.value = layer;
  step.setAttribute('aria-valuetext', `Layer ${layer} of ${circuit.layers.length}`);
  const active = trace.querySelector(`[data-layer="${layer}"]`);
  trace.querySelector('.active')?.classList.remove('active');
  active?.classList.add('active');
  const gates = circuit.layers[layer - 1];
  backward.disabled = forward.disabled = false;
  backward.setAttribute('aria-disabled', String(layer === 1));
  forward.setAttribute('aria-disabled', String(layer === circuit.layers.length));
  document.querySelector('#gate-inspector-title').textContent = `Layer ${String(layer).padStart(2, '0')}`;
  gateCount.value = `${String(layer).padStart(2, '0')} / ${String(circuit.layers.length).padStart(2, '0')}`;

  document.querySelector('#gate-detail').innerHTML = `<ul>${gates.map(gate => {
    const name = GATE_NAMES[gate.name] ?? gate.name;
    const qubits = gate.qubits.map(index => `q${index}`).join(', ');
    const bits = gate.bits.map(index => `c${index}`).join(', ');
    const parameter = gate.parameters?.map(value => `${fmt.format(value)} rad`).join(', ');
    return `<li><strong>${safe(name)}</strong><span>${qubits}${bits ? ` → ${bits}` : ''}${parameter ? ` · ${parameter}` : ''}</span></li>`;
  }).join('')}</ul>`;

  if (scroll && active) {
    const outer = trace.getBoundingClientRect();
    const inner = active.getBoundingClientRect();
    if (inner.left < outer.left || inner.right > outer.right) {
      trace.scrollLeft += inner.left - outer.left - outer.width / 3;
    }
  }
}

function drawTrace() {
  const circuit = currentDiagram();
  const meta = document.querySelector('#trace-meta');
  const note = document.querySelector('#trace-note');
  if (!circuit || !circuit.layers.length) {
    meta.textContent = currentName();
    trace.textContent = mode() === 'qasm'
      ? 'Paste a circuit and choose Check circuit to draw it here.'
      : diagrams ? 'Source diagram unavailable.' : 'Loading source diagram…';
    document.querySelector('#gate-detail').innerHTML = '';
    note.textContent = '';
    step.disabled = backward.disabled = forward.disabled = true;
    return;
  }
  meta.textContent = `${currentName()} / ${circuit.qubits} qubits / ${circuit.layers.length} layers`;
  trace.innerHTML = getCircuitSvg(circuit);
  trace.scrollLeft = 0;
  note.textContent = mode() !== 'qasm' && preset.id === 'stress7'
    ? `${circuit.source} · Source topology. Rotation angles are randomized on each run.`
    : `${circuit.source} · Source gates before transpilation.`;
  step.disabled = false;
  step.max = circuit.layers.length;
  selectLayer(1, false);
}

// ------------------------------------------------------------------- setup
function syncSetup(reset) {
  if (reset) {
    preset = PRESETS.find(item => item.id === fields.circuit.value) ?? PRESETS[0];
    fields.spec.value = preset.spec;
    fields.metric.value = preset.metric;
    fields.target.value = '';
    document.querySelector('#preset-metric').textContent = METRICS[preset.metric];
    document.querySelector('#preset-spec').textContent = preset.spec;
    document.querySelector('#preset-target').textContent = preset.metric === 'parity'
      ? 'Target states ' + preset.target.split(',').map(bits => `|${bits}⟩`).join(' + ')
      : '';
  }
  const m = mode();
  document.querySelector('#custom').hidden = m === 'example';
  document.querySelector('#preset').hidden = m !== 'example';
  document.querySelector('#circuit-setting').hidden = m === 'qasm';
  document.querySelector('#qasm-panel').hidden = m !== 'qasm';
  if (m === 'qasm' && !fields.qasm.value.trim()) {
    fields.qasm.value = SAMPLE_QASM;
    fields.qasmName.value = 'Bell pair';
    fields.spec.value = 'F(prob(|11>) > 0.45)';
    fields.metric.value = 'probability';
    fields.target.value = '';
  }
  fields.target.disabled = fields.metric.value === 'expectation';
  drawTrace();
  if (!completed) paintComparator();
  else updateContext();
}

async function api(path, options = {}) {
  const response = await fetch(path, options);
  const data = await response.json().catch(() => null);
  if (!response.ok || !data) {
    const detail = data?.detail;
    const message = typeof detail === 'string' ? detail
      : Array.isArray(detail) ? detail.map(item => `${item.loc?.slice(-1)[0] ?? 'input'}: ${item.msg}`).join('; ')
        : detail ? JSON.stringify(detail) : `HTTP ${response.status}`;
    throw new Error(message);
  }
  return data;
}

async function inspectQasm() {
  const message = document.querySelector('#qasm-status');
  const preview = document.querySelector('#qasm-preview');
  message.textContent = 'Checking…';
  try {
    const data = await api(`${API}/circuits/inspect`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ qasm: fields.qasm.value }),
    });
    qasmDiagram = data.diagram;
    const c = data.circuit;
    const outcomes = data.ideal.available
      ? data.ideal.top_outcomes.slice(0, 4).map(o => `<li><code>|${safe(o.state)}⟩</code><span>${(o.probability * 100).toFixed(1)}%</span></li>`).join('')
      : `<li>${safe(data.ideal.reason)}</li>`;
    preview.hidden = false;
    preview.innerHTML = `
      <p><strong>${c.num_qubits} qubits</strong> · ${c.two_qubit_gates} two-qubit gates · depth ${c.depth}</p>
      <p class="help">Ideal (noiseless) outcomes</p><ul>${outcomes}</ul>
      ${data.suggested_spec ? `<button type="button" class="ghost-button" data-spec="${safe(data.suggested_spec)}">Use <code>${safe(data.suggested_spec)}</code></button>` : ''}`;
    message.textContent = 'Circuit is valid.';
    drawTrace();
  } catch (error) {
    preview.hidden = true;
    message.textContent = error.message;
  }
}

// Mirror a run (new, scenario or saved) back into the form so the setup,
// trace and readings all describe the same experiment.
function loadRunIntoForm(data) {
  if (data.circuit === 'custom' && data.qasm) {
    fields.mode.value = 'qasm';
    fields.qasm.value = data.qasm;
    fields.qasmName.value = data.circuit_name ?? '';
    qasmDiagram = data.diagram ?? null;
  } else if (PRESETS.some(item => item.id === data.circuit)) {
    fields.circuit.value = data.circuit;
    syncSetup(true);
    const same = data.spec === preset.spec && data.metric === preset.metric;
    fields.mode.value = same ? 'example' : 'custom';
  }
  if (fields.mode.value !== 'example') {
    fields.spec.value = data.spec;
    fields.metric.value = data.metric;
    fields.target.value = data.circuit === 'custom' ? '' : (data.target === preset.target ? '' : data.target ?? '');
  }
  fields.backend.value = data.backend;
  if (data.shots && [...fields.shots.options].some(o => Number(o.value) === data.shots)) fields.shots.value = String(data.shots);
  fields.noise.value = Math.round((data.adversarial_noise ?? 0) * 100);
  form.dispatchEvent(new Event('input'));
  syncSetup(false);
}

function showResult(data, note = '') {
  completed = data;
  completedInput = JSON.stringify(getInput());
  savedNote = note;
  runError = '';
  setStatus(data.verdict === 'pass' ? 'Pass' : 'Fail', data.verdict === 'pass' ? 'pass' : 'fail');
  paintComparator();
  paintExplanation(data);
  paintReport(data);
}

// ------------------------------------------------------------- explanation
function paintExplanation(data) {
  const ex = data.explanation;
  if (!ex) { explain.hidden = true; return; }
  const pass = data.verdict === 'pass';
  const m = ex.margin ?? {};
  const scenario = SCENARIOS.find(item => item.id === data.scenario);
  explain.hidden = false;
  replayEntrance(explain);
  explain.innerHTML = `
    <div class="section-line"><h2 id="explain-title">Why it ${pass ? 'passed' : 'failed'}</h2>
      <span class="chip" data-verdict="${safe(data.verdict)}">${pass ? 'Pass' : 'Fail'}${m.strength ? ` · ${safe(STRENGTH[m.strength])}` : ''}</span></div>
    <div class="explain-grid">
      <div class="explain-lead">
        ${scenario ? `<p class="explain-story"><span>Demo · ${safe(scenario.title)}</span>${safe(scenario.story)}</p>` : ''}
        <p class="explain-headline">${safe(ex.summary)}</p>
        <p class="explain-detail">${safe(ex.headline)}</p>
        ${m.standard_errors != null ? `
        <dl class="explain-stats">
          <div><dt>Distance from anchor</dt><dd>${m.standard_errors.toFixed(1)} SE</dd></div>
          <div><dt>Shots to flip</dt><dd>${m.shots_to_flip != null ? fmtCount.format(m.shots_to_flip) : '—'} / ${fmtCount.format(data.shots ?? 0)}</dd></div>
          <div><dt>Took</dt><dd>${data.elapsed_seconds != null ? `${data.elapsed_seconds.toFixed(1)} s` : '—'}</dd></div>
        </dl>` : ''}
        <p class="explain-flip">${safe(ex.flip)}</p>
      </div>
      <ol class="explain-steps">
        ${ex.steps.map(s => `<li><h3>${safe(s.title)}</h3><p>${safe(s.detail).replace(/`([^`]+)`/g, '<code>$1</code>')}</p></li>`).join('')}
      </ol>
    </div>
    ${ex.caveats?.length ? `<div class="caveats"><h3>Keep in mind</h3><ul>${ex.caveats.map(c => `<li>${safe(c)}</li>`).join('')}</ul></div>` : ''}`;
}

// ------------------------------------------------------------------ report
function paintReport(data) {
  const targets = (data.target || '').split(',').map(target => target.trim()).filter(Boolean);
  const counts = Object.entries(data.counts || {});
  const total = counts.reduce((sum, [, count]) => sum + count, 0);
  const top = counts.sort((a, b) => b[1] - a[1]).slice(0, 5);
  const distribution = top.map(([basis, count]) => {
    const percent = total === 0 ? 0 : 100 * count / total;
    const target = targets.includes(basis);
    return `<li><button type="button" class="outcome${target ? ' target' : ''}" aria-pressed="false" data-count="${count}" data-basis="${safe(basis)}" data-percent="${percent.toFixed(1)}">
      <span class="basis">|${safe(basis)}⟩ ${target ? '<small>Target</small>' : ''}</span>
      <span class="track" aria-hidden="true"><i style="--share:${percent}%"></i></span><strong>${percent.toFixed(1)}%</strong><span class="sr">${fmtCount.format(count)} shots</span>
    </button></li>`;
  }).join('');
  const exportLinks = data.id ? `
    <div class="export-row"><span>Download this run</span>
      <a href="${API}/runs/${encodeURIComponent(data.id)}/export?format=md" download>Report (.md)</a>
      <a href="${API}/runs/${encodeURIComponent(data.id)}/export?format=json" download>Data (.json)</a>
      <a href="${API}/runs/${encodeURIComponent(data.id)}/export?format=csv" download>Row (.csv)</a>
      <code>Run ${safe(data.id)}</code></div>` : '';

  report.hidden = false;
  replayEntrance(report);
  report.innerHTML = `
    <div class="section-line"><h2>Run evidence</h2><span>${data.verdict === 'pass' ? 'Pass' : 'Fail'}</span></div>
    <div class="evidence-grid">
      <div class="provenance"><h3>${safe(data.circuit_name)}</h3>
        <dl><div><dt>Backend</dt><dd>${safe(data.backend)}</dd></div><div><dt>Metric</dt><dd>${safe(METRICS[data.metric])}</dd></div><div><dt>Injected noise</dt><dd>${Math.round(data.adversarial_noise * 100)}%</dd></div><div><dt>Qubits</dt><dd>${data.num_qubits}</dd></div>${data.shots ? `<div><dt>Shots</dt><dd>${fmtCount.format(data.shots)}</dd></div>` : ''}${data.seed != null ? `<div><dt>Seed</dt><dd>${safe(data.seed)}</dd></div>` : ''}${data.target ? `<div><dt>Target states</dt><dd>${safe(data.target)}</dd></div>` : ''}</dl>
        <div class="evidence-spec"><span>Run specification</span><code>${safe(data.spec)}</code></div>
      </div>
      <div class="distribution"><h3>Shot distribution</h3>
        <p class="help">Top ${top.length} outcomes · ${fmtCount.format(total)} total shots</p>
        <div class="shot-axis" aria-hidden="true"><span>0%</span><span>50%</span><span>100%</span></div>
        <ul>${distribution}</ul><p id="outcome-detail" role="status">Select an outcome to inspect its shot count.</p>
      </div>
    </div>
    ${exportLinks}
    <details><summary>Structured report <span>JSON</span></summary>
      <button id="copy-report" type="button">Copy JSON</button><span id="copy-status" role="status"></span>
      <pre tabindex="0" aria-label="Exact verification response"></pre>
    </details>`;
  const json = JSON.stringify(data, null, 2);
  report.querySelector('pre').textContent = json;
  report.querySelector('#copy-report').addEventListener('click', async () => {
    const message = report.querySelector('#copy-status');
    try {
      await navigator.clipboard.writeText(json);
      message.textContent = 'Copied';
    } catch {
      message.textContent = 'Clipboard unavailable. Select the JSON to copy it manually.';
    }
  });
}

// ----------------------------------------------------------------- running
async function submit(body, label) {
  if (pending) return;
  pending = true;
  runError = '';
  settings.disabled = true;
  demoList.querySelectorAll('button').forEach(button => { button.disabled = true; });
  runButton.setAttribute('aria-disabled', 'true');
  runLabel.textContent = 'Verifying…';
  setStatus(label ?? 'Request in progress', 'running');
  announce.textContent = 'Verification request in progress.';
  if (!completed) paintComparator();
  else updateContext();

  try {
    const data = await api(RUN_URL, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    });
    if (body.scenario) loadRunIntoForm(data);
    showResult(data);
    announce.textContent = `Verification complete. ${data.verdict}. Measured ${METRICS[data.metric]} ${fmt.format(data.metric_value)}. Adaptive anchor ${fmt.format(data.threshold)}.`;
    loadHistory();
  } catch (error) {
    setStatus('Request failed', 'error');
    runError = `Verification couldn’t finish. ${error.message} Review the inputs and try again.`;
    announce.textContent = runError;
  } finally {
    pending = false;
    settings.disabled = false;
    demoList.querySelectorAll('button').forEach(button => { button.disabled = false; });
    runButton.removeAttribute('aria-disabled');
    runLabel.textContent = 'Run verification';
    if (!completed) paintComparator();
    else updateContext();
  }
}

function run(event) {
  event.preventDefault();
  const input = getInput();
  if (mode() === 'qasm' && !input.spec) {
    runError = 'Add a specification for your circuit, or use Check circuit for a suggestion.';
    setStatus('Needs a specification', 'error');
    paintComparator();
    return;
  }
  submit(input);
}

// ------------------------------------------------------------------- demos
function paintDemos() {
  if (!SCENARIOS.length) {
    document.querySelector('#demos').hidden = true;
    return;
  }
  demoList.innerHTML = SCENARIOS.map((s, index) => `
    <li><button type="button" class="demo" data-scenario="${safe(s.id)}">
      <span class="demo-index">${String(index + 1).padStart(2, '0')}</span>
      <span class="demo-title">${safe(s.title)}</span>
      <span class="demo-story">${safe(s.story)}</span>
      <span class="demo-foot"><span class="chip" data-verdict="${safe(s.expect)}">Expect ${safe(s.expect)}</span><span aria-hidden="true">Run →</span></span>
    </button></li>`).join('');
}

// ----------------------------------------------------------------- history
async function loadHistory() {
  try {
    const data = await api(`${API}/runs?limit=25`);
    historyMeta.innerHTML = data.total
      ? `${fmtCount.format(data.total)} saved run${data.total === 1 ? '' : 's'} · <a href="${API}/runs/export.csv" download>Download all (.csv)</a>`
      : '';
    if (!data.runs.length) {
      historyBody.innerHTML = '<p class="empty-caption">Runs you make here are saved automatically and listed in this table.</p>';
      return;
    }
    historyBody.innerHTML = `<div class="table-wrap"><table>
      <thead><tr><th scope="col">When</th><th scope="col">Circuit</th><th scope="col">Specification</th><th scope="col">Verdict</th><th scope="col" class="num">Measured</th><th scope="col" class="num">Anchor</th><th scope="col"><span class="sr">Actions</span></th></tr></thead>
      <tbody>${data.runs.map(r => `<tr${completed?.id === r.id ? ' aria-current="true"' : ''}>
        <td>${safe(fmtTime.format(new Date(r.created_at)))}</td>
        <td>${safe(r.label || r.circuit_name || PRESETS.find(p => p.id === r.circuit)?.name || r.circuit)}</td>
        <td><code>${safe(r.spec)}</code></td>
        <td><span class="chip" data-verdict="${safe(r.verdict)}">${r.verdict === 'pass' ? 'Pass' : 'Fail'}</span></td>
        <td class="num">${r.metric_value != null ? fmt.format(r.metric_value) : '—'}</td>
        <td class="num">${r.threshold != null ? fmt.format(r.threshold) : '—'}</td>
        <td class="row-actions"><button type="button" data-open="${safe(r.id)}">Open</button><a href="${API}/runs/${encodeURIComponent(r.id)}/export?format=md" download>.md</a><button type="button" data-delete="${safe(r.id)}" aria-label="Delete run ${safe(r.id)}">Delete</button></td>
      </tr>`).join('')}</tbody></table></div>`;
  } catch {
    historyMeta.textContent = '';
    historyBody.innerHTML = '<p class="empty-caption">Run history is unavailable on this server.</p>';
  }
}

historyBody.addEventListener('click', async event => {
  const open = event.target.closest('[data-open]');
  const remove = event.target.closest('[data-delete]');
  try {
    if (open) {
      const data = await api(`${API}/runs/${encodeURIComponent(open.dataset.open)}`);
      loadRunIntoForm(data);
      showResult(data, `Showing saved run from ${fmtTime.format(new Date(data.created_at))}.`);
      loadHistory();
      document.querySelector('.instrument').scrollIntoView({ behavior: 'smooth' });
    } else if (remove) {
      await api(`${API}/runs/${encodeURIComponent(remove.dataset.delete)}`, { method: 'DELETE' });
      loadHistory();
    }
  } catch (error) {
    historyMeta.textContent = error.message;
  }
});

// ------------------------------------------------------------------ wiring
function fillCircuits() {
  fields.circuit.innerHTML = PRESETS.map(({ id, name }) => `<option value="${safe(id)}">${safe(name)}</option>`).join('');
}

fillCircuits();
form.addEventListener('submit', run);
form.addEventListener('change', event => {
  if (['circuit', 'mode', 'metric'].includes(event.target.name)) syncSetup(event.target.name === 'circuit');
  else updateContext();
});
form.addEventListener('input', event => {
  if (event.target.name === 'noise' || event.target === form) {
    const noise = `${fields.noise.value}%`;
    document.querySelector('#noise-value').value = noise;
    fields.noise.setAttribute('aria-valuetext', noise);
    fields.noise.style.setProperty('--injected', `${Number(fields.noise.value) / Number(fields.noise.max) * 100}%`);
  }
  if (event.target.name === 'qasm') {
    qasmDiagram = null;
    document.querySelector('#qasm-preview').hidden = true;
    document.querySelector('#qasm-status').textContent = '';
  }
  if (event.target.name === 'qasmName') document.querySelector('#trace-meta').textContent = currentName();
  savedNote = '';
  updateContext();
});
document.querySelector('#inspect-qasm').addEventListener('click', inspectQasm);
document.querySelector('#qasm-panel').addEventListener('click', event => {
  const use = event.target.closest('[data-spec]');
  if (!use) return;
  fields.spec.value = use.dataset.spec;
  fields.metric.value = 'probability';
  fields.target.value = '';
  syncSetup(false);
});
demoList.addEventListener('click', event => {
  const demo = event.target.closest('[data-scenario]');
  if (!demo || pending) return;
  const scenario = SCENARIOS.find(item => item.id === demo.dataset.scenario);
  document.querySelector('.instrument').scrollIntoView({ behavior: 'smooth' });
  submit({ scenario: demo.dataset.scenario }, `Demo · ${scenario?.title ?? 'running'}`);
});
svg.addEventListener('pointermove', event => {
  if (completed) showProbe(getDialFraction(svg, event));
});
svg.addEventListener('pointerleave', () => showProbe(null));
step.addEventListener('input', () => selectLayer(Number(step.value)));
backward.addEventListener('click', () => { if (backward.getAttribute('aria-disabled') !== 'true') selectLayer(layer - 1); });
forward.addEventListener('click', () => { if (forward.getAttribute('aria-disabled') !== 'true') selectLayer(layer + 1); });
trace.addEventListener('click', event => {
  const group = event.target.closest('[data-layer]');
  if (group) selectLayer(Number(group.dataset.layer), false);
});
report.addEventListener('click', event => {
  const outcome = event.target.closest('[data-count]');
  if (!outcome) return;
  report.querySelectorAll('.outcome').forEach(button => button.setAttribute('aria-pressed', String(button === outcome)));
  document.querySelector('#outcome-detail').textContent =
    `|${outcome.dataset.basis}⟩ · ${fmtCount.format(Number(outcome.dataset.count))} shots · ${outcome.dataset.percent}% of all shots`;
});
syncSetup(true);

fetch('/static/circuits.json').then(response => {
  if (!response.ok) throw new Error('Circuit diagrams unavailable.');
  return response.json();
}).then(circuits => {
  diagrams = circuits;
  drawTrace();
}).catch(() => {
  diagrams = {};
  drawTrace();
});

api(`${API}/catalog`).then(catalog => {
  if (catalog.presets?.length) {
    const current = fields.circuit.value;
    PRESETS = catalog.presets;
    fillCircuits();
    if (PRESETS.some(p => p.id === current)) fields.circuit.value = current;
    syncSetup(true);
  }
  SCENARIOS = catalog.scenarios ?? [];
  paintDemos();
  runRequestedDemo();
}).catch(() => paintDemos());

// /app?demo=<scenario id> (linked from the landing page) runs that demo once.
function runRequestedDemo() {
  const id = params.get('demo');
  const scenario = SCENARIOS.find(item => item.id === id);
  if (!scenario || pending) return;
  submit({ scenario: id }, `Demo · ${scenario.title}`);
}

api(`${API}/health`).then(health => {
  document.querySelector('#engine-info').textContent =
    `Qiskit ${health.qiskit} · Aer ${health.qiskit_aer} simulation · IBM backend noise models`;
}).catch(() => {});

loadHistory();

// Panels that re-render in place (explanation, report) replay their entrance
// so each new result visibly arrives instead of swapping instantly.
function replayEntrance(el) {
  el.classList.remove('enter');
  void el.offsetWidth;
  el.classList.add('enter');
}

// Smooth in-page navigation for every hash link (masthead, "guided demo",
// "Why this verdict"), with focus moved to the target for keyboard users.
const smoothOK = !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
document.addEventListener('click', event => {
  const link = event.target.closest('a[href^="#"]');
  if (!link || link.getAttribute('href').length < 2) return;
  const target = document.querySelector(link.getAttribute('href'));
  if (!target) return;
  event.preventDefault();
  target.scrollIntoView({ behavior: smoothOK ? 'smooth' : 'auto', block: 'start' });
  history.replaceState(null, '', link.getAttribute('href'));
  if (!target.hasAttribute('tabindex')) target.setAttribute('tabindex', '-1');
  target.focus({ preventScroll: true });
});
