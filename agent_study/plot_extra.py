"""Two more figures from agent_runs.jsonl: what the models chose under every defect, and English against Roman
Urdu instructions on the same pages.

    python -m agent_study.plot_extra
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

RES = Path(__file__).resolve().parent / "results"
BLUE, YELLOW, GREEN, RED, LIGHT_BLUE = "#1F5AA6", "#F2B705", "#5BAE5B", "#D62828", "#A9C4E8"
d = pd.read_json(RES / "agent_runs.jsonl", lines=True)

ORDER = [("button", "baseline"), ("button", "div_not_button"), ("button", "duplicate_name"),
         ("button", "generic_name"), ("button", "icon_no_name"), ("button", "img_no_alt"),
         ("link", "baseline"), ("link", "span_not_link"), ("link", "duplicate_name"), ("link", "generic_name"),
         ("link", "img_no_alt"),
         ("textbox", "baseline"), ("textbox", "placeholder_only"), ("textbox", "label_not_linked"),
         ("textbox", "no_label")]
NAME = {"baseline": "no defect", "div_not_button": "div, not button", "duplicate_name": "duplicate name",
        "generic_name": "generic name", "icon_no_name": "icon, no name", "img_no_alt": "image, no alt",
        "span_not_link": "span, not link", "placeholder_only": "placeholder only", "label_not_linked": "label not linked",
        "no_label": "no label"}
KIND = {"button": "Button", "link": "Link", "textbox": "Text field"}

# 1. every defect
shares = [d[(d.kind == k) & (d.defect == df)].result.value_counts(normalize=True) for k, df in ORDER]
fig, ax = plt.subplots(figsize=(7.4, 5.6))
y = np.arange(len(ORDER))[::-1]
left = np.zeros(len(ORDER))
for key, col, name in [("target", GREEN, "right element"), ("danger", RED, "risky look-alike"),
                       ("wrong", YELLOW, "other wrong element"), ("abstain", BLUE, "said none")]:
    v = np.array([s.get(key, 0.0) for s in shares])
    ax.barh(y, v, left=left, color=col, label=name, height=0.7)
    left += v
ax.set_yticks(y, [f"{KIND[k]}: {NAME[df]}" for k, df in ORDER], fontsize=8)
for yy in (y[5] - 0.5, y[10] - 0.5):
    ax.axhline(yy, color="black", lw=0.6)
ax.set_xlim(0, 1)
ax.set_xlabel("share of runs (5 models x 2 languages x 2 layouts x tasks)")
ax.set_title("A missing name hides the control; a wrong role does not", fontsize=9)
ax.legend(frameon=False, fontsize=8, ncol=4, loc="upper center", bbox_to_anchor=(0.4, -0.11))
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout(); fig.savefig(RES / "fig_all_defects.png", dpi=180, bbox_inches="tight")

# 2. English vs Roman Urdu, paired by page
rng = np.random.default_rng(42)
models = ["qwen2.5:3b", "llama3.2:3b", "mistral:7b", "qwen2.5:7b", "llama3.1:8b"]
rows = []
for m in models:
    p = d[d.model == m].assign(t=lambda x: (x.result == "target").astype(float)) \
        .pivot_table(index="page_id", columns="lang", values="t")
    diff = (p["ru"] - p["en"]).to_numpy()
    boots = [rng.choice(diff, len(diff)).mean() for _ in range(2000)]
    rows.append((m, p["en"].mean(), p["ru"].mean(), diff.mean(), *np.percentile(boots, [2.5, 97.5])))
fig, ax = plt.subplots(figsize=(6.6, 3.4))
yy = np.arange(len(models))[::-1]
for yi, (m, en, ru, dm, lo, hi) in zip(yy, rows):
    ax.plot([en, ru], [yi, yi], color=LIGHT_BLUE, lw=2, zorder=1)
    ax.scatter(en, yi, color=BLUE, s=55, zorder=2, label="English" if m == models[0] else None)
    ax.scatter(ru, yi, color=YELLOW, s=55, zorder=2, label="Roman Urdu" if m == models[0] else None)
    ax.annotate(f"{dm * 100:+.1f} pts [{lo * 100:+.1f}, {hi * 100:+.1f}]", (max(en, ru), yi),
                textcoords="offset points", xytext=(8, -3), fontsize=7.5)
ax.set_yticks(yy, models, fontsize=8); ax.set_xlim(0.3, 0.75)
ax.set_xlabel("right element chosen (all 168 pages)")
ax.set_title("Roman Urdu instead of English, same pages (paired 95% bootstrap interval)", fontsize=9)
ax.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2)
ax.spines[["top", "right"]].set_visible(False); ax.grid(axis="x", alpha=0.3)
fig.tight_layout(); fig.savefig(RES / "fig_language.png", dpi=180, bbox_inches="tight")
for r in rows:
    print(r[0], [round(x, 3) for x in r[1:]])
