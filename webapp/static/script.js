import { GATE_NAMES, getCircuitSvg, getDialFraction, moveProbe, renderDial } from './diagrams.js';

const API_BASE = new URLSearchParams(location.search).get('api') || '/api/verify';
const PRESETS = [
  { id: 'qpe', name: 'Phase estimation', spec: 'F(prob(|100>) > 0.1)', metric: 'parity', target: '100,010' },
  { id: 'ghz', name: 'GHZ state', spec: 'F(prob(|111>) > 0.7)', metric: 'probability', target: '111' },
  { id: 'bv10', name: 'Bernstein–Vazirani', spec: 'G(prob(|1101101101>) > 0.5)', metric: 'probability', target: '1101101101' },
  { id: 'stress7', name: 'Adversarial ansatz', spec: 'G(prob(|0000000>) > 0.1)', metric: 'expectation', target: '' },
];
const METRICS = { probability: 'Probability', parity: 'Parity', expectation: 'Expectation' };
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
const trace = document.querySelector('#trace-viewport');
const step = document.querySelector('#gate-step');
const backward = document.querySelector('#gate-back');
const forward = document.querySelector('#gate-next');
const gateCount = document.querySelector('#gate-count');
const fmt = new Intl.NumberFormat('en', { minimumFractionDigits: 4, maximumFractionDigits: 4 });
const fmtCount = new Intl.NumberFormat('en');

let preset = PRESETS[0];
let diagrams;
let layer = 1;
let completed;
let completedInput;
let pending = false;
let domain = [0, 1];
let runError = '';

function safe(value) {
  return String(value ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  })[char]);
}

function signed(value) {
  return (value > 0 ? '+' : '') + fmt.format(value);
}

function getInput() {
  const custom = fields.mode.value === 'custom';
  return {
    circuit: preset.id,
    spec: custom ? fields.spec.value.trim() || preset.spec : preset.spec,
    metric: custom ? fields.metric.value : preset.metric,
    target: custom ? fields.target.value.trim() : preset.target,
    backend: fields.backend.value,
    noise: Number(fields.noise.value) / 100,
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
    : runError || (changed ? 'Setup changed. Showing the previous run.' : '');
}

function paintComparator() {
  const input = getInput();
  const result = completed;
  const metric = METRICS[result?.metric ?? input.metric];
  const value = result?.metric_value;
  const anchor = result?.threshold;
  const operator = result?.spec.match(/(<=|>=|<|>)\s*\d+(?:\.\d+)?\s*\)?\s*$/)?.[1];
  const criterion = operator ? `Pass when measured ${operator.startsWith('<') ? '≤' : '≥'} anchor.` : '';
  domain = result
    ? [Math.min(result.metric === 'expectation' ? -1 : 0, Math.floor(value), Math.floor(anchor)), Math.max(1, Math.ceil(value), Math.ceil(anchor))]
    : [input.metric === 'expectation' ? -1 : 0, 1];

  renderDial(svg, ...domain, result);
  svg.setAttribute('aria-label', result
    ? `Measured ${metric.toLowerCase()} ${fmt.format(value)}. Adaptive anchor ${fmt.format(anchor)}.`
    : `${metric} scale from ${domain[0]} to ${domain[1]}. Awaiting measurement.`);

  readout.innerHTML = result ? `
    <div class="measured-caption">Measured ${safe(metric.toLowerCase())}</div>
    <strong class="dial-value">${fmt.format(value)}</strong>
    <div class="dial-delta">${signed(value - anchor)} <span>from anchor</span></div>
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
    <div class="probe-row"><label for="scale-probe">Scale probe</label><input type="range" id="scale-probe" min="0" max="100" value="50" aria-valuetext="${((domain[0] + domain[1]) / 2).toFixed(2)}"><output id="probe-value" for="scale-probe">—</output><span class="pass-criterion">${criterion}</span><a href="#report">Run evidence ↓</a></div>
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

function selectLayer(value, scroll = true) {
  const circuit = diagrams?.[preset.id];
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
  const circuit = diagrams?.[preset.id];
  const meta = document.querySelector('#trace-meta');
  const note = document.querySelector('#trace-note');
  if (!circuit) {
    meta.textContent = preset.name;
    trace.textContent = diagrams ? 'Source diagram unavailable.' : 'Loading source diagram…';
    step.disabled = backward.disabled = forward.disabled = true;
    return;
  }
  meta.textContent = `${preset.name} / ${circuit.qubits} qubits / ${circuit.layers.length} layers`;
  trace.innerHTML = getCircuitSvg(circuit);
  trace.scrollLeft = 0;
  note.textContent = preset.id === 'stress7'
    ? `${circuit.source} · Source topology. Rotation angles are randomized on each run.`
    : `${circuit.source} · Source gates before transpilation.`;
  step.disabled = false;
  step.max = circuit.layers.length;
  selectLayer(1, false);
}

function syncSetup(reset) {
  if (reset) {
    preset = PRESETS.find(item => item.id === fields.circuit.value);
    fields.spec.value = preset.spec;
    fields.metric.value = preset.metric;
    fields.target.value = '';
    document.querySelector('#preset-metric').textContent = METRICS[preset.metric];
    document.querySelector('#preset-spec').textContent = preset.spec;
    document.querySelector('#preset-target').textContent = preset.metric === 'parity'
      ? 'Target states ' + preset.target.split(',').map(bits => `|${bits}⟩`).join(' + ')
      : '';
    drawTrace();
  }
  const custom = fields.mode.value === 'custom';
  document.querySelector('#custom').hidden = !custom;
  document.querySelector('#preset').hidden = custom;
  fields.target.disabled = fields.metric.value === 'expectation';
  if (!completed) paintComparator();
  else updateContext();
}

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

  report.hidden = false;
  report.innerHTML = `
    <div class="section-line"><h2>Run evidence</h2><span>${data.verdict === 'pass' ? 'Pass' : 'Fail'}</span></div>
    <div class="evidence-grid">
      <div class="provenance"><h3>${safe(data.circuit_name)}</h3>
        <dl><div><dt>Backend</dt><dd>${safe(data.backend)}</dd></div><div><dt>Metric</dt><dd>${safe(METRICS[data.metric])}</dd></div><div><dt>Injected noise</dt><dd>${Math.round(data.adversarial_noise * 100)}%</dd></div><div><dt>Qubits</dt><dd>${data.num_qubits}</dd></div>${data.target ? `<div><dt>Target states</dt><dd>${safe(data.target)}</dd></div>` : ''}</dl>
        <div class="evidence-spec"><span>Run specification</span><code>${safe(data.spec)}</code></div>
      </div>
      <div class="distribution"><h3>Shot distribution</h3>
        <p class="help">Top ${top.length} outcomes · ${fmtCount.format(total)} total shots</p>
        <div class="shot-axis" aria-hidden="true"><span>0%</span><span>50%</span><span>100%</span></div>
        <ul>${distribution}</ul><p id="outcome-detail" role="status">Select an outcome to inspect its shot count.</p>
      </div>
    </div>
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

async function run(event) {
  event.preventDefault();
  if (pending) return;
  const input = getInput();
  pending = true;
  runError = '';
  settings.disabled = true;
  runButton.setAttribute('aria-disabled', 'true');
  runLabel.textContent = 'Verifying…';
  setStatus('Request in progress', 'running');
  announce.textContent = 'Verification request in progress.';
  if (!completed) paintComparator();
  else updateContext();

  try {
    const response = await fetch(API_BASE, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(input),
    });
    const data = await response.json().catch(() => null);
    if (!response.ok || !data) {
      const detail = data?.detail;
      throw new Error(typeof detail === 'string' ? detail : detail ? JSON.stringify(detail) : `HTTP ${response.status}`);
    }

    completedInput = JSON.stringify(input);
    completed = data;
    setStatus(data.verdict === 'pass' ? 'Pass' : 'Fail', data.verdict === 'pass' ? 'pass' : 'fail');
    announce.textContent = `Verification complete. ${data.verdict}. Measured ${METRICS[data.metric]} ${fmt.format(data.metric_value)}. Adaptive anchor ${fmt.format(data.threshold)}.`;
    paintComparator();
    paintReport(data);
  } catch (error) {
    setStatus('Request failed', 'error');
    runError = `Verification couldn’t finish. ${error.message} Review the inputs and try again.`;
    announce.textContent = runError;
  } finally {
    pending = false;
    settings.disabled = false;
    runButton.removeAttribute('aria-disabled');
    runLabel.textContent = 'Run verification';
    if (!completed) paintComparator();
    else updateContext();
  }
}

fields.circuit.innerHTML = PRESETS.map(({ id, name }) => `<option value="${id}">${name}</option>`).join('');
form.addEventListener('submit', run);
form.addEventListener('change', event => {
  if (['circuit', 'mode', 'metric'].includes(event.target.name)) syncSetup(event.target.name === 'circuit');
  else updateContext();
});
form.addEventListener('input', event => {
  if (event.target.name === 'noise') {
    const noise = `${fields.noise.value}%`;
    document.querySelector('#noise-value').value = noise;
    fields.noise.setAttribute('aria-valuetext', noise);
    fields.noise.style.setProperty('--injected', `${Number(fields.noise.value) / Number(fields.noise.max) * 100}%`);
  }
  updateContext();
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
