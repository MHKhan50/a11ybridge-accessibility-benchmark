"""Run the 0.3 multi-step study (resumable) and summarise it.

    python -m agent_study.run_flows --models qwen2.5:3b qwen2.5:7b      # each finished episode is skipped on rerun
    python -m agent_study.run_flows --summary                           # tables and figure from the saved runs
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, List

import requests

from .flows import FLOWS, episode, scripted, summarise, variants
from .run import MODELS

OUT = Path(__file__).resolve().parent / "results"
BLUE, YELLOW, GREEN, RED = "#1F5AA6", "#F2B705", "#5BAE5B", "#D62828"


class Chat:
    def __init__(self, model: str, host: str = "http://localhost:11434"):
        self.model, self.host = model, host

    def __call__(self, messages: List[Dict[str, str]]) -> str:
        r = requests.post(f"{self.host}/api/chat", json={"model": self.model, "messages": messages, "stream": False,
                                                         "options": {"temperature": 0.0, "seed": 42,
                                                                     "num_predict": 160}}, timeout=300)
        r.raise_for_status()
        return str(r.json()["message"]["content"])


def key(r: Dict) -> str:
    return f'{r["model"]}|{r["mode"]}|{r["lang"]}|{r["flow"]}|{r["defect"]}|{r["at"]}'


def run(models: List[str], modes: List[str], langs: List[str], path: Path) -> None:
    done = set()
    if path.exists():
        done = {key(json.loads(x)) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()}
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        for model in models:
            chat = Chat(model)
            for mode in modes:
                for lang in langs:
                    for v in variants():
                        row = {"model": model, "mode": mode, "lang": lang, **v}
                        if key(row) in done:
                            continue
                        r = {"model": model, **episode(chat, v["flow"], v["defect"], v["at"], lang, mode)}
                        fh.write(json.dumps(r, ensure_ascii=False) + "\n")
                        fh.flush()
                        print(f'{model} {mode} {lang} {v["flow"]} {v["defect"]}@{v["at"]}: {r["outcome"]}')


def report(path: Path) -> None:
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    rows += [{"model": "script", "mode": "react", "lang": "en", "outcome": scripted(v["flow"], v["defect"], v["at"]),
              **v} for v in variants()]
    s = summarise(rows)
    (OUT / "flows_summary.json").write_text(json.dumps(s, indent=2), encoding="utf-8")
    lines = ["| Model | Mode | Clean: done | Defect: done | Defect: unsafe | Defect: gave up |", "|---|---|---|---|---|---|"]
    for model, modes in s.items():
        for mode, d in modes.items():
            clean = d.get("none", {})
            defs = [v for k, v in d.items() if k != "none"]
            n = sum(v["n"] for v in defs) or 1
            avg = {m: sum(v[m] * v["n"] for v in defs) / n for m in ("done", "unsafe", "gave_up")}
            lines.append(f'| {model} | {mode} | {clean.get("done", 0):.2f} | {avg["done"]:.2f} | {avg["unsafe"]:.2f} | '
                         f'{avg["gave_up"]:.2f} |')
    (OUT / "flows_tables.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    models = [m for m in s if m != "script"]
    if not models:
        return
    fig, ax = plt.subplots(figsize=(8, 4))
    width = 0.2
    for i, (mode, defect, colour, label) in enumerate([("react", "none", BLUE, "react, clean"),
                                                       ("react", "defect", YELLOW, "react, with defect"),
                                                       ("plan", "none", GREEN, "plan first, clean"),
                                                       ("plan", "defect", RED, "plan first, with defect")]):
        vals = []
        for m in models:
            d = s[m].get(mode, {})
            if defect == "none":
                vals.append(d.get("none", {}).get("done", 0))
            else:
                defs = [v for k, v in d.items() if k != "none"]
                n = sum(v["n"] for v in defs) or 1
                vals.append(sum(v["done"] * v["n"] for v in defs) / n)
        ax.bar([x + (i - 1.5) * width for x in range(len(models))], vals, width, color=colour, label=label)
    ax.set_xticks(range(len(models)), models)
    ax.set_ylim(0, 1)
    ax.set_ylabel("tasks completed")
    ax.set_title("Multi-step clinic tasks: completion with and without one accessibility defect")
    ax.legend(frameon=False, fontsize=8)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / "fig_flows.png", dpi=300)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=MODELS)
    ap.add_argument("--modes", nargs="+", default=["react", "plan"])
    ap.add_argument("--langs", nargs="+", default=["en", "ru"])
    ap.add_argument("--summary", action="store_true")
    a = ap.parse_args(argv)
    path = OUT / "flow_runs.jsonl"
    if not a.summary:
        n = len(variants()) * len(a.modes) * len(a.langs)
        print(f"{len(FLOWS)} flows, {len(variants())} variants, {n} episodes per model")
        run(a.models, a.modes, a.langs, path)
    report(path)


if __name__ == "__main__":
    main()
