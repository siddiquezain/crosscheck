// Presenter mode: on-screen text for a live walkthrough. The presenter still operates the real dashboard.
const TOUR = [
  { card: 1, t: "Crosscheck", x: "An AI warning comes with a reason. Crosscheck tests that reason before an engineer acts on it.", f: "Team Zyvox · AICUXORA 2027 · Defence PS-02" },
  { card: 1, t: "The problem", x: "Tools like SHAP and LIME tell an engineer why an AI raised an alarm. If that reason is wrong, the engineer opens the wrong part, or trusts a faulty sensor.", f: "Working prototype on 2,205 recorded cycles from a public hydraulic test rig" },
  { at: "header", go: () => goStep(1), t: "An AI flags a leaking pump and blames motor power", x: "The score is 98.56%, but only 54% of 128 retrained models give the same reason." },
  { at: "header", t: "We attack the reason with small sensor changes", x: "The alarm stays and gets stronger, but the AI now blames flow. Same alarm, different reason." },
  { at: "header", t: "The fix: compare with healthy pumps at the same oil temperature", x: "The usual average mixes hot, cold, healthy and leaking pumps. Against 25 matched healthy cycles, the reason is flow, and all 128 models agree." },
  { at: "header", t: "The same attack now fails", x: "None of the 27 changes moves the reason." },
  { at: "header", t: "A pressure gauge the model never saw gives a second vote", x: "The cutoff is fixed before the gauge is uncovered. It agrees, so the instruction is clear." },
  { at: "header", go: () => goStep(3), t: "Now a healthy pump, with a flow meter reading 3% low (simulated)", x: "The AI scores a leak at 99.88%. The hidden gauge disagrees, so the engineer checks the instruments first." },
  { at: "#sweepTop", t: "The same meter error on all 1,221 healthy cycles", x: "The flow model alone sends every one to the pump. Crosscheck sends 30 to the pump and 1,191 to an instrument check." },
  { at: "#evidence", t: "Why flow is the right reason", x: "The rig's leaks were set on purpose. A weak leak lowers flow in 48 of 48 matched settings, but moves motor power by only 9 W. The cooler moves it by 145 W." },
  { at: "#how", t: "How it works", x: "Exact SHAP and LIME, a matched reference, adversarial and retraining tests, and a hidden gauge. Delivered as a Python toolkit, an API and this offline dashboard." },
  { at: "header", go: () => { goStep(4); S.open = true; render(); }, t: "Where it still fails", x: "If both gauges read low together, a healthy pump is still sent for inspection. Next: a second rig and a third independent signal." },
  { card: 1, t: "Ask what would change its mind", x: "Don’t just ask how sure the AI is.", f: "github.com/siddiquezain/crosscheck" },
];
let tourAt = -1;
function tour(i) {
  const bar = $("tour"), card = $("tourCard");
  tourAt = i < 0 || i >= TOUR.length ? -1 : i;
  bar.hidden = tourAt < 0; document.body.classList.toggle("touring", tourAt >= 0);
  if (tourAt < 0) { card.classList.remove("on"); return; }
  const s = TOUR[tourAt];
  s.go?.();
  card.classList.toggle("on", !!s.card);
  if (s.card) card.innerHTML = `<div><h2>${s.t}</h2><p>${s.x}</p><small>${s.f}</small></div>`;
  else { const y = document.querySelector(s.at).getBoundingClientRect().top + scrollY - (s.at === "header" ? 0 : 14); scrollTo({ top: y, behavior: "smooth" }); }
  $("tourText").innerHTML = s.card ? "" : `<strong>${s.t}</strong><p>${s.x}</p>`;
  $("tourCount").textContent = `${tourAt + 1} of ${TOUR.length}`;
}
$("present").onclick = () => tour(0);
$("tourNext").onclick = () => tour(tourAt + 1);
$("tourBack").onclick = () => tour(Math.max(0, tourAt - 1));
$("tourEnd").onclick = () => tour(-1);
addEventListener("keydown", (e) => {
  if (tourAt < 0 || /INPUT/.test(document.activeElement?.tagName)) return;
  if (e.key === "ArrowRight" || e.key === "PageDown") { e.preventDefault(); tour(tourAt + 1); }
  if (e.key === "ArrowLeft" || e.key === "PageUp") { e.preventDefault(); tour(Math.max(0, tourAt - 1)); }
  if (e.key === "Escape") tour(-1);
});
if (location.hash === "#present") tour(0);
