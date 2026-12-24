const $ = (id) => document.getElementById(id);
const engine = createEngine(DATA);
const NAME = { flow: "flow", temperature: "oil temperature", motor_power: "motor power" };
const TITLE = { flow: "Flow", temperature: "Oil temperature", motor_power: "Motor power" };
const UNIT = [" L/min", " °C", " W"], DIGITS = [2, 1, 0];
const pct = (v, d = 0) => (100 * v).toFixed(d) + "%";
const sign = (v, d) => (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(d);
const STEPS = {
  1: { cycle: 1727, reference: "average", gain: 0, shift: 0 },
  2: { cycle: 1727, reference: "matched", gain: 0, shift: 0 },
  3: { cycle: 304, reference: "matched", gain: -3, shift: 0 },
  4: { cycle: 304, reference: "matched", gain: -4, shift: -0.5 },
};
let S = { ...STEPS[1], step: 1, open: false, attacked: false }, A;

// ---- rig drawing, built once then updated so gears and flow keep moving
const teeth = (cx, cy, r, n) => { let p = ""; for (let i = 0; i < n * 2; i++) { const a = (i / (n * 2)) * 2 * Math.PI, q = (i / (n * 2) + 0.5 / (n * 2)) * 2 * Math.PI, R = i % 2 ? r : r + 9;
  p += `${i ? "L" : "M"}${cx + R * Math.cos(a - 0.05)} ${cy + R * Math.sin(a - 0.05)}L${cx + R * Math.cos(q + 0.05)} ${cy + R * Math.sin(q + 0.05)}`; } return p + "Z"; };
$("rig").innerHTML = `<svg viewBox="0 0 448 330" role="img" aria-label="Hydraulic rig: motor, pump, flow meter, pressure gauge and oil tank">
<g fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="M183 164V272M183 96V46H392V272" stroke="#10201e" stroke-width="20"/><path d="M183 164V272M183 96V46H392V272" stroke="#c98a22" stroke-width="12"/><path class="flow" d="M183 272V96V46H392V272" stroke="#ffe3a3" stroke-width="5"/></g>
<rect x="136" y="256" width="304" height="68" rx="8" fill="#10201e"/><path d="M144 282q18-7 36 0t36 0 36 0 36 0 36 0 36 0 36 0 36 0V310q0 6-6 6H150q-6 0-6-6z" fill="#c98a22"/>
<g><rect x="6" y="92" width="92" height="80" rx="9" fill="#10201e"/><path d="M20 104v56M34 104v56M48 104v56M62 104v56" stroke="#3b544e" stroke-width="4"/><path d="M98 132h34" stroke="#10201e" stroke-width="12"/></g>
<rect x="125" y="78" width="116" height="108" rx="16" fill="#10201e"/><path class="gear" d="${teeth(160, 132, 21, 9)}" fill="#eef3ec"/><path class="gear r" d="${teeth(208, 132, 21, 9)}" fill="#c8d5ca"/><circle cx="160" cy="132" r="7" fill="#10201e"/><circle cx="208" cy="132" r="7" fill="#10201e"/>
<circle cx="392" cy="150" r="33" fill="#10201e"/><circle cx="392" cy="150" r="25" fill="#eef3ec"/><path d="M392 166l10-26-10 6-10-6z" fill="#10201e"/>
<g><circle cx="288" cy="42" r="26" fill="#10201e"/><circle cx="288" cy="42" r="19" fill="#6d827b"/><path d="M274 42h28" stroke="#10201e" stroke-width="4"/></g>
<path d="M256 226v62" stroke="#10201e" stroke-width="15" stroke-linecap="round"/><path d="M256 228v58" stroke="#eef3ec" stroke-width="8" stroke-linecap="round"/><path d="M256 252v34" stroke="#e23d0c" stroke-width="4" stroke-linecap="round"/>
<g fill="none" stroke="#e23d0c" stroke-width="6"><rect class="halo" id="h-motor_power" x="-1" y="85" width="106" height="94" rx="14"/><circle class="halo" id="h-flow" cx="392" cy="150" r="42"/><rect class="halo" id="h-temperature" x="240" y="212" width="32" height="88" rx="16"/></g>
<g font-size="15" font-weight="700"><text x="6" y="202">Motor</text><text x="6" y="221" id="r2" font-weight="500"></text><text x="340" y="146" text-anchor="end">Flow meter</text><text x="340" y="165" text-anchor="end" id="r0" font-weight="500"></text><text x="125" y="68">Pump</text><text x="288" y="88" text-anchor="middle">Hidden gauge</text><text x="282" y="228">Oil</text><text x="282" y="246" id="r1" font-weight="500"></text></g></svg>`;

$("dial").innerHTML = `<svg viewBox="0 -14 320 196" role="img" aria-label="Pressure gauge with the vote cutoff">
<defs><clipPath id="face"><path d="M22 160a138 138 0 0 1 276 0z"/></clipPath></defs>
<path d="M10 166a150 150 0 0 1 300 0z" fill="#10201e"/><path d="M22 160a138 138 0 0 1 276 0z" fill="#fbfdf9"/>
<path d="M36 160A124 124 0 0 1 160 36" fill="none" stroke="#ff9a76" stroke-width="20"/><path d="M160 36A124 124 0 0 1 284 160" fill="none" stroke="#8fc6d2" stroke-width="20"/>
<path d="M160 22v32" stroke="#10201e" stroke-width="5"/>
<g font-size="14" font-weight="700"><text x="64" y="150">leak</text><text x="256" y="150" text-anchor="end">no leak</text><text x="160" y="4" text-anchor="middle" id="cut" font-size="16"></text></g>
<g class="needle" id="needle" style="transform-origin:160px 160px"><path d="M160 160V56" stroke="#e23d0c" stroke-width="6" stroke-linecap="round"/></g><circle cx="160" cy="160" r="12" fill="#10201e"/>
<g clip-path="url(#face)"><g class="shutter" id="shutter"><rect x="22" y="84" width="276" height="80" fill="#10201e"/><g stroke="#f0c64a" stroke-width="12"><path d="M10 176l100-100M54 176l100-100M98 176l100-100M142 176l100-100M186 176l100-100M230 176l100-100"/></g><rect x="92" y="104" width="136" height="34" rx="6" fill="#10201e"/><text x="160" y="127" text-anchor="middle" font-size="17" font-weight="800" style="fill:#fff">Covered</text></g></g></svg><p class="lab" id="dialNote" style="margin:8px 0 10px;min-height:42px"></p>`;

$("tests").innerHTML = [["support", "Survives retraining"], ["stability", "Survives small changes"]].map(([k, t]) =>
  `<div class="meter" id="m-${k}"><div><span>${t}</span><strong></strong></div><div class="track"><i></i></div><p class="lab"></p></div>`).join("") +
  `<div class="meter"><div><span>What moves this reading</span></div><p style="margin-top:5px"><span class="role" id="role"></span></p><p class="lab" id="roleNote" style="margin-top:5px"></p></div>`;

const ROLE = {
  flow: "A weak leak lowers flow in 48 of 48 matched settings.",
  temperature: "Leaks push it up in 28 settings and down in 20.",
  motor_power: "A weak leak adds about 9 W. The cooler setting shifts it by 145 W.",
};
function meter(id, v, good, note) {
  const el = $("m-" + id);
  el.classList.toggle("bad", v != null && v < good);
  el.querySelector("strong").textContent = v == null ? "–" : pct(v);
  el.querySelector("i").style.width = v == null ? "0%" : pct(v);
  el.querySelector("p").textContent = note;
}
function bars() {
  const w = 640, x0 = 190, span = 372, X = (v) => x0 + Math.max(-0.2, Math.min(1, v)) * span, show = S.attacked && A.witness;
  $("bars").innerHTML = `<svg viewBox="0 0 ${w} 168" role="img" aria-label="Contributions with retraining bounds"><path d="M${x0} 8V146" stroke="#10201e" stroke-width="2"/>` +
    FEATURES.map((f, j) => { const y = 14 + j * 46, v = A.blend[j], [lo, hi] = A.bounds[j], lead = A.alert && f === A.reason, c = lead ? "#e23d0c" : "#6d827b";
      return `<text x="0" y="${y + 20}" font-size="16" font-weight="${lead ? 800 : 500}">${TITLE[f]}</text><rect x="${Math.min(x0, X(v))}" y="${y + 3}" width="${Math.max(2, Math.abs(X(v) - x0))}" height="24" rx="3" fill="${c}"/>` +
        `<path d="M${X(lo)} ${y + 15}H${X(hi)}M${X(lo)} ${y + 9}v12M${X(hi)} ${y + 9}v12" stroke="#10201e" stroke-width="2.5" fill="none"/>` +
        (show ? `<rect x="${Math.min(x0, X(A.witness.blend[j]))}" y="${y - 1}" width="${Math.max(2, Math.abs(X(A.witness.blend[j]) - x0))}" height="32" rx="4" fill="none" stroke="#0c5a73" stroke-width="3" stroke-dasharray="6 4"/>` : "") +
        `<text x="${w}" y="${y + 20}" text-anchor="end" font-size="16" font-weight="700">${sign(v, 3)}</text>`; }).join("") +
    `<text x="${x0}" y="164" font-size="13" style="fill:#4b5f5a">0</text><text x="${x0 + span}" y="164" font-size="13" text-anchor="end" style="fill:#4b5f5a">pushes the score fully to leak</text></svg>`;
  $("table").innerHTML = `<table><thead><tr><th>Reading</th><th>SHAP</th><th>LIME</th><th>Blend</th><th>90% of retrained models</th></tr></thead><tbody>` + FEATURES.map((f, j) =>
    `<tr><td>${TITLE[f]}</td><td>${sign(A.shap[j], 3)}</td><td>${sign(A.lime[j], 3)}</td><td><b>${sign(A.blend[j], 3)}</b></td><td>${sign(A.bounds[j][0], 3)} to ${sign(A.bounds[j][1], 3)}</td></tr>`).join("") + "</tbody></table>";
}
function render() {
  A = engine.audit(S);
  const w = S.attacked ? A.witness : null, now = w ? FEATURES[w.leader >> 1] : A.reason, row = DATA.rows[S.cycle - 1];
  document.querySelectorAll("[data-step]").forEach((b) => b.setAttribute("aria-pressed", +b.dataset.step === S.step));
  document.querySelectorAll("[data-ref]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.ref === S.reference));
  $("say").innerHTML = !A.alert ? `No leak alarm on cycle ${S.cycle}.` : w ? `Same alarm. Now it blames <em>${NAME[now]}</em>.` : `Leak alarm. The AI blames <em>${NAME[A.reason]}</em>.`;
  $("score").textContent = pct(w ? w.score : A.score, 2);
  FEATURES.forEach((f, j) => { $("h-" + f).style.opacity = A.alert && f === now ? 1 : 0; $("r" + j).textContent = (w ? A.x[j] + w.edit[j] : A.x[j]).toFixed(DIGITS[j]) + UNIT[j]; });
  meter("support", A.alert ? A.support : null, 0.9, A.alert ? `${A.supportN} of 128 retrained models name the same reason.` : "Reasons are tested only for alarms.");
  meter("stability", A.alert ? A.stability : null, 0.95, A.alert ? `${A.keep} of 27 small sensor changes keep it.` : "");
  $("role").textContent = A.alert ? { "leak signal": "Mostly the leak", "weak signal": "Mostly the operating condition", "operating condition": "The operating condition" }[A.role] : "Not tested";
  $("role").className = "role" + (A.alert && A.role !== "leak signal" ? " no" : "");
  $("roleNote").textContent = A.alert ? ROLE[A.reason] : "";
  $("attack").textContent = S.attacked ? "Undo the attack" : "Attack this reason";
  $("attack").disabled = !A.alert; $("attack").style.opacity = A.alert ? 1 : 0.4;
  $("attackNote").textContent = !S.attacked ? "Search 27 small edits for one that keeps the alarm but changes its reason." :
    w ? `Changed by ${w.edit.map((d, j) => sign(d, [2, 1, 0][j]) + UNIT[j]).join(", ")}.` : "No edit changed the reason.";
  $("cut").textContent = A.cutoff.toFixed(2) + " bar";
  const angle = Math.max(-84, Math.min(84, ((A.pressure - A.cutoff) / Math.max(1.2, Math.abs(A.pressure - A.cutoff) * 1.15)) * 84));
  $("needle").style.transform = `rotate(${S.open ? angle : 0}deg)`; $("shutter").style.transform = S.open ? "translateY(100px)" : "none";
  $("dialNote").textContent = S.open ? `Reads ${A.pressure.toFixed(2)} bar, so the second model votes ${A.pressureScore >= 0.5 ? "leak" : "no leak"}.` : `The rule is fixed before anyone looks: at or below ${A.cutoff.toFixed(2)} bar means a leak.`;
  $("open").textContent = S.open ? "Cover the gauge" : "Uncover the gauge";
  $("verdict").className = "verdict " + (S.open ? A.kind : "");
  $("verdict").innerHTML = S.open ? `<strong>${A.verdict}</strong><p>${A.why}</p>` : "<strong>Waiting</strong><p>Uncover the gauge to get the instruction for the engineer.</p>";
  $("cycle").value = S.cycle; $("gain").value = S.gain; $("shift").value = S.shift;
  $("gainV").textContent = sign(S.gain, 1) + "%"; $("shiftV").textContent = sign(S.shift, 1) + " bar";
  $("truth").textContent = S.open ? `Recorded pump condition: ${["no leak", "weak leak", "severe leak"][row[6]]}. The models never see this label.` : "The recorded pump condition appears after you uncover the gauge.";
  bars();
}
const set = (o) => { S = { ...S, step: 0, attacked: false, ...o }; render(); };
const goStep = (n) => set({ ...STEPS[n], step: n, open: false });

// ---- evidence
let W = { gain: -3 };
$("sweep").innerHTML = [0, -1, -2, -3].map((g) => `<button data-gain="${g}">${g ? `Reads ${-g}% low` : "No error"}</button>`).join("");
function waffle() {
  const c = $("waffle"), wide = c.clientWidth || 1000, two = wide > 700, r = devicePixelRatio || 1, gap = 40, pw = two ? (wide - gap) / 2 : wide;
  const cols = two ? 60 : 42, s = pw / cols, h = Math.ceil(1221 / cols) * s, top = 34, H = two ? h + top : 2 * (h + top + 14);
  c.style.height = H + "px"; c.width = wide * r; c.height = H * r;
  const g = c.getContext("2d"); g.scale(r, r); g.textBaseline = "top";
  const v = engine.sweep(W.gain, 0), counts = [0, 0];
  [["Flow model alone", (k) => (k === 1 || k === 2 ? 2 : 0)], ["With Crosscheck", (k) => (k === 2 ? 2 : k ? 1 : 0)]].forEach(([t, f], p) => {
    const ox = two ? p * (pw + gap) : 0, oy = two ? 0 : p * (h + top + 14);
    v.forEach((k, i) => { const z = f(k); if (z === 2) counts[p]++; g.fillStyle = ["#b3c4b8", "#0c5a73", "#e23d0c"][z]; g.fillRect(ox + (i % cols) * s, oy + top + Math.floor(i / cols) * s, s - 1.6, s - 1.6); });
    g.fillStyle = "#10201e"; g.font = "700 18px Archivo"; g.fillText(`${t}: ${counts[p].toLocaleString("en-IN")} sent to the pump`, ox, oy);
  });
  c.setAttribute("aria-label", `Of 1,221 healthy cycles, the flow model alone sends ${counts[0]} to the pump and Crosscheck sends ${counts[1]}.`);
  const n = v.filter((k) => k === 1 || k === 3).length;
  $("waffleLegend").innerHTML = `<span><i style="background:#e23d0c"></i>Sent to a healthy pump</span><span><i style="background:#0c5a73"></i>Sent to check instruments (${n.toLocaleString("en-IN")})</span><span><i style="background:#b3c4b8"></i>No action</span>`;
  document.querySelectorAll("[data-gain]").forEach((b) => { const on = +b.dataset.gain === W.gain; b.setAttribute("aria-pressed", on); b.style.background = on ? "#10201e" : ""; b.style.color = on ? "#fff" : ""; });
}
$("causal").innerHTML = `<svg viewBox="0 0 560 236" role="img" aria-label="Flow falls in all 48 settings, motor power rises in 44, temperature rises in 28">` + FEATURES.map((f, j) => { const y = 24 + j * 76, d = DATA.contrasts.map((c) => c[j]).sort((a, b) => a - b), up = d.filter((v) => v > 0).length;
  return `<text x="0" y="${y}" font-size="16" font-weight="700">${TITLE[f]}</text><text x="560" y="${y}" text-anchor="end" font-size="15">${["down in 48 of 48", `up in ${up}, down in ${48 - up}`, `up in ${up} of 48, but only 9 W`][j]}</text>` + d.map((v, i) => `<path d="${v > 0 ? "M1 13L5 5L9 13" : "M1 5L5 13L9 5"}" transform="translate(${i * 11.7} ${y + 12})" fill="none" stroke-width="2.8" stroke="${j === 0 ? "#e23d0c" : v > 0 ? "#10201e" : "#0c5a73"}"/>`).join(""); }).join("") + "</svg>";
$("models").innerHTML = `<table><thead><tr><th>Model</th><th>Before</th><th>After</th><th style="width:44%"></th></tr></thead><tbody>` + Object.entries(DATA.results.models).map(([k, m]) =>
  `<tr><td>${k}</td><td>${m.flips_average}</td><td><b>${m.flips_matched}</b></td><td><div style="height:7px;background:#e23d0c;width:${m.flips_average / 1.9}%"></div><div style="height:7px;margin-top:3px;background:#0c5a73;width:${Math.max(0.6, m.flips_matched / 1.9)}%"></div></td></tr>`).join("") + "</tbody></table>";

document.querySelectorAll("[data-step]").forEach((b) => (b.onclick = () => goStep(+b.dataset.step)));
document.querySelectorAll("[data-ref]").forEach((b) => (b.onclick = () => set({ reference: b.dataset.ref })));
document.querySelectorAll("[data-gain]").forEach((b) => (b.onclick = () => { W.gain = +b.dataset.gain; waffle(); }));
$("open").onclick = () => { S.open = !S.open; render(); };
$("attack").onclick = () => { S.attacked = !S.attacked; render(); };
$("cycle").onchange = () => set({ cycle: Math.max(1, Math.min(2205, Math.round(+$("cycle").value) || 1)), gain: 0, shift: 0, open: false });
$("random").onclick = () => set({ cycle: 1 + Math.floor(Math.random() * 2205), gain: 0, shift: 0, open: false });
$("gain").oninput = () => set({ gain: +$("gain").value }); $("shift").oninput = () => set({ shift: +$("shift").value });
$("export").onclick = () => { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([JSON.stringify({ input: S, audit: A }, null, 2)], { type: "application/json" })); a.download = `crosscheck-${S.cycle}.json`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000); };
render(); waffle(); addEventListener("resize", waffle); document.fonts?.ready.then(waffle);
