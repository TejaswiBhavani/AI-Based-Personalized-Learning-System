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
from matplotlib.patches import Ellipse, FancyArrowPatch, Rectangle  # noqa: E402

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND)
RESULTS = os.path.join(BACKEND, "research", "results")
FIGS = os.path.join(BACKEND, "research", "figures")

# Colour palette: Okabe-Ito categorical hues (colour-blind safe; checked for CVD
# separation), in a fixed order so a series keeps its colour across figures.
# Marks carry colour; text, axes and outlines stay in dark grey, never black fills.
C = ["#0072B2", "#D55E00", "#009E73", "#E69F00", "#CC79A7"]
LINE = C
INK, INK2, GRID = "#262626", "#595959", "#e3e3e3"
EDGE = "#4d4d4d"
# light tints of the same hues, used as fills in the diagrams
TINT = {"blue": "#e3eef7", "orange": "#fdf0d9", "green": "#dcf1e9", "red": "#f9e2d3", "purple": "#f6e6ef",
        "gray": "#f2f2f2"}
DARK = {"blue": "#0072B2", "orange": "#b07800", "green": "#00805c", "red": "#c05400", "purple": "#a8578a",
        "gray": "#737373"}
BLUE_RAMP = ["#ffffff", "#edf4fb", "#d2e4f3", "#a8cbe7", "#6fa7d5", "#2e7ebf"]
W = 4.8  # inches = 12.2 cm

plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Times New Roman", "STIXGeneral"], "mathtext.fontset": "stix",
    "font.size": 8, "axes.titlesize": 8, "axes.labelsize": 8, "xtick.labelsize": 7.5, "ytick.labelsize": 7.5,
    "legend.fontsize": 7.2, "axes.edgecolor": INK2, "axes.labelcolor": INK,
    "xtick.color": INK2, "ytick.color": INK2, "xtick.labelcolor": INK, "ytick.labelcolor": INK, "text.color": INK,
    "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 0.6,
    "xtick.direction": "out", "ytick.direction": "out",
    "xtick.major.width": 0.5, "ytick.major.width": 0.5, "xtick.major.size": 2.5, "ytick.major.size": 2.5,
    "legend.frameon": False,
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
    ax.yaxis.grid(True, color=GRID, linewidth=0.4, linestyle=":")
    ax.set_axisbelow(True)


# ----------------------------------------------------------------------------
# Fig. 1  System architecture
# ----------------------------------------------------------------------------
def box(ax, x, y, w, h, text, fc="#ffffff", fs=7, bold=False, lw=0.6, ls="-", italic=False, ec=None):
    ax.add_patch(Rectangle((x, y), w, h, fc=fc, ec=ec or EDGE, lw=lw, ls=ls))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
            fontweight="bold" if bold else "normal", style="italic" if italic else "normal", linespacing=1.15)


def arrow(ax, p, q, style="-|>", color=EDGE, lw=0.6, rad=0.0, ls="-", ms=6):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=ms, color=color, lw=lw,
                                 connectionstyle=f"arc3,rad={rad}", linestyle=ls, shrinkA=0, shrinkB=0))


def fig_architecture():
    fig, ax = plt.subplots(figsize=(W, 2.95))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    NL = chr(10)
    fs = 6.0
    agent = dict(fc="white", ec=DARK["blue"])
    core = dict(fc="white", ec=DARK["red"])
    infra = dict(fc=TINT["gray"], ec=DARK["gray"])

    box(ax, 0.02, 0.905, 0.96, 0.072, "Learner interface (React): answers, response latency, document uploads", fs=6.4,
        fc=TINT["green"], ec=DARK["green"])
    box(ax, 0.02, 0.79, 0.96, 0.08, r"Flask REST API and age-aware policy layer, $C(u)$ (Eq. 1)", fs=6.8,
        bold=True, **infra)
    for x0, title, key in ((0.02, "LLM agents", "blue"), (0.51, "Adaptive core (no LLM calls)", "red")):
        ax.add_patch(Rectangle((x0, 0.355), 0.47, 0.40, fc=TINT[key], ec=DARK[key], lw=0.6))
        ax.text(x0 + 0.012, 0.733, title, ha="left", va="center", fontsize=6.4, style="italic", color=DARK[key])
    bw, bh = 0.142, 0.125
    for text, x, y in (("AI Tutor" + NL + "(KG retrieval)", 0.03, 0.54),
                       ("Emotional" + NL + "Agent", 0.181, 0.54),
                       ("Study Buddy" + NL + r"(PDF $\rightarrow$ quiz)", 0.332, 0.54),
                       ("Roadmap" + NL + "Agent", 0.105, 0.38),
                       ("Graph" + NL + "Agent", 0.257, 0.38)):
        box(ax, x, y, bw, bh, text, fs=fs, **agent)
    cw = 0.205
    box(ax, 0.52, 0.54, cw, bh, "Affective analyzer" + NL + r"Risk$(u)$ (Eq. 2)", fs=fs, **core)
    box(ax, 0.765, 0.54, cw, bh, "Intervention engine" + NL + "Q-learning (Eq. 3)", fs=fs, **core)
    box(ax, 0.52, 0.38, cw, bh, "Knowledge graph" + NL + r"$S_{ij}$, IPS (Eqs. 4, 5)", fs=fs, **core)
    box(ax, 0.765, 0.38, cw, bh, "GRL path planner" + NL + r"$Q=\mathbf{w}^{\top}\phi$ (Eqs. 6, 7)", fs=fs, **core)
    box(ax, 0.02, 0.17, 0.47, 0.13,
        NL.join(["GeminiClient", "request smoother (Eq. 8), quota-aware retry,",
                 "JSON extraction and schema check (Alg. 1)"]), fs=fs, **infra)
    box(ax, 0.51, 0.17, 0.47, 0.13,
        NL.join(["PostgreSQL (SQLAlchemy)", "profiles, interactions, study plans,",
                 "Q-table and GRL weights"]), fs=fs, **infra)
    box(ax, 0.07, 0.015, 0.37, 0.075, "Gemini 2.5 Flash-Lite API (external)", fs=fs, ls=(0, (4, 2)),
        ec=DARK["gray"])

    arrow(ax, (0.5, 0.905), (0.5, 0.87), style="<|-|>")
    arrow(ax, (0.255, 0.79), (0.255, 0.755), style="<|-|>")
    arrow(ax, (0.745, 0.79), (0.745, 0.755), style="<|-|>")
    arrow(ax, (0.725, 0.6025), (0.765, 0.6025))
    arrow(ax, (0.725, 0.4425), (0.765, 0.4425))
    arrow(ax, (0.255, 0.355), (0.255, 0.30), style="<|-|>")
    arrow(ax, (0.745, 0.355), (0.745, 0.30), style="<|-|>")
    arrow(ax, (0.255, 0.17), (0.255, 0.09), style="<|-|>")
    # the selected intervention is rendered by the Emotional Agent
    sel = DARK["red"]
    ax.plot([0.8675, 0.8675, 0.252], [0.665, 0.695, 0.695], color=sel, ls=(0, (2, 1.5)), lw=0.7)
    arrow(ax, (0.252, 0.695), (0.252, 0.665), color=sel, lw=0.7)
    ax.text(0.385, 0.703, "selected intervention", fontsize=5.8, style="italic", ha="center", va="bottom")
    save(fig, "fig1_architecture.png")


# ----------------------------------------------------------------------------
# Fig. 2  Affective state transition diagram
# ----------------------------------------------------------------------------
def fig_affect_states():
    fig, ax = plt.subplots(figsize=(W, 2.05))
    ax.set_xlim(0, 1)
    ax.set_ylim(0.02, 0.92)
    ax.axis("off")
    pos = {"Engaged": (0.5, 0.80), "Confused": (0.16, 0.34), "Frustrated": (0.5, 0.14), "Bored": (0.84, 0.34)}
    hue = {"Engaged": "green", "Confused": "orange", "Frustrated": "red", "Bored": "purple"}
    for name, (x, y) in pos.items():
        ax.add_patch(Ellipse((x, y), 0.19, 0.15, fc=TINT[hue[name]], ec=DARK[hue[name]], lw=0.8))
        ax.text(x, y, name, ha="center", va="center", fontsize=8)

    def lab(x, y, t, italic=False):
        ax.text(x, y, t, ha="center", va="center", fontsize=7, style="italic" if italic else "normal",
                bbox=dict(fc="white", ec="none", pad=0.5))

    arrow(ax, (0.415, 0.765), (0.195, 0.41), rad=0.18)
    lab(0.215, 0.64, "errors increase")
    arrow(ax, (0.215, 0.275), (0.41, 0.13), rad=0.18)
    lab(0.24, 0.155, "repeated errors")
    arrow(ax, (0.585, 0.765), (0.805, 0.41), rad=-0.18)
    lab(0.79, 0.64, "task too easy," + chr(10) + "fatigue")
    arrow(ax, (0.59, 0.13), (0.785, 0.275), rad=0.18)
    lab(0.76, 0.155, "disengagement")
    # interventions that move the learner back to Engaged
    dash, ic = (0, (3, 2)), DARK["blue"]
    arrow(ax, (0.235, 0.39), (0.435, 0.735), rad=0.1, ls=dash, color=ic, lw=0.75)
    lab(0.385, 0.52, "hint", True)
    arrow(ax, (0.5, 0.215), (0.5, 0.725), ls=dash, color=ic, lw=0.75)
    lab(0.5, 0.43, "mind game," + chr(10) + "break", True)
    arrow(ax, (0.765, 0.39), (0.565, 0.735), rad=-0.1, ls=dash, color=ic, lw=0.75)
    lab(0.615, 0.52, "challenge", True)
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
    labels = {"python_basics": "Python|basics", "numpy_basics": "NumPy|arrays", "pandas_intro": "Pandas|DataFrames",
              "data_cleaning": "Data|cleaning", "matplotlib_plotting": "Visualization|(Matplotlib)",
              "statistics_101": "Descriptive|statistics", "probability_basics": "Probability|theory",
              "linear_regression": "Linear|regression", "logistic_regression": "Logistic|regression",
              "model_evaluation": "Evaluation|metrics"}
    fig, ax = plt.subplots(figsize=(W, 1.95))
    vmax = max(1e-9, max(ctx.ips.values()))
    rank = {n: i + 1 for i, n in enumerate(order)} if order else {}
    nodes = {}
    for n, (x, y) in pos.items():
        level = min(5, int(round(ctx.ips[n] / vmax * 4)) + 1) if ctx.ips[n] > 0 else 0
        shade = BLUE_RAMP[level]
        if domain == "data_science" and n in labels:
            name = labels[n].replace("|", "\n")
        else:
            name = "\n".join(textwrap.wrap(G.nodes[n].get("name", n), 13, break_long_words=False)[:2])
        nodes[n] = ax.text(x, y, name, ha="center", va="center", fontsize=5.9,
                           color="white" if level >= 5 else INK, zorder=3, linespacing=1.0,
                           bbox=dict(boxstyle="square,pad=0.3", fc=shade, ec=DARK["blue"], lw=0.5))
        ax.text(x, y + (0.37 if y > 1 else -0.37), f"IPS {ctx.ips[n]:.2f}" + (f", #{rank[n]}" if n in rank else ""),
                ha="center", va="center", fontsize=5.6, zorder=3, color=INK2)
    ys = [p[1] for p in pos.values()]
    ax.set_xlim(-0.55, len(gens) - 0.45)
    ax.set_ylim(min(ys) - 0.5, max(ys) + 0.5)
    fig.canvas.draw()
    inv = ax.transData.inverted()
    ext = {}
    for n, t in nodes.items():
        e = t.get_bbox_patch().get_window_extent(fig.canvas.get_renderer())
        (x0, y0), (x1, y1) = inv.transform([(e.x0, e.y0), (e.x1, e.y1)])
        ext[n] = (x0, y0, x1, y1)

    def exit_point(p, q, box_):   # where the segment p->q leaves the rectangle around p
        dx, dy = q[0] - p[0], q[1] - p[1]
        ts = []
        if dx:
            ts.append(((box_[2] if dx > 0 else box_[0]) - p[0]) / dx)
        if dy:
            ts.append(((box_[3] if dy > 0 else box_[1]) - p[1]) / dy)
        t = min(x for x in ts if x > 0)
        return p[0] + t * dx, p[1] + t * dy

    for u, v in G.edges():
        p0, p1 = exit_point(pos[u], pos[v], ext[u]), exit_point(pos[v], pos[u], ext[v])
        ax.add_patch(FancyArrowPatch(p0, p1, arrowstyle="-|>", mutation_scale=5, color=EDGE, lw=0.5,
                                     shrinkA=0, shrinkB=0.5, zorder=4))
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
        ax.scatter([float(k)] * len(vals), vals, s=10, facecolor="white", edgecolor=C[0], lw=0.5, zorder=3)
    ax.plot(xs, [rd[k]["fk_mean"] for k in keys], color=C[0], lw=1.0, marker="s", ms=3.5, zorder=4)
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
POLICY_LABEL = {"cognitive_only": "cognitive only", "rules_risk_gated": "rules (gated)",
                "rules_state": "rules (all)", "q_learning": "Q-learning", "oracle": "oracle"}


def fig_interventions():
    a = load("affect_results.json")
    e2 = a["E2_policies"]
    pols = list(POLICY_LABEL)
    metrics = [("completion", "session\ncompletion"), ("recovery", "recovery"),
               ("neg_frac", "time in\nneg. state")]
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(W, 2.12), gridspec_kw={"width_ratios": [1.3, 1]})
    width = 0.155
    for i, p in enumerate(pols):
        xs = np.arange(len(metrics)) + (i - 2) * width
        mu = [e2[p][m]["mean"] for m, _ in metrics]
        ci = [e2[p][m]["ci95"] for m, _ in metrics]
        ax.bar(xs, mu, width * 0.92, color=C[i], edgecolor="white", linewidth=0.3,
               yerr=ci, error_kw=dict(lw=0.5, capsize=1.2, ecolor=INK), label=POLICY_LABEL[p], zorder=3)
    ax.set_xticks(range(len(metrics)))
    ax.set_xticklabels([t for _, t in metrics])
    ax.set_ylim(0, 1)
    ax.set_ylabel("fraction (mean ± 95% CI)")
    ygrid(ax)
    fig.legend(*ax.get_legend_handles_labels(), ncol=5, frameon=False, loc="upper center",
               bbox_to_anchor=(0.5, 1.02), columnspacing=1.0, handlelength=1.4, handletextpad=0.4)

    conf = a["E1_detection"]["confusion"]
    true_states = ["engaged", "confused", "frustrated", "bored"]
    pred = ["engaged", "confused", "frustrated", "bored", "neutral"]
    M = np.array([[conf[t][p] for p in pred] for t in true_states], dtype=float)
    M = M / M.sum(axis=1, keepdims=True)
    cmap = matplotlib.colors.LinearSegmentedColormap.from_list("b", ["#ffffff", "#c6dbef", "#6baed6", "#2171b5", "#0b3d78"])
    bx.imshow(M, cmap=cmap, vmin=0, vmax=0.8, aspect="auto")
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            bx.text(j, i, f"{M[i, j]:.2f}", ha="center", va="center", fontsize=6.6,
                    color="white" if M[i, j] > 0.5 else INK)
    bx.set_xticks(range(len(pred)))
    bx.set_xticklabels(["engaged", "confused", "frustr.", "bored", "neutral"], rotation=35, ha="right",
                       rotation_mode="anchor")
    bx.set_yticks(range(len(true_states)))
    bx.set_yticklabels(true_states)
    bx.set_xlabel("analyzer label")
    bx.set_ylabel("true state")
    bx.tick_params(length=0, top=False, right=False)
    for sp in bx.spines.values():
        sp.set_visible(False)
    fig.subplots_adjust(wspace=0.42)
    fig.text(0.30, -0.21, "(a) intervention policies", ha="center", fontsize=8)
    fig.text(0.78, -0.21, "(b) rule-based detector (row-normalised)", ha="center", fontsize=8)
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
        kw = dict(color=LINE[i], marker=MARK[i], ms=3.4, lw=0.9, ls=LS[i], markeredgecolor=LINE[i],
                  markerfacecolor="white" if i % 2 else LINE[i], markeredgewidth=0.7, label=STRAT_LABEL[s])
        ax.plot(x, fail, **kw)
        bx.plot(x, p95, **kw)
    for a_ in (ax, bx):
        a_.axvline(30, color=INK2, lw=0.5, ls=":")
        a_.set_xlabel("concurrent learners N")
        ygrid(a_)
    ax.text(29.2, 0.40, "offered load =\n15 RPM quota", fontsize=6.5, ha="right")
    ax.set_ylabel("failed requests (fraction)")
    bx.set_ylabel("p95 latency (s, log)")
    bx.set_yscale("log")
    ax.set_title("(a) user-visible failures", y=-0.36, fontsize=8)
    bx.set_title("(b) tail latency", y=-0.36, fontsize=8)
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
        ax.bar(xs, d_mu, width * 0.92, color=C[i], edgecolor="white", linewidth=0.3,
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
