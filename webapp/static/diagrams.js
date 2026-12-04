const CX = 410;
const CY = 293;
const SWEEP = 232;
const RADIUS = 240;

function angle(fraction) {
  return -SWEEP / 2 + SWEEP * fraction;
}

function point(fraction, radius) {
  const theta = angle(fraction) * Math.PI / 180;
  return [CX + radius * Math.sin(theta), CY - radius * Math.cos(theta)].map(value => value.toFixed(2));
}

function arc(start, end, radius) {
  const first = point(start, radius);
  const last = point(end, radius);
  return `M${first.join(' ')} A${radius} ${radius} 0 ${end - start > 180 / SWEEP ? 1 : 0} 1 ${last.join(' ')}`;
}

function line(fraction, from, to, className) {
  const [x1, y1] = point(fraction, from);
  const [x2, y2] = point(fraction, to);
  return `<line class="${className}" x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}"/>`;
}

function dialMarker(kind, fraction, radius) {
  const [x, y] = [CX, CY - radius];
  const shape = kind === 'measured'
    ? `<circle cx="${x}" cy="${y}" r="7"/>`
    : `<path d="M${x} ${y - 8}l8 8-8 8-8-8z"/>`;
  return `<g class="dial-marker ${kind}" style="--bearing:${angle(fraction)}deg;--entry-bearing:${angle(fraction) * .9}deg">
    <line x1="${x}" y1="${y - 25}" x2="${x}" y2="${y + 25}"/>${shape}</g>`;
}

export function renderDial(svg, low, high, data) {
  const ratio = value => Math.min(1, Math.max(0, (value - low) / (high - low)));
  const divisions = 100;
  const ticks = Array.from({ length: divisions + 1 }, (_, index) => {
    const tenth = index % 10 === 0;
    const half = index % 5 === 0;
    const part = index / divisions;
    const major = tenth ? 'major' : half ? 'half' : 'minor';
    const mark = line(part, RADIUS - (tenth ? 26 : half ? 14 : 8), RADIUS, major);
    const inner = !half ? line(part, 195, 200, 'inner-tick') : '';
    if (!tenth) return mark + inner;
    const [x, y] = point(part, 269);
    const label = Number((low + (high - low) * part).toFixed(2));
    return `${mark}<text class="dial-label${index === 0 || index === divisions ? ' terminal' : ''}" x="${x}" y="${y}">${label}</text>`;
  }).join('');

  let observations = '';
  if (data) {
    const measured = ratio(data.metric_value);
    const anchor = ratio(data.threshold);
    const start = Math.min(measured, anchor);
    const end = Math.max(measured, anchor);
    observations = `<g class="observations">
      <path pathLength="1" class="gap-arc" d="${arc(start, end, 175)}"/>
      ${line(measured, 174, 209, 'measured-guide')}${line(anchor, 174, 228, 'anchor-guide')}
      ${dialMarker('anchor', anchor, 240)}${dialMarker('measured', measured, 215)}
      <g id="probe-line" class="probe-line" visibility="hidden"><line x1="${CX}" x2="${CX}" y1="${CY - 256}" y2="${CY - 174}"/></g>
    </g>`;
  }
  svg.innerHTML = `<defs><linearGradient id="dial-band-fill" x1="0" x2="1" y1="0" y2="0">
      <stop offset="0" stop-color="#c2321a"/><stop offset=".35" stop-color="#e8641c"/>
      <stop offset=".68" stop-color="#f2a21f"/><stop offset="1" stop-color="#f5c843"/></linearGradient></defs>
    <path class="dial-band" d="${arc(0, 1, 222)}"/>
    <path class="dial-outline" d="${arc(0, 1, RADIUS)}"/>
    <path class="dial-outline inner" d="${arc(0, 1, 205)}"/>
    <path class="dial-outline hairline" d="${arc(0, 1, 184)}"/>
    ${ticks}
    ${line(0, 184, 246, 'major')}${line(1, 184, 246, 'major')}
    ${observations}`;
}

export function getDialFraction(svg, event) {
  const matrix = svg.getScreenCTM();
  if (!matrix) return null;
  const coordinates = new DOMPoint(event.clientX, event.clientY).matrixTransform(matrix.inverse());
  const x = coordinates.x - CX;
  const y = coordinates.y - CY;
  const distance = Math.hypot(x, y);
  const fraction = (Math.atan2(x, -y) * 180 / Math.PI + SWEEP / 2) / SWEEP;
  return distance >= 170 && distance <= 280 && fraction >= 0 && fraction <= 1 ? fraction : null;
}

export function moveProbe(svg, fraction) {
  const probe = svg.querySelector('#probe-line');
  if (!probe) return;
  probe.setAttribute('visibility', fraction === null ? 'hidden' : 'visible');
  if (fraction !== null) probe.setAttribute('transform', `rotate(${angle(fraction)} ${CX} ${CY})`);
}

export const GATE_NAMES = {
  h: 'Hadamard', x: 'Pauli X', y: 'Pauli Y', z: 'Pauli Z', s: 'S phase', sdg: 'S† phase',
  t: 'T phase', tdg: 'T† phase', sx: '√X', rx: 'X rotation', ry: 'Y rotation', rz: 'Z rotation',
  p: 'Phase', u: 'General rotation', u1: 'Phase', u2: 'U2 rotation', u3: 'General rotation',
  cx: 'Controlled X', cy: 'Controlled Y', cz: 'Controlled Z', ch: 'Controlled Hadamard',
  cp: 'Controlled phase', crx: 'Controlled X rotation', cry: 'Controlled Y rotation',
  crz: 'Controlled Z rotation', cu1: 'Controlled phase', swap: 'Swap', ccx: 'Toffoli',
  barrier: 'Barrier', measure: 'Measurement', reset: 'Reset',
};

// Short glyphs for gate faces. Anything unknown falls back to "G".
const GATE_LABELS = {
  h: 'H', x: 'X', y: 'Y', z: 'Z', s: 'S', sdg: 'S†', t: 'T', tdg: 'T†', sx: '√X',
  rx: 'Rx', ry: 'Ry', rz: 'Rz', p: 'P', u: 'U', u1: 'U1', u2: 'U2', u3: 'U3', reset: '|0⟩',
};
// Controlled gates: control dot(s) on all but the last qubit, a face on the last.
const CONTROLLED = {
  cx: null, ccx: null, cy: 'Y', cz: 'Z', ch: 'H', cp: 'P', cu1: 'P', crx: 'Rx', cry: 'Ry', crz: 'Rz',
};
const isMulti = gate => gate.qubits.length > 1 && gate.name !== 'barrier';

function circuitGate(operation, x, rail) {
  const { name, qubits, bits } = operation;
  const locations = qubits.map(rail);
  const y = locations[0];
  if (name === 'barrier') {
    return `<line class="trace-barrier" x1="${x}" y1="${Math.min(...locations) - 9}" x2="${x}" y2="${Math.max(...locations) + 9}"/>`;
  }
  if (name in CONTROLLED && locations.length > 1) {
    const target = locations[locations.length - 1];
    const face = CONTROLLED[name];
    const glyph = face === null
      ? `<circle class="gate-face" cx="${x}" cy="${target}" r="8"/><path d="M${x - 5} ${target}h10m-5-5v10"/>`
      : `<rect class="gate-face" x="${x - 12}" y="${target - 8}" width="24" height="16"/><text x="${x}" y="${target}">${face}</text>`;
    const dots = locations.slice(0, -1).map(control => `<circle class="control-dot" cx="${x}" cy="${control}" r="3.5"/>`).join('');
    return dots + glyph;
  }
  if (name === 'swap' && locations.length === 2) {
    return locations.map(at => `<path d="M${x - 5} ${at - 5}l10 10m0-10l-10 10"/>`).join('');
  }
  if (name === 'measure') {
    return `<rect class="gate-face" x="${x - 14}" y="${y - 8}" width="28" height="16"/>
      <text x="${x}" y="${y}">M${bits[0]}</text>`;
  }
  if (locations.length > 1) {
    return locations.map(at => `<rect class="gate-face" x="${x - 12}" y="${at - 8}" width="24" height="16"/><text x="${x}" y="${at}">G</text>`).join('');
  }
  const label = GATE_LABELS[name] ?? 'G';
  return `<rect class="gate-face" x="${x - 12}" y="${y - 8}" width="24" height="16"/>
    <text x="${x}" y="${y}">${label}</text>`;
}

export function getCircuitSvg(circuit) {
  const layers = circuit.layers;
  const left = 65;
  const right = 30;
  const width = Math.max(750, left + right + layers.length * 39);
  const height = Math.max(138, 54 + circuit.qubits * 20);
  const pitch = (width - left - right) / layers.length;
  const spacing = circuit.qubits > 1 ? Math.min(35, (height - 53) / (circuit.qubits - 1)) : 35;
  const rail = index => 20 + index * spacing;
  const wires = Array.from({ length: circuit.qubits }, (_, index) => `
    <text x="15" y="${rail(index)}" class="wire-name">q${index}</text>
    <path class="wire" d="M42 ${rail(index)}H${width - 12}"/>`).join('');
  const columns = layers.map((gates, index) => {
    const x = left + pitch * (index + 0.5);
    // Draw multi-qubit connectors behind each gate face to keep coincident
    // single-qubit gates legible on busy layers.
    const links = gates.filter(isMulti).map(gate =>
      `<path class="gate-link" d="M${x} ${rail(Math.min(...gate.qubits))}V${rail(Math.max(...gate.qubits))}"/>`).join('');
    return `<g class="layer" data-layer="${index + 1}">
      <rect class="layer-hit" x="${x - pitch / 2}" width="${pitch}" y="2" height="${height - 4}"/>
      <path class="layer-axis" d="M${x} 1V${height - 19}"/>
      ${links}${gates.map(gate => circuitGate(gate, x, rail)).join('')}
      <text class="layer-number" x="${x}" y="${height - 8}">${index + 1}</text>
    </g>`;
  }).join('');
  return `<svg viewBox="0 0 ${width} ${height}" style="--trace-width:${width}px" aria-hidden="true">${wires}${columns}</svg>`;
}
