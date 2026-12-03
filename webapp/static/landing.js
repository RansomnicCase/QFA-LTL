// TempoQ landing page. Two illustrations, both clearly labelled on the page:
//  1. The hero "monitor": a simulated shot stream read through a 100-shot window,
//     checked against a pass mark τ with G ("always") semantics.
//  2. The noise explorer: fixed 0.85 pass mark vs TempoQ's τ = p(1 − ε)^V − margin.
const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

/* ---------------------------------------------------------------- monitor */
(() => {
  const canvas = document.getElementById('stream');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  const buttons = [...document.querySelectorAll('.toggle button')];
  const out = { shots: document.getElementById('r-shots'), p: document.getElementById('r-p'), verdict: document.getElementById('r-verdict') };
  const TAU = 0.70, WINDOW = 100, TOTAL = 1024, PER_FRAME = 2;
  const C = { gold: '#f2b33d', miss: '#4d5f80', line: '#ffffff', grid: 'rgba(201,211,227,.12)', text: '#c9d3e3', fail: '#ff8a72', pass: '#5fd3a8' };

  let p = 0.82, shots = [], windowP = [], failedAt = null, seed = 7, raf = 0, pauseUntil = 0;
  const rand = () => ((seed = (seed * 1664525 + 1013904223) >>> 0) / 4294967296);

  function reset(newP) {
    p = newP; shots = []; windowP = []; failedAt = null; seed = newP > 0.6 ? 7 : 11;
  }
  function step() {
    const hit = rand() < p;
    shots.push(hit);
    if (shots.length >= WINDOW) {
      let n = 0;
      for (let i = shots.length - WINDOW; i < shots.length; i++) n += shots[i];
      const wp = n / WINDOW;
      windowP.push(wp);
      if (failedAt === null && wp <= TAU) failedAt = shots.length;
    } else {
      windowP.push(null);
    }
  }

  function size() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const { width, height } = canvas.getBoundingClientRect();
    canvas.width = Math.round(width * dpr); canvas.height = Math.round(height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    return { w: width, h: height };
  }
  let dims = size();

  function draw() {
    const { w, h } = dims;
    ctx.clearRect(0, 0, w, h);
    const tickBand = Math.min(46, h * 0.24);
    const plotTop = 10, plotBottom = h - tickBand - 14, left = 34, right = w - 4;
    const yOf = v => plotBottom - ((v - 0.3) / 0.7) * (plotBottom - plotTop);
    const pxPerShot = Math.max(2.5, Math.min(5, w / 260));
    const visible = Math.floor((right - left) / pxPerShot);
    const start = Math.max(0, shots.length - visible);
    const xOf = i => left + (i - start) * pxPerShot;

    // grid + labels
    ctx.font = '11px "IBM Plex Mono", monospace';
    ctx.textAlign = 'right'; ctx.textBaseline = 'middle';
    for (const v of [0.4, 0.6, 0.8, 1.0]) {
      ctx.strokeStyle = C.grid; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(left, yOf(v)); ctx.lineTo(right, yOf(v)); ctx.stroke();
      ctx.fillStyle = C.text; ctx.globalAlpha = 0.6; ctx.fillText(v.toFixed(1), left - 6, yOf(v)); ctx.globalAlpha = 1;
    }
    // pass mark τ
    ctx.strokeStyle = C.gold; ctx.lineWidth = 1.6; ctx.setLineDash([6, 6]);
    ctx.beginPath(); ctx.moveTo(left, yOf(TAU)); ctx.lineTo(right, yOf(TAU)); ctx.stroke(); ctx.setLineDash([]);
    ctx.fillStyle = C.gold; ctx.textAlign = 'left'; ctx.font = 'italic 15px Newsreader, Georgia, serif';
    ctx.fillText('τ', right - 14, yOf(TAU) - 11);

    // window line
    ctx.beginPath(); let started = false;
    for (let i = start; i < windowP.length; i++) {
      const v = windowP[i]; if (v === null) continue;
      const x = xOf(i), y = yOf(Math.max(0.3, v));
      started ? ctx.lineTo(x, y) : (ctx.moveTo(x, y), started = true);
    }
    ctx.strokeStyle = C.line; ctx.lineWidth = 2; ctx.lineJoin = 'round'; ctx.stroke();
    if (failedAt !== null && failedAt - 1 >= start) {
      const i = failedAt - 1;
      ctx.fillStyle = C.fail; ctx.beginPath(); ctx.arc(xOf(i), yOf(Math.max(0.3, windowP[i])), 5, 0, Math.PI * 2); ctx.fill();
    }
    // window bracket over the newest 100 shots
    if (shots.length) {
      const x0 = xOf(Math.max(start, shots.length - WINDOW)), x1 = xOf(shots.length - 1);
      ctx.fillStyle = 'rgba(242,179,61,.07)'; ctx.fillRect(x0, h - tickBand - 6, x1 - x0 + pxPerShot, tickBand + 6);
    }
    // ticks
    const base = h - 2;
    for (let i = start; i < shots.length; i++) {
      const hit = shots[i];
      ctx.fillStyle = hit ? C.gold : C.miss;
      const th = hit ? tickBand - 6 : (tickBand - 6) * 0.38;
      ctx.fillRect(xOf(i), base - th, Math.max(1.2, pxPerShot * 0.45), th);
    }
  }

  function readout() {
    out.shots.textContent = shots.length.toLocaleString('en');
    const last = windowP[windowP.length - 1];
    out.p.textContent = last == null ? 'filling' : last.toFixed(2);
    let v = 'Filling', state = '';
    if (failedAt !== null) { v = `Fail at shot ${failedAt.toLocaleString('en')}`; state = 'fail'; }
    else if (shots.length >= WINDOW) { v = shots.length >= TOTAL ? 'Pass' : 'Passing'; state = 'pass'; }
    out.verdict.textContent = v; out.verdict.dataset.v = state;
  }

  function frame(t) {
    if (shots.length >= TOTAL) {
      if (!pauseUntil) pauseUntil = t + 2600;
      if (t > pauseUntil) { pauseUntil = 0; reset(p); }
    } else {
      for (let k = 0; k < PER_FRAME; k++) step();
    }
    draw(); readout();
    raf = requestAnimationFrame(frame);
  }

  function runStatic() { while (shots.length < TOTAL) step(); draw(); readout(); }

  let visibleOnScreen = true;
  const start = () => { cancelAnimationFrame(raf); if (reduceMotion) runStatic(); else if (visibleOnScreen) raf = requestAnimationFrame(frame); };
  new IntersectionObserver(([entry]) => {
    visibleOnScreen = entry.isIntersecting;
    if (!visibleOnScreen) cancelAnimationFrame(raf); else start();
  }).observe(canvas);

  buttons.forEach(btn => btn.addEventListener('click', () => {
    buttons.forEach(b => b.setAttribute('aria-pressed', String(b === btn)));
    reset(Number(btn.dataset.p)); pauseUntil = 0;
    if (reduceMotion) runStatic();
  }));
  window.addEventListener('resize', () => { dims = size(); draw(); });
  reset(0.82); start();
})();

/* ---------------------------------------------------------------- explorer */
(() => {
  const svg = document.getElementById('plot');
  const slider = document.getElementById('eps');
  const out = document.getElementById('eps-out');
  if (!svg || !slider) return;

  const NS = 'http://www.w3.org/2000/svg';
  const V = 5, P_IDEAL = 1.0, BUG = 0.5, FIXED = 0.85, SHOTS = 1024, EPS_MAX = 0.10;
  const X0 = 52, X1 = 430, Y0 = 300, Y1 = 18;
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

  for (const p of [0, 0.25, 0.5, 0.75, 1]) {
    el('line', { class: 'grid', x1: X0, x2: X1, y1: y(p), y2: y(p) });
    text(p.toFixed(2), { class: 'tick-label', x: X0 - 8, y: y(p) + 4, 'text-anchor': 'end' });
  }
  el('line', { class: 'axis', x1: X0, x2: X1, y1: Y0, y2: Y0 });
  for (const e of [0, 0.02, 0.04, 0.06, 0.08, 0.10]) {
    el('line', { class: 'axis', x1: x(e), x2: x(e), y1: Y0, y2: Y0 + 4 });
    text(e.toFixed(2), { class: 'tick-label', x: x(e), y: Y0 + 17, 'text-anchor': 'middle' });
  }
  text('device noise ε', { x: X1, y: Y0 + 34, 'text-anchor': 'end' });
  text('P(right answer)', { x: X0, y: Y1 - 6, 'text-anchor': 'start' });

  for (const r of READINGS) {
    const g = el('g', { class: 'reading' });
    el('line', { x1: x(r.eps), x2: x(r.eps), y1: Y0 - 8, y2: Y0 }, g);
    text(r.label, { x: x(r.eps), y: Y0 - 12 - r.row * 12, 'text-anchor': 'middle' }, g);
  }

  el('line', { class: 'fixed', x1: X0, x2: X1, y1: y(FIXED), y2: y(FIXED) });
  el('path', { class: 'buggy', d: path(buggy) });
  el('path', { class: 'correct', d: path(correct) });
  el('path', { class: 'anchor', d: path(anchor) });
  const end = EPS_MAX;
  text('Fixed 0.85', { class: 'line-label fixed-label', x: X1 + 10, y: y(FIXED) + 4 });
  text('Correct', { class: 'line-label', x: X1 + 10, y: y(correct(end)) - 5 });
  text('TempoQ τ', { class: 'line-label anchor-label', x: X1 + 10, y: y(anchor(end)) + 13 });
  text('Buggy', { class: 'line-label buggy-label', x: X1 + 10, y: y(buggy(end)) + 4 });

  const cursor = el('line', { class: 'cursor', y1: Y1, y2: Y0 });
  const dots = {
    correct: el('circle', { class: 'dot', r: 5.5, fill: '#0c1f3a' }),
    anchor: el('circle', { class: 'dot', r: 5.5, fill: '#f2b33d' }),
    buggy: el('circle', { class: 'dot', r: 5, fill: '#c2412d' }),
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
    slider.setAttribute('aria-valuetext', `epsilon ${e.toFixed(3)}`);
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
