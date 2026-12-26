"""Report of the questions visitors asked that had no prepared answer.

    python tools/question_report.py            # last 30 days
    python tools/question_report.py --days 7

Writes reports/questions-<date>.md and data/faq_candidates.json:
- ranked list of unknown questions (live AI answers, cached answers, offline misses)
- the AI answer each one got, ready to promote to the FAQ (tools/promote_questions.py)
- a ready Google Flow prompt for the most-asked ones, to make them premade videos
"""
import argparse
import json
import re
import time
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QDIR = ROOT / "cache" / "questions"
UNKNOWN = {"live", "cached"}


def norm(text):
    text = text.lower().replace("’", "'")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9' ]+", " ", text)).strip()


def slug(text):
    return "_".join(norm(text).replace("'", "").split()[:6]) or "question"


def flow_template():
    text = (ROOT / "FLOW_PROMPTS.txt").read_text(encoding="utf-8")
    m = re.search(r"--- \d+\. \S+\.mp4[^\n]*\n(.*?)\n", text, re.S)
    line = m.group(1) if m else ""
    spoken = re.search(r'pace: "(.*?)"', line)
    return line, spoken.group(1) if spoken else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--top", type=int, default=25)
    args = ap.parse_args()
    since = time.time() - args.days * 86400

    rows = []
    log = QDIR / "questions.jsonl"
    if log.exists():
        for line in log.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("ts", 0) >= since:
                rows.append(r)
    cache = {}
    if (QDIR / "answers.json").exists():
        cache = json.loads((QDIR / "answers.json").read_text(encoding="utf-8"))

    totals = defaultdict(int)
    groups = defaultdict(lambda: {"count": 0, "asked": [], "last": 0})
    for r in rows:
        totals[r["source"]] += 1
        unknown = r["source"] in UNKNOWN or (r["source"] == "offline" and not r.get("id"))
        if not unknown:
            continue
        g = groups[norm(r["q"])]
        g["count"] += 1
        g["last"] = max(g["last"], r["ts"])
        if r["q"] not in g["asked"]:
            g["asked"].append(r["q"])

    ranked = sorted(groups.items(), key=lambda kv: (-kv[1]["count"], -kv[1]["last"]))[: args.top]
    template, spoken = flow_template()

    candidates, lines = [], []
    today = date.today().isoformat()
    lines += [f"# Saha AVC — unknown questions ({today}, last {args.days} days)", "",
              f"Questions asked: **{len(rows)}** — videos {totals['library']}, instant FAQ {totals['faq']}, "
              f"AI {totals['live']}, cached AI {totals['cached']}, while PC was away {totals['offline']}.", "",
              "To add answers to the FAQ: `python tools/promote_questions.py <id> <id> ...` (ids below).", ""]
    for i, (key, g) in enumerate(ranked, 1):
        hit = cache.get(key)
        answer = hit["answer"] if hit else "(no answer saved yet — it will be written next time the PC is on)"
        cid = slug(g["asked"][0])
        candidates.append({"id": cid, "questions": g["asked"][:10], "answer": answer if hit else None,
                           "count": g["count"]})
        lines += [f"## {i}. {g['asked'][0]}  —  asked {g['count']}×", f"- id: `{cid}`"]
        if len(g["asked"]) > 1:
            lines.append("- also asked as: " + "; ".join(g["asked"][1:5]))
        lines += [f"- AI answer: {answer}"]
        if hit and template and spoken and i <= 10:
            spoken_line = answer.replace('"', "'").replace("AVC", "A-V-C")
            lines += ["- Google Flow prompt (save as `library/" + cid + ".mp4`):", "",
                      "  " + template.replace(spoken, spoken_line), ""]
        lines.append("")

    (ROOT / "reports").mkdir(exist_ok=True)
    out = ROOT / "reports" / f"questions-{today}.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    (ROOT / "data" / "faq_candidates.json").write_text(
        json.dumps({"made": today, "candidates": candidates}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(rows)} questions, {len(groups)} unknown. Report: {out}")


if __name__ == "__main__":
    main()
