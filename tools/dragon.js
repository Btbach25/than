/* Than's voxel rig. python tools/build_sprites.py runs it: node tools/dragon.js <temp folder> <ground|air> <stage> */
const INK = '#1A2450', CREAM = '#F4D88C', CREAM2 = '#D9B45C', EMBER = '#F2A33C', RED = '#E2542D', WHITE = '#FFFFFF', SKY = '#7CC4EA';
const PAL = {
  ok: ['#35BFA8', '#1E8A78'], sleep: ['#6FAFCB', '#487F99'], warm: ['#A9B85A', '#7C8A36'],
  hot: ['#F06A45', '#B53D1E'], weak: ['#AFC0BB', '#7F928D'], flash: ['#FFFFFF', '#FFFFFF']
};
const FORM = {
  1: { cy: 6, rx: 5.2, ry: 6, rz: 5.2, hy: 15, hz: 1.5, head: [6.4, 5, 5.5], sn: 4, horn: 4, hs: 0, hb: 0, wing: 6, leg: 3, lw: 3, tail: 9, W: 120, H: 112 },
  2: { cy: 8.5, rx: 6.2, ry: 7.6, rz: 5.8, hy: 21, hz: 2.5, head: [6.4, 5, 5.8], sn: 5, horn: 6, hs: 0.25, hb: 0.5, wing: 10, leg: 4, lw: 3, tail: 13, W: 144, H: 132 },
  3: { cy: 11, rx: 8, ry: 9.6, rz: 7, hy: 29, hz: 5, head: [6.6, 5, 6.4], sn: 6, horn: 9, hs: 0.3, hb: 0.9, wing: 16, leg: 6, lw: 4, tail: 17, W: 196, H: 160 }
};
const ART = {
  bolt: ['..YYY', '.YYY.', '.YY..', 'YYYYY', '..YY.', '.YY..', '.Y...'],
  heart: ['RR.RR', 'RRRRR', '.RRR.', '..R..'],
  ask: ['.WW.', 'W..W', '..W.', '....', '..W.'],
  zed: ['WWWW', '..W.', '.W..', 'WWWW'],
  hand: ['..BBBB.', '..BBBB.', '.WWWWWW', 'WWWWWWW', 'W.WWWWW', '..W.W.W', '..W.W.W'],
  moon: ['..YYY', '.YY..', 'YY...', 'YY...', '.YY..', '..YYY'],
  cross: ['R...R', '.R.R.', '..R..', '.R.R.', 'R...R'],
  star: ['.Y.', 'YYY', '.Y.']
};
const INKS = { Y: '#FFD23F', R: '#E8455A', W: WHITE, B: '#2C8FD0' };
const key = (x, y, z) => (x + 45) * 10000 + y * 100 + (z + 45);

class Model {
  constructor() { this.v = new Map(); this.tf = null; this.oz = 0; this.own = 0; }
  set(x, y, z, c) {
    if (this.tf) y = this.tf(x, y);
    x = Math.round(x); y = Math.round(y); z = Math.round(z) + this.oz;
    if (y < 0 || y > 98) return;
    this.v.set(key(x, y, z), [x, y, z, c, this.own]); // the last one tells Than's body from its things
  }
  box(x, y, z, w, h, d, c) { for (let i = 0; i < w; i++) for (let j = 0; j < h; j++) for (let k = 0; k < d; k++) this.set(x + i, y + j, z + k, c); }
  ball(cx, cy, cz, rx, ry, rz, c) {
    for (let x = Math.floor(cx - rx); x <= cx + rx; x++) for (let y = Math.floor(cy - ry); y <= cy + ry; y++) for (let z = Math.floor(cz - rz); z <= cz + rz; z++) {
      const a = (x - cx) / rx, b = (y - cy) / ry, d = (z - cz) / rz;
      if (a * a + b * b + d * d <= 1) this.set(x, y, z, c);
    }
  }
  limb(a, b, r, c) {
    const n = Math.ceil(Math.max(Math.abs(b[0] - a[0]), Math.abs(b[1] - a[1]), Math.abs(b[2] - a[2]))) || 1;
    for (let i = 0; i <= n; i++) { const t = i / n; this.ball(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t, r, r, r, c); }
  }
  paint(x, y, w, h, c) {
    for (let i = 0; i < w; i++) for (let j = 0; j < h; j++) {
      const X = Math.round(x + i), Y = Math.round(this.tf ? this.tf(x + i, y + j) : y + j);
      for (let z = 34; z > -34; z--) { const q = this.v.get(key(X, Y, z)); if (q) { q[3] = c; break; } }
    }
  }
  tint(test, c) { this.v.forEach((q) => { if (test(q[0], q[1], q[2], q[3])) q[3] = c; }); }
  back(x, y, h, c) {
    for (let z = -34; z < 34; z++) if (this.v.has(key(x, Math.round(y), z))) { this.box(x, y, z - 2 - this.oz, 1, h, 2, c); return; }
  }
  art(name, x, y, z, d) {
    const r = ART[name];
    r.forEach((row, j) => { for (let i = 0; i < row.length; i++) if (row[i] !== '.') this.box(x + i, y + r.length - 1 - j, z, 1, 1, d || 1, INKS[row[i]]); });
  }
  eyes(cx, y, kind) {
    const L = cx - 4, R = cx + 3, P = (x, b, c) => this.paint(x, y + b, 1, 1, c || INK);
    const each = (dots) => dots.forEach(([a, b, c]) => { P(L - 1 + a, b, c); P(R + 2 - a, b, c); });
    if (kind === 'closed') each([[0, 0], [1, 0], [2, 0]]);
    else if (kind === 'happy') each([[0, 0], [1, 1], [2, 0]]);
    else if (kind === 'squeeze') each([[0, 2], [1, 1], [0, 0]]);
    else if (kind === 'dizzy') each([[0, 0], [2, 0], [1, 1], [0, 2], [2, 2]]);
    else if (kind === 'tired') each([[0, 1], [1, 1], [2, 1], [1, 0]]);
    else if (kind === 'wide') { this.paint(L - 1, y, 3, 3, WHITE); this.paint(R, y, 3, 3, WHITE); P(L, 1); P(R + 1, 1); }
    else { this.paint(L, y, 2, 3, INK); this.paint(R, y, 2, 3, INK); P(L, 2, WHITE); P(R, 2, WHITE); }
  }
}

/* Turn a finished head around the neck. Looks up each target cell in the source so no holes appear. */
function turnHead(m, head, x0, z0, angle) {
  const c = Math.cos(angle), s = Math.sin(angle), ys = new Set();
  head.v.forEach((q) => ys.add(q[1]));
  for (let x = -24; x <= 24; x++) for (let z = -24; z <= 24; z++) {
    const X = Math.round(x * c - z * s) + x0, Z = Math.round(x * s + z * c) + z0;
    ys.forEach((y) => { const q = head.v.get(key(X, y, Z)); if (q) m.set(x + x0, y, z + z0 - m.oz, q[3]); });
  }
}

function body(m, st, p) {
  const D = FORM[st], pal = PAL[p.pal || 'ok'], A = pal[0], B = pal[1], one = p.pal === 'flash';
  const G = one ? WHITE : CREAM, E = one ? WHITE : EMBER;
  const by = p.by || 0, sq = p.sq || 0, fat = p.fat || 0, lie = !!p.lie, t = p.t || 0;
  if (lie) m.oz = -2 - st * 2;
  const bc = (lie ? 4.4 + (p.breath || 0) * 0.4 : D.cy - sq * 0.5) + by, ry = (lie ? 4.6 + (p.breath || 0) * 0.4 : D.ry - sq * 0.5), rx = D.rx + fat + (lie ? 1.4 : 0) + sq * 0.5, rz = D.rz + fat * 0.5;
  const wag = p.wag || 0, K = D.tail;
  let tip = [0, 0, 0];
  for (let k = 0; k <= K; k++) {
    const u = k / K, r = (2.7 + st * 0.2) * (1 - u) + 0.9;
    tip = [(D.rx + 3 + st * 1.5) * Math.pow(u, 1.4) + (typeof wag === 'function' ? wag(u) : wag) * 4 * u, 2.4 + by + u * u * (1 + st * 2) - (p.drop || 0) * u * 4, -rz + 1 - Math.sin(u * 2.3) * (3 + st * 1.5)];
    m.ball(tip[0], tip[1], tip[2], r, r, r, A);
  }
  const f = p.t % 4 < 2 ? 1 : 0;
  m.ball(tip[0] + 1, tip[1] + 1.5, tip[2], 1.4 + st * 0.3, 1.8 + st * 0.5, 1.4 + st * 0.3, E);
  m.box(tip[0] + 1, tip[1] + 2 + st * 0.6 + f, tip[2], 1, st, 1, one ? WHITE : '#FFE066');
  m.ball(0, bc, 0, rx, ry, rz, A);
  const g = one ? WHITE : (p.glow || CREAM);
  m.ball(0, bc - 0.5, 1.7, rx - 1.6, Math.max(2, ry - 1.2), rz - 0.5, g);
  if (st > 1 && !one) m.v.forEach((q) => { if (q[3] === g && q[1] % 3 === 0) q[3] = p.glow === '#FFB02E' ? '#E2742A' : CREAM2; });
  const n = Math.round(D.wing * (p.fold || lie ? 0.55 : 1)), fl = p.flap || 0, wy = bc + ry * 0.25;
  for (let i = 0; i < n; i++) {
    const h = Math.max(2, Math.round((n + 1 - i) * (st === 3 ? 0.85 : 1)) - (i % 4 === 2 ? 1 : 0)), y = wy + i * (0.45 + fl * 0.55) - (st === 3 ? 1 : 0);
    [1, -1].forEach((s) => { const x = s * (rx - 0.6 + i) - (s < 0 ? 0 : 0); m.box(x, y, -3 - i * 0.2, 1, h, 1, B); m.box(x, y + h - 1, -3 - i * 0.2, 1, 1, 2, A); });
  }
  if (st > 1) for (let y = bc - ry * 0.4; y < bc + ry - 1; y += 3) m.back(0, y, 2, E);
  const leg = p.leg || [[0, 0], [0, 0]];
  [-1, 1].forEach((s, i) => {
    const lx = s < 0 ? -D.rx + 0.2 : D.rx - D.lw + 0.8, q = leg[i];
    if (lie) { m.box(s < 0 ? -rx + 1 : rx - 4, 0, rz - 1, 3, 2, 3, B); return; }
    m.box(lx, by + q[1], -1 + q[0], D.lw, D.leg, 5, B);
    if (st > 1 && !one) for (let c = 0; c < D.lw; c += 2) m.box(lx + c, by + q[1], 4 + q[0], 1, 1, 1, WHITE);
  });
  const arm = p.arm || [], hands = [];
  [-1, 1].forEach((s, i) => {
    const o = arm[i] || (lie ? [1, -3, 5] : [1.2, -2.6, 3]), k = 1 + (st - 1) * 0.3, S = [s * (rx - 1), bc + ry * 0.3, rz * 0.45], H = [S[0] + s * o[0] * k, Math.max(1, S[1] + o[1] * k), S[2] + o[2] * k];
    m.limb(S, H, 1.25 + st * 0.15, A); m.ball(H[0], H[1], H[2], 1.4 + st * 0.15, 1.4 + st * 0.15, 1.4 + st * 0.15, B); hands.push(H);
  });
  const hx = Math.round(p.hx || 0), hy = Math.round((lie ? 5.4 : D.hy - sq) + by + (p.hy || 0)), hz = (lie ? rz + 3 : D.hz) + (p.hz || 0);
  if (st > 1 && !lie) m.limb([0, bc + ry - 3, 0], [hx, hy - 2, hz - 1], st === 3 ? 3.6 : 3.2, A);
  const whole = m;
  if (p.turn) { m = new Model(); m.oz = whole.oz; }
  if (p.tilt) m.tf = (x, y) => y + (x - hx) * p.tilt;
  const h = D.head;
  for (let i = 0; i < D.horn; i++) { m.box(hx - 5 - i * D.hs, hy + 3 + i * (st === 3 ? 0.7 : 1), hz - 2.5 - i * D.hb, 2, 2, 2, G); m.box(hx + 4 + i * D.hs, hy + 3 + i * (st === 3 ? 0.7 : 1), hz - 2.5 - i * D.hb, 2, 2, 2, G); }
  m.ball(hx, hy, hz, h[0], h[1], h[2], A);
  for (let i = 0; i < st; i++) m.box(hx, hy + 4 - i * 2, hz - 2.5 - i * 2, 1, 3, 2, E);
  if (st > 1) [-1, 1].forEach((s) => m.box(hx + s * 7 - (s < 0 ? 1 : 0), hy - 2, hz - 1, 2, 3, 2, E));
  const nz = Math.round(hz + 3.5);
  m.box(hx - 3, hy - 4, nz, 7, 3, D.sn, A);
  if (p.pal === 'hot' || p.blush) { m.paint(hx - 6, hy - 2, 2, 1, '#F58FA0'); m.paint(hx + 5, hy - 2, 2, 1, '#F58FA0'); }
  if (!one) {
    m.paint(hx - 2, hy - 2, 1, 1, INK); m.paint(hx + 2, hy - 2, 1, 1, INK);
    if (p.mouth === 'smile') { m.paint(hx - 1, hy - 4, 3, 1, INK); m.paint(hx - 2, hy - 3, 1, 1, INK); m.paint(hx + 2, hy - 3, 1, 1, INK); }
    if (p.mouth === 'open') { m.box(hx - 2, hy - 6, nz, 5, 1, D.sn - 1, A); m.box(hx - 2, hy - 5, nz, 5, 1, D.sn - 1, '#8E1F2F'); m.paint(hx - 1, hy - 4, 3, 1, '#8E1F2F'); }
    if (p.mouth === 'flat') m.paint(hx - 1, hy - 4, 3, 1, INK);
    m.eyes(hx, hy, p.eye || 'open');
  }
  m.tf = null;
  if (p.turn) turnHead(whole, m, hx, Math.round(hz) - 1 + whole.oz, p.turn);
  return { x: hx, y: hy, z: hz, top: hy + 5, nose: nz + D.sn, hands, rx, bc, ry, rz, by };
}

const TAU = Math.PI * 2, R = Math.round;
/* Every pose passes through here, so that poses can be looked at and mixed. See "Smooth motion". */
let seePose = null;
const pose = (m, st, p) => { m.own = 1; const a = body(m, st, seePose ? seePose(p) : p); m.own = 0; return a; };
let dragon = pose, AIR = null, BLEND = 1; // AIR: 'hover' while poses are turned into flying ones, 'sky' for no shadow
const battery = (m, x, y, z, cells, c) => { m.box(x, y, z, 12, 6, 1, INK); m.box(x + 12, y + 2, z, 1, 2, 1, INK); m.box(x + 1, y + 1, z, 10, 4, 2, '#E9EEF2'); for (let i = 0; i < cells; i++) m.box(x + 2 + i * 2, y + 2, z + 1, 1, 2, 2, c); };
const rise = (m, x, y, z, u, far, c, s) => m.box(x, y + u * far, z, s || 2, s || 2, s || 2, c);
const stars = (m, a, w, r) => { for (let i = 0; i < 3; i++) m.art('star', R(a.x + Math.cos(w + i * TAU / 3) * r) - 1, a.top + 2, R(a.z + Math.sin(w + i * TAU / 3) * r)); };

/* ---- Physics ----
 * Steps: for half the cycle a foot is planted and moves back exactly at walking speed, so it never slides; then it lifts and swings forward.
 * speed is in voxels per second; the app uses it to move the window. */
const BEATS = 10, SUB = 2, FPS = BEATS, GRAVITY = 90; // voxels per second squared, about right for a plush-sized animal
const foot = (p, stride, lift) => { p = ((p % 1) + 1) % 1; if (p < 0.5) return [stride * (0.5 - 2 * p), 0]; const u = (p - 0.5) * 2; return [stride * (u - 0.5), Math.sin(u * Math.PI) * lift]; };
const gait = (p, stride, lift) => [foot(p, stride, lift), foot(p + 0.5, stride, lift)];
const strideFor = (speed, frames) => speed * frames / FPS / 2;
/* Thrown up and caught T seconds later: height follows a parabola, u runs 0..1. */
const toss = (u, T) => GRAVITY / 2 * (u * T) * (T - u * T);
/* The tail is dragged along, so its tip always lags behind its base. */
const whip = (w, size, lag = 1.3) => (u) => Math.sin(w - u * lag) * size;
/* n = frames in one loop (10 per second), k = the most typical frame */
const ANIM = {
  idle: { n: 48, k: 3, f(m, s, t, w) { dragon(m, s, { t, hy: Math.sin(w * 2) > 0.2 ? 0 : -1, wag: whip(w * 4, 1), flap: Math.sin(w * 2) * 0.2, mouth: 'smile', eye: t === 20 || t === 21 || t === 44 ? 'closed' : 'open' }); } },
  sleep: { n: 24, k: 6, f(m, s, t, w) {
    const a = dragon(m, s, { t, lie: 1, pal: 'sleep', eye: 'closed', breath: Math.sin(w), wag: -0.3 });
    m.art('zed', a.x + 6, a.top + 4 + R(t / 24 * 5), 2); if (t > 7) m.art('zed', a.x + 11, a.top + 9 + R((t - 8) / 24 * 6), 1);
  } },
  busy: { n: 6, k: 1, yaw: 0.75, f(m, s, t, w) {
    const p = t / 6, L = gait(p, strideFor(26, 6), 3), air = Math.abs(Math.sin(w)) * 1.6;
    const a = dragon(m, s, { t, by: air, leg: L, arm: [[1, -1, 2 - L[0][0] * 0.6], [1, -1, 2 - L[1][0] * 0.6]], hz: 1.5, wag: whip(w, 0.4), flap: Math.sin(w) * 0.3, eye: 'open', mouth: 'flat' });
    for (let i = 0; i < 3; i++) m.box(-3 + i * 3, 4 + i * 6, -14 - ((t * 2 + i * 4) % 9), 1, 1, 6, WHITE);
    m.box(a.x - 7, a.top - 1 - (t % 6) * 0.6, a.z - 4 - (t % 6), 1, 2, 1, SKY);
  } },
  warm: { n: 20, k: 6, f(m, s, t, w) {
    const a = dragon(m, s, { t, pal: 'warm', eye: 'tired', mouth: 'flat', blush: 1, hy: Math.sin(w) > 0 ? 0 : -1, wag: Math.sin(w) * 0.5 });
    for (let i = 0; i < 3; i++) { const u = ((t + i * 6.67) % 20) / 20, r = u < 0.5 ? 2 : 3; [-1, 1].forEach((d) => rise(m, a.x + d * (5 + u * 8) - 1, a.y - 3, a.nose - 1, u, 10, '#F4F7F9', r)); }
  } },
  hot: { n: 16, k: 8, yaw: -0.95, f(m, s, t, w) {
    const on = t > 3 && t < 14, L = on ? Math.min((t - 3) * 2, 8, (14 - t) * 2) * (0.8 + s * 0.25) : 0;
    const a = dragon(m, s, { t, pal: 'hot', glow: '#FFB02E', eye: 'squeeze', mouth: 'open', hz: on ? 1 : -1, hy: on ? -1 : 1, flap: Math.sin(w * 2) * 0.4, arm: [[2, -1, 2], [2, -1, 2]] });
    for (let i = 0; i < L; i++) { const r = 1.2 + i * 0.42, j = (t + i) % 2 ? 0.6 : 0; m.ball(a.x + j * 0.5, a.y - 4 + j, a.nose + i * 1.4, r, r, 1.4, i < L * 0.35 ? '#FFE066' : i < L * 0.7 ? '#F9A02B' : RED); }
    for (let i = 0; i < 2; i++) { const u = ((t + i * 8) % 16) / 16; rise(m, a.x - 3 + i * 5, a.top + 1, a.z - 3, u, 8, WHITE); }
  } },
  cooled: { n: 16, k: 4, f(m, s, t, w) {
    const q = Math.sin(w * 2), a = dragon(m, s, { t, eye: 'happy', mouth: 'smile', wag: Math.sin(w) * 0.6, arm: [[1.2, -2.6, 3], [5, 1 + q * 1.5, 3]] }), h = a.hands[1];
    m.box(h[0], h[1], h[2], 1, 4, 1, '#B8651B'); m.ball(h[0] + 1 + q, h[1] + 6, h[2], 3.6, 3.2, 1, '#F58FA0');
    for (let i = 0; i < 3; i++) { const u = ((t + i * 5.33) % 16) / 16; m.box(a.x + 3 - u * 16, a.top + 1 + i * 2, a.z, 4, 1, 1, '#D6F0FA'); }
  } },
  ram: { n: 16, k: 4, f(m, s, t, w) {
    const a = dragon(m, s, { t, fat: 3.4 + Math.sin(w) * 0.5, eye: 'wide', mouth: 'flat', blush: 1, hy: Math.sin(w) > 0 ? 1 : 0, arm: [[0.5, -1.5, 5], [0.5, -1.5, 5]], leg: [[2, 0], [2, 0]] });
    [[-a.rx - 8, 0], [-a.rx - 7, 3], [-a.rx - 8, 6]].forEach((q) => { m.box(q[0], q[1], 4, 7, 2, 4, '#3E8E4E'); m.box(q[0] + 1, q[1], 8, 2, 2, 1, INK); m.box(q[0] + 4, q[1], 8, 2, 2, 1, INK); });
    if (t > 8) m.box(a.x + 8, a.top - 1 + (t - 8) * 0.7, a.z, 2, 2, 2, '#D6F0FA');
  } },
  disk: { n: 16, k: 3, f(m, s, t, w) {
    const q = R(Math.sin(w) * 1.4), up = FORM[s].hy - FORM[s].cy + 1, a = dragon(m, s, { t, eye: 'squeeze', mouth: 'flat', sq: Math.sin(w * 2) > 0 ? 1 : 0, arm: [[1.8, up * 0.8, 0], [1.8, up * 0.8, 0]], wag: q * 0.4 });
    const y = a.top + (FORM[s].horn > 4 ? 2 : 1), C = [['#C98A4B', 12, 5, 0], ['#7FA6C9', 10, 4, q], ['#D8A25E', 8, 4, q * 2]];
    let Y = y; C.forEach(([c, W, H, d]) => { m.box(a.x - W / 2 + d, Y, a.z - 4, W, H, 7, c); m.box(a.x - 1 + d, Y, a.z + 3, 2, H, 1, CREAM); Y += H; });
    m.box(a.x + 8, a.y + 3 - (t % 8) * 0.5, a.z + 3, 1, 2, 1, SKY);
  } },
  offline: { n: 24, k: 4, f(m, s, t, w) {
    const l = t < 12 ? 1 : -1, a = dragon(m, s, { t, eye: 'wide', mouth: 'flat', tilt: l * 0.16, wag: Math.sin(w) * 0.4, arm: [[1.2, -2.6, 3], [2, 2, 3]] });
    [2, 4, 6, 8].forEach((h, i) => m.box(a.rx + 5 + i * 3, 8 + a.y * 0.3, 2, 2, h, 2, i < (t % 12 < 6 ? 1 : 0) ? '#FFD23F' : '#A9B3C6'));
    if (t % 12 > 2) m.art('cross', R(a.rx + 8), R(10 + a.y * 0.3), 5, 1);
    m.art('ask', a.x - 11, a.top + (t % 12 < 6 ? 0 : 1), 2);
  } },
  lowbattery: { n: 20, k: 2, f(m, s, t, w) {
    const a = dragon(m, s, { t, lie: 1, pal: 'weak', eye: t > 13 ? 'closed' : 'tired', mouth: 'flat', breath: Math.sin(w) * 0.6, drop: 0.5, wag: -0.2 });
    battery(m, a.x - 6, a.top + 7, 0, t % 10 < 6 ? 1 : 0, RED);
  } },
  charging: { n: 20, k: 13, f(m, s, t, w) {
    const z = t % 4 < 2, a = dragon(m, s, { t, eye: 'happy', mouth: 'open', glow: z ? '#FFE98A' : CREAM, by: z ? 1 : 0, flap: z ? 0.4 : -0.1, wag: Math.sin(w * 2), arm: [[-0.5, 0, 6], [-0.5, 0, 6]] });
    m.art('bolt', a.x - 2, a.bc - 3, R(a.rz + 7), 2);
    battery(m, a.x - 6, a.top + 5, 0, 1 + Math.floor(t / 5), '#3FAE5A');
    [[-10, 3], [9, 5], [-9, 12], [10, 13]].forEach((q, i) => { if ((t + i) % 4 < 2) { m.box(q[0] * a.rx / 6, q[1], 5, 1, 3, 1, '#FFD23F'); m.box(q[0] * a.rx / 6 - 1, q[1] + 1, 5, 3, 1, 1, '#FFD23F'); } });
  } },
  crashed: { n: 24, k: 5, f(m, s, t, w) {
    const a = dragon(m, s, { t, eye: 'dizzy', mouth: 'flat', sq: 2, hx: R(Math.sin(w) * 1.4), tilt: Math.sin(w) * 0.12, leg: [[4, 0], [4, 0]], drop: 0.5, fold: 1 });
    m.paint(a.x - 4, a.y + 3, 5, 1, '#FFF3DF'); m.paint(a.x - 3, a.y + 4, 3, 1, '#FFF3DF'); m.paint(a.x - 2, a.y + 3, 1, 2, '#E8455A'); m.ball(a.x + 4, a.y + 4.5, a.z + 1, 2.2, 2, 2.2, '#F58FA0');
    stars(m, a, w, 9);
  } },
  hello: { n: 12, k: 2, f(m, s, t, w) { const q = Math.sin(w * 2); dragon(m, s, { t, eye: 'happy', mouth: 'open', by: t > 8 ? 1 : 0, tilt: 0.08, wag: q, flap: 0.3 + q * 0.3, arm: [[5 + q * 2, 6 - Math.abs(q), 3], [1.2, -2.6, 3]] }); } },
  petted: { n: 16, k: 5, f(m, s, t, w) {
    const q = Math.sin(w * 2), a = dragon(m, s, { t, eye: 'happy', mouth: 'smile', blush: 1, hy: -1, sq: Math.abs(q) > 0.5 ? 1 : 0, wag: Math.sin(w * 4), tilt: q * 0.06 });
    m.art('hand', R(a.x - 2 + q * 4), a.top + 2 + (FORM[s].horn > 4 ? 1 : 0), R(a.z + 3), 2);
    for (let i = 0; i < 2; i++) { const u = ((t + i * 8) % 16) / 16; m.art('heart', R(i ? a.rx + 5 : -a.rx - 10), R(a.y - 3 + u * 12), 4); }
  } },
  held: { n: 12, k: 2, f(m, s, t, w) {
    const q = Math.sin(w), a = dragon(m, s, { t, by: 7, eye: 'wide', mouth: 'open', hx: q > 0.5 ? 1 : q < -0.5 ? -1 : 0, leg: [[q * 2, -1], [-q * 2, -1]], arm: [[3, 3 + q, 2], [3, 3 - q, 2]], drop: 0.7, wag: q, flap: Math.sin(w * 3) * 0.6 });
    m.art('hand', a.x - 2, a.top + 1, R(a.z), 2);
  } },
  land: { n: 16, k: 1, f(m, s, t) {
    const a = dragon(m, s, { t, sq: t < 2 ? 5 : t < 4 ? 3 : 0, by: t > 4 && t < 7 ? 2 : 0, eye: t < 7 ? 'squeeze' : t < 13 ? 'dizzy' : 'open', mouth: 'flat', arm: t < 4 ? [[4, -1, 1], [4, -1, 1]] : [], flap: t < 4 ? 0.8 : 0 });
    if (t < 7) [-1, 1].forEach((d) => { m.ball(d * (a.rx + 4 + t), 1.5 + t * 0.3, 2, 2.4 - t * 0.2, 2 - t * 0.15, 2, '#E9EEF2'); m.ball(d * (a.rx + 1 + t), 1, 6, 1.6, 1.4, 1.6, WHITE); });
  } },
  fall: { n: 22, k: 3, f(m, s, t, w) {
    if (t < 6) { dragon(m, s, { t, by: Math.max(0, 8 - GRAVITY / 2 * (t / FPS) ** 2 * 0.5), eye: 'wide', mouth: 'open', arm: [[3, 5, 1], [3, 5, 1]], flap: t % 2 ? 1 : -0.3, leg: [[1, 0], [-1, 0]] }); return; }
    ANIM.land.f(m, s, t - 6, w);
  } },
  walk: { n: 12, k: 2, yaw: 0.95, speed: 10, f(m, s, t, w) {
    const L = gait(t / 12, strideFor(10, 12), 2);
    dragon(m, s, { t, by: Math.abs(Math.sin(w)) > 0.6 ? 1 : 0, leg: L, arm: [[1, -2.4, 2 - L[0][0] * 0.4], [1, -2.4, 2 - L[1][0] * 0.4]], wag: whip(w, 0.7), mouth: 'smile' });
  } },
  fly: { n: 8, k: 1, yaw: 0.5, f(m, s, t, w) { const q = Math.sin(w); dragon(m, s, { t, by: 7 - R(q * 1.5), flap: q * 1.1 + 0.2, eye: 'happy', mouth: 'open', leg: [[-2, 1], [-2, 1]], arm: [[1, -1, 4], [1, -1, 4]], wag: q * 0.4 }); } },
  bedtime: { n: 32, k: 12, f(m, s, t, w) {
    const y = t > 7 && t < 21, a = dragon(m, s, { t, eye: y ? 'closed' : 'tired', mouth: y ? 'open' : 'flat', hy: y ? 1 : 0, arm: y ? [[1.2, -2.6, 3], [-1.5, 3.5, 7]] : [], wag: Math.sin(w) * 0.3, fold: 1 });
    for (let i = 0; i < 6; i++) m.ball(a.x + i * 0.9, a.y + 4 + i * 1.3, a.z - 0.5, 5.4 - i * 0.85, 1.2, 4.8 - i * 0.7, i % 2 ? '#8C7BD0' : '#6A58B8');
    m.ball(a.x + 7, a.y + 11, a.z, 1.6, 1.6, 1.6, WHITE); m.ball(a.x, a.y + 3.6, a.z, 6, 1, 5.6, WHITE);
    m.eyes(a.x, a.y, y ? 'closed' : 'tired');
    m.art('moon', -a.rx - 11, a.top + 2 + (t % 16 < 8 ? 0 : 1), 0);
  } },
  water: { n: 28, k: 5, f(m, s, t, w) {
    const d = t > 9 && t < 21, lv = t < 10 ? 4 : t < 21 ? Math.max(1, 4 - Math.floor((t - 9) / 4)) : 1;
    const a = dragon(m, s, { t, eye: d || t > 21 ? 'happy' : 'open', mouth: d ? 'open' : 'smile', hy: d ? 1 : 0, arm: [[1.2, -2.6, 3], d ? [-2.5, 2.5, 7 + s] : [3, 0.5, 5]], wag: Math.sin(w * 2) * 0.5 }), h = a.hands[1];
    m.box(h[0] - 1, h[1], h[2] + 1, 5, 6, 4, '#E4F4FB'); m.box(h[0] - 1, h[1], h[2] + 1, 5, lv, 5, '#2C8FD0');
    if (t > 21) m.art('star', R(a.rx + 5), a.top - 1 + (t % 4 < 2 ? 0 : 1), 4);
  } },
  gaming: { n: 16, k: 2, f(m, s, t, w) {
    const q = Math.sin(w * 2), a = dragon(m, s, { t, eye: t > 13 ? 'closed' : 'open', mouth: 'flat', arm: [[-1, -1.5 + (q > 0 ? 0.6 : 0), 6], [-1, -1.5 + (q < 0 ? 0.6 : 0), 6]], leg: [[2, 0], [2, 0]], sq: 1, tilt: Math.sin(w) * 0.07, wag: Math.sin(w) * 0.4 }), y = a.bc - 2, z = a.rz + 6;
    m.box(a.x - 5, y, z, 11, 3, 3, '#3A4569'); m.box(a.x - 6, y - 2, z, 3, 3, 3, '#3A4569'); m.box(a.x + 4, y - 2, z, 3, 3, 3, '#3A4569');
    m.box(a.x - 4, y + 1, z + 3, 2, 1, 1, WHITE); m.box(a.x + 3, y + 1, z + 3, 1, 1, 1, t % 4 < 2 ? '#FFD23F' : RED);
    for (let i = 0; i <= 24; i++) { const g = Math.PI * i / 24; m.box(a.x + Math.cos(g) * 7.6, a.y + Math.sin(g) * 6.6, a.z - 1, 1, 1, 2, INK); }
    [-1, 1].forEach((d) => m.ball(a.x + d * 7.4, a.y - 0.5, a.z - 0.5, 1.8, 3, 2.6, RED));
  } },
  muted: { n: 24, k: 4, f(m, s, t, w) {
    const a = dragon(m, s, { t, eye: 'closed', mouth: 'flat', hy: Math.sin(w) > 0 ? 0 : -1, fold: 1, arm: [[1.2, -2.6, 3], [6, -1, 2]], wag: Math.sin(w) * 0.25 }), h = a.hands[1];
    m.box(h[0] + 1, h[1] - 4, h[2] + 1, 1, 8, 1, '#B8651B'); m.ball(h[0] + 2, h[1] + 7, h[2] + 1, 4.4, 4.4, 0.9, RED); m.box(h[0] - 1, h[1] + 6, h[2] + 2, 6, 2, 1, WHITE);
  } },
  treat: { n: 12, k: 2, f(m, s, t, w) {
    const c = t % 4 < 2, a = dragon(m, s, { t, eye: 'happy', mouth: c ? 'open' : 'smile', blush: 1, hy: c ? 0 : -1, wag: Math.sin(w * 2), arm: [[-1.5, 1, 6.5], [-1.5, 1, 6.5]] }), y = a.bc + a.ry * 0.3 + 1, z = a.rz + 7;
    m.box(-7, y, z, 15, 1, 2, '#FFF6DC'); m.box(-8, y - 1, z, 2, 3, 2, '#FFF6DC'); m.box(7, y - 1, z, 2, 3, 2, '#FFF6DC');
    m.ball(0, y + 0.3, z + 0.5, 4.6 - Math.floor(t / 4) * 0.5, 2.8, 2.8, '#A5502B'); m.paint(-2, y + 1, 3, 1, '#D98452');
    if (c) { m.box(-5, y + 3 + t % 2, z + 2, 1, 1, 1, '#A5502B'); m.box(5, y + 2 + t % 2, z + 2, 1, 1, 1, '#A5502B'); }
  } },
  celebrate: { n: 16, k: 2, f(m, s, t, w) {
    const q = Math.sin(w * 2); dragon(m, s, { t, by: toss((t % 8) / 8, 0.8) * 0.45, sq: t % 8 === 0 ? 1 : 0, eye: 'happy', mouth: 'open', tilt: Math.sin(w) * 0.12, arm: [[3, q > 0 ? 6 : 1, 2], [3, q < 0 ? 6 : 1, 2]], leg: [[q * 2, 0], [-q * 2, 0]], flap: q * 0.6, wag: Math.sin(w * 2) });
    const top = FORM[s].hy + 13, C = ['#E8455A', '#FFD23F', '#2C8FD0', '#8C7BD0', '#F58FA0'];
    for (let i = 0; i < 14; i++) { const u = (i * 0.37 + t / 16) % 1, x = ((i * 7) % 15 - 7) * (1.7 + s * 0.3); m.box(x + Math.sin(u * TAU + i) * 1.5, top * (1 - u), (i * 5) % 11 - 3, (t + i) % 4 < 2 ? 2 : 1, 1, 1, C[i % 5]); }
  } },
  evolve: { n: 48, k: 40, f(m, s, t, w) {
    const nx = Math.min(3, s + 1);
    if (t < 10) dragon(m, s, { t, eye: 'closed', mouth: 'flat', hx: t > 4 ? (t % 2 ? 1 : 0) : 0, glow: t % 2 ? '#FFE98A' : CREAM });
    else if (t < 28) dragon(m, (t < 18 ? t % 4 < 3 : t < 23 ? t % 2 : t % 4 < 1) ? s : nx, { t, pal: 'flash', by: 2, flap: 0.5 });
    else dragon(m, nx, { t, eye: t < 34 ? 'closed' : 'happy', mouth: t < 34 ? 'flat' : 'open', by: t >= 34 && t < 38 ? 2 : 0, flap: t < 34 ? 0 : 0.7 + Math.sin(t) * 0.3, arm: t < 34 ? [] : [[3, 5, 2], [3, 5, 2]], wag: Math.sin(t / 2) });
    const F = FORM[nx];
    if (t < 28) for (let i = 0; i < 10; i++) { const u = ((i * 0.31 + t / 12) % 1), r = (1 - u) * (F.rx + 13) + 4, g = i * 2.4 + t * 0.12; m.box(Math.cos(g) * r, F.cy + Math.sin(g * 1.7) * F.cy * 0.9 + 4, Math.sin(g) * r, 2, 2, 2, i % 2 ? '#FFD23F' : '#F9A02B'); }
    else if (t < 40) for (let i = 0; i < 12; i++) { const r = F.rx + 3 + (t - 28) * 0.9, g = i * TAU / 12; m.art('star', R(Math.cos(g) * r) - 1, R(F.cy + 4 + Math.sin(g) * r * 0.8), 6); }
  } }
};

const ramp = (t, from, to) => Math.max(0, Math.min(1, (t - from) / (to - from)));
const headset = (m, a) => {
  for (let i = 0; i <= 24; i++) { const g = Math.PI * i / 24; m.box(a.x + Math.cos(g) * 7.6, a.y + Math.sin(g) * 6.6, a.z - 1, 1, 1, 2, INK); }
  [-1, 1].forEach((d) => m.ball(a.x + d * 7.4, a.y - 0.5, a.z - 0.5, 1.8, 3, 2.6, RED));
};
const SIT = { sq: 2, leg: [[4, 0], [4, 0]] };
/* Idle animations: picked at random when the PC has nothing to report */
Object.assign(ANIM, {
  lookaround: { n: 40, k: 9, f(m, s, t, w) {
    // Eyes and head lead, the body stays put and the tail swings the other way for balance.
    const ease = (from, to) => { const u = ramp(t, from, to); return u * u * (3 - 2 * u); };
    const turn = 0.8 * (ease(16, 22) * 2 - ease(3, 7) - ease(32, 36)), q = turn / 0.8;
    dragon(m, s, { t, turn, tilt: (t > 9 && t < 14 ? 0.12 : t > 25 && t < 30 ? -0.12 : 0), eye: t === 4 || t === 18 || t === 33 ? 'closed' : 'open', mouth: t > 34 ? 'smile' : 'flat', wag: (u) => -q * u * 0.8 });
  } },
  stretch: { n: 28, k: 12, f(m, s, t, w) { const u = t > 6 && t < 20; dragon(m, s, { t, sq: t > 2 && t < 7 ? 2 : u ? -2 : 0, hy: u ? 1 : 0, eye: t > 3 && t < 22 ? 'closed' : 'happy', mouth: u ? 'open' : 'smile', arm: u ? [[3, 6 + t % 2 * 0.6, 1], [3, 6 + t % 2 * 0.6, 1]] : [], flap: u ? 1 : 0, wag: u ? 0 : Math.sin(w * 3) * 0.5 }); } },
  scratch: { n: 20, k: 5, f(m, s, t, w) {
    const g = t < 14, a = dragon(m, s, { t, eye: g ? 'squeeze' : 'happy', mouth: g ? 'flat' : 'smile', tilt: g ? -0.14 : 0, arm: [g ? [4 - t % 2 * 1.4, 5 + s * 1.4 + t % 2, 3] : [1.2, -2.6, 3], [1.2, -2.6, 3]], wag: g ? 0.2 : Math.sin(w * 4) });
    if (g) m.box(a.x - 11 - t % 2, a.top - 2 + t % 3, a.z, 2, 1, 1, WHITE);
  } },
  tailchase: { n: 24, k: 5, yaw: (t) => -(t < 18 ? t / 18 * TAU : 0), f(m, s, t, w) {
    if (t < 18) { const q = Math.sin(t * 1.6); dragon(m, s, { t, by: Math.abs(q) > 0.6 ? 1 : 0, eye: 'wide', mouth: 'open', leg: [[q * 3, 0], [-q * 3, 0]], arm: [[2, 1, 4], [2, 1, 4]], hx: 2, wag: 0.6 }); return; }
    const a = dragon(m, s, Object.assign({ t, eye: 'dizzy', mouth: 'flat', tilt: t % 4 < 2 ? 0.12 : -0.12 }, SIT)); stars(m, a, t * 0.5, 8);
  } },
  sneeze: { n: 28, k: 17, yaw: -0.8, f(m, s, t, w) {
    const b = t < 15, x = t >= 15 && t < 21, a = dragon(m, s, { t, eye: t < 5 || t > 23 ? 'open' : 'squeeze', mouth: x ? 'open' : 'flat', hz: b ? -Math.min(3, t / 4) : x ? 3 : 0, hy: b ? Math.min(2, t / 6) : x ? -2 : 0, sq: x ? 2 : 0, blush: 1, arm: x ? [[3, 0, -1], [3, 0, -1]] : [] });
    if (x) for (let i = 0; i < 7; i++) { const u = t - 14; m.box(a.x + Math.sin(i * 2.1) * u * 0.8, a.y - 3 + Math.cos(i * 1.7) * u * 0.7, a.nose + u * 1.3 + i % 3, 2, 2, 2, ['#FFE066', '#F9A02B', WHITE][i % 3]); }
    if (t > 20) m.box(a.x, a.y - 3 + (t - 20) * 0.9, a.nose + 1, 2, 2, 2, '#E9EEF2');
  } },
  bubblegum: { n: 32, k: 18, yaw: -0.75, f(m, s, t, w) {
    const pop = t > 23, a = dragon(m, s, { t, eye: pop ? (t < 28 ? 'wide' : 'happy') : 'closed', mouth: pop ? 'open' : 'flat', hy: Math.sin(w * 2) * 0.6, wag: Math.sin(w * 2) * 0.4 }), y = a.y - 3;
    if (!pop) { const q = 0.8 + t * 0.19; m.ball(a.x, y, a.nose + q, q, q, q, '#F58FB8'); m.paint(a.x - Math.floor(q / 2) - 1, y + Math.floor(q / 2), 1, 1, WHITE); }
    else if (t < 28) for (let i = 0; i < 8; i++) { const g = i * TAU / 8, q = 4 + (t - 23) * 1.4; m.box(a.x + Math.cos(g) * q, y + Math.sin(g) * q, a.nose + 4, 2, 1, 1, '#F58FB8'); }
  } },
  swinglegs: { n: 20, k: 3, f(m, s, t, w) { const q = Math.sin(w * 2); dragon(m, s, { t, sq: 2, leg: [[4, q > 0 ? 1 : 0], [4, q > 0 ? 0 : 1]], tilt: Math.sin(w) * 0.1, hx: R(Math.sin(w)), mouth: 'smile', eye: 'happy', wag: Math.sin(w), arm: [[2.5, -3, 0], [2.5, -3, 0]] }); } },
  dance: { n: 16, k: 2, f(m, s, t, w) {
    const q = Math.sin(w), z = Math.sin(w * 2), a = dragon(m, s, { t, by: Math.abs(z) > 0.7 ? 1 : 0, hx: R(q), turn: q * 0.3, tilt: -q * 0.14, eye: 'happy', mouth: 'open', arm: q > 0 ? [[3, 5, 2], [3, -2, 3]] : [[3, -2, 3], [3, 5, 2]], leg: [[0, q > 0.5 ? 2 : 0], [0, q < -0.5 ? 2 : 0]], wag: -q, flap: z * 0.4 });
    note(m, a, t, 16);
  } },
  headphones: { n: 16, k: 3, f(m, s, t, w) {
    const a = dragon(m, s, { t, hy: t % 8 < 4 ? 0 : -1, tilt: Math.sin(w) * 0.08, eye: 'closed', mouth: 'smile', wag: Math.sin(w * 2) * 0.6, leg: [[0, t % 8 < 2 ? 1 : 0], [0, 0]] });
    headset(m, a); note(m, a, t, 16);
  } },
  lift: { n: 20, k: 8, f(m, s, t, w) {
    const u = t > 4 && t < 15, l = u ? 1 : 0, sh = u ? t % 2 * 0.6 : 0, a = dragon(m, s, { t, sq: u ? 0 : 2, eye: u ? 'squeeze' : 'open', mouth: u ? 'open' : 'flat', blush: u, arm: [[3, l ? 10 + sh : -1, 4], [3, l ? 10 + sh : -1, 4]] }), h = a.hands, y = h[0][1], z = h[0][2] + 1;
    m.box(h[0][0] - 3, y, z, h[1][0] - h[0][0] + 7, 1, 1, '#8C98B8'); [h[0][0] - 5, h[1][0] + 3].forEach((x) => { m.ball(x + 0.5, y, z, 1.2, 3.4, 3.4, '#3A4569'); });
    if (u) m.box(a.x + 8, a.y + 3 - (t % 5), a.z + 3, 1, 2, 1, SKY);
  } },
  read: { n: 32, k: 5, f(m, s, t, w) {
    const f = t > 22 && t < 28 ? (t - 22) / 6 : 0, a = dragon(m, s, Object.assign({ t, eye: t % 16 === 9 ? 'closed' : 'open', mouth: t > 27 ? 'smile' : 'flat', hy: -1, turn: 0.16 * (1 - (t % 16) / 8), arm: [[-0.5, -1.5, 6], [-0.5, -1.5, 6]], wag: Math.sin(w * 2) * 0.4 }, SIT)), y = R(a.bc - 3), z = R(a.rz + 6);
    for (let i = 0; i < 7; i++) [-1, 1].forEach((d) => { const x = d > 0 ? i : -i; m.box(x, y, z + Math.floor(i / 3), 1, 6, 1, '#E2542D'); m.box(x, y + 1, z - 1 + Math.floor(i / 3), 1, 6, 1, WHITE); });
    if (f) for (let i = 0; i < 6; i++) m.box(Math.cos(f * Math.PI) * i, y + 1 + Math.sin(f * Math.PI) * i * 0.6, z - 1, 1, 6, 1, '#D6E4EC');
  } },
  typing: { n: 16, k: 4, yaw: -0.7, f(m, s, t, w) {
    const e = t > 12, a = dragon(m, s, Object.assign({ t, eye: e ? 'happy' : 'open', mouth: e ? 'smile' : 'flat', arm: [[-0.5, e ? 2 : -2.5 + (t % 2), 6], [-0.5, e ? 2 : -2.5 + ((t + 1) % 2), 6]], wag: Math.sin(w * 2) * 0.4 }, SIT)), z = R(a.rz + 5);
    m.box(-6, 0, z, 13, 1, 6, '#8C98B8'); m.box(-5, 1, z + 1, 11, 1, 3, INK);
    for (let j = 0; j < 7; j++) m.box(-6, 1 + j, z + 6 + Math.floor(j / 3), 13, 1, 1, '#3A4569');
    m.box(-5, 2, z + 5, 11, 5, 1, '#BFE6F5'); m.box(-1, 4, z + 9, 3, 2, 1, EMBER);
  } },
  marshmallow: { n: 24, k: 6, f(m, s, t, w) {
    const eat = t > 17, a = dragon(m, s, Object.assign({ t, eye: eat ? 'happy' : 'open', mouth: eat ? (t % 4 < 2 ? 'open' : 'smile') : 'smile', arm: [eat ? [-1.5, 3, 7] : [2, 0, 5], [1.2, -2.6, 3]], blush: 1, wag: Math.sin(w * 2) * 0.5 }, SIT)), x = -a.rx - 8, z = 7, h = a.hands[0];
    m.box(x - 3, 0, z, 7, 1, 2, '#8A5526'); m.box(x, 0, z - 3, 2, 1, 7, '#A5682F');
    const k = t % 4; m.ball(x + 0.5, 2.5, z + 0.5, 2.6, 2.4, 2.4, RED); m.ball(x + (k < 2 ? 0 : 1), 4.5, z + 0.5, 1.8, 2.4, 1.8, '#F9A02B'); m.box(x + (k < 2 ? 1 : 0), 5, z + 2, 1, 2 + k % 2, 1, '#FFE066');
    if (!eat) { m.limb([h[0], h[1], h[2]], [x + 1, 9, z], 0.6, '#B8651B'); m.box(x - 1, 8, z - 1, 3, 3, 3, t > 10 ? '#E8C08A' : WHITE); }
  } },
  ball: { n: 16, k: 4, f(m, s, t, w) {
    const T = 0.8, u = (t % 8) / 8, h = toss(u, T) * 0.8, hit = t % 8 === 0;
    const a = dragon(m, s, { t, eye: 'open', mouth: 'open', hy: hit ? -1 : t % 8 === 7 ? 1 : 0, sq: hit ? 1 : 0, arm: [[3, 1, 3], [3, 1, 3]], wag: whip(w * 2, 0.5) });
    const y = a.top + (s > 1 ? 5 : 3.4) + h, z = a.z + 1; m.ball(a.x, y, z, 3.4, 3.4, 3.4, '#E8455A'); m.tint((X, Y, Z, q) => q === '#E8455A' && (X - a.x + t) % 5 === 0, WHITE);
  } },
  butterfly: { n: 40, k: 30, f(m, s, t, w) {
    const land = t > 22 && t < 37, F = FORM[s], u = Math.min(1, t / 22), g = u * TAU * 1.25;
    const a = dragon(m, s, { t, eye: land ? 'wide' : 'open', mouth: land ? 'flat' : 'smile', tilt: land ? 0 : Math.cos(g) * 0.1, turn: land ? 0 : t >= 37 ? 0.5 : Math.cos(g) * 0.7 * (1 - u * u), wag: land ? 0 : Math.sin(w * 3) * 0.5 });
    const fly = t >= 37 ? (t - 36) * 3 : 0, x = land || fly ? a.x + fly : Math.cos(g) * (F.rx + 9) * (1 - u * u) , y = land || fly ? a.y - 4 + fly : F.hy + 4 + Math.sin(g * 2) * 3 - u * 4, z = land || fly ? a.nose : 8, f = (land ? t % 6 < 3 : t % 2) ? 1 : 0;
    m.box(x, y, z, 1, 3, 1, INK); [-1, 1].forEach((d) => { m.box(x + (d > 0 ? 1 : -2 - f), y + 1 + (f ? 0 : 1), z, 2 + f, 3, 1, '#F2C230'); m.box(x + (d > 0 ? 1 : -2), y - (f ? 0 : 0), z, 2, 1, 1, '#E2542D'); });
  } },
  nodoff: { n: 36, k: 16, f(m, s, t, w) {
    const j = t > 26, a = dragon(m, s, Object.assign({ t, eye: j ? (t < 31 ? 'wide' : 'tired') : t < 8 ? 'tired' : 'closed', mouth: 'flat', hy: j ? (t < 29 ? 1 : 0) : -Math.min(4, Math.floor(t / 5)), hz: j ? 0 : Math.min(3, Math.floor(t / 7)), wag: 0.1 }, SIT));
    if (t > 11 && !j) { const q = 1 + ((t - 11) % 8) * 0.3; m.ball(a.x - 3, a.y - 2, a.nose + q, q, q, q, '#BFE6F5'); }
  } },
  coffee: { n: 32, k: 6, f(m, s, t, w) {
    const sip = t > 19 && t < 28, a = dragon(m, s, Object.assign({ t, eye: sip ? 'closed' : t > 27 ? 'happy' : 'tired', mouth: sip ? 'open' : 'smile', arm: [[1.2, -2.6, 3], sip ? [-2.5, 2.5, 7 + s] : [1.2, -2.6, 3]], wag: Math.sin(w) * 0.4 }, SIT)), h = a.hands[1];
    const x = sip ? h[0] - 1 : -a.rx - 9, y = sip ? h[1] : 0, z = sip ? h[2] + 1 : 6, lv = sip ? 3 : 1 + Math.floor(Math.min(t, 19) / 7);
    m.box(x, y, z, 5, 5, 4, '#E4F4FB'); m.box(x, y, z, 5, lv, 5, '#5A3420');
    if (!sip) { m.box(x - 1, 5, z - 1, 7, 1, 6, '#A9B3C6'); m.box(x, 6, z, 5, 4, 4, '#C9D2DE'); m.box(x + 1, 10, z + 1, 3, 1, 2, '#A9B3C6'); if (t % 4 < 2 && t < 20) m.box(x + 2, 4, z + 5, 1, 1, 1, '#5A3420'); }
    const u = (t % 16) / 16; m.box(x + 1 + (t % 8 < 4 ? 0 : 1), (sip ? y + 6 : 12) + u * 6, z + 1, 1, 2, 1, WHITE);
  } },
  gardening: { n: 40, k: 34, f(m, s, t, w) {
    const pour = t < 22, a = dragon(m, s, { t, eye: pour ? 'open' : 'happy', mouth: pour ? 'smile' : 'open', arm: [pour ? [4, 1, 4] : [3, t % 4 < 2 ? 5 : 4, 2], pour ? [1.2, -2.6, 3] : [3, t % 4 < 2 ? 5 : 4, 2]], by: !pour && t % 8 < 3 ? 1 : 0, wag: Math.sin(w * 3) * 0.6 }), x = R(-a.rx - 10), z = 5, h = a.hands[0], g = Math.max(0, Math.floor((t - 8) / 3));
    m.box(x - 2, 0, z - 2, 6, 4, 6, '#C8683A'); m.box(x - 3, 4, z - 3, 8, 1, 8, '#E08650'); m.box(x - 1, 5, z - 1, 4, 1, 4, '#5A3420');
    const H = Math.min(7, g); if (H) { m.box(x, 5, z, 1, H + 1, 1, '#3FAE5A'); if (H > 2) m.box(x + 1, 7, z, 2, 1, 1, '#3FAE5A'); if (H > 4) m.box(x - 2, 9, z, 2, 1, 1, '#3FAE5A'); }
    if (H > 6) { m.box(x - 2, 13, z, 5, 1, 1, '#F58FB8'); m.box(x, 11, z, 1, 5, 1, '#F58FB8'); m.box(x, 13, z + 1, 1, 1, 1, '#FFD23F'); }
    if (pour) { m.box(h[0] - 2, h[1], h[2] + 1, 4, 4, 4, '#2C8FD0'); m.box(h[0] - 4, h[1] + 2, h[2] + 2, 2, 1, 1, '#2C8FD0'); for (let i = 0; i < 3; i++) m.box(x + i - 1, h[1] - 1 - ((t + i * 2) % 5), h[2] + 1, 1, 1, 1, SKY); }
  } }
});
function note(m, a, t, n) {
  [0, 1].forEach((i) => { const u = ((t + i * n / 2) % n) / n, x = R(i ? a.rx + 6 : -a.rx - 9), y = R(a.y - 1 + u * 11), c = i ? '#E8455A' : '#FFD23F'; m.box(x, y, 3, 2, 2, 1, c); m.box(x + 1, y + 2, 3, 1, 4, 1, c); m.box(x + 2, y + 5, 3, 2, 1, 1, c); });
}

/* Prey. Runs along z, facing forward (z increasing). */
const PREY = {
  chicken(m, x, y, z, p, look) {
    m.ball(x, y + 4, z, 2.6, 2.6, 3.4, WHITE); m.ball(x, y + 5.5, z - 3.4, 1.4, 2, 1.4, '#E9EEF2'); m.ball(x, y + 8 - look, z + 2.6 + look * 0.8, 1.7, 1.8, 1.7, WHITE);
    m.box(x, y + 9 - look, z + 2 + look * 0.8, 1, 2, 2, RED); m.box(x, y + 7 - look, z + 4 + look * 0.8, 1, 1, 2, EMBER);
    [-1, 1].forEach((d) => m.box(x + d * 2 - (d > 0 ? 0 : 0), y + 8 - look, z + 3 + look * 0.8, 1, 1, 1, INK));
    foot2(p, 5).forEach((f, i) => m.box(x + (i ? 1 : -1), y + f[1], z + f[0], 1, 2, 1, EMBER));
  },
  rabbit(m, x, y, z, p, look) {
    const c = '#D9C2A8'; m.ball(x, y + 3, z - 1, 2.8, 2.8, 3.8, c); m.ball(x, y + 6 - look * 0.6, z + 3, 2.2, 2.1, 2.2, c); m.ball(x, y + 3.5, z - 5, 1.4, 1.4, 1.4, WHITE);
    [-1, 1].forEach((d) => { m.box(x + d * 1.4, y + 8 - look * 0.6, z + 1.5 - Math.min(2, y), 1, 4, 1, c); m.box(x + d * 2, y + 6 - look * 0.6, z + 4, 1, 1, 1, INK); });
    m.box(x - 1, y, z - 3 - Math.min(2, y), 3, 1, 3, '#BFA486'); m.box(x - 1, y, z + 2, 3, 1, 1, '#BFA486');
  },
  crab(m, x, y, z, p) {
    const c = '#EE6240', s = Math.floor(p * 4) % 2; m.ball(x, y + 2.6, z, 2.6, 1.8, 3.6, c);
    [-1, 1].forEach((d) => { m.box(x + 2, y + 4, z + d * 1.4, 1, 2, 1, WHITE); m.box(x + 3, y + 5, z + d * 1.4, 1, 1, 1, INK); m.ball(x + 1.5, y + 3.5 + (d > 0 ? s : 1 - s), z + d * 5, 1.4, 1.6, 1.4, c); });
    for (let i = 0; i < 3; i++) m.box(x - 1, y, z - 3 + i * 3 + (i % 2 ? s : -s), 3, 1 + (i % 2 === s ? 1 : 0), 1, '#B53D1E');
  }
};
const foot2 = (p, stride) => [foot(p, stride, 1.6), foot(p + 0.5, stride, 1.6)];
const CHASE_SPEED = 30, SNEAK_SPEED = 4, GAP = 19; // voxels per second, and the distance to the prey
const HUNT = { yaw: 1.15, wide: 1.75 };
/* Chickens waddle, rabbits hop in parabolas, crabs scuttle low. */
const preyHop = (name, p) => (name === 'rabbit' ? toss((p * 2) % 1, 0.3) * 3.2 : name === 'chicken' ? Math.abs(Math.sin(p * TAU)) : 0);
Object.keys(PREY).forEach((name) => {
  const prey = PREY[name];
  ANIM['sneak_' + name] = Object.assign({ n: 24, k: 6, speed: SNEAK_SPEED }, HUNT, { f(m, s, t, w) {
    const L = gait(t / 24, strideFor(SNEAK_SPEED, 24), 1.5), z = FORM[s].rz + GAP - SNEAK_SPEED * t / FPS;
    dragon(m, s, { t, sq: 2, hz: 2, hy: -1, leg: L, arm: [[1.5, -0.5, 4 - L[0][0] * 0.4], [1.5, -0.5, 4 - L[1][0] * 0.4]], eye: 'open', mouth: 'flat', wag: whip(w * 2, 0.5), fold: 1 });
    prey(m, 0, 0, z, 0, name === 'crab' ? 0 : t % 8 < 4 ? 3 : 0);
    if (t > 19) { m.box(0, 13, z, 1, 3, 1, '#FFD23F'); m.box(0, 11, z, 1, 1, 1, '#FFD23F'); }
  } });
  ANIM['chase_' + name] = Object.assign({ n: 12, k: 3, speed: CHASE_SPEED }, HUNT, { f(m, s, t, w) {
    const p = (t % 6) / 6, L = gait(p, strideFor(CHASE_SPEED, 6), 3), q = w * 2;
    dragon(m, s, { t, by: Math.abs(Math.sin(q)) * 1.8, leg: L, arm: [[1.5, 1.5, 5], [1.5, 1.5, 5]], hz: 2, eye: 'open', mouth: 'open', wag: whip(q, 0.35), flap: Math.sin(q) * 0.4 });
    prey(m, 0, preyHop(name, t / 6), FORM[s].rz + GAP - 3 + Math.sin(w) * 1.5, t / 3, 0);
    for (let i = 0; i < 3; i++) { const u = ((t + i * 4) % 12) / 12; m.ball(i - 1, 1 + u * 2, -7 - u * 11, 1.8 * (1 - u) + 0.4, 1.4 * (1 - u) + 0.4, 1.8 * (1 - u) + 0.4, '#E9EEF2'); }
  } });
  /* Pounce: crouch, fly in a parabola, land where the prey was. The window covers the distance. */
  const leap = (m, s, t) => {
    const T = 6, u = Math.min(1, Math.max(0, (t - 3) / T)), fly = u > 0 && u < 1;
    return dragon(m, s, { t, sq: t < 3 ? 3 : t === 9 ? 3 : t < 12 ? 1 : 0, by: toss(u, T / FPS) * 0.55, hz: fly ? 2 : 0, arm: fly ? [[2, 3, 6], [2, 3, 6]] : [[1, -1.5, 5], [1, -1.5, 5]], leg: fly ? [[-3, 1], [-3, 1]] : [[0, 0], [0, 0]], eye: t < 10 ? 'open' : t < 13 ? 'closed' : 'happy', mouth: fly ? 'open' : 'smile', flap: fly ? 1 : 0, wag: whip(t * 0.8, 0.5) });
  };
  ANIM['catch_' + name] = Object.assign({ n: 30, k: 22 }, HUNT, { wide: 1.75, speed: Array.from({ length: 30 }, (_, t) => (t >= 3 && t < 9 ? 22 : 0)), f(m, s, t) {
    const a = leap(m, s, t), start = FORM[s].rz + GAP - 3, z = start - Math.max(0, Math.min(6, t - 3)) * 2.2;
    if (t < 9) { prey(m, 0, 0, z, t < 4 ? 0 : t / 3, 0); return; }
    /* Caught, so now they're friends: the prey hops onto Than's head. */
    const u = Math.min(1, (t - 12) / 5), top = a.top + (s > 1 ? 2 : 0);
    if (t < 12) prey(m, 0, 0, a.rz + 5, 0, 0);
    else prey(m, 0, top * u + toss(u, 0.5) * 0.6, a.rz + 5 + (a.z - 1 - a.rz - 5) * u, 0, 0);
    if (t > 18) m.art('heart', -2, a.y + (t - 18) * 0.5, a.z - 14, 2);
  } });
  ANIM['miss_' + name] = Object.assign({ n: 32, k: 14 }, HUNT, { speed: Array.from({ length: 32 }, (_, t) => (t >= 3 && t < 9 ? 22 : t < 12 && t >= 9 ? 9 - (t - 9) * 3 : 0)), f(m, s, t, w) {
    const start = FORM[s].rz + GAP - 3, away = start + Math.max(0, t - 3) * 1.6;
    if (t < 9) leap(m, s, t);
    else if (t < 20) { /* belly flop, sliding on with leftover momentum */
      const a = dragon(m, s, { t, lie: 1, eye: 'squeeze', mouth: 'flat', wag: whip(t, 0.2), breath: 0 });
      if (t < 15) [-1, 1].forEach((d) => m.ball(d * (a.rx + t - 8), 1.5, 6, 2.4 - (t - 9) * 0.3, 1.8 - (t - 9) * 0.2, 2, '#E9EEF2'));
      else stars(m, a, t * 0.6, 7);
    } else dragon(m, s, Object.assign({ t, eye: t < 26 ? 'dizzy' : 'tired', mouth: 'flat', tilt: t < 26 ? Math.sin(t) * 0.1 : 0, wag: 0.1 }, SIT));
    if (away < 46) prey(m, 0, preyHop(name, t / 6), away, t / 3, 0);
  } });
});

/* More idle tricks */
Object.assign(ANIM, {
  jumprope: { n: 8, k: 2, f(m, s, t, w) {
    /* the rope passes under the feet right at the top of the jump */
    const u = t / 8, a = dragon(m, s, { t, by: toss((u + 0.5) % 1, 0.8) * 0.3, sq: t === 4 ? 1 : 0, eye: 'happy', mouth: 'open', arm: [[4, -1.5, 1], [4, -1.5, 1]], wag: whip(w, 0.4) }), g = w + Math.PI, X = a.hands[1][0] + 1, Y = a.bc - 2, H = a.top + 4 - Y;
    for (let i = 0; i <= 26; i++) { const q = i / 26, arc = Math.sin(q * Math.PI); m.box(-X + 2 * X * q, Y + Math.cos(g + Math.PI) * -arc * (Math.cos(g + Math.PI) > 0 ? Y : H), 2 + Math.sin(g) * arc * 9, 1, 1, 1, RED); }
  } },
  hulahoop: { n: 12, k: 2, f(m, s, t, w) {
    const a = dragon(m, s, { t, hx: R(-Math.sin(w)), eye: 'happy', mouth: 'smile', arm: [[3, 5, 1], [3, 5, 1]], wag: whip(w, 0.6) }), r = a.rx + 4;
    for (let i = 0; i < 60; i++) { const g = i * TAU / 60; m.box(Math.sin(w) * 2 + Math.cos(g) * r, a.bc - 1 + Math.cos(g - w) * 1.4, Math.cos(w) * 2 + Math.sin(g) * r, 1, 1, 1, Math.floor((i / 60 + t / 12) * 6) % 2 ? '#F58FB8' : '#FFD23F'); }
  } },
  yoyo: { n: 16, k: 5, f(m, s, t, w) {
    /* drops faster and faster, hits the end, then climbs back slowing down */
    const u = t / 16, a = dragon(m, s, { t, eye: 'open', mouth: 'smile', hy: t > 5 && t < 11 ? -1 : 0, arm: [[1.2, -2.6, 3], [3, 2 + (t < 3 || t > 13 ? 1 : 0), 4]], wag: whip(w * 2, 0.4) }), h = a.hands[1], far = h[1] - 2.5, d = (1 - (2 * u - 1) ** 2) * far;
    for (let y = 0; y < d; y++) m.box(h[0] + 1, h[1] - y, h[2] + 1, 1, 1, 1, WHITE);
    m.ball(h[0] + 1, h[1] - d, h[2] + 1, 2.4, 2.4, 1.2, t % 2 ? '#2C8FD0' : '#8C7BD0'); m.box(h[0] + 1, h[1] - d, h[2] + 2, 1, 1, 1, '#FFD23F');
  } },
  guitar: { n: 16, k: 2, f(m, s, t, w) {
    const q = t % 4 < 2 ? 1 : -1, a = dragon(m, s, Object.assign({ t, eye: 'closed', mouth: 'smile', tilt: Math.sin(w) * 0.1, arm: [[-1.5, -2 + q, 6], [3, 1, 5]], wag: whip(w * 2, 0.5) }, SIT)), y = a.bc - 2, z = a.rz + 4;
    m.ball(-2, y, z, 4, 3.4, 1.4, '#C98A4B'); m.ball(2, y + 1, z, 2.8, 2.6, 1.4, '#C98A4B'); m.ball(-1, y, z + 1, 1.3, 1.3, 1, INK);
    m.limb([4, y + 2, z + 0.5], [a.rx + 6, y + 6, z + 0.5], 0.7, '#8A5526'); m.box(a.rx + 5, y + 6, z, 3, 2, 2, INK); note(m, a, t, 16);
  } },
  painting: { n: 32, k: 24, yaw: -0.7, f(m, s, t, w) {
    const done = t > 25, a = dragon(m, s, { t, eye: done ? 'happy' : 'open', mouth: done ? 'open' : 'flat', arm: [[-1, done ? 4 : 2 + Math.sin(t * 1.3) * 2, 7], [1.2, -2.6, 3]], wag: whip(w * 2, 0.5) }), z = R(a.rz + 11), h = a.hands[0];
    m.box(-7, 0, z + 1, 1, 14, 1, '#8A5526'); m.box(5, 0, z + 1, 1, 14, 1, '#8A5526'); m.box(-8, 5, z, 15, 10, 1, WHITE);
    m.box(h[0], h[1], h[2] + 1, 1, 1, 3, '#B8651B'); m.box(h[0], h[1], h[2] + 4, 1, 1, 1, RED);
    /* the picture is painted on both sides so the viewer can see it */
    [z - 1, z + 2].forEach((Z) => { if (t > 5) m.box(-7, 6, Z, 13, 3, 1, '#3FAE5A'); if (t > 12) m.ball(3, 12, Z, 1.6, 1.6, 0.6, '#FFD23F'); if (t > 19) m.box(-5, 9, Z, 4, 3, 1, RED); if (t > 23) { m.box(-4, 12, Z, 2, 1, 1, RED); } });
  } },
  fishing: { n: 40, k: 12, yaw: 0.9, f(m, s, t, w) {
    const bite = t > 20 && t < 28, up = t >= 28, a = dragon(m, s, Object.assign({ t, eye: up ? 'happy' : bite ? 'wide' : 'open', mouth: up ? 'open' : 'flat', hy: bite ? -1 : 0, arm: [[0, up ? 3 : 0, 6], [0, up ? 3 : 0, 6]], wag: whip(w * 2, 0.4) }, SIT)), h = [0, a.hands[0][1], a.hands[0][2]];
    const tip = [0, h[1] + (up ? 12 : bite ? 6 + t % 2 : 9), h[2] + (up ? 8 : 12)]; m.limb(h, tip, 0.6, '#B8651B');
    const u = up ? Math.min(1, (t - 28) / 4) : 0, low = 2 + u * (tip[1] - 9), sway = up ? Math.sin((t - 28) * 0.9) * 2 * Math.exp(-(t - 28) * 0.12) : 0;
    for (let y = low; y < tip[1]; y++) m.box(sway * (tip[1] - y) / tip[1], y, tip[2], 1, 1, 1, WHITE);
    if (!up) { m.ball(0, 0, tip[2], 5, 0.9, 5, SKY); m.box(0, 1 - (bite && t % 2 ? 1 : 0), tip[2], 2, 2, 2, RED); }
    else { m.ball(sway, low - 1, tip[2], 1.2, 2.8, 1.8, '#2C8FD0'); m.box(sway, low - 5, tip[2] - 1, 1, 2, 3, '#2C8FD0'); }
  } },
  umbrella: { n: 24, k: 4, f(m, s, t, w) {
    const a = dragon(m, s, { t, eye: 'happy', mouth: 'smile', arm: [[1.2, -2.6, 3], [0, 3, 5]], wag: whip(w * 2, 0.4), hx: -1 }), h = a.hands[1], top = a.top + (s > 1 ? 9 : 6), X = h[0] - 1;
    m.box(X, h[1], h[2], 1, top - h[1], 1, '#8A5526');
    for (let i = 0; i < 4; i++) m.ball(X - 2, top + i, h[2] - 3, 11 - i * i * 0.9, 0.9, 9 - i * i * 0.8, i % 2 ? '#F58FA0' : RED);
    for (let i = 0; i < 12; i++) { const u = (i * 0.29 + t / 12) % 1, x = ((i * 7) % 12 - 6) * 3, z = (i * 5) % 9 - 1, under = Math.abs(x - X + 2) < 11, y = (top + 12) * (1 - u); if (!under || y > top + 4) m.box(x, y, z, 1, 2, 1, SKY); }
  } },
  kite: { n: 32, k: 6, yaw: 0.5, wide: 1.5, f(m, s, t, w) {
    const a = dragon(m, s, { t, eye: 'open', mouth: 'open', hy: 1, turn: 0.45 + Math.sin(w) * 0.12, arm: [[1.2, -2.6, 3], [1, 4, 4]], wag: whip(w * 2, 0.4), leg: [[-1, 0], [1, 0]] }), h = a.hands[1], K = [h[0] + 9 + Math.sin(w) * 2, a.top + 7 + Math.sin(w * 2) * 1.5, h[2] + 6];
    for (let i = 0; i <= 20; i++) { const q = i / 20; m.box(h[0] + (K[0] - h[0]) * q, h[1] + (K[1] - h[1]) * q - Math.sin(q * Math.PI) * 2.5, h[2] + (K[2] - h[2]) * q, 1, 1, 1, WHITE); }
    for (let y = -4; y <= 4; y++) { const r = 3 - Math.abs(y) * 0.7; m.box(K[0] - r, K[1] + y, K[2], Math.max(1, R(r * 2 + 1)), 1, 1, (y > 0) ? RED : '#FFD23F'); }
    for (let i = 1; i < 5; i++) m.box(K[0] + Math.sin(w * 2 - i) * 1.4, K[1] - 4 - i * 1.6, K[2], 2, 1, 1, i % 2 ? '#2C8FD0' : RED);
  } },
  paperplane: { n: 32, k: 14, yaw: 0.9, wide: 1.4, f(m, s, t, w) {
    /* throw, one loop through the air, back to the hand */
    const thrown = t > 5, u = thrown ? Math.min(1, (t - 5) / 22) : 0, a = dragon(m, s, { t, eye: 'open', mouth: thrown && t < 24 ? 'open' : 'smile', hy: thrown && t < 24 ? 1 : 0, turn: Math.sin(u * TAU) * -0.5, arm: [[1.2, -2.6, 3], t < 4 ? [1, 3, -2] : [1, 3, 5]], wag: whip(w * 2, 0.5) }), h = a.hands[1], g = u * TAU;
    const x = h[0] + Math.sin(g) * -9, y = h[1] + 2 + Math.sin(u * Math.PI) * 7, z = h[2] + (1 - Math.cos(g)) * 6, back = Math.cos(g) > 0 ? 1 : -1;
    for (let i = 0; i < 5; i++) { const W = Math.ceil((5 - i) * 0.8); m.box(x - W, y, z + (i - 2) * back, W * 2 + 1, 1, 1, WHITE); m.box(x, y - 1, z + (i - 2) * back, 1, 1, 1, '#A9B3C6'); }
  } },
  icecream: { n: 32, k: 5, f(m, s, t, w) {
    const lick = t % 8 < 3 && t < 24, sad = t > 25, a = dragon(m, s, { t, eye: sad ? 'wide' : 'happy', mouth: lick ? 'open' : sad ? 'flat' : 'smile', hy: lick ? -1 : 0, arm: [[1.2, -2.6, 3], [-2.5, 1, 7]], wag: sad ? 0 : whip(w * 2, 0.6) }), h = a.hands[1];
    for (let i = 0; i < 4; i++) m.box(h[0] - Math.floor(i / 2), h[1] - 1 + i, h[2] + 1, 1 + Math.floor(i / 2) * 2, 1, 2, '#D9A25E');
    const r = 2.8 - Math.floor(t / 8) * 0.35, fall = sad ? GRAVITY / 2 * ((t - 25) / FPS) ** 2 * 0.6 : 0, Y = Math.max(r, h[1] + 4 - fall); m.ball(h[0] + (sad ? 2 : 0), Y, h[2] + 2, r, Y <= r ? r * 0.7 : r, r, '#F58FB8');
  } }
});

/* For Claude Code: working, done, needs the user, out of usage */
const signAt = (a) => { return [a.x - 5, a.top + (a.y > 18 ? 4 : 3)]; };
Object.assign(ANIM, {
  claudeworking: { n: 24, k: 4, f(m, s, t, w) {
    const q = t % 6 < 3, a = dragon(m, s, { t, eye: t === 20 || t === 21 ? 'closed' : 'open', mouth: 'smile', hy: q ? 0 : -1, arm: [[1, -2.4, 4], q ? [2, 4, 5] : [0.5, -1, 7]], wag: Math.sin(w * 2) * 0.5 }), h = a.hands[1];
    m.box(h[0], h[1], h[2] + 1, 1, 6, 1, '#B8651B'); m.box(h[0] - 1, h[1] + 5, h[2], 3, 2, 5, '#8C98B8');
    const y = R(a.bc - a.ry * 0.7), z = R(a.rz + 7); m.box(-2, 0, z, 8, y + 1, 4, '#3A4569'); m.box(-3, y + 1, z - 1, 10, 1, 6, '#8C98B8');
    if (!q) for (let i = 0; i < 4; i++) m.box(2 + (i - 1.5) * 3, y + 3 + (t % 3) + i % 2, z + 2, 1, 1, 1, i % 2 ? '#FFD23F' : '#F9A02B');
    for (let i = 0; i < 3; i++) m.box(a.x - 5 + i * 4, a.top + (a.y > 18 ? 9 : 6) + (Math.floor(t / 4) % 3 === i ? 1 : 0), a.z, 2, 2, 2, WHITE);
  } },
  claudedone: { n: 20, k: 6, f(m, s, t, w) {
    const a = dragon(m, s, { t, by: toss((t % 10) / 10, 1) * 0.2, sq: t % 10 === 0 ? 1 : 0, eye: 'happy', mouth: 'open', flap: Math.sin(w * 4) * 0.5, arm: [[2.5, 5, 3], [2.5, 5, 3]], wag: Math.sin(w * 4) }), [x, y] = signAt(a);
    m.box(x, y, a.z, 11, 9, 1, WHITE);
    [[2, 4], [3, 3], [4, 2], [5, 3], [6, 4], [7, 5], [8, 6]].forEach(([i, k]) => m.box(x + i, y + k, a.z + 1, 1, 2, 1, '#3FAE5A'));
    for (let i = 0; i < 5; i++) if ((t + i * 2) % 5 < 2) m.box((i - 2) * (a.rx * 0.9) + (i % 2), a.y + 4 - i % 3 * 4, 6, 1, 1, 1, '#FFD23F');
  } },
  claudewaiting: { n: 20, k: 4, f(m, s, t, w) {
    const q = Math.sin(w * 2), a = dragon(m, s, { t, eye: 'wide', mouth: t % 10 < 5 ? 'open' : 'flat', by: t % 10 < 3 ? 1 : 0, arm: [[5 + q * 2, 6 - Math.abs(q), 3], [1.2, -2.6, 3]], wag: q * 0.6 }), [x, y] = signAt(a), b = t % 10 < 5 ? 1 : 0;
    m.box(x, y + b, a.z, 11, 9, 1, '#FFD23F'); m.box(x + 4, y + b - 1, a.z, 3, 1, 1, '#FFD23F');
    m.box(x + 5, y + b + 4, a.z + 1, 2, 4, 1, INK); m.box(x + 5, y + b + 1, a.z + 1, 2, 2, 1, INK);
  } },
  claudelimit: { n: 24, k: 5, f(m, s, t, w) {
    const a = dragon(m, s, Object.assign({ t, eye: 'tired', mouth: 'flat', drop: 0.5, tilt: Math.sin(w) * 0.06, hy: Math.sin(w) > 0 ? 0 : -1, fold: 1 }, SIT)), x = R(-a.rx - 9), z = 6, u = t / 24, top = Math.ceil(4 * (1 - u)), low = 4 - top;
    m.box(x - 1, 0, z - 1, 8, 1, 6, '#B8651B'); m.box(x - 1, 13, z - 1, 8, 1, 6, '#B8651B');
    [[0, 6, 1], [1, 4, 5], [2, 2, 6], [1, 4, 8], [0, 6, 9]].forEach(([i, W, y], k) => m.box(x + i, y, z, W, k === 0 || k === 4 ? 4 : k === 1 || k === 3 ? 1 : 2, 3, '#E4F4FB'));
    if (top) m.box(x + 1, 9, z + 1, 4, top, 3, '#F2A33C'); if (low) m.box(x + 1, 1, z + 1, 4, low, 3, '#F2A33C'); if (t % 2) m.box(x + 2, 5, z + 1, 1, 3, 3, '#F2A33C');
  } }
});


Object.assign(ANIM, {
  juggling: { n: 12, k: 2, f(m, s, t, w) {
    const T = 0.8, a = dragon(m, s, { t, eye: 'open', mouth: 'open', hy: 1, arm: [[2.5, -1 + (t % 4 < 2 ? 1 : 0), 4], [2.5, -1 + (t % 4 < 2 ? 0 : 1), 4]], wag: whip(w, 0.4) }), [L, Q] = a.hands;
    [RED, '#FFD23F', '#2C8FD0'].forEach((c, i) => { const p = (t / 12 + i / 3) % 1, right = p < 0.5, u = (p % 0.5) * 2, A = right ? L : Q, B = right ? Q : L; m.ball(A[0] + (B[0] - A[0]) * u, A[1] + 3 + toss(u, T) * (1 + (a.top - A[1]) / 12), A[2] + 1, 1.7, 1.7, 1.7, c); });
  } },
  drums: { n: 8, k: 1, f(m, s, t, w) {
    const h = t % 4 < 2, a = dragon(m, s, Object.assign({ t, eye: 'happy', mouth: 'open', hy: t % 4 === 0 ? -1 : 0, arm: [[1, h ? 2 : -2, 6], [1, h ? -2 : 2, 6]], wag: whip(w, 0.5) }, SIT)), z = R(a.rz + 9);
    [-4, 4].forEach((x, i) => { m.ball(x, 2.5, z, 3.6, 3, 3.6, RED); m.box(x - 3, 5, z - 3, 7, 1, 7, WHITE); const H = a.hands[i]; m.limb(H, [x, (i ? !h : h) ? 9 : 6.5, z], 0.6, '#C98A4B'); });
    if (t % 4 === 0) m.box(-9, 8, z, 2, 1, 1, '#FFD23F'); if (t % 4 === 2) m.box(8, 8, z, 2, 1, 1, '#FFD23F');
  } },
  cooking: { n: 16, k: 6, f(m, s, t, w) {
    /* flip the pan: the egg goes up, turns over once and lands back in the pan */
    const T = 0.9, u = t > 3 && t < 13 ? (t - 3) / 9 : 0, up = t === 3 || t === 4, a = dragon(m, s, { t, eye: u ? 'open' : 'happy', mouth: u ? 'open' : 'smile', hy: u ? 1 : 0, arm: [[1.2, -2.6, 3], [-1, up ? 1 : -1, 6]], wag: whip(w * 2, 0.4) }), h = a.hands[1], x = -1, y = h[1], z = h[2] + 5;
    m.limb(h, [x, y, z - 2], 0.6, INK); m.ball(x, y, z, 4, 0.9, 3.6, '#3A4569');
    const Y = y + 1.4 + toss(u, T) * 0.8, flat = Math.abs(Math.cos(u * TAU)); m.ball(x, Y, z, 2.8, 0.7 + (1 - flat) * 1.6, 2.4, WHITE); m.ball(x, Y + 0.8, z, 1.2, 0.8, 1.2, '#FFD23F');
    m.ball(x, 0.6, z, 2, 1.6 + t % 2, 2, '#F9A02B');
  } },
  sweeping: { n: 16, k: 3, f(m, s, t, w) {
    const q = Math.sin(w), a = dragon(m, s, { t, turn: q * 0.4, eye: t % 16 > 13 ? 'closed' : 'open', mouth: 'smile', arm: [[-1 - q, 0, 6], [0 + q, -1, 6]], wag: whip(w, 0.6, 2) }), x = q * 6, z = a.rz + 6;
    m.limb([x * 0.2, a.y - 4, z - 1], [x, 3, z], 0.6, '#B8651B'); m.box(x - 2, 0, z - 1, 5, 3, 3, '#D9A25E');
    for (let i = 0; i < 3; i++) { const u = ((t + i * 5) % 16) / 16; m.box(8 + u * 5, toss(u, 0.5) * 0.7, z - i, 1, 1, 1, '#A9A39A'); }
  } },
  stargazing: { n: 32, k: 10, yaw: 0.7, f(m, s, t, w) {
    const a = dragon(m, s, Object.assign({ t, eye: 'open', mouth: t > 18 ? 'open' : 'smile', hy: 0, arm: [[0, 0, 5], [0, 0, 5]], wag: whip(w * 2, 0.4) }, SIT)), z = a.nose + 1, y = a.y;
    m.limb([0, y - 1, z], [0, y + 6, z + 8], 1.4, '#6A58B8'); m.ball(0, y + 7, z + 9, 2, 2, 2, '#FFD23F'); m.limb([0, y, z + 3], [-4, 0, z + 1], 0.6, INK); m.limb([0, y, z + 3], [4, 0, z + 5], 0.6, INK);
    [[-9, 6], [8, 9], [-3, 12]].forEach(([x, k], i) => { if ((t + i * 5) % 16 < 12) m.art('star', x, a.top + k - 6, -4); });
    if (t > 17 && t < 24) { const u = (t - 17) / 7; m.limb([14 - u * 26, a.top + 9 - u * 7, -5], [17 - u * 26, a.top + 10 - u * 7, -5], 0.6, WHITE); }
  } },
  cupcake: { n: 32, k: 4, f(m, s, t, w) {
    const blow = t > 13 && t < 19, out = t >= 17, a = dragon(m, s, Object.assign({ t, eye: blow ? 'closed' : out ? 'happy' : 'open', mouth: blow || out ? 'open' : 'smile', hz: t > 8 && t < 14 ? -1 : blow ? 2 : 0, blush: 1, arm: [[-1.5, -1, 6], [-1.5, -1, 6]], wag: whip(w * 2, 0.7) }, SIT)), y = Math.max(0, R(a.bc - 4)), z = R(a.rz + 8);
    m.box(-2, y, z - 2, 5, 3, 5, '#D9A25E'); m.ball(0, y + 4, z, 3.4, 2, 3.2, '#F58FB8'); m.box(0, y + 6, z, 1, 3, 1, WHITE); if (!out) m.box(0, y + 9, z, 1, 1 + t % 2, 1, '#F9A02B'); else if (t < 26) m.box(t % 2, y + 9 + (t - 17) * 0.6, z, 1, 1, 1, '#E9EEF2');
  } },
  noodles: { n: 16, k: 3, f(m, s, t, w) {
    const up = t % 8 < 4, a = dragon(m, s, Object.assign({ t, eye: up ? 'closed' : 'happy', mouth: up ? 'open' : 'smile', blush: 1, hy: -1, arm: [[-1, -2.5, 6], [-1.5, up ? 1.5 : -0.5, 6]], wag: whip(w * 2, 0.6) }, SIT)), y = Math.max(0, R(a.bc - 5)), z = R(a.rz + 7), h = a.hands[1];
    m.ball(0, y + 2, z, 5, 2.6, 4, RED); m.ball(0, y + 4, z, 4.4, 0.8, 3.4, '#FFE9A8');
    const top = up ? a.y - 4 : y + 6; [-1, 0, 1].forEach((x) => { for (let Y = y + 4; Y < top; Y++) m.box(x + (Y % 3 === 0 ? 1 : 0), Y, z, 1, 1, 1, '#FFE9A8'); });
    m.limb(h, [1, top, z + 1], 0.5, '#8A5526'); const u = (t % 16) / 16; m.box(-4, y + 6 + u * 8, z - 1, 1, 2, 1, WHITE);
  } },
  balloon: { n: 32, k: 6, f(m, s, t, w) {
    /* the balloon sways a beat behind the hand because the string is slack */
    const q = Math.sin(w), a = dragon(m, s, { t, turn: 0.3 + q * 0.2, eye: 'open', mouth: 'smile', hy: 1, arm: [[1.2, -2.6, 3], [2 + q, 3, 3]], wag: whip(w * 2, 0.5) }), h = a.hands[1], X = h[0] + 2 + Math.sin(w - 0.9) * 3, Y = h[1] + 13 + Math.cos(w * 2) * 0.6;
    for (let y = h[1]; y < Y - 3; y++) { const u = (y - h[1]) / (Y - h[1]); m.box(h[0] + (X - h[0]) * u * u, y, h[2], 1, 1, 1, WHITE); }
    m.ball(X, Y, h[2], 3.8, 4.4, 3.8, RED); m.paint(X - 2, Y + 1, 1, 2, WHITE); m.box(X, Y - 5, h[2], 1, 1, 1, RED);
  } },
  snowman: { n: 40, k: 30, f(m, s, t, w) {
    const st = Math.min(3, Math.floor(t / 8)), pat = t % 4 < 2, done = t > 26, a = dragon(m, s, { t, eye: done ? 'happy' : 'open', mouth: done ? 'open' : 'smile', arm: [done ? [3, 5, 3] : [4, pat ? 1 : -1, 4], done ? [3, 5, 3] : [1.2, -2.6, 3]], wag: whip(w * 3, 0.5) }), x = -a.rx - 9, z = 4;
    m.ball(x, 3, z, 4, 3.4, 3.8, WHITE); if (st > 0) m.ball(x, 8, z, 3, 2.8, 2.9, WHITE);
    if (st > 1) { m.ball(x, 12, z, 2.4, 2.2, 2.3, WHITE); m.paint(x - 1, 12, 1, 1, INK); m.paint(x + 1, 12, 1, 1, INK); m.box(x, 11, z + 2, 1, 1, 2, EMBER); } if (st > 2) m.box(x - 2, 14, z - 2, 5, 1, 5, INK), m.box(x - 1, 15, z - 1, 3, 2, 3, INK);
    for (let i = 0; i < 9; i++) { const u = (i * 0.37 + t / 40) % 1; m.box(((i * 11) % 34) - 17 + Math.sin(u * 9 + i) * 1.5, 30 * (1 - u), (i * 5) % 12 - 5, 1, 1, 1, WHITE); }
  } },
  punchingbag: { n: 16, k: 5, yaw: 0.9, wide: 1.4, f(m, s, t, w) {
    /* the bag is a pendulum: a punch throws it out, then it dies down */
    const hit = t % 8, j = hit < 2, side = t < 8, sw = Math.sin(hit / 8 * TAU) * Math.exp(-hit * 0.22) * 0.55, a = dragon(m, s, { t, eye: j ? 'squeeze' : 'open', mouth: j ? 'open' : 'flat', hz: j ? 1.5 : 0, by: hit === 4 ? 1 : 0, arm: [[0, 1, j && side ? 9 : 3], [0, 1, j && !side ? 9 : 3]], leg: [[2, 0], [-2, 0]], wag: whip(w * 2, 0.4) }), top = 27, Z = a.rz + 15;
    m.box(-1, top, Z - 8, 3, 1, 9, '#8A5526'); m.box(0, 0, Z + 9, 2, top + 1, 2, '#8A5526'); m.box(0, top, Z, 2, 1, 10, '#8A5526');
    for (let y = 0; y < 20; y++) { const q = Math.sin(sw) * y, Y = top - Math.cos(sw) * y; if (y < 6) m.box(0, Y, Z + q, 1, 1, 1, '#A9B3C6'); else m.ball(0, Y, Z + q, 3, 0.8, 3, y % 5 === 0 ? '#B53D1E' : RED); }
  } },
  soapbubbles: { n: 32, k: 12, yaw: -0.5, wide: 1.4, f(m, s, t, w) {
    const b = t % 16 < 9, a = dragon(m, s, { t, eye: b ? 'closed' : 'happy', mouth: b ? 'open' : 'smile', arm: [[-1.5, 2, 7], [1.2, -2.6, 3]], wag: whip(w * 2, 0.5) }), h = a.hands[0];
    m.limb([h[0], h[1], h[2] + 1], [h[0] + 1, a.y - 3, a.nose + 2], 0.5, RED);
    /* bubbles are light, so drag slows them and then they float up */
    for (let i = 0; i < 6; i++) { const u = ((t + i * 5.33) % 32) / 32, d = 1 - Math.exp(-u * 3), r = 1.2 + (i % 3) * 0.7; if (u < 0.92) m.ball(Math.sin(i * 2 + u * 6) * 3, a.y - 3 + u * u * 16 + (i % 2) * 2, a.nose + 4 + d * 13, r, r, r, i % 2 ? '#BFE6F5' : '#E4D9F7'); }
  } },
  basketball: { n: 8, k: 2, f(m, s, t, w) {
    const u = t / 8, a = dragon(m, s, { t, sq: 1, eye: 'open', mouth: 'smile', arm: [[1.5, 0, 3], [4, t < 2 || t > 6 ? 0.5 : -1, 3]], leg: [[1, 0], [-1, 0]], wag: whip(w, 0.4) }), h = a.hands[1], H = h[1] - 4;
    /* speeds up on the way down, slows down on the bounce */
    const y = 2.6 + H * (1 - (u < 0.5 ? 2 * u : 2 - 2 * u) ** 2), k = t === 4 ? 0.7 : 0;
    m.ball(h[0] + 1, Math.max(2.6 - k, y - k), h[2] + 1, 2.8 + k * 0.6, 2.8 - k, 2.8, '#E8792B'); m.tint((X, Y, Z, q) => q === '#E8792B' && X === R(h[0] + 1), INK);
  } },
  skateboard: { n: 24, k: 14, yaw: 0.95, speed: 16, f(m, s, t, w) {
    /* ollie: crouch, pop, the board follows, land */
    const T = 0.8, u = t > 9 && t < 18 ? (t - 9) / 8 : 0, y = u && u <= 1 ? toss(u, T) * 0.75 : 0, crouch = t > 6 && t < 10 || t === 18 || t === 17, a = dragon(m, s, { t, by: 3 + y, sq: crouch ? 2 : 0, eye: y ? 'happy' : 'open', mouth: y ? 'open' : 'smile', arm: [[3, y ? 4 : 1, 0], [3, y ? 4 : 1, 0]], leg: [[2, 0], [-2, 0]], wag: whip(w * 2, 0.5) }), p = y ? Math.sin(u * Math.PI) * 0.25 * Math.cos(u * Math.PI) : 0;
    for (let z = -8; z <= 8; z++) m.box(-2, 2 + y + z * p + (Math.abs(z) > 6 ? 1 : 0), z, 5, 1, 1, '#8C7BD0'); [-5, 5].forEach((z) => [-2, 2].forEach((x) => m.box(x, y + z * p, z, 1, 2, 2, '#FFD23F')));
    if (!y) for (let i = 0; i < 3; i++) m.box(-4 + i * 4, 6 + i * 5, -13 - ((t * 2 + i * 5) % 8), 1, 1, 5, WHITE);
  } },
  sandcastle: { n: 40, k: 34, f(m, s, t, w) {
    const st = Math.floor(t / 9), dig = t % 6 < 3 && t < 34, a = dragon(m, s, Object.assign({ t, eye: t > 33 ? 'happy' : 'open', mouth: t > 33 ? 'open' : 'smile', arm: [t > 33 ? [3, 5, 2] : [3, dig ? -3 : 0, 6], t > 33 ? [3, 5, 2] : [1.2, -2.6, 3]], wag: whip(w * 3, 0.5) }, SIT)), x = -a.rx - 8, z = 7, c = '#E8C78A', d = '#CFA865';
    m.box(x - 5, 0, z - 4, 11, 1, 9, c); if (st > 0) m.box(x - 3, 1, z - 2, 7, 3, 5, c), m.paint(x, 1, 1, 2, d); if (st > 1) [-4, 3].forEach((q) => m.box(x + q, 1, z - 1, 2, 6, 2, d)); if (st > 2) { m.box(x - 1, 4, z - 1, 3, 4, 3, c); m.box(x, 8, z, 1, 4, 1, WHITE); m.box(x + 1, 10, z, 2 + t % 2, 2, 1, RED); }
    if (t < 34) { const h = a.hands[0]; m.box(h[0] - 1, h[1] - 3, h[2] + 1, 3, 3, 1, '#2C8FD0'); m.box(h[0], h[1], h[2] + 1, 1, 3, 1, '#2C8FD0'); }
  } }
});

const GROUND = 17; // from the bottom of the frame up to the ground
const LIGHT = [-0.35, 0.78, 0.52];
const PITCH = 0.34, UNIT = 2.9, BASE = 0.76, GAIN = 0.36, LIGHT_STEPS = 4;
const DIRS = [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]];
const rgb = (h) => [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)];

function raster(model, W, H, yaw, flat, make) {
  const S = UNIT, img = make(W, H), px = img.data, zb = new Float32Array(W * H).fill(-1e9);
  const pitch = flat ? 0 : PITCH, cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch), N = 4;
  const proj = (x, y, z) => { const a = x * cy + z * sy, b = -x * sy + z * cy; return [a, y * cp - b * sp, b * cp + y * sp]; };
  const faces = DIRS.map((d) => {
    const n = proj(d[0], d[1], d[2]);
    if (n[2] <= 0.01) return null;
    const l = Math.max(0, n[0] * LIGHT[0] + n[1] * LIGHT[1] + n[2] * LIGHT[2]), pts = [];
    for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) { const a = (i + 0.5) / N - 0.5, b = (j + 0.5) / N - 0.5; pts.push(d[0] ? proj(d[0] * 0.5, a, b) : d[1] ? proj(a, d[1] * 0.5, b) : proj(a, b, d[2] * 0.5)); }
    return { o: d[0] * 10000 + d[1] * 100 + d[2], lit: flat ? 1 : BASE + Math.round(l * LIGHT_STEPS) / LIGHT_STEPS * GAIN, pts };
  }).filter(Boolean);
  const memo = {};
  model.v.forEach((q, id) => {
    let o = null, base;
    for (const f of faces) {
      if (model.v.has(id + f.o)) continue;
      if (!o) { o = proj(q[0], q[1], q[2]); base = memo[q[3]] || (memo[q[3]] = rgb(q[3])); }
      for (const p of f.pts) {
        const X = Math.floor(W / 2 + (o[0] + p[0]) * S), Y = Math.floor(H - GROUND - (o[1] + p[1]) * S);
        if (X < 1 || Y < 1 || X >= W - 1 || Y >= H - 1) continue;
        const i = Y * W + X, z = o[2] + p[2];
        if (z <= zb[i]) continue;
        zb[i] = z; px[i * 4] = Math.min(255, base[0] * f.lit); px[i * 4 + 1] = Math.min(255, base[1] * f.lit); px[i * 4 + 2] = Math.min(255, base[2] * f.lit); px[i * 4 + 3] = 255;
      }
    }
  });
  const on = (i) => zb[i] > -1e8;
  for (let y = 1; y < H - 1; y++) for (let x = 1; x < W - 1; x++) { const i = y * W + x; if (!on(i) && (on(i - 1) || on(i + 1) || on(i - W) || on(i + W))) { px[i * 4] = 26; px[i * 4 + 1] = 36; px[i * 4 + 2] = 80; px[i * 4 + 3] = 255; } }
  if (!flat && AIR !== 'sky') shadow(model, px, W, H, S, sp);
  return img;
}
/* A soft shadow under the feet shows whether Than is standing or in the air. */
function shadow(model, px, W, H, S, sp) {
  let reach = 0, low = 99;
  const mid = W / 2 + (model.cx || 0) * S;
  model.v.forEach((q) => { low = Math.min(low, q[1]); if (q[1] < 12) reach = Math.max(reach, Math.min(11, Math.abs(q[0]))); });
  const rx = (reach + 1.5) * S * (low > 2 ? 0.7 : 1), ry = Math.max(3, rx * sp), cy = H - GROUND - S * 0.2;
  for (let y = Math.max(0, Math.floor(cy - ry)); y < Math.min(H, cy + ry); y++) for (let x = Math.max(0, Math.floor(mid - rx)); x < Math.min(W, mid + rx); x++) {
    const i = (y * W + x) * 4, r = ((x - mid) / rx) ** 2 + ((y - cy) / ry) ** 2;
    if (r < 1 && px[i + 3] === 0) { px[i] = 12; px[i + 1] = 18; px[i + 2] = 44; px[i + 3] = r < 0.6 ? 90 : 50; }
  }
}
const sizeOf = (anim, st) => { const a = ANIM[anim], D = FORM[anim === 'evolve' ? Math.min(3, st + 1) : st]; if (a.air) return { W: 2 * R(D.W * Math.max(a.wide || 1, a.mode ? 1.3 : 1.2) / 2), H: D.H + R((20 + (a.tall || 0)) * (1 + (st - 1) * 0.35)) }; return { W: 2 * Math.round(D.W * (ANIM[anim].wide || 1) / 2), H: D.H }; };
const yawOf = (anim, t) => { const y = (ANIM[anim] || ANIM.idle).yaw; return typeof y === 'function' ? y(t) : y || 0; };
/* Voxel data so the app can turn the dragon: 5 bytes each for x, y, z, colour, open faces.
 * The 6 bits follow DIRS. Voxels buried inside are dropped. */
function pack(model, palette) {
  const rows = [], offsets = DIRS.map((d) => d[0] * 10000 + d[1] * 100 + d[2]);
  model.v.forEach((q, id) => {
    const open = offsets.reduce((bits, o, i) => (model.v.has(id + o) ? bits : bits | (1 << i)), 0);
    if (!open) return;
    if (!palette.includes(q[3])) palette.push(q[3]);
    rows.push([q[0] + 64, q[1], q[2] + 64, palette.indexOf(q[3]), open]);
  });
  const count = Buffer.alloc(2);
  count.writeUInt16LE(rows.length);
  // stored by column because it compresses better
  return Buffer.concat([count, ...[0, 1, 2, 3, 4].map((c) => Buffer.from(rows.map((r) => r[c])))]);
}

/* ---- In the air, for the phone ----
 * hover: wings beat, legs dangle. cloud: for anything that sits, lies or needs a floor.
 * Hunts and walks have flying ones of their own, further down. */
const hover = (m, st, p) => {
  const n = AIR_N, beats = Math.max(1, R(n / 8)), g = TAU * beats * p.t / n, q = Math.sin(g), sway = Math.sin(g / beats);
  return pose(m, st, Object.assign({}, p, {
    by: 3 + (p.by || 0) * 0.6 - q * 0.9, sq: 0, fold: 0, flap: q * 1.05 + 0.25,
    leg: [[-1.5 + sway, -0.6 + (q > 0 ? 0 : 0.4)], [-1.5 - sway, -0.6 + (q > 0 ? 0.4 : 0)]],
    wag: typeof p.wag === 'function' ? p.wag : whip(g / beats * 2, 0.5), drop: 0.35,
  }));
};
let AIR_N = 24;
function lifted(m, by) { by = R(by); const v = new Map(); m.v.forEach((q) => { q[1] += by; v.set(key(q[0], q[1], q[2]), q); }); m.v = v; }
function cloud(m, x, y, z, rx, rz, c = WHITE, low = '#C4DCF0') {
  m.ball(x, y, z, rx, 2.4, rz, c);
  [[-0.72, 0.5, 0.3, 2.6], [0.7, 0.3, 0.35, 2.8], [-0.3, 0.4, 0.85, 2.3], [0.35, 0.1, 0.9, 2.5], [0.95, -0.3, 0, 1.9], [-1, -0.4, 0, 1.9]].forEach(([a, b, d, r]) => m.ball(x + a * rx, y + b, z + d * rz, r * 1.25, r, r, c));
  m.tint((X, Y, Z, q) => q === c && Y < y - 0.9, low);
}
/* Turn the whole model around a point: axis x tips it forwards, z rolls it. */
function spin(m, axis, angle, cy, cz = 0) {
  angle *= BLEND;
  const c = Math.cos(angle), s = Math.sin(angle), v = new Map();
  for (let u = -38; u <= 38; u++) for (let k = -38; k <= 38; k++) {
    const a = R(u * c + k * s), b = R(-u * s + k * c), y = k + cy; // where this cell came from
    if (y < 0) continue;
    for (let o = -30; o <= 30; o++) {
      const q = m.v.get(axis === 'z' ? key(a, b + cy, o) : key(o, b + cy, a + cz));
      if (q) { const X = axis === 'z' ? u : o, Z = axis === 'z' ? o : u + cz; v.set(key(X, y, Z), [X, y, Z, q[3], q[4]]); }
    }
  }
  m.v = v;
}
const CLOUD = 'sleep lowbattery claudelimit claudeworking typing marshmallow coffee gardening cooking fishing drums stargazing snowman punchingbag sandcastle painting ram swinglegs nodoff read guitar noodles cupcake crashed bedtime muted sweeping disk basketball jumprope lift'.split(' ');
const GROUND_ONLY = /^(walk|fly|held|fall|land|evolve|(sneak|chase|catch|miss)_.*)$/;
const AIRSET = {};
Object.keys(ANIM).filter((n) => !GROUND_ONLY.test(n)).forEach((name) => {
  const a = ANIM[name], on = CLOUD.includes(name);
  AIRSET['air_' + name] = Object.assign({}, a, { mode: on ? 'cloud' : 'hover', from: name, f(m, s, t, w) {
    AIR_N = a.n; a.f(m, s, t, w);
    if (!on) return;
    let l = 0, r = 0, b = 0, f = 0; m.v.forEach((q) => { if (q[1] < 2) { l = Math.min(l, q[0]); r = Math.max(r, q[0]); b = Math.min(b, q[2]); f = Math.max(f, q[2]); } });
    lifted(m, 5 * BLEND); const sink = Math.sin(w) * 0.5;
    const c = new Model(); cloud(c, (l + r) / 2, 3.4 + sink, (b + f) / 2, (r - l) / 2 + 1.5, Math.min(9, (f - b) / 2 + 1));
    c.v.forEach((q, k) => { if (!m.v.has(k)) m.v.set(k, q); });
  } });
});
const fl = pose;
const beat = (t, n) => Math.sin(TAU * t / n);
Object.assign(AIRSET, {
  takeoff: { n: 20, k: 9, yaw: 0.5, f(m, s, t) {
    const up = t > 5, u = Math.max(0, t - 5), y = Math.min(8, u * u * 0.18 + u * 0.3);
    fl(m, s, { t, sq: t > 1 && t < 6 ? 3 : 0, by: up ? y - beat(t, 4) * 0.7 : 0, flap: up ? beat(t, 4) * 1.2 + 0.2 : t > 1 ? 1.1 : 0, eye: up ? 'happy' : 'open', mouth: up ? 'open' : 'smile', leg: up ? [[-2, -1], [-2, -0.5]] : [[0, 0], [0, 0]], arm: up ? [[2, 3, 3], [2, 3, 3]] : [[2, -2, -1], [2, -2, -1]], wag: whip(t * 0.8, 0.5) });
    if (up && t < 13) [-1, 1].forEach((d) => m.ball(d * (4 + u * 1.3), 0.8, 2, 2.4 - u * 0.25, 1.6 - u * 0.15, 2, '#E9EEF2'));
  } },
  cruise: { n: 16, k: 2, yaw: 1.0, wide: 1.5, f(m, s, t, w) {
    const q = Math.sin(w * 2); fl(m, s, { t, by: 6, flap: q * 1.1 + 0.2, eye: 'open', mouth: 'smile', hy: 1, hz: 1, arm: [[0.5, 4, 5], [0.5, 4, 5]], leg: [[-1, -1.5 - Math.sin(w)], [-1, -1.5 + Math.sin(w)]], drop: 1, wag: whip(w * 2, 0.3) });
    spin(m, 'x', -0.62, 14); lifted(m, R(-q * 1.2));
    for (let i = 0; i < 4; i++) m.box(-7 + i * 5, 6 + i * 5, -16 - ((t * 2.5 + i * 5) % 14), 1, 1, 5, WHITE);
  } },
  glide: { n: 32, k: 8, yaw: 0.55, wide: 1.4, f(m, s, t, w) {
    fl(m, s, { t, by: 6, flap: 0.35 + Math.sin(w * 4) * 0.06, eye: t % 16 > 3 ? 'happy' : 'closed', mouth: 'smile', hy: 1, arm: [[4, 0, 1], [4, 0, 1]], leg: [[-1, -1], [-1, -1]], drop: 0.8, wag: whip(w * 2, 0.3) });
    spin(m, 'x', -0.38, 14); spin(m, 'z', Math.sin(w) * 0.32, 14);
  } },
  loop: { n: 24, k: 7, yaw: 1.05, wide: 1.5, f(m, s, t, w) {
    const u = ramp(t, 2, 20), a = (u * u * (3 - 2 * u)) * TAU;
    fl(m, s, { t, by: 6, flap: beat(t, 4) * 0.8 + 0.3, eye: u > 0.2 && u < 0.85 ? 'squeeze' : 'happy', mouth: 'open', arm: [[1, 4, 4], [1, 4, 4]], leg: [[-1, -1], [-1, -1]], drop: 0.6, wag: 0 });
    spin(m, 'x', -0.5 + a, 17);
    for (let i = 1; i < 9; i++) { const g = a - i * 0.3; if (g > 0 && u < 1) m.box(0, 17 - Math.cos(g) * 15, Math.sin(g) * 15, 1, 1, 1, i % 2 ? WHITE : '#BFE6F5'); }
  } },
  barrel: { n: 24, k: 5, f(m, s, t, w) {
    const u = ramp(t, 3, 14), a = u * u * (3 - 2 * u) * TAU, rolling = u > 0 && u < 1;
    fl(m, s, { t, by: 4 - (rolling ? 0 : beat(t, 8)), flap: rolling ? -0.5 : beat(t, 8) + 0.2, eye: rolling ? 'squeeze' : t > 14 && t < 19 ? 'dizzy' : 'happy', mouth: rolling || t > 18 ? 'open' : 'smile', arm: rolling ? [[-0.5, 0, 5], [-0.5, 0, 5]] : [[3, 2, 2], [3, 2, 2]], leg: [[-1, 0], [-1, 0]], wag: whip(w * 3, 0.4) });
    if (rolling) spin(m, 'z', a, 15);
  } },
  touchdown: { n: 20, k: 6, yaw: 0.5, f(m, s, t) {
    const down = t < 10, y = down ? 9 * (1 - t / 10) ** 1.4 : 0, near = t > 5;
    fl(m, s, { t, by: y, flap: down ? beat(t, near ? 2.6 : 5) * 1.1 + 0.3 : t < 14 ? 0.8 : 0, eye: down ? 'open' : 'happy', mouth: down ? 'flat' : 'smile', sq: t === 10 || t === 11 ? 3 : t === 12 ? 1 : 0, leg: down ? [[2, 0], [1, 0]] : [[0, 0], [0, 0]], arm: t < 14 ? [[3, 2, 1], [3, 2, 1]] : [], wag: whip(t * 0.6, 0.4) });
    if (t > 7 && t < 15) [-1, 1].forEach((d) => m.ball(d * (4 + (t - 7) * 1.2), 0.8, 2, 2.4 - (t - 7) * 0.25, 1.6 - (t - 7) * 0.15, 2, '#E9EEF2'));
  } },
  cloudbounce: { n: 20, k: 6, f(m, s, t, w) {
    const u = (t % 10) / 10, y = toss(u, 1) * 0.34, hit = t % 10 === 0 || t % 10 === 9, flip = t < 10;
    fl(m, s, { t, by: y, sq: hit ? 3 : 0, eye: 'happy', mouth: 'open', flap: hit ? 0 : 0.6, arm: hit ? [[2, -2, 2], [2, -2, 2]] : [[3, 5, 1], [3, 5, 1]], leg: hit ? [[0, 0], [0, 0]] : flip ? [[3, 1], [3, 1]] : [[-2, 1], [2, 1]], wag: whip(w * 2, 0.5) });
    lifted(m, 5 * BLEND); const c = new Model(); cloud(c, 0, hit ? 2.4 : 3.6, 1, hit ? 11 : 9, 6); c.v.forEach((q, k) => { if (!m.v.has(k)) m.v.set(k, q); });
  } },
  bathang: { n: 32, k: 6, f(m, s, t, w) {
    const a = fl(m, s, { t, pal: 'sleep', by: 0, fold: 1, flap: -0.9, eye: 'closed', mouth: t > 20 && t < 25 ? 'open' : 'flat', hy: Math.sin(w * 2) > 0 ? 0 : -1, arm: [[-1, -1, 4], [-1, -1, 4]], wag: whip(w, 0.3) });
    spin(m, 'z', Math.PI, 16); lifted(m, 2);
    const v = new Map(), g = Math.sin(w) * 0.1; m.v.forEach((q) => { const x = R(q[0] + (33 - q[1]) * g); v.set(key(x, q[1], q[2]), [x, q[1], q[2], q[3], q[4]]); }); m.v = v;
    m.art('zed', 9, 8 - R(t / 32 * 6), 3);
  } },
  balloons: { n: 32, k: 6, tall: 26, f(m, s, t, w) {
    const q = Math.sin(w), a = fl(m, s, { t, by: 3 + q * 1.2, fold: 1, flap: -0.5, eye: 'happy', mouth: 'smile', hx: R(q), arm: [[1, 8, 3], [1, 8, 3]], leg: [[2 * Math.sin(w * 2), -0.5], [-2 * Math.sin(w * 2), -0.5]], wag: whip(w * 2, 0.6) });
    [[-8, 17, RED], [0, 20, '#FFD23F'], [8, 17, '#2C8FD0']].forEach(([x, y, c], i) => { const h = a.hands[i < 2 ? 0 : 1], X = x + Math.sin(w - 0.8 - i * 0.4) * 1.5, Y = a.y + y; for (let k = 0; k <= 24; k++) { const u = k / 24; m.box(h[0] + (X - h[0]) * u, h[1] + (Y - 4 - h[1]) * u, h[2] - 3 * u, 1, 1, 1, WHITE); } m.ball(X, Y, h[2] - 3, 3.8, 4.5, 3.8, c); m.paint(X - 2, Y + 1, 1, 2, WHITE); });
  } },
  starcatch: { n: 40, k: 26, f(m, s, t, w) {
    const got = t > 21, g = t * 0.42, sx = Math.sin(g) * 13 * (1 - ramp(t, 14, 21)), side = Math.sign(sx);
    const a = fl(m, s, { t, by: 3 - beat(t, 8), flap: beat(t, got ? 8 : 4) + 0.2, eye: got ? 'happy' : 'wide', mouth: 'open', turn: got ? 0 : -sx * 0.05, blush: got, hx: got ? 0 : R(side), arm: got ? [[-1.5, 0.5, 6], [-1.5, 0.5, 6]] : side > 0 ? [[2, 0, 3], [3, 5, 4]] : [[3, 5, 4], [2, 0, 3]], leg: [[-1, 0], [-1, 0]], wag: whip(w * 4, 0.6) });
    const y = got ? a.bc + 1 : a.y + 3 + Math.sin(g * 2) * 4 * (1 - ramp(t, 14, 21)), z = got ? a.rz + 7 : 9, x = got ? 0 : sx;
    m.ball(x, y, z, 1.6, 1.6, 1, '#FFD23F'); [[0, 3], [0, -3], [3, 1], [-3, 1], [2, -2], [-2, -2]].forEach(([i, j]) => m.box(R(x) + i, R(y) + j, z, 1, 1, 1, '#FFD23F')); m.box(R(x) - 2, R(y) + 1, z, 5, 1, 1, '#FFD23F'); m.box(R(x), R(y) - 2, z, 1, 5, 1, '#FFD23F');
    if (got) for (let i = 0; i < 5; i++) if ((t + i * 2) % 6 < 3) m.box((i - 2) * 6, a.y + 5 - i % 3 * 5, 6, 1, 1, 1, '#FFE98A');
  } },
  raincloud: { n: 40, k: 8, tall: 12, f(m, s, t, w) {
    const fan = t > 20, off = fan ? Math.max(0, t - 24) ** 1.5 * 0.45 : 0, sun = t > 32;
    const a = fl(m, s, { t, by: 3 - beat(t, 8), flap: fan && !sun ? beat(t, 2.6) * 1.4 : beat(t, 8) * 0.7, eye: sun ? 'happy' : fan ? 'squeeze' : 'tired', mouth: sun ? 'open' : 'flat', hy: fan ? 0 : -1, turn: fan && !sun ? 0.4 : 0, arm: fan && !sun ? [[1, 1, 4], [4, 4 + beat(t, 2.6) * 2, 2]] : [[1, -2, 3], [1, -2, 3]], leg: [[-1, 0], [-1, 0]], drop: 0.5, wag: whip(w * 2, 0.3) });
    const x = off, y = a.top + 9; if (off < 20) { cloud(m, x, y, 1, 7, 4, '#8C98B8', '#5D6A8C'); }
    if (off < 6) for (let i = 0; i < 10; i++) { const u = (i * 0.31 + t / 10) % 1, X = (i * 7) % 15 - 7 + x; m.box(X, y - 3 - u * 24, 7 - i % 4, 1, 2, 1, SKY); }
  } },
  airmail: { n: 24, k: 4, yaw: 0.35, f(m, s, t, w) {
    const q = beat(t, 8), a = fl(m, s, { t, by: 4 - q, flap: q * 1.1 + 0.2, eye: 'happy', mouth: 'open', arm: [[-0.5, -1, 6], [-0.5, -1, 6]], leg: [[-2 + q * 0.5, 0], [-2 - q * 0.5, 0]], drop: 0.5, wag: whip(w * 2, 0.5) }), y = R(a.bc - 4), z = R(a.rz + 6);
    m.box(-6, y, z, 13, 8, 1, WHITE); for (let i = 0; i < 7; i++) { m.box(-6 + i, y + 7 - R(i * 0.7), z + 1, 1, 1, 1, '#A9B3C6'); m.box(6 - i, y + 7 - R(i * 0.7), z + 1, 1, 1, 1, '#A9B3C6'); }
    m.box(-1, y + 2, z + 1, 3, 2, 1, RED); m.box(0, y + 1, z + 1, 1, 1, 1, RED);
    for (let i = 0; i < 3; i++) { const u = ((t + i * 8) % 24) / 24; m.box(-10 - i * 2, 6 + i * 7, -4 - u * 14, 1, 1, 4, WHITE); }
  } },
  birdfriend: { n: 48, k: 34, tall: 8, f(m, s, t, w) {
    const sit = t > 20 && t < 42, u = ramp(t, 0, 20), g = u * TAU * 1.5, out = Math.max(0, t - 41);
    const a = fl(m, s, { t, by: 3 - beat(t, 8), flap: beat(t, 8) * 0.9 + 0.2, eye: sit ? (t % 12 < 9 ? 'happy' : 'closed') : 'open', mouth: 'smile', turn: sit ? 0 : -Math.sin(g) * 0.6 * (1 - u), arm: [[1.5, -1.5, 3], [1.5, -1.5, 3]], leg: [[-1, 0], [-1, 0]], wag: whip(w * 3, 0.5) });
    const X = sit ? 0 : Math.sin(g) * 15 * (1 - u) + out * 2, Y = a.top + 2 + (sit ? 0 : (1 - u) * 5 + out * 1.2), z = sit ? a.z : 7, f = sit ? 0 : t % 2 ? 2 : -1;
    m.ball(X, Y + 1, z, 2.4, 2, 2.4, '#2C8FD0'); m.ball(X, Y + 3, z + 1, 1.8, 1.6, 1.8, '#58B4F0'); m.box(X, Y + 2, z + 3, 1, 1, 2, EMBER); [-1, 1].forEach((d) => { m.box(X + d, Y + 3, z + 2.6, 1, 1, 1, INK); m.box(X + d * 3 - (d < 0 ? 1 : 0), Y + 1 + (f > 0 ? 1 : 0), z, f ? 3 : 1, 1, 2, '#1D6FA8'); });
    if (sit) note(m, a, t % 16, 16);
  } },
  smokering: { n: 32, k: 18, yaw: -0.85, wide: 1.5, f(m, s, t, w) {
    const puff = t > 9 && t < 15, a = fl(m, s, { t, by: 3 - beat(t, 8), flap: beat(t, 8) * 0.9 + 0.2, eye: t < 10 ? 'closed' : puff ? 'open' : 'happy', mouth: puff ? 'open' : t < 10 ? 'flat' : 'smile', hz: t < 10 ? -t * 0.2 : puff ? 2 : 0, arm: [[1, -1, 3], [1, -1, 3]], leg: [[-1, 0], [-1, 0]], wag: whip(w * 2, 0.5) });
    [10, 14].forEach((b) => { if (t < b) return; const u = (t - b) / (32 - b), r = 2 + u * 5, z = a.nose + 2 + (1 - Math.exp(-u * 2.2)) * 20; for (let i = 0; i < 40; i++) { const g = i * TAU / 40; if (u < 0.7 || i % 3) m.box(Math.cos(g) * r, 17 + Math.sin(g) * r + u * 3, z, 1, 1, u < 0.5 ? 2 : 1, u < 0.3 ? '#F2C79A' : '#E9EEF2'); } });
  } },
});

/* Prey with wings. Flies along z, facing forward (z increasing); f is the wing beat, -1..1. */
const WINGED = {
  duck(m, x, y, z, f) {
    const c = '#8A6B4A'; m.ball(x, y, z, 2.6, 2.2, 4, c); m.ball(x, y - 0.8, z + 1, 2, 1.6, 2.6, '#D9C7A6'); m.ball(x, y + 2, z + 4.6, 1.8, 1.9, 1.9, '#2F8F5B');
    m.box(x - 1, y, z + 3, 3, 1, 2, WHITE); m.box(x - 1, y + 1, z + 6, 3, 1, 3, EMBER); [-1, 1].forEach((d) => m.box(x + d * 1.6, y + 3, z + 5.4, 1, 1, 1, INK));
    for (let i = 0; i < 6; i++) [-1, 1].forEach((d) => m.box(x + d * (2 + i), y + 1 + f * i * 0.8, z - 1.5 + i * 0.1, 1, 1, 4 - (i > 3 ? 1 : 0), i > 3 ? '#4C6FB5' : c));
  },
  dragonfly(m, x, y, z, f) {
    m.ball(x, y, z + 2, 1.4, 1.4, 1.8, '#3E7FD0'); for (let i = 0; i < 8; i++) m.box(x, y + i * 0.15, z - i, 1, 1, 1, i % 2 ? '#2A5FA8' : '#5FA8F0');
    [-1, 1].forEach((d) => m.ball(x + d * 1.2, y + 0.6, z + 3.6, 1.1, 1.1, 1, RED));
    for (let i = 0; i < 6; i++) [-1, 1].forEach((d) => { m.box(x + d * (1 + i), y + 1 + f * i * 0.4, z + 1, 1, 1, 2, '#DDF3FA'); m.box(x + d * (1 + i), y + 1 - f * i * 0.4, z - 2, 1, 1, 2, '#BFE6F5'); });
  },
  bat(m, x, y, z, f) {
    const c = '#6B5490'; m.ball(x, y, z, 2.3, 2.4, 2.2, c); m.ball(x, y + 1.5, z + 2, 1.9, 1.8, 1.7, c); [-1, 1].forEach((d) => { m.box(x + d * 1.4, y + 3, z + 2, 1, 2, 1, c); m.box(x + d, y + 2, z + 4, 1, 1, 1, '#FFD23F'); });
    m.box(x, y, z + 4, 1, 1, 1, WHITE);
    for (let i = 0; i < 8; i++) [-1, 1].forEach((d) => m.box(x + d * (2 + i), y + f * i * 0.7 - (i % 3 === 2 ? 1 : 0), z, 1, 3 - (i > 5 ? 1 : 0), 1, '#4A3670'));
  },
};
/* Ducks fly straight, dragonflies dart and stop, bats tumble about. */
const course = { duck: (w) => [0, Math.sin(w) * 0.8], dragonfly: (w) => [Math.sin(w * 2) * 1.5, Math.sign(Math.sin(w * 2)) * 1.6], bat: (w) => [Math.sin(w) * 2, Math.sin(w * 2) * 3] };
const SKYHUNT = { yaw: 1.15, wide: 1.9 };
Object.keys(WINGED).forEach((name) => {
  const prey = WINGED[name], flap = (t) => Math.sin(TAU * t / (name === 'dragonfly' ? 2.5 : 4)), ahead = (s) => FORM[s].rz + GAP;
  const wing = (t, n) => beat(t, n) * 1.1 + 0.2, level = (s) => FORM[s].hy - 2;
  AIRSET['sneak_' + name] = Object.assign({ n: 24, k: 6, speed: SNEAK_SPEED }, SKYHUNT, { f(m, s, t, w) {
    fl(m, s, { t, by: 3 - beat(t, 12) * 0.6, flap: beat(t, 12) * 0.6 + 0.1, hz: 2, hy: -1, eye: 'open', mouth: 'flat', arm: [[1, -0.5, 5], [1, -0.5, 5]], leg: [[-2, 0], [-2, 0]], drop: 0.5, wag: whip(w * 2, 0.4) });
    const [x, y] = course[name](w); prey(m, x * 0.5, level(s) + y * 0.6, ahead(s) - SNEAK_SPEED * t / FPS, flap(t));
    if (t > 19) { m.box(0, level(s) + 8, ahead(s) - 9, 1, 3, 1, '#FFD23F'); m.box(0, level(s) + 6, ahead(s) - 9, 1, 1, 1, '#FFD23F'); }
  } });
  AIRSET['chase_' + name] = Object.assign({ n: 12, k: 3, speed: CHASE_SPEED }, SKYHUNT, { f(m, s, t, w) {
    fl(m, s, { t, by: 5, flap: wing(t, 4), hz: 1, hy: 1, eye: 'open', mouth: 'open', arm: [[1, 2, 6], [1, 2, 6]], leg: [[-2, -1], [-2, -1]], drop: 0.8, wag: whip(w * 2, 0.35) });
    spin(m, 'x', -0.35, FORM[s].cy + 6);
    const [x, y] = course[name](w); prey(m, x, level(s) + y, ahead(s) - 2 + Math.sin(w) * 1.5, flap(t));
    for (let i = 0; i < 3; i++) m.box(-6 + i * 5, 7 + i * 5, -14 - ((t * 3 + i * 4) % 12), 1, 1, 5, WHITE);
  } });
  const dash = Array.from({ length: 34 }, (_, t) => (t >= 2 && t < 9 ? 24 : t < 13 && t >= 9 ? 12 - (t - 9) * 3 : 0));
  AIRSET['catch_' + name] = Object.assign({ n: 34, k: 26, once: 1 }, SKYHUNT, { speed: dash, f(m, s, t) {
    const got = t >= 9, up = Math.min(1, Math.max(0, (t - 14) / 6)), a = fl(m, s, { t, by: 4 - beat(t, 8), flap: wing(t, got ? 8 : 4), eye: got ? 'happy' : 'open', mouth: 'open', hz: got ? 0 : 1, arm: got && t < 15 ? [[-0.5, 0, 6], [-0.5, 0, 6]] : got ? [[2.5, 2, 3], [2.5, 2, 3]] : [[1.5, 2, 6], [1.5, 2, 6]], leg: [[-1.5, 0], [-1.5, 0]], drop: 0.5, wag: whip(t * 0.8, 0.5) });
    const hug = a.rz + 6, z = got ? hug + (a.z - 1 - hug) * up : ahead(s) - 2 - Math.max(0, t - 2) * (ahead(s) - 2 - hug) / 7, y = got ? a.bc + (a.top + 3 - a.bc) * up + Math.sin(up * Math.PI) * 4 : level(s) + (a.bc - level(s)) * t / 9;
    prey(m, 0, y, z, up >= 1 ? 0.9 : flap(t)); /* friends now: it rides on Than's head */
    if (t > 21) m.art('heart', -2, a.y + 4 + (t - 21) * 0.5, a.z - 12, 2);
  } });
  AIRSET['miss_' + name] = Object.assign({ n: 34, k: 15, once: 1 }, SKYHUNT, { speed: dash, f(m, s, t) {
    const over = t >= 8 && t < 20, u = Math.min(1, Math.max(0, (t - 8) / 12)), a = fl(m, s, { t, by: 4 - beat(t, 8), flap: over ? -0.3 : wing(t, t < 8 ? 4 : 8), eye: t < 8 ? 'open' : t < 20 ? 'squeeze' : t < 28 ? 'dizzy' : 'tired', mouth: t < 8 ? 'open' : 'flat', hz: t < 8 ? 1 : 0, arm: t < 8 ? [[1.5, 2, 6], [1.5, 2, 6]] : over ? [[3, 3, 2], [3, 3, 2]] : [[1, -1.5, 3], [1, -1.5, 3]], leg: [[-1, 0], [-1, 0]], drop: 0.5, tilt: t >= 20 && t < 28 ? Math.sin(t) * 0.1 : 0, wag: whip(t * 0.7, 0.3) });
    if (over) spin(m, 'x', -(u * u * (3 - 2 * u)) * TAU, FORM[s].cy + 6); /* tumbles right over */
    else if (t >= 20 && t < 28) stars(m, a, t * 0.6, 7);
    const away = Math.max(0, t - 5); if (away < 14) prey(m, 0, level(s) + away * 1.6, ahead(s) - 2 + away * 1.5, flap(t));
  } });
});

/* ---- Smooth motion ----
 * The animations are written in beats, 10 a second, and shown at 20: every second frame mixes the poses around it.
 * They also come with a lead of LEAD frames from Than's resting pose into the first frame, in which Than turns,
 * moves its arms and takes out its things. Played backwards it's the way out. An animation that only happens
 * once, such as a catch, has a lead from its last frame instead, for the way out only. */
const LEAD = 10;
const NO_LEAD = /^(idle|air_idle|held|fall|land|evolve|takeoff|touchdown|chase_.*)$/;
const REST = { eye: 'open', mouth: 'smile', arm: [[1.2, -2.6, 3], [1.2, -2.6, 3]], leg: [[0, 0], [0, 0]] };
const LYING = [[1, -3, 5], [1, -3, 5]];
const mixNumber = (a, b, u) => a + (b - a) * u;
function mixPose(p, q, u) {
  const out = {}, near = u < 0.5 ? p : q, value = (o, k) => (o[k] !== undefined ? o[k] : k === 'arm' && o.lie ? LYING : REST[k]);
  new Set([...Object.keys(p), ...Object.keys(q)]).forEach((k) => {
    const a = value(p, k), b = value(q, k);
    if (k === 'arm' || k === 'leg') out[k] = a.map((v, i) => v.map((n, j) => mixNumber(n, (b[i] || REST[k][i])[j], u)));
    else if (k === 'wag') { const f = (w) => (typeof w === 'function' ? w : () => w || 0), x = f(a), y = f(b); out[k] = (i) => mixNumber(x(i), y(i), u); }
    else if (['eye', 'mouth', 'pal', 'glow', 'lie', 'fold', 'blush'].includes(k)) out[k] = near[k];
    else out[k] = mixNumber(a || 0, b || 0, u);
  });
  /* lying down goes through a deep crouch */
  if (!p.lie !== !q.lie) { const up = p.lie ? 1 - u : u; if (!near.lie) { out.sq = (out.sq || 0) + up * 8; out.hz = (out.hz || 0) + up * 5; } }
  return out;
}
function drawn(name, st, t, change) {
  const a = ANIM[name], m = new Model(), poses = [];
  AIR_N = a.n;
  seePose = (p) => { const q = change ? change(p, poses.length) : p; poses.push(p); return q; };
  const before = AIR; AIR = a.mode === 'hover' ? 'hover' : null;
  a.f(m, st, t, TAU * t / a.n);
  AIR = before; seePose = null;
  return { m, poses };
}
const things = (m) => { let n = 0; m.v.forEach((q) => { if (!q[4]) n++; }); return n; };
function between(name, st, t) {
  const a = ANIM[name], next = t + 1 < a.n ? t + 1 : a.once || /^(catch|miss)_/.test(name) ? t : 0;
  const here = drawn(name, st, t), there = drawn(name, st, next);
  if (here.poses.length !== there.poses.length) return here.m;
  const mid = (p, i) => mixPose(Object.assign({}, here.poses[i]), there.poses[i], 0.5), still = (p, i) => Object.assign(mid(p, i), { t: p.t });
  const half = drawn(name, st, t + 0.5, still).m, n = things(half), [low, high] = [things(here.m), things(there.m)].sort((x, y) => x - y);
  /* some things only exist on whole beats, and would flicker */
  return n >= low * 0.9 - 2 && n <= high * 1.1 + 2 ? half : drawn(name, st, t, still).m;
}
function grow(m, u) {
  const free = new Map(), parts = []; let low = 99;
  m.v.forEach((q, k) => { if (!q[4]) { free.set(k, q); m.v.delete(k); } else low = Math.min(low, q[1]); });
  while (free.size) {
    const [k0, q0] = free.entries().next().value, part = [q0], todo = [q0]; free.delete(k0);
    while (todo.length) { const q = todo.pop(); for (let x = -1; x < 2; x++) for (let y = -1; y < 2; y++) for (let z = -1; z < 2; z++) { const k = key(q[0] + x, q[1] + y, q[2] + z), o = free.get(k); if (o) { free.delete(k); part.push(o); todo.push(o); } } }
    parts.push(part);
  }
  const k = Math.max(0, (u - 0.25) / 0.75), size = k < 1 ? Math.sin(k * 1.9) / Math.sin(1.9) : 1; /* a little too big just before the end */
  if (size < 0.15) return;
  parts.forEach((part) => {
    if (part.length < 5) { if (u > 0.8) part.forEach((q) => m.v.set(key(q[0], q[1], q[2]), q)); return; }
    const at = new Map(part.map((q) => [key(q[0], q[1], q[2]), q])), min = [0, 1, 2].map((i) => Math.min(...part.map((q) => q[i]))), max = [0, 1, 2].map((i) => Math.max(...part.map((q) => q[i])));
    /* things on the floor grow out of it, the others out of the spot closest to Than */
    const near = part.reduce((b, q) => (q[0] ** 2 + (q[1] - 9) ** 2 + (q[2] - 4) ** 2 < b[0] ** 2 + (b[1] - 9) ** 2 + (b[2] - 4) ** 2 ? q : b));
    const o = min[1] <= 1 ? [(min[0] + max[0]) / 2, 0, (min[2] + max[2]) / 2] : near, lo = min.map((v, i) => Math.floor(o[i] + (v - o[i]) * size) - 1), hi = max.map((v, i) => Math.ceil(o[i] + (v - o[i]) * size) + 1);
    for (let x = lo[0]; x <= hi[0]; x++) for (let y = Math.max(0, lo[1]); y <= hi[1]; y++) for (let z = lo[2]; z <= hi[2]; z++) {
      const q = at.get(key(R(o[0] + (x - o[0]) / size), R(o[1] + (y - o[1]) / size), R(o[2] + (z - o[2]) / size)));
      if (q && !m.v.has(key(x, y, z))) m.v.set(key(x, y, z), [x, y, z, q[3], 0]);
    }
  });
}
function leading(name, st, i) {
  const a = ANIM[name], v = (i + 1) / (LEAD + 1), u = v * v * (3 - 2 * v), t = leavesOnly(name) ? a.n - 1 : 0;
  const from = drawn(a.air ? 'air_idle' : 'idle', st, 0).poses[0];
  BLEND = u;
  const { m } = drawn(name, st, t, (p) => Object.assign(mixPose(from, p, u), { t: p.t }));
  BLEND = 1;
  grow(m, u);
  return { m, yaw: turnOf(yawOf(name, t)) * u };
}
const turnOf = (y) => Math.atan2(Math.sin(y), Math.cos(y)); // the short way round
const leavesOnly = (name) => /^(catch|miss)_/.test(name);
/* Everything to show for one animation: whole beats, the frames between them, then the lead. */
function shots(name, st) {
  const a = ANIM[name], out = [];
  for (let t = 0; t < a.n; t++) {
    out.push({ m: drawn(name, st, t).m, yaw: yawOf(name, t) });
    for (let i = 1; i < SUB; i++) out.push({ m: between(name, st, t), yaw: yawOf(name, t + i / SUB) });
  }
  if (!NO_LEAD.test(name)) for (let i = 0; i < LEAD; i++) out.push(leading(name, st, i));
  return out;
}

/* ---- write raw RGBA frames and voxel data ---- */
const fs = require('fs'), path = require('path');
const [outDir, set, only] = process.argv.slice(2);
if (!outDir || !['ground', 'air'].includes(set) || !FORM[only]) { console.error('Usage: node tools/dragon.js <output folder> <ground|air> <stage>'); process.exit(1); }
const make = (w, h) => ({ data: new Uint8ClampedArray(w * h * 4) });
const st = +only, names = Object.keys(ANIM);
if (set === 'air') { FORM[st].wing += [0, 5, 4, 3][st]; dragon = (m, s, p) => (AIR === 'hover' ? hover : pose)(m, s, p); Object.entries(AIRSET).forEach(([n, a]) => { ANIM[n] = Object.assign(a, { air: 1 }); }); }
fs.mkdirSync(outDir, { recursive: true });
const view = { unit: UNIT, pitch: PITCH, light: LIGHT, base: BASE, gain: GAIN, steps: LIGHT_STEPS };
const manifest = { fps: BEATS * SUB, ground: GROUND, view, anims: {} };
for (const name of set === 'air' ? Object.keys(AIRSET) : names) {
  const a = ANIM[name], D = sizeOf(name, st), palette = [], all = shots(name, st), lead = all.length - a.n * SUB, turns = all.map((q) => +q.yaw.toFixed(4));
  const shade = AIR; AIR = set === 'air' && !/^(takeoff|touchdown)$/.test(name) ? 'sky' : null;
  fs.writeFileSync(path.join(outDir, `${st}_${name}.rgba`), Buffer.concat(all.map((q) => Buffer.from(raster(q.m, D.W, D.H, q.yaw, false, make).data.buffer))));
  AIR = shade;
  if (set === 'ground') fs.writeFileSync(path.join(outDir, `${st}_${name}.vox`), Buffer.concat(all.map((q) => pack(q.m, palette))));
  const speed = Array.isArray(a.speed) ? a.speed.flatMap((v) => Array(SUB).fill(v)) : a.speed || 0;
  const info = { frames: a.n * SUB, w: D.W, h: D.H, speed };
  if (lead) { info.lead = lead; if (leavesOnly(name)) info.leaves = true; }
  if (set === 'ground') Object.assign(info, { yaw: turns.every((y) => y === turns[0]) ? turns[0] : turns, palette });
  manifest.anims[name] = info;
}
fs.writeFileSync(path.join(outDir, `${set}_${st}.json`), JSON.stringify(manifest));
