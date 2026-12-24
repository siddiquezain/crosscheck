# Crosscheck

**Tests the reason behind an AI warning before anyone acts on it.**

Team Zyvox · AICUXORA 2027 · Defence PS-02, *Trustworthy, Causal and Uncertainty-Aware Explainable AI*

**[Open the live demo](https://siddiquezain.github.io/crosscheck/)** (also works offline: open `docs/index.html`) · [Results](results/RESULTS.md) · [Architecture](docs/architecture.png) · [Deck](docs/Crosscheck_deck.pdf) · [Overview film](https://youtu.be/TztGUYQ1TdM)

![Crosscheck dashboard](docs/dashboard.png)

## The problem

An AI flags a leaking hydraulic pump with a score of 98.56% and blames **motor power**. Change three readings slightly and the score rises to 99.34%, but now it blames **flow**. Same alarm, different reason. Which one should an engineer act on?

## What Crosscheck does

1. **Explains** the alarm with exact SHAP, LIME on the same masks, and an adaptive blend of the two.
2. **Fixes the comparison.** SHAP and LIME usually compare a reading with the average training row. Here that average mixes leaking and healthy pumps at every oil temperature. Crosscheck compares it with the 25 healthy cycles closest in oil temperature.
3. **Separates** readings that a leak changes from readings the operating condition changes, using the rig's designed settings.
4. **Attacks** the reason with 27 small input changes and 128 retrained models, and reports stability and uncertainty bounds.
5. **Cross-checks** the alarm against a pressure gauge the model never saw, using a cutoff fixed in advance.
6. **Decides:** inspect the pump, check the instruments first, or send for manual review.

## Results

980 leakage alerts, all from rig settings held out of training:

| | Average reference | Crosscheck |
|---|---|---|
| Alerts whose reason flips under small changes | 150 | **0** |
| Same, changes 5 times larger | 397 | **0** |
| Alerts whose reason holds in under 90% of retrained models | 172 | **0** |

If the flow meter reads 3% low (simulated), the flow model alone raises a false alarm on all 1,221 healthy cycles. Crosscheck sends 1,191 of them to an instrument check, and clears no leaking cycle.

`python scripts/benchmark.py` regenerates every number. Full tables, including the ones that go against us, are in [results/RESULTS.md](results/RESULTS.md).

## Quick start

```bash
git clone https://github.com/siddiquezain/crosscheck && cd crosscheck
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest                                   # test suite
python -m crosscheck 1727                # audit one recorded cycle
uvicorn crosscheck.api:app               # dashboard on http://localhost:8000, API docs on /docs
```

For a guided walkthrough, press **Present** in the dashboard, then use the arrow keys.

Or: `docker build -t crosscheck . && docker run -p 8000:8000 crosscheck`

Use it on your own model: any function that maps rows to scores works.

```python
from crosscheck.explain import explain
from crosscheck.reference import MatchedReference
from crosscheck.stress import stress

reference = MatchedReference(k=25, context=1).fit(X_train, healthy=y_train == 0)
explanation = explain(model_fn, X, reference(X))
result = stress(model_fn, X, reference, step=sensor_noise)
```

## Repository

```
src/crosscheck/   explain, reference, causal, stress, uncertainty, verdict, audit, api
web/              dashboard source (no framework, no network calls)
docs/             built dashboard, architecture diagram, deck
scripts/          benchmark and dashboard build
tests/            includes checks against the shap library and of the browser engine against Python
results/          generated results
data/             per-cycle averages, credited
```

## Limits

- One public laboratory rig. No naval or operational data was used.
- Two gauges wrong in the same direction can still fool it: with flow 4% low and pressure 0.5 bar low, 897 of 1,221 healthy cycles are sent to the pump.
- Tree models improve but are not fixed (random forest: 185 flips to 139).
- The matched comparison is more stable but scores slightly worse on one fidelity measure. See the results.
- Attributions describe the model. Low flow is a symptom of a leak, not its cause. Run order and residual heat could still confound the matched comparison.
- Model scores are not calibrated probabilities. Meter errors are simulated.

## Prior work and credits

SHAP (Lundberg and Lee, 2017), LIME (Ribeiro et al., 2016). That the reference changes an attribution is known (Merrick and Taly, 2020), as is bringing causal knowledge into Shapley values (Frye et al., 2020; Heskes et al., 2020). Our contribution is the tested combination: a condition-matched reference, an attack that must fail, a withheld gauge and one instruction.

Data: Helwig, Pignanelli and Schütze (2015), [UCI 447](https://doi.org/10.24432/C5CW21), CC BY 4.0. Font: Archivo, OFL. Code: MIT.

Built with AI assistance (Claude) for code, documentation and media.
