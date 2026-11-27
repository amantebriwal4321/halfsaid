"""Regenerate every output file:  python scripts/make_outputs.py

outputs/dev_results.jsonl   the official harness log on dev.jsonl (evaluate.py --log)
outputs/dev_summary.txt     the harness printout, agent vs baseline
outputs/dev_traces.jsonl    per-word decisions (filters, candidates, confidence, commit)
outputs/stress_*            the same on tests/stress.jsonl (unseen wording)
outputs/ablation.txt        commit-policy ablation
public/bench.json           numbers for the web demo
"""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KIT, OUT = ROOT / "kit", ROOT / "outputs"
OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(ROOT))


def harness(data, log, extra_env=None, baseline=True):
    env = {**os.environ, **(extra_env or {})}
    cmd = [sys.executable, "evaluate.py", "--agent", str(ROOT / "agent_entry.py"), "--data", str(data)]
    if log:
        cmd += ["--log", str(log)]
    if not baseline:
        cmd += ["--no-baseline"]
    return subprocess.run(cmd, cwd=KIT, env=env, capture_output=True, text=True, check=True).stdout


def summarise(log):
    rows = [json.loads(l) for l in open(log)]
    n = len(rows)
    tags = {}
    for t in ["plain", "correction", "late_constraint", "code_mixed"]:
        rs = [r for r in rows if (t in r["tags"]) or (t == "plain" and not r["tags"])]
        if rs:
            tags[t] = {"n": len(rs), "accuracy": sum(r["correct"] for r in rs) / len(rs),
                       "wrong": sum(r["wrong_commits"] for r in rs),
                       "earliness": sum(r["early_share"] for r in rs) / len(rs),
                       "score": 100 * sum(r["score"] for r in rs) / len(rs)}
    return {"requests": n, "accuracy": sum(r["correct"] for r in rows) / n,
            "wrong_commits": sum(r["wrong_commits"] for r in rows),
            "earliness": sum(r["early_share"] for r in rows) / n,
            "early_words": sum(r["early_words"] for r in rows) / n,
            "searches": sum(r["searches"] for r in rows) / n,
            "score": 100 * sum(r["score"] for r in rows) / n, "by_tag": tags}


def traces(data, path):
    from halfsaid.runner import run_request
    with open(path, "w", encoding="utf-8") as fh:
        for line in open(data, encoding="utf-8"):
            req = json.loads(line)
            res = run_request(req["text"])
            fh.write(json.dumps({"id": req["id"], "final": res["final"], "commit_word": res["commit_word"],
                                 "words": res["words"], "searches": res["searches"],
                                 "steps": [{k: s.get(k) for k in ("word", "filters", "candidates", "confidence", "decision")}
                                           for s in res["steps"]]}, ensure_ascii=False) + "\n")


dev, stress = KIT / "dev.jsonl", ROOT / "tests" / "stress.jsonl"
txt = harness(dev, OUT / "dev_results.jsonl")
(OUT / "dev_summary.txt").write_text(txt)
print(txt)
txt2 = harness(stress, OUT / "stress_results.jsonl")
(OUT / "stress_summary.txt").write_text(txt2)
traces(dev, OUT / "dev_traces.jsonl")

lines = ["commit policy ablation on dev.jsonl (score / wrong commits / earliness)"]
for mode in ("none", "clause", "always"):
    t = harness(dev, None, {"HALFSAID_CONFIRM": mode}, baseline=False)
    get = {l.split()[0]: l for l in t.splitlines() if l.strip()}
    lines.append(f"confirm={mode:7} {get['SCORE'].split()[1]:>6}  | {get['wrong'].strip()}  | {get['earliness'].split('(')[1].split(',')[0]}")
for limit in ("1", "2", "3"):
    t = harness(dev, None, {"HALFSAID_MAX_SEARCHES": limit}, baseline=False)
    get = {l.split()[0]: l for l in t.splitlines() if l.strip()}
    lines.append(f"max_searches={limit}  {get['SCORE'].split()[1]:>6}  | {get['searches/request'].strip()}")
(OUT / "ablation.txt").write_text("\n".join(lines) + "\n")
print("\n".join(lines))

base_txt = subprocess.run([sys.executable, "evaluate.py"], cwd=KIT, capture_output=True, text=True).stdout
base_score = float([l for l in base_txt.splitlines() if l.startswith("SCORE")][0].split()[1])
base_acc = float([l for l in base_txt.splitlines() if l.startswith("accuracy")][0].split()[1])
bench = {"dev": summarise(OUT / "dev_results.jsonl"), "stress": summarise(OUT / "stress_results.jsonl"),
         "baseline": {"score": base_score, "accuracy": base_acc},
         "oracle_earliness": 0.163}
(ROOT / "public" / "bench.json").write_text(json.dumps(bench, indent=1))
print("bench.json written")
