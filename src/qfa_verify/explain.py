"""Plain-language explanations of a verification verdict.

`explain_verdict(report)` turns the dict returned by
`UniversalVerifier.verify` into a structured explanation a person can read
without knowing the method: what was measured, how the noise-adjusted anchor
was built, why the verdict came out the way it did, how close it was, and
which caveats apply. Every number in the text comes from the report itself;
nothing here re-runs or re-derives the verdict.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

METRIC_LABELS = {
    "probability": "probability of the target state",
    "parity": "combined probability of the target states",
    "expectation": "Z-expectation value",
}


def _fmt(x: Optional[float], nd: int = 4) -> str:
    if x is None:
        return "n/a"
    return f"{x:.{nd}f}"


def _ket_list(target: Any) -> str:
    if target is None or target == "":
        return ""
    items = target if isinstance(target, (list, tuple)) else str(target).split(",")
    return " + ".join(f"|{str(t).strip()}⟩" for t in items if str(t).strip())


def _strength(z_dist: float) -> str:
    """Bucket the distance between the measurement and the anchor."""
    if z_dist >= 3:
        return "clear"
    if z_dist >= 1:
        return "moderate"
    return "marginal"


def explain_verdict(report: Dict[str, Any], target: Any = None) -> Dict[str, Any]:
    """Build a structured explanation for one verification report.

    Returns a dict with:
      headline   one sentence: verdict and the comparison that decided it
      summary    two or three sentences in plain language
      steps      ordered list of {title, detail} describing the pipeline
      margin     numeric closeness of the decision
      flip       what would have changed the verdict
      caveats    list of strings that limit what the verdict means
    """
    verdict = str(report.get("verdict", "")).lower()
    passed = verdict == "pass"
    value = float(report.get("metric_value", 0.0))
    anchor = float(report.get("threshold", 0.0))
    eps = report.get("calibration_loss")
    shots = int(report.get("shots") or 1024)
    noise = float(report.get("adversarial_noise") or 0.0)
    details = report.get("anchor_details") or {}
    method = details.get("method", report.get("anchor_method", "derived"))
    parsed = report.get("spec_parsed") or {}
    pred = parsed.get("predicate") or {}
    comparison = pred.get("comparison", ">")
    upper = comparison in ("<", "<=")
    spec_t = pred.get("threshold")
    spec = report.get("spec", "")
    metric_type = report.get("metric_type") or pred.get("type") or "probability"
    if metric_type not in METRIC_LABELS:
        metric_type = "probability"
    metric_label = METRIC_LABELS[metric_type]
    kets = _ket_list(target if target is not None else pred.get("bases") or pred.get("basis"))
    what = f"{metric_label} {kets}".strip() if metric_type != "expectation" else metric_label

    # --- closeness of the decision -------------------------------------
    gap = (anchor - value) if upper else (value - anchor)  # >0 means pass side
    # Shot-noise standard error at the anchor: how much a run sitting exactly
    # on the anchor would scatter. Using the anchor (not the measured value)
    # keeps the scale meaningful when the measurement is near 0 or 1.
    p_for_se = min(max(anchor, 1e-3), 1 - 1e-3) if metric_type != "expectation" else None
    se = math.sqrt(p_for_se * (1 - p_for_se) / shots) if p_for_se is not None else None
    z_dist = abs(gap) / se if se else None
    shots_to_flip = int(math.ceil(abs(gap) * shots)) if metric_type != "expectation" else None

    rel = "at or below" if upper else "at or above"
    side = "stayed" if passed else "did not stay"
    headline = (
        f"{verdict.upper()}: the measured {what} was {_fmt(value)}, "
        f"{'which is' if passed else 'which is not'} {rel} the noise-adjusted anchor of {_fmt(anchor)}."
    )

    # --- steps ----------------------------------------------------------
    steps: List[Dict[str, str]] = []
    steps.append({
        "title": "Read the specification",
        "detail": (
            f"`{spec}` asks that the {what} be "
            f"{'below' if upper else 'above'} {spec_t} on an ideal machine. "
            f"Real hardware is noisy, so that number is not used as the cut-off directly."
        ),
    })
    if eps is not None:
        steps.append({
            "title": "Measure the noise (calibration probe)",
            "detail": (
                f"A two-qubit Bell-state probe ran on the same physical qubits the circuit uses. "
                f"It lost {float(eps) * 100:.2f}% of its fidelity, so ε = {_fmt(float(eps))}."
            ),
        })
    if method == "derived":
        V = details.get("effective_volume")
        f = details.get("survival")
        p_ideal = details.get("p_ideal")
        src = details.get("p_ideal_source", "spec")
        src_text = ("the known-correct reference circuit" if src == "reference"
                    else "the specification's own threshold")
        steps.append({
            "title": "Size up the circuit",
            "detail": (
                f"After compiling for the device, the circuit has {details.get('n_2q')} two-qubit gate{'' if details.get('n_2q') == 1 else 's'} "
                f"on a {details.get('width')}-qubit register, giving an effective volume "
                f"V = {details.get('n_2q')} + 0.1 × {details.get('width')} = {_fmt(V, 2)}."
            ),
        })
        if upper:
            steps.append({
                "title": "Build the anchor",
                "detail": (
                    f"Noise pushes this quantity up, toward its fully scrambled value "
                    f"{_fmt(details.get('p_uniform'))}. With survival (1 − ε)^V = {_fmt(f)}, a correct "
                    f"circuit should read about {_fmt(details.get('expected_upper'))}. Adding a "
                    f"95% shot-noise margin of {_fmt(details.get('margin_upper'))} for {shots} shots "
                    f"gives the anchor {_fmt(anchor)}."
                ),
            })
        else:
            steps.append({
                "title": "Build the anchor",
                "detail": (
                    f"The ideal value {_fmt(p_ideal)} comes from {src_text}. Noise is expected to keep "
                    f"(1 − ε)^V = {_fmt(f)} of it, so a correct circuit should read about "
                    f"{_fmt(details.get('expected'))}. Subtracting a 95% shot-noise margin of "
                    f"{_fmt(details.get('margin'))} for {shots} shots gives the anchor {_fmt(anchor)}."
                ),
            })
    elif method == "legacy_fallback":
        steps.append({
            "title": "Build the anchor",
            "detail": (
                "The exact ideal value could not be computed for this circuit "
                f"({details.get('reason', 'too large')}), so the older heuristic anchor "
                f"max(0.10, 0.98 × (1 − ε)^V) = {_fmt(anchor)} was used."
            ),
        })
    else:
        steps.append({
            "title": "Build the anchor",
            "detail": f"The legacy heuristic anchor max(0.10, 0.98 × (1 − ε)^V) gave {_fmt(anchor)}.",
        })
    if noise > 0:
        steps.append({
            "title": "Inject extra noise",
            "detail": (
                f"You asked for {noise * 100:.0f}% adversarial gate errors on top of the device noise. "
                "The anchor does not know about these, so it measures whether the verifier catches them."
            ),
        })
    steps.append({
        "title": "Run and compare",
        "detail": (
            f"The circuit ran for {shots} shots and gave {_fmt(value)}. "
            f"The measurement {side} {'under' if upper else 'over'} the anchor, so the verdict is {verdict.upper()}."
        ),
    })

    # --- flip hint ------------------------------------------------------
    if metric_type == "expectation":
        flip = (f"The verdict would flip if the expectation value moved by {_fmt(abs(gap))} "
                f"{'up' if passed != upper else 'down'}.")
    else:
        direction = ("rose" if upper else "fell") if passed else ("fell" if upper else "rose")
        flip = (f"The verdict would flip if the measured value {direction} by {_fmt(abs(gap))}, "
                f"about {shots_to_flip} of {shots} shots.")

    strength = _strength(z_dist) if z_dist is not None else None

    # --- caveats --------------------------------------------------------
    caveats: List[str] = []
    ideal_check = details.get("ideal_check") or {}
    static_fail = ideal_check.get("satisfies_spec") is False
    if static_fail:
        caveats.append(
            f"Even a perfect, noiseless run of this circuit gives {_fmt(ideal_check.get('p_ideal_self'))}, "
            f"which already misses the specification's bound of {spec_t}. The circuit or the "
            "specification is wrong, independent of noise."
        )
    if strength == "marginal":
        caveats.append(
            "The measurement sits within one standard error of the anchor, so a rerun "
            "could reasonably give the other verdict. More shots would settle it."
        )
    if metric_type in ("probability", "parity"):
        caveats.append(
            "This check looks only at measured probabilities. Faults that change phases but "
            "not the output distribution (for example in QFT-style circuits) are invisible to it."
        )
    if method == "derived" and details.get("p_ideal_source") == "spec":
        caveats.append(
            "The ideal value comes from the specification's threshold, so the anchor is only as "
            "good as that number. Supplying a known-correct reference circuit is stricter."
        )

    # --- summary --------------------------------------------------------
    if passed:
        summary = (
            "The circuit behaved as the specification requires once the device's measured noise is "
            "taken into account."
            + (f" It cleared the anchor by {z_dist:.1f} standard errors, a {strength} pass."
               if z_dist is not None else "")
        )
    else:
        cause = ("The extra noise you injected is the most likely cause."
                 if noise > 0 else
                 ("The circuit itself does not meet the specification." if static_fail else
                  "The shortfall is larger than the device's measured noise explains, which points to a "
                  "fault in the circuit."))
        summary = (
            f"The circuit's output missed the noise-adjusted anchor"
            f"{f' by {z_dist:.1f} standard errors' if z_dist is not None else ''}. {cause}"
        )

    return {
        "headline": headline,
        "summary": summary,
        "steps": steps,
        "margin": {
            "gap": gap,
            "standard_error": se,
            "standard_errors": z_dist,
            "strength": strength,
            "shots_to_flip": shots_to_flip,
        },
        "flip": flip,
        "caveats": caveats,
    }
