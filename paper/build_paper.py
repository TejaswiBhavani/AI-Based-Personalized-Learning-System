"""
build_paper.py
==============
Builds the ICCNOVA-2027 manuscript (Springer LNCS / Atlantis Press proceedings
template, splnproc2311) from the experiment result files.  Every number in the
text and tables is read from backend/research/results/*.json, so the paper can
be regenerated after re-running the experiments:

    python paper/build_paper.py <path-to-splnproc2311.docm>
    powershell -File paper/finalize_word.ps1        # equations + PDF via Word

The macro-enabled template is converted to a plain .docx (macros removed);
its paragraph styles are used unchanged.
"""

import io
import json
import os
import re
import sys
import zipfile

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
RES = os.path.join(REPO, "backend", "research", "results")
FIG = os.path.join(REPO, "backend", "research", "figures")
OUT = os.path.join(HERE, "ICCNOVA2027_Developmentally_Adaptive_MAS.docx")
TEXT_W = 12.2  # cm, LNCS text width
NBSP = " "


# ----------------------------------------------------------------------------
# Results
# ----------------------------------------------------------------------------
def load(name):
    with open(os.path.join(RES, name), encoding="utf8") as f:
        return json.load(f)


AFF, LLM, RATE, PATH = (load("affect_results.json"), load("llm_results.json"),
                        load("rate_limit_results.json"), load("path_results.json"))
with open(os.path.join(RES, "live_llm_client_stats.json"), encoding="utf8") as f:
    CLIENT = json.load(f)
E1, E2, E2T = AFF["E1_detection"], AFF["E2_policies"], AFF["E2_tests"]
E3, E4, E4T = AFF["E3_robustness"], AFF["E4_age"], AFF["E4_tests"]
LIVE, PERT, LEX = LLM["live"], LLM["perturbation"], LLM["live_extraction"]
RR = RATE["results"]
PM, PT = PATH["main"]["summary"], PATH["main"]["tests"]


def per_graph_delta(policy):
    """Mean final-mastery difference to the Kahn order per graph (percentage points)."""
    seeds = PATH["main"]["per_seed"]
    return [100 * sum(s[d][policy]["final_mastery"] - s[d]["kahn_topo"]["final_mastery"] for s in seeds) / len(seeds)
            for d in PATH["graphs"]]


def f2(x):
    return f"{x:.2f}"


def f3(x):
    return f"{x:.3f}".replace("0.", ".", 1) if 0 <= x < 1 else f"{x:.3f}"


def pct(x, d=1):
    return f"{100 * x:.{d}f}%"


def pval(p):
    return "< .001" if p < 0.001 else f"= {p:.3f}".replace("0.", ".", 1)


def mci(d, digits=3):
    return f"{f3(d['mean'])} ± {f3(d['ci95'])}"


def eff(e, dz=True):
    """Paired effect: 'Δ = +.080 ± .012, d_z = 2.3' (Δ in the units of the metric)."""
    sign = "" if round(abs(e["diff"]), 3) == 0 else ("+" if e["diff"] > 0 else "−")
    d = neg(f"{e['d_z']:.1f}")
    return f"Δ = {sign}{f3(abs(e['diff']))} ± {f3(e['ci95'])}" + (f", *d*~z~ = {d}" if dz else "")


def neg(x):
    return str(x).replace("-", "−")


def f2s(x):
    return f"{x:.2f}".replace("0.", ".", 1)


def rr(strat, n, key):
    return RR[strat][str(n)][key]["mean"]


def rules_correct_total():
    return sum(int(e.get("rules_match_best", 0)) for e in E3["envs"])


R = {
    "n_calls": LIVE["overall"]["n"], "n_ok": LIVE["overall"]["ok"], "n_429": LIVE["overall"]["http_429"],
    "n_req": CLIENT["requests"], "n_5xx": CLIENT["http_5xx"], "n_retry": CLIENT["retries"],
    "api_med": f"{LIVE['overall']['api_median']:.1f}", "api_p95": f"{LIVE['overall']['api_p95']:.1f}",
    "tot_med": f"{LIVE['overall']['total_median']:.1f}", "tot_p95": f"{LIVE['overall']['total_p95']:.1f}",
    "rho": f2(LIVE["spearman_cu_fk"]),
    "fk_lo": f"{LIVE['readability']['3.0']['fk_mean']:.1f}", "fk_hi62": f"{LIVE['readability']['6.2']['fk_mean']:.1f}",
    "fk_hi78": f"{LIVE['readability']['7.8']['fk_mean']:.1f}",
    "n_lessons": sum(v["n"] for v in LIVE["readability"].values()),
    "lex_n": LEX["n"], "lex_fenced": LEX["fenced_responses"],
    "lex_s0": LEX["totals"]["S0_naive"], "lex_s2": LEX["totals"]["S2_first_last_brace"],
    "lex_s3": LEX["totals"]["S3_balanced_repair"],
    "rec_s2": pct(PERT["overall_recoverable"]["S2_first_last_brace"], 0),
    "rec_s3": pct(PERT["overall_recoverable"]["S3_balanced_repair"], 0),
    "auc_fix": f3(E1["auc_risk_fixed"]), "auc_leg": f3(E1["auc_risk_legacy_ms"]), "auc_err": f3(E1["auc_error_only"]),
    "sat_leg": pct(E1["legacy_saturation_rate"]), "sat_fix": pct(E1["fixed_saturation_rate"]),
    "trig_leg": pct(E1["trigger_rate_legacy"]), "trig_fix": pct(E1["trigger_rate_fixed"]),
    "auc_d5": f3(E1["delta_sweep"]["5.0"]["auc"]), "sat_d5": pct(E1["delta_sweep"]["5.0"]["saturation_rate"]),
    "acc_nn": pct(E1["accuracy_excluding_neutral"]), "neutral": pct(E1["neutral_rate"], 0),
    "n_steps": f"{E1['n_steps']:,}", "n_pos": f"{E1['positives']:,}",
    "cog_c": f3(E2["cognitive_only"]["completion"]["mean"]), "cog_r": f3(E2["cognitive_only"]["recovery"]["mean"]),
    "rs_c": f3(E2["rules_state"]["completion"]["mean"]), "rs_r": f3(E2["rules_state"]["recovery"]["mean"]),
    "rg_c": f3(E2["rules_risk_gated"]["completion"]["mean"]),
    "q_c": f3(E2["q_learning"]["completion"]["mean"]), "q_r": f3(E2["q_learning"]["recovery"]["mean"]),
    "or_c": f3(E2["oracle"]["completion"]["mean"]), "or_r": f3(E2["oracle"]["recovery"]["mean"]),
    "p_rules_cog": pval(E2T["rules_state_vs_cognitive_only_completion"]),
    "p_q_rules_c": pval(E2T["q_learning_vs_rules_state_completion"]),
    "p_q_rules_r": pval(E2T["q_learning_vs_rules_state_recovery"]),
    "e3_rs_c": f3(E3["aggregate"]["rules_state"]["completion"]["mean"]),
    "e3_q_c": f3(E3["aggregate"]["q_learning"]["completion"]["mean"]),
    "e3_rs_r": f3(E3["aggregate"]["rules_state"]["recovery"]["mean"]),
    "e3_q_r": f3(E3["aggregate"]["q_learning"]["recovery"]["mean"]),
    "e3_or_c": f3(E3["aggregate"]["oracle"]["completion"]["mean"]),
    "e3_p_c": pval(E3["tests_q_vs_rules"]["completion"]), "e3_p_r": pval(E3["tests_q_vs_rules"]["recovery"]),
    "e3_wins": E3["q_completion_wins"], "e3_n": len(E3["envs"]), "e3_match": rules_correct_total(),
    "e3_slots": 3 * len(E3["envs"]),
    "e4_mm_fix": f2(E4["fixed"]["abs_mismatch"]["mean"]), "e4_mm_eq1": f2(E4["eq1"]["abs_mismatch"]["mean"]),
    "e4_g_fix": f3(E4["fixed"]["gain"]["mean"]), "e4_g_eq1": f3(E4["eq1"]["gain"]["mean"]),
    "e4_g_age": f3(E4["age_only"]["gain"]["mean"]),
    "e4_c_fix": f3(E4["fixed"]["completion"]["mean"]), "e4_c_eq1": f3(E4["eq1"]["completion"]["mean"]),
    "e4_p_g": pval(E4T["eq1_vs_fixed_gain"]), "e4_p_c": pval(E4T["eq1_vs_fixed_completion"]),
    "e4_child_fix": f2(AFF["E4_by_cohort"]["fixed"]["child"]["abs_mismatch"]),
    "e4_child_eq1": f2(AFF["E4_by_cohort"]["eq1"]["child"]["abs_mismatch"]),
    "e4_adult_fix": f2(AFF["E4_by_cohort"]["fixed"]["adult"]["abs_mismatch"]),
    "e4_adult_eq1": f2(AFF["E4_by_cohort"]["eq1"]["adult"]["abs_mismatch"]),
    "e4_teen_fix": f2(AFF["E4_by_cohort"]["fixed"]["teen"]["abs_mismatch"]),
    "rl_none30": pct(rr("none", 30, "fail_rate"), 0), "rl_none50": pct(rr("none", 50, "fail_rate"), 0),
    "rl_retry30": pct(rr("retry_only", 30, "fail_rate"), 0), "rl_retry50": pct(rr("retry_only", 50, "fail_rate"), 0),
    "rl_leg30": pct(rr("smoother_4w_legacy", 30, "fail_rate"), 0),
    "rl_4w30": pct(rr("smoother_4w", 30, "fail_rate"), 0), "rl_4w40": pct(rr("smoother_4w", 40, "fail_rate"), 0),
    "rl_4w429_30": pct(rr("smoother_4w", 30, "api_429_rate"), 0),
    "rl_sm_p95_20": f"{rr('smoother', 20, 'p95_s'):.0f}", "rl_tb_p95_20": f"{rr('token_bucket', 20, 'p95_s'):.0f}",
    "rl_sm_p95_25": f"{rr('smoother', 25, 'p95_s'):.0f}", "rl_sm_p95_30": f"{rr('smoother', 30, 'p95_s'):.0f}",
    "rl_sm_p95_50": f"{rr('smoother', 50, 'p95_s') / 60:.0f}", "rl_none_p95": f"{rr('none', 20, 'p95_s'):.0f}",
    "rl_samples": RATE["config"]["service_samples"],
    "p_grl_m": f3(PM["final_mastery"]["grl"]["mean"]), "p_ips_m": f3(PM["final_mastery"]["ips_review"]["mean"]),
    "p_kahn_m": f3(PM["final_mastery"]["kahn_topo"]["mean"]), "p_rand_m": f3(PM["final_mastery"]["random_topo"]["mean"]),
    "p_gc_m": f3(PM["final_mastery"]["greedy_cohesion"]["mean"]),
    "p_ips_rev": pct(PM["review_frac"]["ips_review"]["mean"], 0), "p_grl_rev": pct(PM["review_frac"]["grl"]["mean"], 0),
    "p_t_ips": pval(PT["grl_vs_ips_review_final_mastery"]), "p_t_kahn": pval(PT["grl_vs_kahn_topo_final_mastery"]),
    "p_t_gc": pval(PT["grl_vs_greedy_cohesion_final_mastery"]),
    "s_neither_grl": f3(PATH["sensitivity"]["neither"]["final_mastery"]["grl"]["mean"]),
    "s_neither_kahn": f3(PATH["sensitivity"]["neither"]["final_mastery"]["kahn_topo"]["mean"]),
    "s_tr_grl": f3(PATH["sensitivity"]["transfer_only"]["final_mastery"]["grl"]["mean"]),
    "s_tr_kahn": f3(PATH["sensitivity"]["transfer_only"]["final_mastery"]["kahn_topo"]["mean"]),
    "s_tr_gc": f3(PATH["sensitivity"]["transfer_only"]["final_mastery"]["greedy_cohesion"]["mean"]),
    "s_fo_grl": f3(PATH["sensitivity"]["forget_only"]["final_mastery"]["grl"]["mean"]),
    "s_fo_gc": f3(PATH["sensitivity"]["forget_only"]["final_mastery"]["greedy_cohesion"]["mean"]),
    "w_review": f2(PATH["deployed_weights"]["is_review"]), "w_coh": f2(PATH["deployed_weights"]["cohesion"]),
    "w_ready": f2(PATH["deployed_weights"]["readiness"]), "w_ips": f2(PATH["deployed_weights"]["ips"]),
    "n_eval_aff": AFF["config"]["n_eval"], "n_train_aff": AFF["config"]["n_train"],
    "seeds_aff": len(AFF["config"]["seeds"]), "T_aff": AFF["config"]["T_steps"],
    "n_eval_path": PATH["config"]["n_eval"], "n_train_path": PATH["config"]["n_train"],
    "seeds_path": len(PATH["config"]["seeds"]),
    "n_units_path": len(PATH["config"]["seeds"]) * len(PATH["graphs"]),
    "seeds_rate": len(RATE["config"]["seeds"]),
    # per-class detection quality (Sect. 6.5)
    "f1_eng": f2s(E1["per_class"]["engaged"]["f1"]), "f1_conf": f2s(E1["per_class"]["confused"]["f1"]),
    "f1_frus": f2s(E1["per_class"]["frustrated"]["f1"]), "f1_bored": f2s(E1["per_class"]["bored"]["f1"]),
    "rec_bored": pct(E1["per_class"]["bored"]["recall"]), "prev_bored": pct(E1["per_class"]["bored"]["prevalence"], 0),
    "macro_f1": f2s(E1["macro_f1"]),
    # paired effect sizes
    "eff_rules_cog_c": eff(E2T["effects"]["rules_state_vs_cognitive_only_completion"]),
    "eff_q_rules_c": eff(E2T["effects"]["q_learning_vs_rules_state_completion"]),
    "eff_q_rules_r": eff(E2T["effects"]["q_learning_vs_rules_state_recovery"]),
    "eff_e3_c": eff(E3["effects_q_vs_rules"]["completion"]),
    "eff_e4_g": eff(E4T["effects"]["eq1_vs_fixed_gain"], dz=False),
    "eff_grl_gc": eff(PATH["main"]["effects"]["grl_vs_greedy_cohesion_final_mastery"]),
    "eff_grl_ips": eff(PATH["main"]["effects"]["grl_vs_ips_review_final_mastery"], dz=False),
    # mean weights of the leave-one-domain-out planners that Table 5 evaluates
    "wl_review": f2(PATH["main"]["weights_lodo_mean"]["is_review"]),
    "wl_coh": f2(PATH["main"]["weights_lodo_mean"]["cohesion"]),
    "wl_ready": f2(PATH["main"]["weights_lodo_mean"]["readiness"]),
    "wl_ips": f2(PATH["main"]["weights_lodo_mean"]["ips"]),
}

# ----------------------------------------------------------------------------
# References (LNCS style).  Numbered in order of first citation.
# ----------------------------------------------------------------------------
REFS = {
    "kasneci2023": "Kasneci, E., et al.: ChatGPT for good? On opportunities and challenges of large language models "
                   "for education. Learn. Individ. Differ. 103, 102274 (2023)",
    "ouyang2022": "Ouyang, L., et al.: Training language models to follow instructions with human feedback. In: "
                  "Advances in Neural Information Processing Systems 35, pp. 27730–27744 (2022)",
    "dmello2012": "D’Mello, S., Graesser, A.: Dynamics of affective states during complex learning. Learn. Instr. "
                  "22(2), 145–157 (2012)",
    "baker2010": "Baker, R.S.J.d., D’Mello, S.K., Rodrigo, M.M.T., Graesser, A.C.: Better to be frustrated than bored: "
                 "the incidence, persistence, and impact of learners’ cognitive–affective states during interactions "
                 "with three different computer-based learning environments. Int. J. Hum.-Comput. Stud. 68(4), "
                 "223–241 (2010)",
    "zhang2021": "Zhang, K., Yang, Z., Başar, T.: Multi-agent reinforcement learning: a selective overview of theories "
                 "and algorithms. In: Vamvoudakis, K.G., et al. (eds.) Handbook of Reinforcement Learning and Control, "
                 "pp. 321–384. Springer, Cham (2021)",
    "park2023": "Park, J.S., O’Brien, J., Cai, C.J., Morris, M.R., Liang, P., Bernstein, M.S.: Generative agents: "
                "interactive simulacra of human behavior. In: Proc. 36th Annual ACM Symposium on User Interface "
                "Software and Technology (UIST ’23), pp. 1–22. ACM (2023)",
    "doroudi2019": "Doroudi, S., Aleven, V., Brunskill, E.: Where’s the reward? A review of reinforcement learning for "
                   "instructional sequencing. Int. J. Artif. Intell. Educ. 29(4), 568–620 (2019)",
    "nabizadeh2020": "Nabizadeh, A.H., Leal, J.P., Rafsanjani, H.N., Shah, R.R.: Learning path personalization and "
                     "recommendation methods: a survey of the state-of-the-art. Expert Syst. Appl. 159, 113596 (2020)",
    "afsar2022": "Afsar, M.M., Crump, T., Far, B.: Reinforcement learning based recommender systems: a survey. ACM "
                 "Comput. Surv. 55(7), 1–38 (2023)",
    "amin2023": "Amin, S., Uddin, M.I., Alarood, A.A., Mashwani, W.K., Alzahrani, A., Alzahrani, A.O.: Smart e-learning "
                "framework for personalized adaptive learning and sequential path recommendations using reinforcement "
                "learning. IEEE Access 11, 89769–89790 (2023). https://doi.org/10.1109/ACCESS.2023.3305584",
    "cai2019": "Cai, D., Zhang, Y., Dai, B.: Learning path recommendation based on knowledge tracing model and "
               "reinforcement learning. In: 2019 IEEE 5th International Conference on Computer and Communications "
               "(ICCC), pp. 1881–1885. IEEE (2019)",
    "corbett1994": "Corbett, A.T., Anderson, J.R.: Knowledge tracing: modeling the acquisition of procedural knowledge. "
                   "User Model. User-Adapt. Interact. 4(4), 253–278 (1994)",
    "baig2024": "Baig, D., Nurbakova, D., Mbaye, B., Calabretto, S.: Knowledge graph-based recommendation system for "
                "personalized e-learning. In: Adjunct Proc. 32nd ACM Conference on User Modeling, Adaptation and "
                "Personalization (UMAP Adjunct ’24), pp. 561–566. ACM, New York (2024). "
                "https://doi.org/10.1145/3631700.3665229",
    "song2019": "Song, W., Duan, Z., Yang, Z., Zhu, H., Zhang, M., Tang, J.: Ekar: an explainable method for knowledge "
                "aware recommendation. arXiv:1906.09506 (2019)",
    "haldar2025": "Haldar, S.C., Sengupta, S., Das, A.K.: Personalized learning path recommendation using graph "
                  "reinforcement learning. Procedia Comput. Sci. 258, 3480–3489 (2025). "
                  "https://doi.org/10.1016/j.procs.2025.04.604",
    "wang2023": "Wang, J., Zhang, Y., Sun, L., Liu, Y., Zhang, W., Zhang, Y.: Learning path design on knowledge graph by "
                "using reinforcement learning. In: 2023 IEEE International Conference on Bioinformatics and "
                "Biomedicine (BIBM), pp. 3480–3485. IEEE (2023). https://doi.org/10.1109/BIBM58861.2023.10386061",
    "whitehill2014": "Whitehill, J., Serpell, Z., Lin, Y.C., Foster, A., Movellan, J.R.: The faces of engagement: "
                     "automatic recognition of student engagement from facial expressions. IEEE Trans. Affect. Comput. "
                     "5(1), 86–98 (2014)",
    "willard2023": "Willard, B.T., Louf, R.: Efficient guided generation for large language models. arXiv:2307.09702 "
                   "(2023)",
    "gemini2023": "Gemini Team, Google: Gemini: a family of highly capable multimodal models. arXiv:2312.11805 (2023)",
    "lewis2020": "Lewis, P., et al.: Retrieval-augmented generation for knowledge-intensive NLP tasks. In: Advances in "
                 "Neural Information Processing Systems 33, pp. 9459–9474 (2020)",
    "vygotsky1978": "Vygotsky, L.S.: Mind in Society: The Development of Higher Psychological Processes. Harvard "
                    "University Press, Cambridge, MA (1978)",
    "sutton2018": "Sutton, R.S., Barto, A.G.: Reinforcement Learning: An Introduction, 2nd edn. MIT Press, Cambridge, "
                  "MA (2018)",
    "melo2007": "Melo, F.S., Ribeiro, M.I.: Q-learning with linear function approximation. In: Bshouty, N.H., Gentile, "
                "C. (eds.) COLT 2007. LNCS, vol. 4539, pp. 308–322. Springer, Heidelberg (2007)",
    "kincaid1975": "Kincaid, J.P., Fishburne, R.P., Rogers, R.L., Chissom, B.S.: Derivation of new readability formulas "
                   "(Automated Readability Index, Fog Count and Flesch Reading Ease Formula) for Navy enlisted "
                   "personnel. Research Branch Report 8-75, Naval Technical Training Command, Millington, TN (1975)",
    "good2005": "Good, P.: Permutation, Parametric and Bootstrap Tests of Hypotheses, 3rd edn. Springer, New York "
                "(2005)",
}
CITE_ORDER = []


def cite_numbers(text):
    """Replaces [@a,@b] with LNCS numeric citations in order of first appearance."""
    def repl(m):
        keys = [k.strip().lstrip("@") for k in m.group(1).split(",")]
        nums = []
        for k in keys:
            if k not in REFS:
                raise KeyError(f"unknown reference {k}")
            if k not in CITE_ORDER:
                CITE_ORDER.append(k)
            nums.append(CITE_ORDER.index(k) + 1)
        nums = sorted(set(nums))
        parts, i = [], 0
        while i < len(nums):
            j = i
            while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
                j += 1
            parts.append(f"{nums[i]}–{nums[j]}" if j - i >= 2 else ",".join(str(n) for n in nums[i:j + 1]))
            i = j + 1
        return "[" + ",".join(parts) + "]"
    return re.sub(r"\[(@[^\]]+)\]", repl, text)


# ----------------------------------------------------------------------------
# Template handling
# ----------------------------------------------------------------------------
def clean_template(docm_path):
    """Converts the macro-enabled LNCS template into a plain .docx in memory."""
    src = zipfile.ZipFile(docm_path)
    buf = io.BytesIO()
    dst = zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED)
    drop = ("word/vbaProject.bin", "word/vbaData.xml", "word/_rels/vbaProject.bin.rels")
    for item in src.infolist():
        name = item.filename
        if name in drop or name.startswith("customUI/"):
            continue
        data = src.read(name)
        if name == "[Content_Types].xml":
            s = data.decode("utf8")
            s = s.replace("application/vnd.ms-word.document.macroEnabled.main+xml",
                          "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml")
            s = re.sub(r'<Default Extension="bin"[^>]*/>', "", s)
            s = re.sub(r'<Override PartName="/word/vbaData.xml"[^>]*/>', "", s)
            s = re.sub(r'<Default Extension="ICO"[^>]*/>', "", s, flags=re.I)
            data = s.encode("utf8")
        elif name == "word/_rels/document.xml.rels":
            s = data.decode("utf8")
            s = re.sub(r'<Relationship [^>]*Target="vbaProject.bin"[^>]*/>', "", s)
            data = s.encode("utf8")
        elif name == "word/settings.xml":
            # the template ships with read-only editing restrictions (meant for the
            # sample text); the generated manuscript must remain editable
            s = data.decode("utf8")
            s = re.sub(r"<w:documentProtection[^>]*/>", "", s)
            s = re.sub(r'<w:attachedTemplate [^>]*/>', "", s)
            data = s.encode("utf8")
        elif name == "_rels/.rels":
            s = data.decode("utf8")
            s = re.sub(r'<Relationship [^>]*Target="customUI/[^"]*"[^>]*/>', "", s)
            data = s.encode("utf8")
        dst.writestr(item, data)
    dst.close()
    buf.seek(0)
    return buf


MARK = re.compile(r"(\*\*.+?\*\*|\*.+?\*|~.+?~|_\{.+?\}|\^.+?\^)")


def add_runs(p, text, size=None, base_bold=False):
    text = cite_numbers(text)
    for tok in MARK.split(text):
        if not tok:
            continue
        bold = italic = sub = sup = False
        if tok.startswith("**") and tok.endswith("**") and len(tok) > 4:
            tok, bold = tok[2:-2], True
        elif tok.startswith("*") and tok.endswith("*") and len(tok) > 2:
            tok, italic = tok[1:-1], True
        elif tok.startswith("~") and tok.endswith("~") and len(tok) > 2:
            tok, sub, italic = tok[1:-1], True, True          # italic (variable) subscript
        elif tok.startswith("_{") and tok.endswith("}") and len(tok) > 3:
            tok, sub = tok[2:-1], True                        # upright subscript
        elif tok.startswith("^") and tok.endswith("^") and len(tok) > 2:
            tok, sup = tok[1:-1], True
        r = p.add_run(tok)
        r.bold = bold or base_bold or None
        r.italic = italic or None
        if sub:
            r.font.subscript = True
        if sup:
            r.font.superscript = True
        if size:
            r.font.size = Pt(size)
    return p


class Paper:
    def __init__(self, template):
        self.doc = Document(clean_template(template))
        body = self.doc.element.body
        for child in list(body):
            if child.tag != qn("w:sectPr"):
                body.remove(child)
        self.fig_no = self.tab_no = self.eq_no = 0
        self.first_after_heading = True
        self.after_table = False

    def p(self, style, text="", **kw):
        par = self.doc.add_paragraph(style=style)
        if self.after_table and style in ("Normal", "p1a"):
            par.paragraph_format.space_before = Pt(8)   # breathing space below a table
        self.after_table = False
        if text:
            add_runs(par, text, **kw)
        return par

    def title(self, text):
        self.p("papertitle", text)

    def h1(self, text):
        self.p("heading1", text)
        self.first_after_heading = True

    def h2(self, text):
        self.p("heading2", text)
        self.first_after_heading = True

    def para(self, text):
        style = "p1a" if self.first_after_heading else "Normal"
        self.first_after_heading = False
        return self.p(style, text)

    def runin(self, head, text):
        par = self.p("p1a" if self.first_after_heading else "Normal")
        self.first_after_heading = False
        add_runs(par, f"**{head}** " + text)
        return par

    def bullets(self, items):
        for it in items:
            self.p("bulletitem", it)
        self.first_after_heading = True

    def eq(self, unicode_math):
        """Equation paragraph; the linear UnicodeMath text is built up by Word
        (finalize_word.ps1).  Layout follows the template: TAB eq TAB (n)."""
        self.eq_no += 1
        par = self.doc.add_paragraph(style="equation")
        par.add_run("\t")
        par.add_run(unicode_math)
        par.add_run(f"\t({self.eq_no})")
        self.first_after_heading = True
        return self.eq_no

    def figure(self, filename, caption, width_cm=TEXT_W):
        self.fig_no += 1
        self.after_table = False
        par = self.doc.add_paragraph(style="image")
        par.paragraph_format.keep_with_next = True
        par.add_run().add_picture(os.path.join(FIG, filename), width=Cm(width_cm))
        cap = self.doc.add_paragraph(style="figurecaption")
        add_runs(cap, f"**Fig. {self.fig_no}.** " + caption)
        self.first_after_heading = True
        return self.fig_no

    def table(self, caption, header, rows, widths_cm, size=8, align=None):
        self.tab_no += 1
        cap = self.doc.add_paragraph(style="tablecaption")
        add_runs(cap, f"**Table {self.tab_no}.** " + caption)
        t = self.doc.add_table(rows=len(rows) + 1, cols=len(header))
        t.alignment = 1  # center
        t.autofit = False
        tblPr = t._tbl.tblPr
        layout = OxmlElement("w:tblLayout")
        layout.set(qn("w:type"), "fixed")
        tblPr.append(layout)
        align = align or (["left"] + ["center"] * (len(header) - 1))
        for ri, row in enumerate([header] + rows):
            tr = t.rows[ri]
            trPr = tr._tr.get_or_add_trPr()
            cant = OxmlElement("w:cantSplit")
            trPr.append(cant)
            for ci, val in enumerate(row):
                cell = tr.cells[ci]
                cell.width = Cm(widths_cm[ci])
                par = cell.paragraphs[0]
                par.paragraph_format.first_line_indent = Cm(0)
                par.paragraph_format.space_before = Pt(0.5)
                par.paragraph_format.space_after = Pt(0.5)
                par.alignment = {"left": WD_ALIGN_PARAGRAPH.LEFT, "center": WD_ALIGN_PARAGRAPH.CENTER,
                                 "right": WD_ALIGN_PARAGRAPH.RIGHT}[align[ci]]
                if ri == 0:
                    par.paragraph_format.keep_with_next = True
                add_runs(par, str(val), size=size)
                borders = OxmlElement("w:tcBorders")
                edges = []
                if ri == 0:
                    edges = [("top", "12"), ("bottom", "6")]
                if ri == len(rows):
                    edges.append(("bottom", "12"))
                for edge, sz in edges:
                    b = OxmlElement(f"w:{edge}")
                    b.set(qn("w:val"), "single")
                    b.set(qn("w:sz"), sz)
                    b.set(qn("w:space"), "0")
                    b.set(qn("w:color"), "000000")
                    borders.append(b)
                if edges:
                    cell._tc.get_or_add_tcPr().append(borders)
        # keep rows of the table together with the caption
        for row in t.rows[:-1]:
            for cell in row.cells:
                for par in cell.paragraphs:
                    par.paragraph_format.keep_with_next = True
        self.first_after_heading = True
        self.after_table = True
        return self.tab_no

    def code(self, caption, lines):
        cap = self.doc.add_paragraph(style="p1a")
        cap.paragraph_format.space_before = Pt(6)
        cap.paragraph_format.keep_with_next = True
        add_runs(cap, caption, size=9)
        for i, line in enumerate(lines):
            par = self.doc.add_paragraph(style="programcode")
            par.paragraph_format.keep_with_next = i < len(lines) - 1
            par.paragraph_format.line_spacing = Pt(10)
            r = par.add_run(f"{i + 1:>2}: {line}")
            r.font.size = Pt(8)
        self.first_after_heading = True

    def clear_headers(self):
        for sec in self.doc.sections:
            for part in (sec.header, sec.even_page_header, sec.first_page_header,
                         sec.footer, sec.even_page_footer, sec.first_page_footer):
                for par in part.paragraphs:
                    for child in list(par._p):
                        if child.tag != qn("w:pPr"):
                            par._p.remove(child)

    def no_hyphen(self, par):
        el = OxmlElement("w:suppressAutoHyphens")
        par._p.get_or_add_pPr().append(el)
        return par

    def set_running_heads(self, left, right):
        for sec in self.doc.sections:
            for hdr in (sec.header, sec.even_page_header, sec.first_page_header):
                for par in hdr.paragraphs:
                    for r in par.runs:
                        if "F. Author and S. Author" in r.text:
                            r.text = r.text.replace("F. Author and S. Author", left)
                        if "Contribution Title (shortened if too long)" in r.text:
                            r.text = r.text.replace("Contribution Title (shortened if too long)", right)

    def references(self):
        par = self.p("heading1", "References")   # unnumbered, as in the template instructions
        numpr = OxmlElement("w:numPr")
        for tag, val in (("w:ilvl", "0"), ("w:numId", "0")):
            el = OxmlElement(tag)
            el.set(qn("w:val"), val)
            numpr.append(el)
        par._p.get_or_add_pPr().append(numpr)
        self.first_after_heading = True
        for k in CITE_ORDER:
            self.p("referenceitem", REFS[k])

    def save(self, path):
        self.doc.core_properties.title = ("Developmentally Adaptive Educational Interfaces: Affect-Aware Multi-Agent "
                                         "LLM Tutoring with Graph Reinforcement Learning Path Planning")
        self.doc.core_properties.author = "N. Rajasekhar Reddy, H. T. Bhavani, Y. Vyshnavi, V. Lahari"
        self.doc.core_properties.comments = ""
        self.doc.save(path)


# ----------------------------------------------------------------------------
# Manuscript
# ----------------------------------------------------------------------------
def build(template):
    P = Paper(template)
    P.clear_headers()   # Atlantis Press: no page numbers, headers or footers

    P.no_hyphen(P.p("papertitle", "Developmentally Adaptive Educational Interfaces: Affect-Aware Multi-Agent "
                                  "LLM Tutoring with Graph Reinforcement Learning Path Planning"))
    names = ["N. Rajasekhar Reddy*", "Hari Tejaswi Bhavani", "Yenugandla Vyshnavi", "Veerabathini Lahari"]
    names = [n.replace(" ", NBSP) for n in names]
    P.no_hyphen(P.p("author", ", ".join(names[:-1]) + ", and " + names[-1]))
    adr = P.no_hyphen(P.p("address", "Department of Information Technology, Institute of Aeronautical Engineering,"))
    adr.add_run().add_break()
    adr.add_run("Hyderabad, Telangana, India")
    adr.add_run().add_break()
    emails = ["rajasekharnennuri@iare.ac.in", "23951a12f9@iare.ac.in", "23951a12j1@iare.ac.in", "23951a1256@iare.ac.in"]
    for i, e in enumerate(emails):
        if i:
            adr.add_run(", ")
        r = adr.add_run(e)
        r.style = P.doc.styles["e-mail"]
    note = P.no_hyphen(P.p("address", "*Corresponding author"))

    def neg(x):
        return str(x).replace("-", "−")

    abstract = (
        "Adaptive tutoring systems must decide when a learner needs support, which support to give and in what "
        "order to present material; when language models generate the content, these decisions are rarely "
        "evaluated on their own. This paper presents and evaluates a developmentally adaptive tutoring platform "
        "in which five Gemini-based agents share an adaptive core: an age-aware complexity score, a behavioural "
        "affect model, a Q-learning intervention engine and a graph reinforcement learning (GRL) planner for "
        "curriculum knowledge graphs. An audit found eight implementation defects, one of which saturated "
        f"the affective risk score on {R['sat_leg']} of steps. The corrected system was evaluated with live "
        "Gemini 2.5 Flash-Lite calls, a parsing benchmark, a load simulation and simulated (not human) learners. "
        f"Lesson readability tracked the requested complexity (Spearman ρ = {R['rho']}); a bracket-matching JSON "
        f"extractor recovered {R['rec_s3']} of recoverable corrupted outputs (original: {R['rec_s2']}); "
        f"rule-based interventions raised simulated session completion from {R['cog_c']} to {R['rs_c']}; and "
        "the GRL planner exceeded the original importance-score ordering in final mastery on unseen curricula "
        f"({R['p_grl_m']} vs. {R['p_ips_m']}) but not a greedy cohesion heuristic ({R['p_gc_m']}). Q-learning did not "
        f"outperform the rules while the behavioural affect estimator labelled {R['neutral']} of steps as neutral, and "
        "per-process rate limiting failed when several server workers shared one quota. Reliable affect "
        "detection and shared rate limiting therefore matter more than learned intervention policies.")
    par = P.p("abstract")
    add_runs(par, "**Abstract.** " + abstract)
    par = P.p("keywords")
    add_runs(par, "**Keywords:** Intelligent tutoring systems, Large language models, Multi-agent systems, "
                  "Affective computing, Graph reinforcement learning, Learning path recommendation.")

    # ------------------------------------------------------------------ 1
    P.h1("Introduction")
    P.para("Personalised learning-path recommendation has recently been framed as graph reinforcement learning "
           "(GRL): Haldar et al. ran Q-learning over a graph of learning objects (LOs) and ranked the objects by "
           "an importance score derived from the graph structure [@haldar2025]. In parallel, large language "
           "models (LLMs) have made it cheap to generate explanations, exercises and feedback "
           "[@kasneci2023,@ouyang2022]. A working tutor, however, must also notice when a learner struggles, "
           "choose a useful response and keep running when the provider throttles requests. Confusion, "
           "frustration and boredom affect persistence differently [@dmello2012,@baker2010], and separate agents "
           "for pedagogical, emotional and assessment roles avoid overloading one prompt [@zhang2021,@park2023]. "
           "Yet such adaptive components are seldom tested in isolation, and reinforcement "
           "learning (RL) for instructional sequencing is easy to over-claim [@doroudi2019].")
    P.para("This paper describes and evaluates such a system: a developmentally adaptive tutor built with Flask, "
           "React and Google Gemini. An audit of the first prototype against its specification revealed defects that "
           "would have distorted every result, so all numbers reported here come from the corrected code. The "
           "contributions of this paper are:")
    P.bullets([
        "a description of the implemented architecture and its adaptive core (Sects. 3 and 4);",
        "an implementation audit of eight defects, their effects and their fixes (Table 1);",
        "a feature-based GRL planner [@haldar2025] that transfers to curricula unseen in training;",
        "a reproducible evaluation that reports negative as well as positive results (Sect. 6).",
    ])

    # ------------------------------------------------------------------ 2
    P.h1("Related Work")
    P.runin("Learning-path recommendation.",
            "Surveys group path personalisation into content-based, collaborative and sequence-aware methods "
            "[@nabizadeh2020], and recommendation is increasingly cast as sequential decision making "
            "[@afsar2022], e.g. Q-learning over e-learning paths [@amin2023] or RL combined with knowledge "
            "tracing [@cai2019] in the tradition of Bayesian knowledge tracing (BKT) [@corbett1994]. Knowledge "
            "graphs make prerequisites explicit [@baig2024,@song2019]; Wang et al. ran deep Q-networks on such a "
            "graph [@wang2023], and Haldar et al. ranked learning objects by Independent Importance Scores (IPS) "
            "[@haldar2025]. As RL sequencing often fails to beat sensible baselines [@doroudi2019], simple "
            "heuristics serve as baselines here.")
    P.runin("Affect-aware tutoring.",
            "Resolved confusion can support learning, while lasting frustration and boredom predict disengagement "
            "[@dmello2012,@baker2010]. Affect can be sensed with cameras [@whitehill2014]; this system uses "
            "correctness and response time, which every web tutor records.")
    P.runin("LLM agents and structured output.",
            "Instruction-tuned models [@ouyang2022,@gemini2023] make agent designs practical [@park2023], but their "
            "JSON output is not guaranteed to parse. Constrained decoding fixes this at generation time "
            "[@willard2023]; with a hosted API the client must repair and validate the text afterwards.")

    # ------------------------------------------------------------------ 3
    P.h1("System Architecture")
    P.para("Fig. 1 gives an overview. The React front end records each answer with its response time and sends it "
           "to a Flask REST API backed by PostgreSQL. Five LLM agents share one client: the **AI Tutor** writes "
           "lessons and quizzes and adds matching knowledge-graph nodes to its prompt (keyword-based retrieval "
           "augmentation [@lewis2020]); the **Emotional Agent** writes encouragement, stories and intervention "
           "content; the **Study Buddy** turns an uploaded PDF or text into a quiz; and the **Roadmap** and "
           "**Graph** agents draft roadmaps and new curriculum graphs. The adaptive core makes no LLM calls, so it "
           "is cheap to simulate.")
    P.figure("fig1_architecture.png", "Architecture of the tutoring system. The adaptive core (right) chooses "
             "interventions and learning paths; every LLM request passes through the GeminiClient.", width_cm=9.4)
    P.runin("Age-aware policy layer.",
            "For learner *u* with age *A*~u~ and recent success rate 0 ≤ *E*~s~ ≤ 1, every prompt is "
            "parameterised by the developmental complexity score")
    P.eq("C(u)=α log_10 A_u+β E_s+γ")
    P.para("where α = 3, β = 2 and γ = 1, so that *C* ranges from about 3 to 8 for learners aged 8 to 30. The aim "
           "is to keep material within the learner’s zone of proximal development [@vygotsky1978]: younger or "
           "struggling learners get shorter sentences and more concrete examples.")
    P.runin("Affective analyzer.",
            "Let *e*~i~ mark an error in each of the last *N* = 10 interactions and let Δ*t* be their mean "
            "response time in seconds. The affective risk score is")
    P.eq('"Risk"(u)=min(100, 100/N ∑_(i=1)^N▒e_i+δ max(0,Δt-τ))')
    P.para("with δ = 1 point per second and τ = 30 s. Separately, a rule-based labeller assigns the last five "
           "interactions to one of five states: *engaged* (few errors, fast), *confused* (many errors, fast), "
           "*frustrated* (many errors, slow), *bored* (few errors, very slow) or *neutral*. Fig. 2 shows the "
           "non-neutral states, their transitions and the rule-based responses.")
    P.runin("RL intervention engine.",
            "If the risk exceeds 60 and the label is negative, the engine picks one of eight actions (hint, visual "
            "aid, break, mind game, video, easier problem, challenge, none) ε-greedily from a Q-table updated by "
            "Q-learning [@sutton2018]:")
    P.eq("Q(s_t,a_t)←Q(s_t,a_t)+α[r_(t+1)+γ max_a Q(s_(t+1),a)-Q(s_t,a_t)]")
    P.para("The state is the detected label. The reward arrives with the learner’s next interaction: +1 for "
           "engaged, +0.3 for neutral, −1 for a negative state, +0.5 for leaving a negative state and +0.2 for a "
           "correct answer. The Emotional Agent turns the chosen action into a message for the learner.")

    P.figure("fig2_affect_states.png", "Affective states handled by the Emotional Agent. Solid arrows: typical "
             "transitions [@dmello2012]; dashed arrows: rule-based interventions (the Q-learning engine may choose "
             "any of the eight actions).", width_cm=9.0)
    # ------------------------------------------------------------------ 4
    P.h1("Learning-Path Planning and Client Resilience")
    P.h2("Curriculum Knowledge Graphs")
    P.para("Each subject is stored as a directed acyclic graph whose nodes are LOs and whose edges run from a "
           "prerequisite to the LO that depends on it. Three graphs were written by hand (mathematics, "
           "programming and data science; 6–10 LOs) and four were produced by the Graph Agent (biology, "
           "geography, physics and a non-academic ‘orange’ topic; 22–25 LOs). Following Haldar et al. "
           "[@haldar2025], cohesion adds direct links *I*~ij~ and shared neighbours *C*~ij~ (Eq. 4), and the IPS "
           "of an LO combines its in- and out-degree *I*~i~, *O*~i~ with a keyword-density weight *W*~k~/*d*~k~ "
           "(Eq. 5):")
    P.eq("S_ij=I_ij+C_ij")
    P.eq('"IPS"("LO"_i)=I_i/(I_i+O_i+λ)⋅W_k/d_k')
    P.para("Because edges point towards dependent LOs, IPS is near 0 for foundational LOs and near 1 for "
           "integrative ones (Fig. 3). The original "
           "study-plan generator follows topological generations in IPS order and inserts a review when an LO "
           "has recent errors.")
    P.h2("Feature-Based GRL Planner")
    P.para("Tabular Q-learning over graph nodes cannot transfer between curricula. Each candidate action *a* "
           "(an unlocked LO, or a review of a weak prerequisite) is therefore described by nine features "
           "φ(*s*,*a*): a bias term, IPS, cohesion with the previous LO, prerequisite readiness and "
           "knowledge gap from BKT estimates [@corbett1994], the share of LOs the action would unlock, a review "
           "flag, staleness and depth. The action value is linear in these features and is trained by "
           "semi-gradient Q-learning [@melo2007]:")
    P.eq("Q(s,a)=w^⊤ φ(s,a)")
    P.eq("w←w+α_w [r+γ max_(a^') Q(s^',a^')-Q(s,a)] φ(s,a)")
    P.para("The reward is the number of newly mastered LOs plus 0.2 per completed LO, minus a step cost of 0.02. "
           "As the weights do not depend on the domain, a planner trained on some graphs can sequence an unseen "
           "one. Sect. 6.6 therefore tests each graph with a planner that never saw it; the deployed weights were "
           "trained on all seven graphs (fallback: IPS order).")
    P.figure("fig3_knowledge_graph.png", "Data-science curriculum graph. Shading encodes IPS (Eq. 5); #k is the "
             "position of each LO in the plan produced by the deployed GRL planner.", width_cm=10.0)
    P.h2("GeminiClient Resilience Layer")
    P.para("All agents reach Gemini 2.5 Flash-Lite through one client. A deterministic smoother delays each "
           "request so that consecutive requests start at least Δ_{min} = 4 s apart, which corresponds to a quota "
           "of 15 requests per minute (RPM):")
    P.eq('t_"wait"=max(0,Δ_"min"-(t_"now"-t_"last"))')
    P.para("The revised client separates daily-quota responses, which are reported to the user, from per-minute "
           "and server errors, which are retried up to five times with exponential back-off that follows the "
           "server’s RetryInfo hint (capped at 30 s). The API key now travels in a request header rather than "
           "the URL and is no longer logged.")
    P.h2("Robust Structured-Output Extraction")
    P.para("The original Algorithm 1 took the text between the first ‘{’ and the last ‘}’, which breaks on JSON "
           "arrays (quizzes, roadmaps), trailing notes with braces and common LLM formatting slips. The revised "
           "procedure matches brackets outside quoted strings and checks each candidate against the schema:")
    P.code("**Algorithm 1.** Balanced-bracket JSON extraction with repair and validation", [
        "R ← StripMarkdownFences(R_raw)",
        "for each index i where R[i] ∈ {'[', '{'} (expected type first):",
        "    j ← MatchingBracket(R, i)          # skips quoted strings",
        "    if j = NULL: continue                # truncated payload",
        "    for S in [R[i..j], Repair(R[i..j])]:  # commas, escapes, quotes",
        "        obj ← json.loads(S) or literal_eval(S)",
        "        if obj ≠ NULL and Validate(obj, schema): return obj",
        "return NULL                              # caller reports an error",
    ])

    P.para("Fig. 4 shows the running dashboard for a new learner; the study plan follows the GRL order of "
           "Fig. 3.")
    P.figure("fig8_dashboard.png", "Dashboard of the running system: risk card (Eq. 2), GRL study plan and "
             "prerequisite map.", width_cm=9.2)
    # ------------------------------------------------------------------ 5
    P.h1("Implementation Audit")
    P.para("Table 1 lists the defects found by checking the code against Sects. 3 and 4 and by adding unit "
           "tests. The most serious were a millisecond/second mismatch in the risk score (Eq. 2) and an RL "
           "engine that never called its own update rule.")
    P.table("Defects found in the original implementation and their corrections.",
            ["Component", "Defect", "Consequence", "Correction"],
            [["Risk score (Eq. 2)", "latency in ms, τ in s", f"saturated on {R['sat_leg']} of steps",
              "seconds, δ = 1/s"],
             ["RL engine (Eq. 3)", "update never called", "Q-table never learned", "reward at next step"],
             ["Interventions", "content for 3 of 8 actions", "silent no-op actions", "content for all 8"],
             ["JSON extraction", "first ‘{’ to last ‘}’", "arrays mis-typed", "Alg. 1 + schema"],
             ["GeminiClient", "all 429s = daily quota", "no retry on RPM limits", "quota-aware retry"],
             ["GeminiClient", "API key in URL and logs", "key exposure", "header, not logged"],
             ["Study plan", "lifetime error count", "LOs stuck in review", "last 5 attempts"],
             ["AI Tutor", "duplicate method", "dead, misleading code", "removed"]],
            [2.6, 3.4, 3.4, 2.8], size=7.5, align=["left"] * 4)

    # ------------------------------------------------------------------ 6
    P.h1("Evaluation")
    P.h2("Protocol")
    P.para(f"**Live measurements.** On 6 December 2026, {R['n_calls']} representative agent calls were made "
           "to Gemini 2.5 Flash-Lite with the smoother on (lessons on five generic topics at four complexity levels, "
           f"quizzes, roadmaps, graphs, stories, messages, answer evaluations). They produced {R['n_req']} HTTP "
           f"requests: {R['n_5xx']} server errors (HTTP 503) were retried, and {R['n_429']} HTTP 429 responses "
           f"were classified as daily-quota exhaustion and not retried. Only {R['n_ok']} calls succeeded, so "
           "per-agent figures rest on small samples.")
    P.para("**Simulated learners.** No human participants took part. Simulated learners have BKT knowledge "
           "states (learn 0.25, slip 0.10, guess 0.25) [@corbett1994]; the learning probability is scaled by "
           "prerequisite readiness, current affect and a ZPD factor that penalises the gap between presented "
           "complexity and a capacity growing with age and ability (deliberately not the form of Eq. 1). Affect "
           "follows the transitions of Fig. 2 at rates informed by [@dmello2012,@baker2010], and response times "
           "are log-normal with state-dependent medians (engaged 15 s, confused 9 s, frustrated 42 s, bored "
           f"50 s). Each policy runs {R['n_eval_aff']} sessions of {R['T_aff']} steps for each of "
           f"{R['seeds_aff']} seeds (child, teen and adult cohorts); Q-learning is trained for "
           f"{R['n_train_aff']} sessions per seed. Results are means with 95% t-intervals over seeds; comparisons "
           "use two-sided paired permutation tests [@good2005] and give the paired difference Δ (± 95% CI) and "
           "Cohen’s *d*~z~. *Completion* is the share of sessions without dropout; "
           "*recovery* the share of frustration episodes that return to engagement within five steps.")
    P.h2("Live LLM Latency and Readability")
    lat = LIVE["latency"]

    cols = [("Lesson", "ai_tutor/lesson"), ("Quiz", "ai_tutor/quiz"), ("Eval.", "ai_tutor/evaluate"),
            ("Buddy", "study_buddy/quiz_from_text"), ("Roadmap", "roadmap/roadmap"),
            ("Graph", "graph_agent/knowledge_graph"), ("Story", "emotional_agent/story"),
            ("Message", "emotional_agent/message")]

    def lcell(key, field):
        d = lat[key]
        if field == "ok":
            return f"{d['ok']}/{d['n']}"
        return "–" if d["ok"] == 0 else f"{d[field]:.1f}"
    P.para(f"Successful calls (Table 2) took a median of {R['api_med']} s at the API (p95 {R['api_p95']} s) and "
           f"{R['tot_med']} s end to end (p95 {R['tot_p95']} s); graph generation was slowest. To test whether "
           "Eq. 1 changes the generated text, the Flesch–Kincaid grade "
           f"[@kincaid1975] was computed for {R['n_lessons']} lessons at four values of *C*(*u*). The grade rose from "
           f"{R['fk_lo']} at *C* = 3.0 to {R['fk_hi62']} at *C* = 6.2 and then flattened ({R['fk_hi78']} at "
           f"*C* = 7.8; Spearman ρ = {R['rho']}): the model follows the complexity score, but the effect "
           "saturates at the top of the range.")
    P.table("Live Gemini 2.5 Flash-Lite calls: successful/attempted calls and latency in seconds (Eval.: answer "
            "evaluation; Buddy: Study Buddy). Total time includes smoother waits and retries.",
            [""] + [c for c, _ in cols] + ["All"],
            [["OK / calls"] + [lcell(k, "ok") for _, k in cols] + [f"{R['n_ok']}/{R['n_calls']}"],
             ["API median"] + [lcell(k, "api_median") for _, k in cols] + [R["api_med"]],
             ["API p95"] + [lcell(k, "api_p95") for _, k in cols] + [R["api_p95"]],
             ["Total median"] + [lcell(k, "total_median") for _, k in cols] + [R["tot_med"]]],
            [2.05, 1.15, 0.95, 0.95, 1.1, 1.4, 1.05, 1.0, 1.4, 1.15], size=7.5)
    P.h2("Structured-Output Parsing")
    pp = PERT["per_perturbation"]
    strat_names = {"S0_naive": "S0 json.loads", "S1_fence_strip": "S1 strip fences",
                   "S2_first_last_brace": "S2 original Alg. 1", "S3_balanced_repair": "S3 revised Alg. 1"}
    pkeys = ["P0_clean", "P1_fenced", "P2_preamble", "P3_trailing_note", "P4_trailing_commas",
             "P5_unescaped_latex", "P6_python_literal"]
    rows = []
    for s, name in strat_names.items():
        rows.append([name, f"{LEX['totals'][s]}/{LEX['n']}"] + [str(pp[k][s]) for k in pkeys]
                    + [str(PERT["truncated_false_accept"][s]), pct(PERT["overall_recoverable"][s], 0)])
    P.table(f"Valid parses of live outputs and of {PERT['n_payloads']} payloads under perturbations P0–P6 "
            "(clean, fence, preamble, trailing note, trailing commas, raw LaTeX, Python literal); FA: false accepts.",
            ["Strategy", "Live", "P0", "P1", "P2", "P3", "P4", "P5", "P6", "FA", "P0–P6"],
            rows, [2.9, 1.2] + [0.8] * 7 + [0.85, 1.65], size=7.5)
    P.para(f"Of the {R['lex_n']} live JSON responses, {R['lex_fenced']} came in Markdown fences; the "
           f"original Algorithm 1 (S2) parsed {R['lex_s2']} but kept only the first object of quiz and roadmap "
           f"arrays. Overall S2 recovers {R['rec_s2']} of the recoverable "
           f"cases against {R['rec_s3']} for the revised algorithm (Table 3); no strategy accepted a truncated "
           "payload.")
    P.figure("fig5_rate_limit.png", f"Classroom load at a 15-RPM quota ({R['seeds_rate']} seeds): (a) failed requests; "
             "(b) p95 latency.", width_cm=7.6)
    P.h2("Rate Limiting Under Classroom Load")
    P.para(f"In a discrete-event simulation (Fig. 5), *N* learners each send a request every two minutes on "
           f"average to a rolling 15-RPM quota (service times resampled from the {R['rl_samples']} live "
           f"first-attempt calls; one simulated hour). Without control, {R['rl_none30']} of requests fail at "
           f"*N* = 30 and {R['rl_none50']} at *N* = 50; the original "
           f"client, which never retried a 429, fails as often ({R['rl_leg30']}). The implemented single-process "
           f"smoother (Sect. 4.3) removes failures but serialises requests: p95 latency grows from "
           f"{R['rl_sm_p95_20']} s at *N* = 20 to {R['rl_sm_p95_30']} s at *N* = 30. A shared token bucket "
           f"(burst 3; simulated only) is also failure-free, with a lower p95 at moderate load "
           f"({R['rl_tb_p95_20']} s at *N* = 20). Separate smoothers in four server workers break the guarantee "
           f"({R['rl_4w30']} failures at *N* = 30), so multi-worker servers need a shared limiter.")
    P.h2("Affect Detection and Interventions")
    P.para(f"On {R['n_steps']} simulated steps ({R['n_pos']} followed by dropout within five steps), the "
           f"corrected risk score predicts imminent dropout with an AUC of {R['auc_fix']}, close to the "
           f"millisecond version ({R['auc_leg']}) and above an error-only score ({R['auc_err']}). The unit "
           f"fix thus improves calibration rather than ranking: the old score hit its cap on {R['sat_leg']} of "
           f"steps (corrected: {R['sat_fix']}) and triggered interventions on {R['trig_leg']} of steps "
           f"({R['trig_fix']}). The weak link is the rule-based labeller (Fig. 6b). It returns *neutral* on "
           f"{R['neutral']} of steps, is only {R['acc_nn']} accurate on the rest and mostly reads boredom as "
           f"frustration or neutral. Per-class F1 is {R['f1_eng']} (engaged), {R['f1_conf']} (confused), "
           f"{R['f1_frus']} (frustrated) and {R['f1_bored']} (bored), macro-F1 {R['macro_f1']}.")
    P.para(f"Intervening still helps (Table 4). Rules raise completion from {R['cog_c']} to {R['rs_c']} (*p* "
           f"{R['p_rules_cog']}; {R['eff_rules_cog_c']}) and recovery from {R['cog_r']} to {R['rs_r']}, and gating them by Risk > 60 "
           f"costs almost nothing ({R['rg_c']}). Q-learning reaches {R['q_c']}, statistically indistinguishable "
           f"from the rules (*p* {R['p_q_rules_c']}; {R['eff_q_rules_c']}) but with lower recovery ({R['q_r']}, *p* "
           f"{R['p_q_rules_r']}); the oracle ({R['or_c']} / {R['or_r']}) shows the remaining headroom. In "
           f"{R['e3_n']} environments with randomly reassigned action effects, where the rules chose the best "
           f"action in only {R['e3_match']} of {R['e3_slots']} cases, Q-learning still did not beat them "
           f"(completion {R['e3_q_c']} vs. {R['e3_rs_c']}, *p* {R['e3_p_c']}). With a noisy label as its state, the learner "
           "cannot tell which action caused which outcome: detection, not learning, is the bottleneck.")
    pol_names = {"cognitive_only": "Cognitive only (no affect)", "rules_risk_gated": "Rules, Risk > 60 gate",
                 "rules_state": "Rules, every negative label", "q_learning": "Q-learning (Eq. 3)",
                 "oracle": "Oracle (upper bound)"}
    rows = [[name, mci(E2[k]["completion"]), mci(E2[k]["recovery"]), mci(E2[k]["neg_frac"]),
             mci(E2[k]["gain"]), f"{E2[k]['interventions']['mean']:.1f}"] for k, name in pol_names.items()]
    P.figure("fig6_interventions.png", f"(a) Intervention policies on simulated learners ({R['seeds_aff']} seeds; gated: "
             "Risk > 60; all: every negative label). (b) Confusion matrix of the rule-based affect labeller.",
             width_cm=8.2)
    P.table(f"Intervention policies on simulated learners (mean ± 95% CI over {R['seeds_aff']} seeds).",
            ["Policy", "Completion", "Recovery", "Neg. time", "Mastery gain", "Interv."], rows,
            [3.5, 1.9, 1.9, 1.8, 1.9, 1.2], size=7.5)
    P.runin("Age-aware complexity.",
            f"Replacing a fixed complexity of 5.5 with Eq. 1 cut the mismatch between presented complexity and "
            f"learner capacity from {R['e4_mm_fix']} to {R['e4_mm_eq1']} and raised mastery gain from "
            f"{R['e4_g_fix']} to {R['e4_g_eq1']} (*p* {R['e4_p_g']}; {R['eff_e4_g']}); completion rose from {R['e4_c_fix']} to "
            f"{R['e4_c_eq1']} (*p* {R['e4_p_c']}). Age alone did almost as well (gain {R['e4_g_age']}).")
    P.h2("Learning-Path Sequencing")
    P.para(f"Five sequencing policies were compared on all seven graphs. The GRL planner was trained "
           f"leave-one-domain-out ({R['n_train_path']} episodes on the six other graphs, {R['seeds_path']} "
           f"seeds) and evaluated on {R['n_eval_path']} simulated learners per graph with common random numbers. "
           "These learners have BKT knowledge, prerequisite-dependent learning, transfer between cohesive "
           "consecutive LOs and slow forgetting; an LO counts as completed after two correct answers in a row, "
           "and the budget is five steps per LO.")
    names = {"random_topo": "Random topological order", "kahn_topo": "Kahn topological order",
             "ips_review": "IPS order + review (original)", "greedy_cohesion": "Greedy cohesion (Eq. 4)",
             "grl": "GRL planner (Eqs. 6–7)"}
    rows = []
    for k, name in names.items():
        test = "–" if k == "grl" else pval(PT[f"grl_vs_{k}_final_mastery"])
        rows.append([name, mci(PM["final_mastery"][k]), f"{PM['completed_frac'][k]['mean']:.3f}",
                     f"{PM['path_cohesion'][k]['mean']:.2f}", pct(PM["review_frac"][k]["mean"], 0), test])
    dg, di = per_graph_delta("grl"), per_graph_delta("ips_review")
    assert min(dg) > 0 and max(di) < 0

    def sg(x):
        return f"{x:+.1f}".replace("-", "−")
    P.para(f"The GRL planner reached a final mastery of {R['p_grl_m']}, above the Kahn ({R['p_kahn_m']}) and "
           f"random ({R['p_rand_m']}) orders and well above the original IPS-plus-review policy ({R['p_ips_m']}; "
           f"*p* {R['p_t_ips']}; {R['eff_grl_ips']}), which spent {R['p_ips_rev']} of its budget on reviews against {R['p_grl_rev']} "
           f"for GRL (Table 5). Greedy cohesion was slightly but consistently better ({R['p_gc_m']}; "
           f"GRL {R['eff_grl_gc']}, *p* {R['p_t_gc']}). The held-out planners’ mean weights penalise reviews (*w* = "
           f"{neg(R['wl_review'])}), reward readiness and cohesion ({R['wl_ready']}, {R['wl_coh']}) and weight "
           f"IPS slightly negatively ({neg(R['wl_ips'])}), so the planner rediscovers the cohesion "
           f"heuristic. GRL beat the Kahn order on all seven held-out graphs ({sg(min(dg))} to {sg(max(dg))} pp) "
           f"and IPS plus review lost on all seven. Sensitivity runs locate the gain over Kahn in transfer "
           f"(with neither transfer nor forgetting: {R['s_neither_grl']} vs. {R['s_neither_kahn']}) and the small "
           f"deficit to greedy cohesion in forgetting (forgetting only: {R['s_fo_grl']} vs. {R['s_fo_gc']}; "
           f"transfer only: {R['s_tr_grl']} vs. {R['s_tr_gc']}). The planner’s value is thus transfer, not "
           "superiority: trained on other curricula, it orders an unseen one almost as well as the best baseline.")

    P.table(f"Learning-path policies on held-out graphs (GRL trained on the other six; {len(PATH['graphs'])} "
            f"graphs × {R['seeds_path']} seeds; deployed weights not used). *p*: GRL vs. policy, final mastery.",
            ["Policy", "Final mastery", "Completed", "Cohesion", "Reviews", "*p*"], rows,
            [3.9, 2.1, 1.6, 1.5, 1.5, 1.6], size=7.5)
    # ------------------------------------------------------------------ 7
    P.h1("Discussion and Limitations")
    P.para("Apart from the live LLM measurements, all outcomes come from simulated learners whose assumptions "
           "(intervention effects, transfer, forgetting, response times) are released with the code but not "
           "fitted to learner data, so absolute numbers are not classroom forecasts and the gains in persistence, "
           "recovery and mastery are untested on real learners; the parsing, quota and "
           "detection-noise findings depend least on them. The live sample is small (free-tier quota), "
           "four of the seven graphs were LLM-generated, and the affect model estimates states from correctness "
           "and response time only and was scored against simulated, not observed, emotions. The negative results echo warnings about RL for instructional sequencing "
           "[@doroudi2019]: better detection should precede learned policies.")

    # ------------------------------------------------------------------ 8
    P.h1("Conclusion and Future Work")
    P.para(f"This paper presented a developmentally adaptive multi-agent tutor, corrected eight implementation "
           "defects and evaluated each component reproducibly. The corrected system parses agent output reliably, "
           "adapts reading level to the learner, avoids quota failures as a single server process (simulated "
           f"p95: {R['rl_sm_p95_20']} s at 20 learners, {R['rl_sm_p95_25']} s at 25) and improves simulated persistence through rule-based interventions; its GRL planner transfers to "
           "unseen curricula but does not beat a simpler cohesion heuristic. Future work includes a classroom study with "
           "ethics approval and informed consent, richer affect signals, a shared token bucket and learned "
           "policies once detection is reliable.")

    # ------------------------------------------------------------------ declarations
    par = P.p("acknowlegments")
    add_runs(par, "**Acknowledgments.** This research received no specific grant from any funding agency in the "
                  "public, commercial or not-for-profit sectors.")
    par = P.p("acknowlegments")
    par.paragraph_format.space_before = Pt(5)
    add_runs(par, "**Ethics Statement.** No human participants, human data or animals were involved. Learner data "
                  "come from the simulator of Sect. 6.1; live LLM calls used generic topics and no personal data.")
    par = P.p("acknowlegments")
    par.paragraph_format.space_before = Pt(5)
    add_runs(par, "**Use of Generative AI.** Gemini 2.5 Flash-Lite is a component of the system under study. "
                  "Claude (Anthropic) assisted with code refactoring, experiment scripting and language editing. "
                  "The authors verified all code, results and text and take full responsibility for the content.")
    par = P.p("acknowlegments")
    par.paragraph_format.space_before = Pt(5)
    add_runs(par, "**Data and Code Availability.** Source code, experiment scripts, raw live-call logs, result "
                  "files and figure scripts are available at "
                  "https://github.com/TejaswiBhavani/AI-Based-Personalized-Learning-System (directory "
                  "backend/research).")
    par = P.p("acknowlegments")
    par.paragraph_format.space_before = Pt(5)
    add_runs(par, "**Disclosure of Interests.** The authors have no competing interests to declare that are "
                  "relevant to the content of this article.")
    P.references()
    P.save(OUT)
    unused = [k for k in REFS if k not in CITE_ORDER]
    print("saved", OUT)
    print("figures", P.fig_no, "tables", P.tab_no, "equations", P.eq_no, "references", len(CITE_ORDER),
          "unused refs", unused)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: python paper/build_paper.py <splnproc2311.docm>")
    build(sys.argv[1])
