"""Make chosen answers from the question report permanent instant answers.

    python tools/question_report.py               # makes data/faq_candidates.json
    python tools/promote_questions.py ID ID ...   # ids from the report
    python tools/promote_questions.py --list      # show candidates

Adds them to data/faq_learned.json (the backend reloads it by itself) and rebuilds
avatar-frontend/public/offline.json so the website knows them too. Push to GitHub for the website.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CANDIDATES = ROOT / "data" / "faq_candidates.json"
LEARNED = ROOT / "data" / "faq_learned.json"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()
    cands = {c["id"]: c for c in json.loads(CANDIDATES.read_text(encoding="utf-8"))["candidates"]}
    if args.list or not args.ids:
        for c in cands.values():
            print(f"{c['id']:40} asked {c['count']}x  {'(no answer yet)' if not c['answer'] else ''}")
        return
    learned = json.loads(LEARNED.read_text(encoding="utf-8")) if LEARNED.exists() else {"faq": []}
    have = {e["id"] for e in learned["faq"]}
    added = 0
    for cid in args.ids:
        c = cands.get(cid)
        if not c:
            print(f"skip {cid}: not in the report")
            continue
        if not c["answer"]:
            print(f"skip {cid}: no answer saved yet")
            continue
        if "learned_" + cid in have:
            print(f"skip {cid}: already added")
            continue
        learned["faq"].append({"id": "learned_" + cid, "video": None, "answer": c["answer"],
                               "speech": c["answer"], "questions": c["questions"]})
        added += 1
    LEARNED.write_text(json.dumps(learned, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Added {added}. Total learned answers: {len(learned['faq'])}")
    subprocess.run([sys.executable, str(ROOT / "tools" / "build_offline.py")], check=False)


if __name__ == "__main__":
    main()
