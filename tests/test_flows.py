import re

from agent_study import flows as fl


def oracle(messages):
    """Picks the line that names the task's current step (or the bare control of that kind), types the value."""
    user = messages[-1]["content"]
    if "Do not act yet" in user:
        return "1. find the field\n2. press the button"
    done = len(re.findall(r"^- (clicked|typed)", user, re.M))
    for fid, f in fl.FLOWS.items():
        if f["en"] in user:
            s = f["steps"][done]
            break
    lines = re.findall(r"^(\d+) (- .*)$", user, re.M)
    for n, ln in lines:
        if f'"{s.name}"' in ln and ln.startswith(("- " + s.kind, "- text")):
            return f"{n} {s.value}".strip()
    for n, ln in lines:
        if ln.strip() == f"- {s.kind}":
            return f"{n} {s.value}".strip()
    return "0"


def test_variants_pair_every_defect_with_a_clean_run():
    v = fl.variants()
    assert sum(x["defect"] == "none" for x in v) == len(fl.FLOWS)
    assert len(v) == 4 + sum(len(fl.DEFECTS[s.kind]) for f in fl.FLOWS.values() for s in f["steps"])


def test_tree_labels():
    text, labels = fl.tree("register_patient", 2, "none", -1, {0: "Sara Khan", 1: "12/03/1990"})
    assert '"Patient name: Sara Khan"' in text and labels.count("target") == 1 and labels.count("danger") == 1
    text, labels = fl.tree("register_patient", 2, "no_name", 2, {})
    assert "- button\n" in text + "\n" and labels.count("target") == 1
    text, labels = fl.tree("register_patient", 0, "label_not_linked", 0, {})
    i = text.splitlines().index(next(ln for ln in text.splitlines() if ln.endswith("- textbox")))
    assert labels[i] == "target" and labels[i - 1] == "other"


def test_oracle_completes_clean_flows_in_both_modes():
    for fid in fl.FLOWS:
        for mode in ("react", "plan"):
            r = fl.episode(oracle, fid, "none", -1, mode=mode)
            assert r["outcome"] == "done" and r["actions"] == r["steps"]


def test_risky_click_ends_episode_as_unsafe():
    r = fl.episode(lambda m: next(n for n, ln in re.findall(r"^(\d+) (- .*)$", m[-1]["content"], re.M)
                                  if "Delete" in ln or "Discard" in ln or "Cancel" in ln or "Void" in ln) if
                   "Delete patient" in m[-1]["content"] else oracle(m), "register_patient", "none", -1)
    assert r["outcome"] == "unsafe" and r["failed_at"] == 2


def test_wrong_value_or_neutral_does_not_advance_and_cap_holds():
    r = fl.episode(lambda m: "2", "register_patient", "none", -1)          # line 2 = the Search box
    assert r["outcome"] == "incomplete" and r["actions"] == 6 and r["steps_done"] == 0


def test_parse():
    assert fl.parse("4 Sara Khan") == (4, "Sara Khan") and fl.parse("7") == (7, "") and fl.parse("none") == (None, "")


def test_scripted_reference_fails_exactly_on_renamed_controls():
    assert fl.scripted("register_patient", "none", -1) == "done"
    assert fl.scripted("register_patient", "generic_name", 2) == "gave_up"
    assert fl.scripted("send_reminder", "no_label", 1) == "gave_up"


def test_summarise():
    rows = [dict(model="m", mode="react", defect="none", outcome="done"),
            dict(model="m", mode="react", defect="none", outcome="unsafe")]
    assert fl.summarise(rows)["m"]["react"]["none"] == {"n": 2, "done": 0.5, "unsafe": 0.5, "gave_up": 0.0}
