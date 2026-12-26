"""Build avatar-frontend/public/offline.json: every prepared answer + question, and the matcher's word
lists, so the screen can still answer when the office PC (backend) is unreachable.

Run after changing data/answer_library.json or data/faq.json:  python tools/build_offline.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app import faq  # noqa: E402  (same word lists as the backend matcher)

library = json.loads((ROOT / "data/answer_library.json").read_text(encoding="utf-8"))["answers"]
faqs = json.loads((ROOT / "data/faq.json").read_text(encoding="utf-8"))["faq"]
learned = ROOT / "data/faq_learned.json"
if learned.exists():
    faqs += json.loads(learned.read_text(encoding="utf-8")).get("faq", [])

answers, by_lib = [], {}
for e in library:
    if not e.get("id") or e["id"] in faq.SKIP_IDS:
        continue
    a = {"key": "lib:" + e["id"], "text": e["text"], "speech": e.get("speech") or e["text"],
         "videos": e.get("videos", []), "questions": list(e.get("questions", []))}
    by_lib[e["id"]] = a
    answers.append(a)
for e in faqs:
    if e.get("video") in by_lib:
        by_lib[e["video"]]["questions"] += e.get("questions", [])
        continue
    answers.append({"key": "faq:" + e["id"], "text": e["answer"], "speech": e.get("speech") or e["answer"],
                    "videos": [], "questions": e.get("questions", [])})

out = {
    "version": 1,
    "strong": 0.45,  # no AI to break ties offline, so a little lower than the backend's 0.62
    "stop": sorted(faq.STOP),
    "synonyms": faq.SYNONYMS,
    "topics": sorted(faq.TOPICS),
    "phrases": faq.KEEP_PHRASES,
    "answers": answers,
}
path = ROOT / "avatar-frontend/public/offline.json"
path.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print(f"offline.json: {len(answers)} answers, {sum(len(a['questions']) for a in answers)} questions, "
      f"{path.stat().st_size // 1024} KB")
