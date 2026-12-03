"""Regression tests: no temporal verdict may hinge on a single early shot."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.qfa_verify.ltl.parser import parse_ltl
from src.qfa_verify.qfa.spec_automaton import SpecQFABuilder
from src.qfa_verify.monitoring.temporal_monitor import TemporalMonitor


def _monitor(spec_str, target, threshold, comparison='>', **kw):
    return TemporalMonitor(SpecQFABuilder.from_ltl(parse_ltl(spec_str)),
                           target, threshold, comparison, **kw)


def test_F_not_satisfied_by_one_early_hit():
    m = _monitor("F(prob(|11>) > 0.9)", '11', 0.9)
    ok, _ = m.process_trace(['11'] + ['00'] * 999)
    assert not ok


def test_G_not_violated_by_one_early_miss():
    m = _monitor("G(prob(|11>) > 0.5)", '11', 0.5)
    ok, _ = m.process_trace(['00'] + ['11'] * 999)
    assert ok


def test_F_satisfied_by_sustained_evidence():
    m = _monitor("F(prob(|11>) > 0.9)", '11', 0.9, window_size=100)
    ok, _ = m.process_trace(['00'] * 500 + ['11'] * 200)
    assert ok


def test_G_violated_by_sustained_burst():
    m = _monitor("G(prob(|00>) < 0.10)", '00', 0.10, comparison='<', window_size=100)
    ok, _ = m.process_trace(['11'] * 800 + ['00'] * 300)
    assert not ok


def test_no_letters_before_min_samples():
    m = _monitor("F(prob(|11>) > 0.5)", '11', 0.5, min_samples=50)
    _, hist = m.process_trace(['11'] * 49)
    assert hist == []


def test_bounded_F_counts_decided_letters():
    # 3 decided windows of 10 shots, all unsat -> F<=2 fails at its bound.
    m = _monitor("F<=2(prob(|11>) > 0.5)", '11', 0.5, window_size=10)
    ok, hist = m.process_trace(['00'] * 12)
    assert not ok and len(hist) == 3
