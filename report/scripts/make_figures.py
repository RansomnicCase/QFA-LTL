"""Generate the data figures of the capstone report from the repository's
benchmark outputs (210-circuit expanded run) and the IBM hardware write-up."""
import gzip, json, sys, os
from collections import defaultdict
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RUN = os.path.join(ROOT, "outputs/stats/expanded_fake_brisbane_20261203_162050")
OUT = os.path.join(ROOT, "report/figures")

plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Times New Roman", "Nimbus Roman", "DejaVu Serif"],
    "font.size": 9, "axes.titlesize": 9.5, "axes.labelsize": 9, "legend.fontsize": 8,
    "xtick.labelsize": 8, "ytick.labelsize": 8, "axes.spines.top": False,
    "axes.spines.right": False, "axes.edgecolor": "#666666", "axes.linewidth": 0.6,
    "xtick.color": "#444444", "ytick.color": "#444444", "grid.color": "#e2e2e2",
    "grid.linewidth": 0.5, "savefig.bbox": "tight", "savefig.pad_inches": 0.03,
})
BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED = (
    "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647")
GRAY, LGRAY, INK = "#8a8a8a", "#c4c4c4", "#191919"

spec = json.load(open(os.path.join(RUN, "summary.json")))["spec"]
recs = [json.loads(l) for l in gzip.open(os.path.join(RUN, "records.jsonl.gz"), "rt")]

def save(fig, name):
    fig.savefig(os.path.join(OUT, name + ".pdf")); plt.close(fig)

# ---- 1. operating points (4096 shots, pooled, cluster-bootstrap CIs) -------------
pts = [  # name, recall, lo, hi, ff, lo, hi, role
    ("Calibrated survival anchor (ours)", .781, .714, .842, .020, .000, .046, "ours"),
    ("Derived anchor (ours)", .766, .700, .828, .052, .000, .115, "ours2"),
    ("Golden-reference PI", .791, .727, .851, .035, .021, .051, "base"),
    ("Wilson (held-out)", .732, .663, .798, .000, .000, .000, "base"),
    ("Hoeffding (held-out)", .724, .656, .791, .000, .000, .000, "base"),
    ("Fixed 0.15", .313, .239, .380, .000, .000, .000, "base"),
    ("Compiled-volume ablation", .632, .556, .706, .000, .000, .000, "abl"),
    ("Differential-probe ablation", .941, .904, .973, .856, .742, .950, "abl"),
    ("No-ZKC ablation", .962, .932, .988, .950, .883, .998, "abl"),
]
colr = {"ours": BLUE, "ours2": VIOLET, "base": GRAY, "abl": ORANGE}
fig, axes = plt.subplots(1, 2, figsize=(6.4, 3.0), sharey=True)
names = [p[0] for p in pts]; yy = np.arange(len(pts))
for ax, k, title in [(axes[0], 1, "Bug-detection recall (higher is better)"), (axes[1], 4, "False-failure rate (lower is better)")]:
    for i, p in enumerate(pts):
        v, lo, hi = p[k], p[k+1], p[k+2]; c = colr[p[7]]
        ax.plot([lo, hi], [i, i], color=c, lw=2.2, alpha=0.45, solid_capstyle="round", zorder=2)
        ax.scatter(v, i, s=34, color=c, edgecolor="white", lw=0.8, zorder=3)
        ax.text(v, i - 0.32, f"{v:.3f}", ha="center", fontsize=6.8, color="#444444")
    ax.set_title(title); ax.set_xlim(-0.02, 1.02); ax.grid(True, axis="x", zorder=0)
axes[0].set_yticks(yy, names); axes[0].invert_yaxis()
axes[1].axvspan(-0.02, 0.10, color="#eef5fd", zorder=0)
save(fig, "fig_operating_points")

# ---- 2. recall by effect size ---------------------------------------------------
bins = ["(0.05, 0.20]\nn=2", "(0.20, 0.50]\nn=58", "(0.50, 1.00]\nn=72"]
series = [("Calibrated survival (ours)", [1.0, .900, 1.0], BLUE), ("Derived anchor (ours)", [.5, .885, 1.0], VIOLET),
          ("Wilson (held-out)", [0, .815, 1.0], GRAY), ("Fixed 0.15", [0, 0, .708], LGRAY)]
fig, ax = plt.subplots(figsize=(6.0, 2.7))
x = np.arange(len(bins)); w = 0.19
for i, (n, v, c) in enumerate(series):
    ax.bar(x + (i-1.5)*w, v, w*0.9, color=c, label=n, zorder=3)
ax.set_xticks(x, bins); ax.set_ylim(0, 1.08); ax.set_ylabel("Recall (4096 shots)")
ax.set_xlabel("Effect size: total-variation distance of the fault from the correct output")
ax.grid(True, axis="y", zorder=0); ax.legend(ncol=4, loc="upper center", bbox_to_anchor=(0.5, 1.17), frameon=False)
save(fig, "fig_recall_tvd")

# ---- 3. suite composition --------------------------------------------------------
fams = ["grover", "dj", "ghz", "adder", "qpe", "bv", "qaoa", "qft"]
comp = defaultdict(lambda: defaultdict(int))
for k, v in spec.items():
    cls = v.get("mutant_class", "correct")
    if cls == "noise": cls = "invisible"
    comp[v["family"]][cls] += 1
classes = [("correct", "Correct program", BLUE), ("logic", "Detectable fault", ORANGE),
           ("invisible", "Measurement-invisible fault", LGRAY), ("equivalent", "Equivalent mutant", AQUA)]
fig, ax = plt.subplots(figsize=(6.0, 2.6))
left = np.zeros(len(fams))
for key, lab, c in classes:
    vals = np.array([comp[f][key] for f in fams])
    ax.barh(fams, vals, left=left, color=c, label=lab, edgecolor="white", linewidth=1.2, zorder=3)
    left += vals
for i, t in enumerate(left): ax.text(t + 0.4, i, str(int(t)), va="center", fontsize=7.5, color="#444444")
ax.invert_yaxis(); ax.set_xlabel("Number of circuits"); ax.grid(True, axis="x", zorder=0)
ax.legend(ncol=4, loc="upper center", bbox_to_anchor=(0.5, 1.16), frameon=False, fontsize=7.5)
save(fig, "fig_suite")
print("suite totals", {f: dict(comp[f]) for f in fams})

# ---- 4. survival vs compiled 2q gates (correct programs, 4096 shots) ----------------
corr = [r for r in recs if r["shots"] == 4096 and r["strategy"] == "derived" and r["mutant_class"] == "correct"]
fam_col = dict(zip(fams, [BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED]))
fig, ax = plt.subplots(figsize=(6.2, 3.3))
g_all, s_all = [], []
for r in corr:
    sp = spec[r["circuit"]]
    if len(sp["targets"]) >= 2 ** sp["n_bits"]: continue
    s = r["metric"] / sp["p_ideal"]
    g_all.append((r["n_2q_transpiled"], sp["n_bits"])); s_all.append(s)
    ax.scatter(r["n_2q_transpiled"], s, s=9, color=fam_col[sp["family"]], alpha=0.55, lw=0, zorder=3)
G = np.array(g_all, float); y = np.log(np.array(s_all))
beta = np.linalg.lstsq(G, y, rcond=None)[0]
gg = np.linspace(0, G[:, 0].max() + 3, 100)
eps = np.mean([r["eps"] for r in corr]); ge = np.mean([r["gate_error"] for r in corr]); ro = np.mean([r["readout_error"] for r in corr])
nb = np.median(G[:, 1])
ax.plot(gg, (1 - eps) ** gg, color=INK, ls=":", lw=1.4, label=f"Bell loss charged per compiled gate (ε={eps:.3f})")
ax.plot(gg, (1 - ge) ** gg * (1 - ro) ** nb, color=ORANGE, ls="--", lw=1.4, label="Differential probe (gate + readout)")
ax.plot(gg, np.exp(beta[0] * gg + beta[1] * nb), color=BLUE, lw=1.8, label=f"Fitted survival model ({-beta[0]*100:.2f}%/gate, {-beta[1]*100:.2f}%/bit)")
fam_handles = [ax.scatter([], [], s=18, color=fam_col[f]) for f in fams]
ax.set_ylim(0, 1.1); ax.set_xlim(0, gg.max())
ax.set_xlabel("Two-qubit gates after transpilation to FakeBrisbane"); ax.set_ylabel("Observed / ideal target mass")
ax.grid(True, zorder=0)
h, l = ax.get_legend_handles_labels()
fig.legend(h, l, fontsize=7.5, ncol=1, loc="upper center", bbox_to_anchor=(0.5, -0.0), frameon=False)
ax.legend(fam_handles, fams, title="Family", title_fontsize=7.5, fontsize=7.5, loc="center left",
          bbox_to_anchor=(1.01, 0.5), frameon=False, handletextpad=0.3)
save(fig, "fig_survival")
print("fit beta", beta, "eps", eps, "gate", ge, "ro", ro, "n", len(s_all))

# ---- 5. safety margin of correct programs: metric - threshold ----------------------
fig, axes = plt.subplots(1, 2, figsize=(6.4, 2.9), sharey=True)
for ax, strat, title in [(axes[0], "derived", "Derived anchor"), (axes[1], "calibrated", "Calibrated survival anchor")]:
    rows = [r for r in recs if r["shots"] == 4096 and r["strategy"] == strat and r["mutant_class"] == "correct"]
    for i, f in enumerate(fams):
        m = [r["metric"] - r["threshold"] for r in rows if spec[r["circuit"]]["family"] == f]
        jit = (np.random.default_rng(i).random(len(m)) - 0.5) * 0.5
        bad = np.array(m) < 0
        ax.scatter(np.array(m)[~bad], i + jit[~bad], s=6, color=fam_col[f], alpha=0.5, lw=0, zorder=3)
        ax.scatter(np.array(m)[bad], i + jit[bad], s=10, color=RED, marker="x", lw=0.8, zorder=4)
    ax.axvline(0, color=INK, lw=0.8); ax.set_title(title)
    ax.set_yticks(range(len(fams)), fams); ax.grid(True, axis="x", zorder=0)
    ax.set_xlabel("Metric − threshold (× = false failure)")
axes[0].invert_yaxis()
save(fig, "fig_margin")

# ---- 6. IBM hardware per family (5 reps, device probe) -----------------------------
hw_f = ["bv", "dj", "grover", "qaoa", "ghz", "qft"]
mar = {"bv": (5, 15), "dj": (5, 15), "grover": (5, 15), "qaoa": (5, 15), "ghz": (0, 7), "qft": (5, 0)}
fez = {"bv": (5, 15), "dj": (5, 15), "grover": (5, 15), "qaoa": (5, 12), "ghz": (5, 5), "qft": (5, 0)}
fig, axes = plt.subplots(1, 2, figsize=(6.4, 2.6), sharey=True)
x = np.arange(len(hw_f)); w = 0.36
for ax, idx, title, den in [(axes[0], 0, "Correct circuits passed (of 5 runs)", 5), (axes[1], 1, "Faulty runs caught (of 15)", 15)]:
    a = [mar[f][idx] / den for f in hw_f]; b = [fez[f][idx] / den for f in hw_f]
    ax.bar(x - w/2, a, w*0.92, color=BLUE, label="ibm_marrakesh", zorder=3)
    ax.bar(x + w/2, b, w*0.92, color=ORANGE, label="ibm_fez", zorder=3)
    for xi, v in zip(list(x - w/2) + list(x + w/2), a + b):
        if v == 0: ax.text(xi, 0.02, "0", ha="center", va="bottom", fontsize=7, color=INK)
    ax.set_xticks(x, hw_f); ax.set_title(title, pad=4); ax.grid(True, axis="y", zorder=0); ax.set_ylim(0, 1.05)
axes[0].set_ylabel("Fraction")
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, ncol=2, loc="lower center", bbox_to_anchor=(0.5, 1.0), frameon=False, fontsize=8,
           handlelength=1.2, columnspacing=1.8)
save(fig, "fig_hardware")

# ---- 7. layout-aware probe negative result ----------------------------------------
fig, ax = plt.subplots(figsize=(5.2, 2.5))
labels = ["marrakesh\ndevice probe", "marrakesh\nlayout probe", "fez\ndevice probe", "fez\nlayout probe"]
rec = [70/90, 60/90, 70/90, 61/90]; lo = [.682, .564, .682, .576]; hi = [.851, .755, .851, .765]
cols = [BLUE, LGRAY, BLUE, LGRAY]
ax.bar(range(4), rec, 0.6, color=cols, zorder=3,
       yerr=[np.array(rec)-np.array(lo), np.array(hi)-np.array(rec)], capsize=3, error_kw=dict(lw=0.8))
for i, v in enumerate(rec): ax.text(i, 0.05, f"{v*100:.1f}%", ha="center", color="white", fontsize=8, zorder=4)
ax.set_xticks(range(4), labels); ax.set_ylabel("Recall (90 faulty runs)"); ax.set_ylim(0, 1)
ax.grid(True, axis="y", zorder=0)
save(fig, "fig_layout_probe")
