"""
figures.py
==========
Renders every figure of the paper from the JSON files in research/results
(nothing is typed in by hand).  Output: research/figures/fig*.png at 600 dpi,
sized for the 12.2 cm text width of the Springer LNCS proceedings layout.

    python -m research.figures
"""

import json
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import networkx as nx  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND)
RESULTS = os.path.join(BACKEND, "research", "results")
FIGS = os.path.join(BACKEND, "research", "figures")

# Validated categorical order (dataviz reference palette, light mode):
# CVD-adjacent dE >= 11.8, normal-vision dE >= 20.5.  Low-contrast slots are
# relieved by legends, direct labels and the numeric tables in the paper.
C = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
BLUE_RAMP = ["#eef5fd", "#cfe2f9", "#9fc5f2", "#5f9fe9", "#257de0", "#1a5aa6"]
HATCH = ["", "//", "..", "xx", "\\\\"]
W = 4.8  # inches = 12.2 cm

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 7.5, "axes.titlesize": 8,
    "axes.labelsize": 7.5, "xtick.labelsize": 7, "ytick.labelsize": 7,
    "legend.fontsize": 6.8, "axes.edgecolor": INK2, "axes.labelcolor": INK,
    "xtick.color": INK2, "ytick.color": INK2, "text.color": INK,
    "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 0.6,
    "xtick.major.width": 0.6, "ytick.major.width": 0.6, "hatch.linewidth": 0.5,
    "savefig.dpi": 600, "savefig.bbox": "tight", "savefig.pad_inches": 0.02,
})


def load(name):
    with open(os.path.join(RESULTS, name), encoding="utf8") as f:
        return json.load(f)


def save(fig, name):
    os.makedirs(FIGS, exist_ok=True)
    fig.savefig(os.path.join(FIGS, name))
    plt.close(fig)
    print("wrote", name)


def ygrid(ax):
    ax.yaxis.grid(True, color=GRID, linewidth=0.5)
    ax.set_axisbelow(True)


# ----------------------------------------------------------------------------
# Fig. 1  System architecture
# ----------------------------------------------------------------------------
def box(ax, x, y, w, h, text, fc="#ffffff", ec=INK2, fs=6.6, bold=False, lw=0.7):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.004,rounding_size=0.012",
                                fc=fc, ec=ec, lw=lw))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
            fontweight="bold" if bold else "normal", linespacing=1.15)


def arrow(ax, p, q, style="-|>", color=INK2, lw=0.7, rad=0.0, ls="-"):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=6, color=color, lw=lw,
                                 connectionstyle=f"arc3,rad={rad}", linestyle=ls,
                                 shrinkA=0, shrinkB=0))


def fig_architecture():
    fig, ax = plt.subplots(figsize=(W, 2.9))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    light, core, ext = "#f3f3f3", "#eef5fd", "#fff4e8"
    fs = 5.3

    box(ax, 0.02, 0.905, 0.96, 0.075, "Learner interface (React + Vite): answers, response latency, PDF uploads",
        fc=light, fs=fs)
    box(ax, 0.02, 0.785, 0.96, 0.085, "Flask REST API + Age-Aware Adaptive Policy Layer,  C(u)  (Eq. 1)",
        fc=core, fs=5.9, bold=True)
    # group frames
    for x0, title in ((0.02, "LLM agents"), (0.51, "adaptive core (no LLM calls)")):
        ax.add_patch(FancyBboxPatch((x0, 0.355), 0.47, 0.40, boxstyle="round,pad=0.004,rounding_size=0.015",
                                    fc="none", ec=INK2, lw=0.5, ls=(0, (3, 2))))
        ax.text(x0 + 0.015, 0.732, title, ha="left", va="center", fontsize=5.8, color=INK2, style="italic")
    bw, bh = 0.13, 0.13
    NL = chr(10)
    for text, x, y in (("AI Tutor" + NL + "(KG retrieval)", 0.035, 0.535),
                       ("Emotional" + NL + "Agent", 0.185, 0.535),
                       ("Study Buddy" + NL + "(PDF → quiz)", 0.335, 0.535),
                       ("Roadmap" + NL + "Agent", 0.11, 0.375),
                       ("Graph" + NL + "Agent", 0.26, 0.375)):
        box(ax, x, y, bw, bh, text, fs=fs)
    cw = 0.195
    box(ax, 0.525, 0.535, cw, bh, "Affective Analyzer" + NL + "Risk(u)  (Eq. 2)", fc=core, fs=fs)
    box(ax, 0.77, 0.535, cw, bh, "Intervention Engine" + NL + "Q-learning  (Eq. 3)", fc=core, fs=fs)
    box(ax, 0.525, 0.375, cw, bh, "Knowledge Graph" + NL + "S_ij, IPS  (Eqs. 4–5)", fc=core, fs=fs)
    box(ax, 0.77, 0.375, cw, bh, "GRL Path Planner" + NL + "Q = wᵀφ  (Eqs. 6–7)", fc=core, fs=fs)
    box(ax, 0.02, 0.165, 0.47, 0.135,
        NL.join(["GeminiClient resilience layer", "time-gap smoother (Eq. 8), quota-aware retry,",
                 "JSON extraction + schema check (Alg. 1)"]), fc=ext, fs=fs)
    box(ax, 0.51, 0.165, 0.47, 0.135,
        NL.join(["PostgreSQL via SQLAlchemy", "profiles, interactions, study plans,",
                 "Q-table and GRL weights (JSON)"]), fc=light, fs=fs)
    box(ax, 0.105, 0.015, 0.30, 0.075, "Gemini 2.5 Flash-Lite API", ec=C[1], lw=0.9, fs=fs)

    arrow(ax, (0.5, 0.905), (0.5, 0.87), style="<|-|>")
    arrow(ax, (0.255, 0.785), (0.255, 0.755), style="<|-|>")
    arrow(ax, (0.745, 0.785), (0.745, 0.755), style="<|-|>")
    arrow(ax, (0.725, 0.60), (0.77, 0.60))
    arrow(ax, (0.725, 0.44), (0.77, 0.44))
    arrow(ax, (0.255, 0.355), (0.255, 0.30), style="<|-|>")
    arrow(ax, (0.745, 0.355), (0.745, 0.30), style="<|-|>")
    arrow(ax, (0.255, 0.165), (0.255, 0.09), style="<|-|>", color=C[1], lw=0.9)
    # chosen intervention is rendered by the Emotional Agent
    ax.plot([0.8675, 0.8675, 0.25], [0.665, 0.695, 0.695], color=C[0], ls="--", lw=0.8)
    arrow(ax, (0.25, 0.695), (0.25, 0.668), color=C[0], lw=0.8)
    ax.text(0.40, 0.703, "selected intervention", fontsize=5.0, color=C[0], ha="center", va="bottom")
    save(fig, "fig1_architecture.png")


# ----------------------------------------------------------------------------
# Fig. 2  Affective state transition diagram
# ----------------------------------------------------------------------------
def fig_affect_states():
    fig, ax = plt.subplots(figsize=(W, 2.25))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    pos = {"Engaged": (0.5, 0.80), "Confused": (0.16, 0.30), "Frustrated": (0.5, 0.14), "Bored": (0.84, 0.30)}
    fills = {"Engaged": "#e6f7ef", "Confused": "#eef5fd", "Frustrated": "#fdeceb", "Bored": "#fdf4e0"}
    for name, (x, y) in pos.items():
        ax.add_patch(FancyBboxPatch((x - 0.095, y - 0.075), 0.19, 0.15,
                                    boxstyle="round,pad=0.004,rounding_size=0.05",
                                    fc=fills[name], ec=INK2, lw=0.8))
        ax.text(x, y, name, ha="center", va="center", fontsize=7.4, fontweight="bold")

    def lab(x, y, t, color=INK):
        ax.text(x, y, t, ha="center", va="center", fontsize=6.2, color=color,
                bbox=dict(fc="white", ec="none", pad=0.6))

    # natural transitions (solid)
    arrow(ax, (0.41, 0.74), (0.20, 0.38), rad=0.15)
    lab(0.22, 0.62, "errors increase")
    arrow(ax, (0.22, 0.225), (0.405, 0.13), rad=0.15)
    lab(0.25, 0.12, "repeated errors")
    arrow(ax, (0.59, 0.74), (0.80, 0.38), rad=-0.15)
    lab(0.78, 0.62, "task too easy /\nfatigue")
    arrow(ax, (0.595, 0.13), (0.78, 0.225), rad=0.15)
    lab(0.76, 0.12, "disengagement")
    # interventions (dashed, back to engaged)
    blue = C[0]
    arrow(ax, (0.25, 0.36), (0.43, 0.72), rad=0.12, color=blue, ls="--", lw=0.8)
    lab(0.40, 0.50, "hint", blue)
    arrow(ax, (0.5, 0.215), (0.5, 0.725), color=blue, ls="--", lw=0.8)
    lab(0.5, 0.40, "mind game /\nbreak", blue)
    arrow(ax, (0.75, 0.36), (0.57, 0.72), rad=-0.12, color=blue, ls="--", lw=0.8)
    lab(0.60, 0.50, "challenge", blue)
    ax.text(0.0, 0.98, "solid: observed transitions   dashed: rule-based interventions "
            "(the Q-learning engine may choose any of 8 actions)", fontsize=5.8, color=INK2, va="top")
    save(fig, "fig2_affect_states.png")


# ----------------------------------------------------------------------------
# Fig. 3  Sample knowledge graph with IPS and the deployed GRL plan
# ----------------------------------------------------------------------------
def fig_knowledge_graph(domain="data_science"):
    from modules.graph_rl_planner import DEFAULT_WEIGHTS_PATH, GraphContext, GraphRLPlanner
    from modules.knowledge_graph import KnowledgeGraph

    G = KnowledgeGraph(domain).graph
    ctx = GraphContext(G)
    order = None
    if os.path.exists(DEFAULT_WEIGHTS_PATH):
        order = GraphRLPlanner.load().plan_order(G)
    import textwrap

    gens = list(nx.topological_generations(G))
    pos = {}
    for i, gen in enumerate(gens):
        gen = sorted(gen)
        for j, n in enumerate(gen):
            pos[n] = (i * 1.0, -(j - (len(gen) - 1) / 2) * 1.0)
    if domain == "data_science":   # hand-tuned layered layout without edge crossings
        pos.update({"python_basics": (0, 0), "numpy_basics": (1, 0), "pandas_intro": (2, 0),
                    "data_cleaning": (3, 0.5), "matplotlib_plotting": (3, -0.5), "linear_regression": (4, 0),
                    "logistic_regression": (5, 0), "model_evaluation": (6, 0),
                    "statistics_101": (3.15, 1.3), "probability_basics": (4.55, 1.3)})
    labels = {"python_basics": "Python|Basics", "numpy_basics": "NumPy|Arrays", "pandas_intro": "Pandas|DataFrames",
              "data_cleaning": "Data|Cleaning", "matplotlib_plotting": "Visualization|(Matplotlib)",
              "statistics_101": "Descriptive|Statistics", "probability_basics": "Probability|Theory",
              "linear_regression": "Linear|Regression", "logistic_regression": "Logistic|Regression",
              "model_evaluation": "Evaluation|Metrics"}
    fig, ax = plt.subplots(figsize=(W, 1.95))
    vmax = max(1e-9, max(ctx.ips.values()))
    rank = {n: i + 1 for i, n in enumerate(order)} if order else {}
    for u, v in G.edges():
        ax.add_patch(FancyArrowPatch(pos[u], pos[v], arrowstyle="-|>", mutation_scale=5, color=INK2, lw=0.6,
                                     shrinkA=15, shrinkB=15, connectionstyle="arc3,rad=0.0", zorder=1))
    for n, (x, y) in pos.items():
        shade = BLUE_RAMP[min(5, int(round(ctx.ips[n] / vmax * 4)) + 1)] if ctx.ips[n] > 0 else BLUE_RAMP[0]
        if domain == "data_science" and n in labels:
            name = labels[n].replace("|", "\n")
        else:
            name = "\n".join(textwrap.wrap(G.nodes[n].get("name", n), 13, break_long_words=False)[:2])
        dark = ctx.ips[n] / vmax > 0.6
        ax.text(x, y, name, ha="center", va="center", fontsize=4.9, color="white" if dark else INK, zorder=3,
                linespacing=1.05,
                bbox=dict(boxstyle="round,pad=0.35,rounding_size=0.35", fc=shade, ec=INK2, lw=0.5))
        ax.text(x, y + (0.36 if y > 1 else -0.36), f"IPS {ctx.ips[n]:.2f}" + (f" · #{rank[n]}" if n in rank else ""),
                ha="center", va="center", fontsize=4.6, color=INK2, zorder=3)
    ys = [p[1] for p in pos.values()]
    ax.set_xlim(-0.55, len(gens) - 0.45)
    ax.set_ylim(min(ys) - 0.5, max(ys) + 0.5)
    ax.axis("off")
    save(fig, "fig3_knowledge_graph.png")


# ----------------------------------------------------------------------------
# Fig. 4  Lesson readability vs C(u)  (live Gemini outputs)
# ----------------------------------------------------------------------------
def fig_readability():
    r = load("llm_results.json")["live"]
    rd = r["readability"]
    keys = sorted(rd, key=float)
    fig, ax = plt.subplots(figsize=(W * 0.62, 1.9))
    xs = [float(k) for k in keys]
    for k in keys:
        vals = rd[k]["fk_values"]
        ax.scatter([float(k)] * len(vals), vals, s=12, color=C[0], alpha=0.55, lw=0, zorder=3)
    ax.plot(xs, [rd[k]["fk_mean"] for k in keys], color=C[0], lw=1.6, marker="o", ms=4.2,
            markeredgecolor="white", markeredgewidth=0.8, zorder=4)
    for k in keys:
        ax.annotate(f"{rd[k]['fk_mean']:.1f}", (float(k), rd[k]["fk_mean"]), textcoords="offset points",
                    xytext=(0, 7), ha="center", fontsize=6.2, color=INK,
                    bbox=dict(fc="white", ec="none", pad=0.3))
    ax.set_xlabel("requested developmental complexity C(u)")
    ax.set_ylabel("Flesch–Kincaid grade")
    ax.set_xticks(xs)
    ygrid(ax)
    n = sum(rd[k]["n"] for k in keys)
    ax.set_title(f"AI Tutor lessons (n = {n}), Spearman ρ = {r['spearman_cu_fk']:.2f}", fontsize=7)
    save(fig, "fig4_readability.png")


# ----------------------------------------------------------------------------
# Fig. 5  Intervention policies + detector confusion matrix
# ----------------------------------------------------------------------------
POLICY_LABEL = {"cognitive_only": "cognitive only", "rules_risk_gated": "rules (risk-gated)",
                "rules_state": "rules (every step)", "q_learning": "Q-learning", "oracle": "oracle (upper bound)"}


def fig_interventions():
    a = load("affect_results.json")
    e2 = a["E2_policies"]
    pols = list(POLICY_LABEL)
    metrics = [("completion", "session\ncompletion"), ("recovery", "recovery"),
               ("neg_frac", "time in\nneg. state")]
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(W, 2.3), gridspec_kw={"width_ratios": [1.3, 1]})
    width = 0.155
    for i, p in enumerate(pols):
        xs = np.arange(len(metrics)) + (i - 2) * width
        mu = [e2[p][m]["mean"] for m, _ in metrics]
        ci = [e2[p][m]["ci95"] for m, _ in metrics]
        ax.bar(xs, mu, width * 0.9, color=C[i], hatch=HATCH[i], edgecolor="white", linewidth=0.4,
               yerr=ci, error_kw=dict(lw=0.6, capsize=1.2, ecolor=INK), label=POLICY_LABEL[p], zorder=3)
    ax.set_xticks(range(len(metrics)))
    ax.set_xticklabels([t for _, t in metrics])
    ax.set_ylim(0, 1)
    ax.set_ylabel("fraction (mean ± 95% CI)")
    ygrid(ax)
    fig.legend(*ax.get_legend_handles_labels(), ncol=3, frameon=False, loc="upper center",
               bbox_to_anchor=(0.5, 1.08), columnspacing=0.9, handlelength=1.4, handletextpad=0.4)
    ax.set_title("(a) intervention policies", y=-0.33, fontsize=7)

    conf = a["E1_detection"]["confusion"]
    true_states = ["engaged", "confused", "frustrated", "bored"]
    pred = ["engaged", "confused", "frustrated", "bored", "neutral"]
    M = np.array([[conf[t][p] for p in pred] for t in true_states], dtype=float)
    M = M / M.sum(axis=1, keepdims=True)
    cmap = matplotlib.colors.LinearSegmentedColormap.from_list("b", BLUE_RAMP)
    bx.imshow(M, cmap=cmap, vmin=0, vmax=0.7, aspect="auto")
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            bx.text(j, i, f"{M[i, j]:.2f}", ha="center", va="center", fontsize=5.8,
                    color="white" if M[i, j] > 0.45 else INK)
    bx.set_xticks(range(len(pred)))
    bx.set_xticklabels(["engaged", "confused", "frustr.", "bored", "neutral"], rotation=35, ha="right",
                       rotation_mode="anchor")
    bx.set_yticks(range(len(true_states)))
    bx.set_yticklabels(true_states)
    bx.set_xlabel("analyzer label")
    bx.set_ylabel("true state")
    for s in bx.spines.values():
        s.set_visible(False)
    bx.tick_params(length=0)
    bx.set_title("(b) rule-based detector, row-normalised", y=-0.47, fontsize=7)
    fig.subplots_adjust(wspace=0.42)
    save(fig, "fig6_interventions.png")


# ----------------------------------------------------------------------------
# Fig. 6  Rate-limit simulation
# ----------------------------------------------------------------------------
STRAT_LABEL = {"none": "no control", "retry_only": "retry only", "smoother": "smoother, 1 process",
               "smoother_4w": "smoother, 4 processes", "token_bucket": "shared token bucket"}
MARK = ["o", "s", "^", "D", "v"]
LS = ["-", "--", "-", "-.", ":"]


def fig_rate_limit():
    r = load("rate_limit_results.json")["results"]
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(W, 2.0))
    for i, s in enumerate(STRAT_LABEL):
        ns = sorted(r[s], key=int)
        x = [int(n) for n in ns]
        fail = [r[s][n]["fail_rate"]["mean"] for n in ns]
        p95 = [max(1.0, r[s][n]["p95_s"]["mean"]) for n in ns]
        kw = dict(color=C[i], marker=MARK[i], ms=3.2, lw=1.2, ls=LS[i], markeredgecolor="white",
                  markeredgewidth=0.4, label=STRAT_LABEL[s])
        ax.plot(x, fail, **kw)
        bx.plot(x, p95, **kw)
    for a_ in (ax, bx):
        a_.axvline(30, color=INK2, lw=0.6, ls=":")
        a_.set_xlabel("concurrent learners N")
        ygrid(a_)
    ax.text(29.2, 0.40, "offered load =\n15 RPM quota", fontsize=5.6, color=INK2, ha="right")
    ax.set_ylabel("failed requests (fraction)")
    bx.set_ylabel("p95 latency (s, log)")
    bx.set_yscale("log")
    ax.set_title("(a) user-visible failures", y=-0.42, fontsize=7)
    bx.set_title("(b) tail latency", y=-0.42, fontsize=7)
    ax.legend(ncol=3, frameon=False, loc="upper left", bbox_to_anchor=(-0.05, 1.25), columnspacing=0.8,
              handlelength=2.2)
    fig.subplots_adjust(wspace=0.38)
    save(fig, "fig5_rate_limit.png")


# ----------------------------------------------------------------------------
# Fig. 7  Learning-path sequencing (leave-one-domain-out)
# ----------------------------------------------------------------------------
PATH_LABEL = {"random_topo": "random topological", "kahn_topo": "Kahn topological",
              "ips_review": "IPS + review (original)", "greedy_cohesion": "greedy cohesion",
              "grl": "GRL planner"}


def fig_paths():
    r = load("path_results.json")
    per_seed = r["main"]["per_seed"]
    graphs = r["graphs"]
    doms = sorted(graphs, key=lambda d: graphs[d]["nodes"])
    short = {"mathematics": "Math.", "programming": "Progr.", "data_science": "Data sci.", "biology": "Biology",
             "geography": "Geogr.", "orange": "Orange", "physics": "Physics"}
    fig, ax = plt.subplots(figsize=(W, 1.95))
    # Differences to the deterministic Kahn order (paired by seed and learner), in percentage points
    pols = [p for p in PATH_LABEL if p != "kahn_topo"]
    width = 0.19
    for k, p in enumerate(pols):
        i = list(PATH_LABEL).index(p)
        d_mu = [100 * np.mean([s[d][p]["final_mastery"] - s[d]["kahn_topo"]["final_mastery"] for s in per_seed])
                for d in doms]
        xs = np.arange(len(doms)) + (k - 1.5) * width
        ax.bar(xs, d_mu, width * 0.9, color=C[i], hatch=HATCH[i], edgecolor="white", linewidth=0.4,
               label=PATH_LABEL[p], zorder=3)
    ax.axhline(0, color=INK2, lw=0.7, zorder=4)
    ax.set_xticks(range(len(doms)))
    ax.set_xticklabels([f"{short[d]}\n|V|={graphs[d]['nodes']}" for d in doms], fontsize=6.3)
    ax.set_ylabel("Δ final mastery vs. Kahn (pp)")
    ygrid(ax)
    ax.legend(ncol=4, frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.2), columnspacing=0.8,
              handlelength=1.4, fontsize=6.2)
    save(fig, "fig7_paths.png")


def main():
    fig_architecture()
    fig_affect_states()
    fig_readability()
    fig_interventions()
    fig_rate_limit()
    if os.path.exists(os.path.join(RESULTS, "path_results.json")):
        fig_knowledge_graph()
        fig_paths()
    else:
        print("path_results.json missing: skipping Fig. 3 and Fig. 7")


if __name__ == "__main__":
    main()
