// Crosscheck engine for the browser. Mirrors src/crosscheck; tests/test_dashboard.py checks they agree.
const FEATURES = ["flow", "temperature", "motor_power"];
const STEP = [0.02, 0.5, 5];
const sigmoid = (z) => 1 / (1 + Math.exp(-z));
const dot = (a, b) => a.reduce((s, v, i) => s + v * b[i], 0);
const predict = (m, x) => sigmoid(m.b + dot(m.w, x));
const leaderOf = (v) => {
  let i = 0;
  v.forEach((a, j) => { if (Math.abs(a) > Math.abs(v[i])) i = j; });
  return 2 * i + (v[i] > 0 ? 1 : 0);
};

function explain(D, m, x, ref) {
  const V = [];
  for (let k = 0; k < 8; k++) V.push(predict(m, x.map((v, j) => ((k >> j) & 1 ? v : ref[j]))));
  const shap = D.shap.map((w) => dot(w, V)), lime = D.lime.map((w) => dot(w, V));
  const u = shap.map((s, j) => (s - lime[j]) / 2);
  const y = x.map((v, j) => V[7] - predict(m, x.map((a, i) => (i === j ? (a + ref[j]) / 2 : a))) - lime[j] / 2);
  const share = Math.max(0, Math.min(1, dot(u, y) / (dot(u, u) + 1e-12)));
  const blend = lime.map((l, j) => l + share * (shap[j] - l));
  return { score: V[7], shap, lime, blend, share, leader: leaderOf(blend) };
}

// Mean of the k healthy rows nearest in oil temperature. `times` repeats rows for resampled training sets.
function matched(rows, t, times, k = 25) {
  let hi = 0, n = rows.length;
  let a = 0, b = n;
  while (a < b) { const c = (a + b) >> 1; rows[c][1] < t ? (a = c + 1) : (b = c); }
  let lo = a - 1; hi = a;
  const sum = [0, 0, 0];
  let left = k;
  while (left > 0 && (lo >= 0 || hi < n)) {
    const r = hi >= n || (lo >= 0 && t - rows[lo][1] <= rows[hi][1] - t) ? rows[lo--] : rows[hi++];
    const c = Math.min(left, times ? times[r[3]] || 0 : 1);
    if (!c) continue;
    for (let j = 0; j < 3; j++) sum[j] += c * r[j];
    left -= c;
  }
  return sum.map((v) => v / (k - left));
}

function createEngine(D) {
  const pairOf = (r) => r[7];
  const healthy = [0, 1, 2, 3].map((f) =>
    D.rows.filter((r) => r[1] !== f && r[6] === 0).map((r) => [r[2], r[3], r[4], pairOf(r)]).sort((p, q) => p[1] - q[1]));
  const reference = (fold, kind, x) => (kind === "matched" ? matched(healthy[fold], x[1]) : D.folds[fold].mean);

  function audit(o) {
    const row = D.rows[o.cycle - 1], fold = row[1], F = D.folds[fold], kind = o.reference || "matched";
    const x = [row[2] * (1 + (o.gain || 0) / 100), row[3], row[4]];
    const e = explain(D, F.flow, x, reference(fold, kind, x));
    let keep = 0, witness = null;
    for (const a of [-1, 0, 1]) for (const b of [-1, 0, 1]) for (const c of [-1, 0, 1]) {
      const d = [a * STEP[0], b * STEP[1], c * STEP[2]], z = x.map((v, j) => v + d[j]);
      const m = explain(D, F.flow, z, reference(fold, kind, z));
      if (m.leader === e.leader) keep++;
      else if (!witness && m.score >= 0.5 === e.score >= 0.5) witness = { edit: d, ...m };
    }
    const runs = F.refits.map((r) => explain(D, r, x, kind === "matched" ? matched(healthy[fold], x[1], r.times) : r.mean));
    const support = runs.filter((r) => r.leader === e.leader).length;
    const pct = (j, p) => {
      const v = runs.map((r) => r.blend[j]).sort((a, b) => a - b), q = p * (v.length - 1), i = Math.floor(q);
      return v[i] + (q - i) * ((v[i + 1] ?? v[i]) - v[i]);
    };
    const bounds = [0, 1, 2].map((j) => [pct(j, 0.05), pct(j, 0.95)]);
    const P = F.pressure, cutoff = -(P.b + P.w[1] * x[1] + P.w[2] * x[2]) / P.w[0];
    const pressure = row[5] + (o.shift || 0), pressureScore = predict(P, [pressure, x[1], x[2]]);
    const reason = FEATURES[e.leader >> 1], role = F.roles[reason];
    return { x, ...e, reason, role, stability: keep / 27, keep, witness, support: support / runs.length, supportN: support, bounds,
      cutoff, pressure, pressureScore, alert: e.score >= 0.5, ...decide(e.score >= 0.5, pressureScore >= 0.5, role, support / runs.length, keep / 27) };
  }

  // The verdict for a pump/instrument decision over every healthy cycle at a given meter error.
  function sweep(gain, shift) {
    return D.rows.filter((r) => r[6] === 0).map((r) => {
      const F = D.folds[r[1]], q = predict(F.flow, [r[2] * (1 + gain / 100), r[3], r[4]]) >= 0.5;
      const p = predict(F.pressure, [r[5] + shift, r[3], r[4]]) >= 0.5;
      return q && p ? 2 : q ? 1 : p ? 3 : 0; // 2 pump, 1 flow alarm refuted, 3 pressure only, 0 clear
    });
  }
  return { audit, sweep };
}

function decide(q, p, role, support, stability) {
  if (q !== p) return { verdict: "Check the instruments first", kind: "instruments", why: "The hidden gauge disagrees with the alarm. One of the two readings is wrong." };
  if (!q) return { verdict: "No leak action", kind: "clear", why: "Both models vote no leak." };
  if (role !== "leak signal") return { verdict: "Send for manual review", kind: "review", why: "Both models vote leak, but the stated reason mostly tracks the operating condition." };
  if (support < 0.9 || stability < 0.95) return { verdict: "Send for manual review", kind: "review", why: "Both models vote leak, but the stated reason does not survive testing." };
  return { verdict: "Inspect the pump", kind: "pump", why: "Both models vote leak, and the reason survives testing." };
}
if (typeof module !== "undefined") module.exports = { createEngine, explain, matched };
