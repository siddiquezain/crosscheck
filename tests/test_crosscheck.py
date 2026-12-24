import numpy as np
import pytest

from crosscheck import load_cycles
from crosscheck.audit import Crosscheck, audit_cycle
from crosscheck.causal import CONTEXT_ONLY, SIGNAL, causal_factors
from crosscheck.explain import explain, lime_weights, mask_table, shap_weights
from crosscheck.models import LinearModel
from crosscheck.reference import AverageReference, MatchedReference
from crosscheck.stress import stress
from crosscheck.verdict import CLEAR, INSTRUMENTS, PUMP, REVIEW, decide


@pytest.fixture(scope="module")
def c():
    return load_cycles()


def test_dataset_shape(c):
    assert len(c) == 2205
    assert np.bincount(c.grade).tolist() == [1221, 492, 492]
    assert np.bincount(c.fold).tolist() == [399, 399, 599, 808]


def test_no_rig_setting_is_shared_between_folds(c):
    pair = c.valve * 1000 + c.accumulator
    for p in np.unique(pair):
        assert len(np.unique(c.fold[pair == p])) == 1


@pytest.mark.parametrize("d", [1, 2, 3, 5])
def test_shap_is_complete_and_exact_for_linear_models(d):
    rng = np.random.default_rng(d)
    w, X, ref = rng.normal(size=d), rng.normal(size=(20, d)), rng.normal(size=d)
    e = explain(lambda z: z @ w, X, ref)
    np.testing.assert_allclose(e.shap, (X - ref) * w, atol=1e-10)
    np.testing.assert_allclose(e.lime, (X - ref) * w, atol=1e-8)
    assert shap_weights(d).shape == lime_weights(d).shape == (d, len(mask_table(d)))


def test_shap_sums_to_score_change(c):
    m = LinearModel.fit(c.X, c.leaking)
    ref = AverageReference().fit(c.X)
    e = explain(m, c.X[:200], ref(c.X[:200]))
    np.testing.assert_allclose(e.shap.sum(1), e.score - m(ref(c.X[:200])), atol=1e-12)


def test_exact_shap_matches_the_shap_library(c):
    shap = pytest.importorskip("shap")
    m = LinearModel.fit(c.X, c.leaking)
    background = c.X.mean(0, keepdims=True)
    theirs = shap.explainers.Exact(m, shap.maskers.Independent(background))(c.X[::300])
    np.testing.assert_allclose(explain(m, c.X[::300], background).shap, theirs.values, atol=1e-8)


def test_matched_reference_uses_only_healthy_neighbours(c):
    ref = MatchedReference(k=25).fit(c.X, ~c.leaking)
    healthy = c.X[~c.leaking]
    for x in c.X[::97]:
        nearest = np.sort(abs(healthy[:, 1] - x[1]))[:25]
        used = ref(x)[0]
        by_hand = healthy[abs(healthy[:, 1] - x[1]) <= nearest[-1] + 1e-12]
        if len(by_hand) == 25:  # skip exact ties
            np.testing.assert_allclose(used, by_hand.mean(0), rtol=1e-9)


def test_cutoff_is_the_decision_boundary(c):
    m = LinearModel.fit(c.X, c.leaking)
    x = c.X[:5].copy()
    x[:, 0] = m.cutoff(x)
    np.testing.assert_allclose(m(x), 0.5, atol=1e-9)


def test_1727_flips_with_average_reference_and_holds_when_matched(c):
    old, new = audit_cycle(1727, "average", cycles=c), audit_cycle(1727, "matched", cycles=c)
    assert old.score == new.score > 0.98
    assert (old.reason, old.reason_flips, old.verdict) == ("motor_power", True, REVIEW)
    assert old.support < 0.6
    assert (new.reason, new.reason_flips, new.support, new.verdict) == ("flow", False, 1.0, PUMP)


def test_flip_witness_really_flips(c):
    old = audit_cycle(1727, "average", cycles=c, refits=2)
    fold = int(c.fold[1726])
    x = Crosscheck(c, fold, "average", refits=2)
    moved = x.audit(c.X[1726] + old.flip_edit)
    assert moved.alert == old.alert and moved.reason != old.reason


def test_healthy_pump_with_a_bad_meter_goes_to_instruments(c):
    r = audit_cycle(304, flow_gain=-3, cycles=c, refits=8)
    assert c.grade[303] == 0 and r.alert and r.score > 0.99
    assert r.verdict == INSTRUMENTS


def test_known_failure_both_meters_drift_together(c):
    """Documented limit: a shared error can still fool both models."""
    r = audit_cycle(304, flow_gain=-4, pressure_shift=-0.5, cycles=c, refits=8)
    assert c.grade[303] == 0 and r.verdict == PUMP


def test_no_alert_flips_with_matched_reference(c):
    for f in range(4):
        tr, te = c.fold != f, c.fold == f
        m = LinearModel.fit(c.X[tr], c.leaking[tr])
        ref = MatchedReference().fit(c.X[tr], ~c.leaking[tr])
        assert not stress(m, c.X[te], ref).flipped[m(c.X[te]) >= 0.5].any()


def test_causal_roles(c):
    roles = {f.feature: f for f in causal_factors(c)}
    assert roles["flow"].role == SIGNAL and roles["flow"].consistent == 48
    assert roles["temperature"].role == CONTEXT_ONLY


@pytest.mark.parametrize("args,expected", [
    ((True, True, SIGNAL, 1.0, 1.0), PUMP), ((True, False, SIGNAL, 1.0, 1.0), INSTRUMENTS),
    ((False, True, SIGNAL, 1.0, 1.0), INSTRUMENTS), ((False, False, SIGNAL, 1.0, 1.0), CLEAR),
    ((True, True, SIGNAL, 0.5, 1.0), REVIEW), ((True, True, CONTEXT_ONLY, 1.0, 1.0), REVIEW)])
def test_verdict_table(args, expected):
    assert decide(*args)[0] == expected


def test_bad_input_is_rejected(c):
    x = Crosscheck(c, 0, refits=2)
    with pytest.raises(ValueError):
        x.audit([7.9, float("nan"), 2300])
    with pytest.raises(KeyError):
        audit_cycle(9999, cycles=c)
