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
  const C = { gold: '#ffb000', hot: '#ff7a1a', tau: '#ffd84a', miss: '#3b3566', line: '#fff3dc', grid: 'rgba(255,196,120,.10)', text: '#c8c2d8', fail: '#ff8a6b', pass: '#6ee7b4' };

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
    ctx.strokeStyle = C.tau; ctx.lineWidth = 1.6; ctx.setLineDash([6, 6]); ctx.shadowColor = C.tau; ctx.shadowBlur = 8;
    ctx.beginPath(); ctx.moveTo(left, yOf(TAU)); ctx.lineTo(right, yOf(TAU)); ctx.stroke(); ctx.setLineDash([]); ctx.shadowBlur = 0;
    ctx.fillStyle = C.tau; ctx.textAlign = 'left'; ctx.font = 'italic 16px Newsreader, Georgia, serif';
    ctx.fillText('τ', right - 14, yOf(TAU) - 11);

    // window line
    ctx.beginPath(); let started = false;
    for (let i = start; i < windowP.length; i++) {
      const v = windowP[i]; if (v === null) continue;
      const x = xOf(i), y = yOf(Math.max(0.3, v));
      started ? ctx.lineTo(x, y) : (ctx.moveTo(x, y), started = true);
    }
    ctx.strokeStyle = C.line; ctx.lineWidth = 2; ctx.lineJoin = 'round'; ctx.shadowColor = C.hot; ctx.shadowBlur = 12; ctx.stroke(); ctx.shadowBlur = 0;
    if (failedAt !== null && failedAt - 1 >= start) {
      const i = failedAt - 1;
      ctx.fillStyle = C.fail; ctx.shadowColor = C.fail; ctx.shadowBlur = 14; ctx.beginPath(); ctx.arc(xOf(i), yOf(Math.max(0.3, windowP[i])), 5, 0, Math.PI * 2); ctx.fill(); ctx.shadowBlur = 0;
    }
    // window bracket over the newest 100 shots
    if (shots.length) {
      const x0 = xOf(Math.max(start, shots.length - WINDOW)), x1 = xOf(shots.length - 1);
      ctx.fillStyle = 'rgba(255,176,0,.08)'; ctx.fillRect(x0, h - tickBand - 6, x1 - x0 + pxPerShot, tickBand + 6);
    }
    // ticks
    const base = h - 2;
    for (let i = start; i < shots.length; i++) {
      const hit = shots[i];
      ctx.fillStyle = hit ? (i % 3 ? C.gold : C.hot) : C.miss;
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
    correct: el('circle', { class: 'dot', r: 5.5, fill: '#1d1630' }),
    anchor: el('circle', { class: 'dot', r: 6, fill: '#e2541c' }),
    buggy: el('circle', { class: 'dot', r: 5, fill: '#b0246b' }),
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

/* ---------------------------------------------------------------- cover art */
// The hero is alive: a Bloch sphere revolving on a tilted axis with its state
// vector precessing, a neon spacetime grid flowing toward the viewer and
// breathing into a well, and a slowly turning prismatic burst. One loop drives
// all three and stops when the hero is off screen or motion is reduced.
(() => {
  const NS = 'http://www.w3.org/2000/svg';
  const mk = (name, attrs, parent) => {
    const n = document.createElementNS(NS, name);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
    if (parent) parent.appendChild(n);
    return n;
  };
  const f1 = v => v.toFixed(1);

  /* ---- burst (static geometry; CSS turns and pulses it) ---- */
  const burst = document.getElementById('burst');
  if (burst) {
    const colors = ['#ff3d9a', '#ff7a1a', '#ffd84a', '#fff3dc', '#7dffb0', '#3de0ff', '#8b6cff', '#ffb000'];
    const defs = mk('defs', {}, burst);
    const f = mk('filter', { id: 'soft', x: '-20%', y: '-20%', width: '140%', height: '140%' }, defs);
    mk('feGaussianBlur', { stdDeviation: 2.4 }, f);
    const halo = mk('radialGradient', { id: 'halo' }, defs);
    [['0', '#fff3dc', '.55'], ['.2', '#ffb000', '.25'], ['.5', '#ff3d9a', '.08'], ['1', '#000', '0']]
      .forEach(([o, c, a]) => mk('stop', { offset: o, 'stop-color': c, 'stop-opacity': a }, halo));
    mk('circle', { r: 420, fill: 'url(#halo)', class: 'halo' }, burst);
    const rays = mk('g', { filter: 'url(#soft)', 'stroke-linecap': 'round', class: 'rays' }, burst);
    let seed = 3; const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
    for (let i = 0; i < 64; i++) {
      const a = rnd() * Math.PI * 2, r0 = 40 + rnd() * 50, r1 = 160 + rnd() * 300;
      const ray = mk('line', { x1: Math.cos(a) * r0, y1: Math.sin(a) * r0, x2: Math.cos(a) * r1, y2: Math.sin(a) * r1,
        stroke: colors[i % colors.length], 'stroke-width': 1 + rnd() * 3.5, 'stroke-opacity': 0.25 + rnd() * 0.5 }, rays);
      ray.style.animationDelay = `${(-rnd() * 5).toFixed(2)}s`;
    }
    const stars = mk('g', { class: 'stars' }, burst);
    for (let i = 0; i < 46; i++) {
      const a = rnd() * Math.PI * 2, r = 120 + rnd() * 360;
      const st = mk('circle', { cx: Math.cos(a) * r, cy: Math.sin(a) * r, r: 0.8 + rnd() * 1.8, fill: '#fff3dc' }, stars);
      st.style.animationDelay = `${(-rnd() * 4).toFixed(2)}s`;
      st.style.animationDuration = `${(2.5 + rnd() * 3).toFixed(2)}s`;
    }
  }

  /* ---- grid well ---- */
  const well = document.getElementById('well');
  let drawGrid = () => {};
  if (well) {
    const W = 1600, horizon = 30, camH = 1.25, focal = 640, wx = 1.9, wz = 3.4;
    const defs = mk('defs', {}, well);
    const grad = mk('linearGradient', { id: 'neon', x1: 0, y1: 0, x2: 0, y2: 1 }, defs);
    [['0', '#ff3d1f', '.35'], ['.45', '#ff6a1a', '.85'], ['.8', '#ffb000', '1'], ['1', '#ffe27a', '1']]
      .forEach(([o, c, a]) => mk('stop', { offset: o, 'stop-color': c, 'stop-opacity': a }, grad));
    const glow = mk('filter', { id: 'glow', x: '-10%', y: '-10%', width: '120%', height: '120%' }, defs);
    mk('feGaussianBlur', { stdDeviation: 3.2, result: 'b' }, glow);
    const merge = mk('feMerge', {}, glow);
    mk('feMergeNode', { in: 'b' }, merge); mk('feMergeNode', { in: 'SourceGraphic' }, merge);
    const g = mk('g', { fill: 'none', stroke: 'url(#neon)', 'stroke-width': 1.3, filter: 'url(#glow)', transform: 'translate(0 -40)' }, well);
    const across = mk('path', {}, g), along = mk('path', {}, g);
    const Z0 = 1.15, ZMAX = 9, RATIO = 1.09;

    drawGrid = (t) => {
      const amp = 2.1 * (1 + 0.12 * Math.sin(t * 0.9));
      const depth = (x, z) => -amp * Math.exp(-((x - wx) ** 2 + (z - wz) ** 2) / 2.2);
      const P = (x, z) => { const s = focal / z; return [W / 2 + x * s, horizon + (camH - depth(x, z)) * s * 0.62]; };
      const seg = pts => pts.map((p, i) => `${i ? 'L' : 'M'}${f1(p[0])},${f1(p[1])}`).join('');
      // Lines across the view drift toward the viewer: shift each depth by a
      // fraction of the geometric spacing, wrapping at the near edge.
      const phase = (t * 0.35) % 1;
      let d = '';
      for (let k = -1; ; k++) {
        const z = Z0 * RATIO ** (k + 1 - phase) * 1.0;
        if (z > ZMAX) break;
        if (z < Z0) continue;
        const pts = []; for (let x = -9; x <= 9; x += 0.3) pts.push(P(x, z));
        d += seg(pts);
      }
      across.setAttribute('d', d);
      let d2 = '';
      for (let x = -9; x <= 9.01; x += 0.36) {
        const pts = []; for (let z = Z0; z <= ZMAX; z *= 1.05) pts.push(P(x, z));
        d2 += seg(pts);
      }
      along.setAttribute('d', d2);
    };
  }

  /* ---- revolving Bloch sphere ---- */
  const back = document.getElementById('orb-back');
  const front = document.getElementById('orb-front');
  const vec = document.getElementById('orb-vector');
  const state = document.getElementById('orb-state');
  const trail = document.getElementById('orb-trail');
  let drawOrb = () => {};
  if (back && front && vec && state) {
    front.replaceChildren(); back.replaceChildren();
    const R = 92, TILT = -0.42, THETA = 0.95;
    const circles = [];
    for (const lat of [0, 0.62, -0.62]) circles.push(u => [R * Math.cos(lat) * Math.cos(u), R * Math.sin(lat), R * Math.cos(lat) * Math.sin(u)]);
    for (const lon of [0, Math.PI / 3, (2 * Math.PI) / 3]) circles.push(u => [R * Math.cos(u) * Math.cos(lon), R * Math.sin(u), R * Math.cos(u) * Math.sin(lon)]);
    const fronts = circles.map((_, i) => mk('path', { 'stroke-opacity': i === 0 ? 0.95 : 0.7 }, front));
    const backs = circles.map(() => mk('path', {}, back));
    const view = (p, a) => {
      const [x, y, z] = p;
      const x1 = x * Math.cos(a) + z * Math.sin(a), z1 = -x * Math.sin(a) + z * Math.cos(a);
      const y2 = y * Math.cos(TILT) - z1 * Math.sin(TILT), z2 = y * Math.sin(TILT) + z1 * Math.cos(TILT);
      return [x1, -y2, z2];
    };
    const history = [];
    drawOrb = (t) => {
      const a = t * 0.45;
      circles.forEach((fn, i) => {
        let df = '', db = '', prevFront = null;
        for (let k = 0; k <= 64; k++) {
          const [sx, sy, sz] = view(fn((k / 64) * Math.PI * 2), a);
          const isFront = sz >= 0;
          const cmd = (prevFront === isFront ? 'L' : 'M') + f1(sx) + ',' + f1(sy);
          if (isFront) df += cmd; else db += cmd;
          prevFront = isFront;
        }
        fronts[i].setAttribute('d', df); backs[i].setAttribute('d', db);
      });
      // State vector precesses about the sphere's axis (Larmor precession).
      const phi = t * 1.25;
      const sp = [R * Math.sin(THETA) * Math.cos(phi), R * Math.cos(THETA), R * Math.sin(THETA) * Math.sin(phi)];
      const [px, py, pz] = view(sp, a);
      vec.setAttribute('d', `M0 0L${f1(px)},${f1(py)}`);
      vec.setAttribute('stroke-opacity', pz >= 0 ? 1 : 0.45);
      state.setAttribute('cx', f1(px)); state.setAttribute('cy', f1(py));
      state.setAttribute('r', f1(7.5 + 2.5 * (pz / R)));
      state.setAttribute('fill-opacity', pz >= 0 ? 1 : 0.55);
      if (trail) {
        history.push([px, py]); if (history.length > 40) history.shift();
        trail.setAttribute('d', history.map((p, i) => `${i ? 'L' : 'M'}${f1(p[0])},${f1(p[1])}`).join(''));
      }
    };
  }

  /* ---- one loop for the hero ---- */
  const hero = document.querySelector('.hero');
  let raf = 0, t0 = performance.now(), running = false;
  // The grid is the heaviest layer (it is glow-filtered), so it redraws at ~30 fps.
  let frame = 0;
  const tick = now => { const t = (now - t0) / 1000; if (frame++ % 2 === 0) drawGrid(t); drawOrb(t); raf = requestAnimationFrame(tick); };
  const play = () => { if (!running) { running = true; raf = requestAnimationFrame(tick); } };
  const stop = () => { running = false; cancelAnimationFrame(raf); };
  drawGrid(0); drawOrb(1.2);
  if (!reduceMotion && hero) {
    new IntersectionObserver(([e]) => (e.isIntersecting ? play() : stop())).observe(hero);
    document.addEventListener('visibilitychange', () => (document.hidden ? stop() : play()));
  }
})();

/* ---------------------------------------------------------------- page motion */
// Sections rise in as they arrive, the results count up, the pipeline draws
// itself, and the noise explorer sweeps once to show it can be dragged.
(() => {
  const targets = document.querySelectorAll('[data-reveal]');
  if (reduceMotion || !('IntersectionObserver' in window)) {
    targets.forEach(el => el.classList.add('in'));
    return;
  }
  document.documentElement.classList.add('motion');

  const countUp = el => {
    const text = el.dataset.final || el.textContent;
    el.dataset.final = text;
    const nums = [...text.matchAll(/\d+/g)].map(m => Number(m[0]));
    if (!nums.length) return;
    const start = performance.now(), dur = 1400;
    const step = now => {
      const k = Math.min(1, (now - start) / dur), e = 1 - (1 - k) ** 3;
      let i = 0;
      el.textContent = text.replace(/\d+/g, () => String(Math.round(nums[i++] * e)));
      if (k < 1) requestAnimationFrame(step); else el.textContent = text;
    };
    requestAnimationFrame(step);
  };

  const sweep = () => {
    const slider = document.getElementById('eps');
    if (!slider || slider.dataset.touched) return;
    const target = Number(slider.value), start = performance.now(), dur = 2200;
    const step = now => {
      if (slider.dataset.touched) return;
      const k = Math.min(1, (now - start) / dur);
      // 0 → 0.1 → back to the resting value, so both verdicts are seen.
      const v = k < 0.55 ? (k / 0.55) * 100 : 100 - ((k - 0.55) / 0.45) * (100 - target);
      slider.value = String(Math.round(v));
      slider.dispatchEvent(new Event('input'));
      if (k < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  };
  const slider = document.getElementById('eps');
  slider?.addEventListener('pointerdown', () => { slider.dataset.touched = '1'; });
  slider?.addEventListener('keydown', () => { slider.dataset.touched = '1'; });

  const io = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      const el = entry.target;
      el.classList.add('in');
      el.querySelectorAll('.big').forEach(countUp);
      if (el.classList.contains('explorer')) setTimeout(sweep, 500);
      io.unobserve(el);
    }
  }, { threshold: 0.18, rootMargin: '0px 0px -6% 0px' });
  targets.forEach(el => io.observe(el));
})();

// On narrow screens the scope covers the bottom of the hero, so lift the grid
// into the gap between the buttons and the scope.
(() => {
  const well = document.getElementById('well');
  const hero = document.querySelector('.hero');
  const monitor = document.querySelector('.monitor');
  if (!well || !hero || !monitor) return;
  const place = () => {
    if (window.innerWidth > 640) { well.style.bottom = ''; return; }
    const lift = hero.getBoundingClientRect().bottom - monitor.getBoundingClientRect().top - 120;
    well.style.bottom = `${Math.max(0, lift)}px`;
  };
  place();
  window.addEventListener('resize', place);
})();
