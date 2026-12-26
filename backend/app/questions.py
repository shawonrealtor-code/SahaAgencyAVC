"""Question log + answer cache (all on the office PC, in cache/questions/).

- Every question is appended to questions.jsonl: time, question, how it was answered, score, ms.
- Live AI answers are kept in answers.json, so the same question later is answered instantly.
- Questions asked while the PC was unreachable arrive later from the screen (origin "offline").

Reports and promoting answers to the FAQ: tools/question_report.py and tools/promote_questions.py.
"""

import json
import logging
import re
import threading
import time
from pathlib import Path

log = logging.getLogger("saha.questions")

DIR = Path("/app/cache/questions")
LOG_FILE = DIR / "questions.jsonl"
CACHE_FILE = DIR / "answers.json"
CACHE_DAYS = 60          # cached AI answers older than this are written fresh
MAX_LEN = 300            # ignore anything longer (pasted text, noise)
_lock = threading.Lock()


def norm(text: str) -> str:
    text = text.lower().replace("’", "'")
    text = re.sub(r"[^a-z0-9' ]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def record(question: str, source: str, how: str = "", score: float = 0.0, ms: float = 0.0,
           answer_id: str = "", origin: str = "live", ts: float | None = None) -> None:
    question = (question or "").strip()
    if not question or len(question) > MAX_LEN:
        return
    row = {"ts": round(ts or time.time(), 1), "q": question, "source": source, "how": how,
           "score": round(float(score or 0), 3), "ms": round(float(ms or 0)), "id": answer_id, "origin": origin}
    try:
        with _lock:
            DIR.mkdir(parents=True, exist_ok=True)
            with LOG_FILE.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError as error:
        log.warning("Could not log question: %s", error)


def _load_cache() -> dict:
    try:
        return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def cached_answer(question: str) -> str | None:
    key = norm(question)
    if not key:
        return None
    with _lock:
        cache = _load_cache()
        hit = cache.get(key)
        if not hit or time.time() - hit.get("first", 0) > CACHE_DAYS * 86400:
            return None
        hit["count"] = hit.get("count", 1) + 1
        hit["last"] = time.time()
        _save(cache)
    return hit["answer"]


def remember_answer(question: str, answer: str) -> None:
    key = norm(question)
    if not key or not answer or len(question) > MAX_LEN:
        return
    with _lock:
        cache = _load_cache()
        now = time.time()
        cache[key] = {"question": question.strip(), "answer": answer, "count": 1, "first": now, "last": now}
        _save(cache)


def _save(cache: dict) -> None:
    try:
        DIR.mkdir(parents=True, exist_ok=True)
        tmp = CACHE_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(CACHE_FILE)
    except OSError as error:
        log.warning("Could not save answer cache: %s", error)
