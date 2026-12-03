// Hero explorer: an illustration of the TempoQ pass mark, not a measurement.
// Model: correct circuit's target probability p(ε) = p_ideal (1 − ε)^V, a bug
// halves p_ideal, and the pass mark is τ = p(ε) − margin (Wilson-style, 1,024 shots).
(() => {
  const svg = document.getElementById('plot');
  const slider = document.getElementById('eps');
  const out = document.getElementById('eps-out');
  if (!svg || !slider) return;

  const NS = 'http://www.w3.org/2000/svg';
  const V = 5, P_IDEAL = 1.0, BUG = 0.5, FIXED = 0.85, SHOTS = 1024, EPS_MAX = 0.10;
  const X0 = 52, X1 = 440, Y0 = 300, Y1 = 18;
  const READINGS = [
    { eps: 0.032, label: 'ibm_marrakesh', row: 0 },
    { eps: 0.053, label: 'ibm_fez', row: 1 },
    { eps: 0.064, label: 'FakeBrisbane', row: 0 },
  ];

  const correct = e => P_IDEAL * (1 - e) ** V;
  const buggy = e => BUG * P_IDEAL * (1 - e) ** V;
  const anchor = e => {
    const p = correct(e);
    return p - Math.max(1.96 * Math.sqrt(p * (1 - p) / SHOTS), 0.02);
  };
  const x = e => X0 + (e / EPS_MAX) * (X1 - X0);
  const y = p => Y0 - p * (Y0 - Y1);

  const el = (name, attrs, parent = svg) => {
    const node = document.createElementNS(NS, name);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
    parent.appendChild(node);
    return node;
  };
  const text = (str, attrs, parent) => { const t = el('text', attrs, parent); t.textContent = str; return t; };
  const path = f => {
    let d = '';
    for (let i = 0; i <= 80; i++) {
      const e = (i / 80) * EPS_MAX;
      d += `${i ? 'L' : 'M'}${x(e).toFixed(1)},${y(f(e)).toFixed(1)}`;
    }
    return d;
  };

  // Grid and axes
  for (const p of [0, 0.25, 0.5, 0.75, 1]) {
    el('line', { class: 'grid', x1: X0, x2: X1, y1: y(p), y2: y(p) });
    text(p.toFixed(2), { class: 'tick-label', x: X0 - 8, y: y(p) + 4, 'text-anchor': 'end' });
  }
  el('line', { class: 'axis', x1: X0, x2: X1, y1: Y0, y2: Y0 });
  el('line', { class: 'axis', x1: X0, x2: X0, y1: Y0, y2: Y1 });
  for (const e of [0, 0.02, 0.04, 0.06, 0.08, 0.10]) {
    el('line', { class: 'axis', x1: x(e), x2: x(e), y1: Y0, y2: Y0 + 4 });
    text(e.toFixed(2), { class: 'tick-label', x: x(e), y: Y0 + 17, 'text-anchor': 'middle' });
  }
  text('device noise ε', { x: X1, y: Y0 + 34, 'text-anchor': 'end' });
  text('P(right answer)', { x: X0, y: Y1 - 6, 'text-anchor': 'start' });

  // Real probe readings
  for (const r of READINGS) {
    const g = el('g', { class: 'reading' });
    el('line', { x1: x(r.eps), x2: x(r.eps), y1: Y0 - 8, y2: Y0 });
    text(r.label, { x: x(r.eps), y: Y0 - 12 - r.row * 12, 'text-anchor': 'middle' }, g);
  }

  // Curves
  el('line', { class: 'fixed', x1: X0, x2: X1, y1: y(FIXED), y2: y(FIXED) });
  el('path', { class: 'correct', d: path(correct) });
  el('path', { class: 'anchor', d: path(anchor) });
  el('path', { class: 'buggy', d: path(buggy) });
  const end = EPS_MAX;
  text('Fixed 0.85', { class: 'line-label', x: X1 + 8, y: y(FIXED) + 4 });
  text('Correct', { class: 'line-label', x: X1 + 8, y: y(correct(end)) - 4 });
  text('TempoQ pass mark', { class: 'line-label anchor-label', x: X1 + 8, y: y(anchor(end)) + 12 });
  text('Buggy', { class: 'line-label', x: X1 + 8, y: y(buggy(end)) + 4 });

  // Cursor
  const cursor = el('line', { class: 'cursor', y1: Y1, y2: Y0 });
  const dots = {
    correct: el('circle', { class: 'dot', r: 5, fill: 'var(--ink)' }),
    anchor: el('circle', { class: 'dot', r: 5, fill: 'var(--verm)' }),
    buggy: el('circle', { class: 'dot', r: 4.5, fill: 'var(--secondary)' }),
  };

  const cell = (id, passes, shouldPass) => {
    const td = document.getElementById(id);
    const right = passes === shouldPass;
    td.dataset.right = String(right);
    td.dataset.verdict = passes ? 'pass' : 'fail';
    td.innerHTML = `${passes ? 'Pass' : 'Fail'}<span>${right ? 'right call' : shouldPass ? 'false alarm' : 'bug missed'}</span>`;
  };

  const update = () => {
    const e = (Number(slider.value) / 100) * EPS_MAX;
    const c = correct(e), a = anchor(e), b = buggy(e);
    out.textContent = e.toFixed(3);
    slider.setAttribute('aria-valuetext', `ε ${e.toFixed(3)}`);
    cursor.setAttribute('x1', x(e)); cursor.setAttribute('x2', x(e));
    for (const [k, v] of [['correct', c], ['anchor', a], ['buggy', b]]) {
      dots[k].setAttribute('cx', x(e)); dots[k].setAttribute('cy', y(v));
    }
    cell('v-fc', c > FIXED, true);
    cell('v-tc', c > a, true);
    cell('v-fb', b > FIXED, false);
    cell('v-tb', b > a, false);
  };
  slider.addEventListener('input', update);
  update();
})();
