"""Measure Saha AVC answer times on the office PC.

Run with the backend up:  python measure_timings.py
Optional backend address: python measure_timings.py http://localhost:8081
Writes timings.csv and prints a summary per answer path (library / faq / live)
plus the voice time for each answer. No extra packages needed.
"""
import csv, json, statistics, sys, time, urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8081").rstrip("/")
QUESTIONS = [
    # expected: library (premade video)
    "hello", "what are your hours", "where is your office", "how do I file a claim",
    "do you offer home insurance", "who are you",
    # expected: faq (instant spoken answer)
    "how much does car insurance cost in virginia", "what is a deductible",
    "do I need flood insurance", "what does renters insurance cover",
    "is term life cheaper than whole life", "what is an umbrella policy",
    # expected: live (AI writes the answer)
    "can you explain why my premium went up after a storm in my neighborhood",
    "my teenage son got his license, what should I do first",
    "compare general liability with professional liability for a small bakery",
]
HEAD = {"Content-Type": "application/json", "ngrok-skip-browser-warning": "1"}

def post(path, body, timeout=120):
    req = urllib.request.Request(BASE + path, json.dumps(body).encode(), HEAD)
    t = time.perf_counter()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
    return (time.perf_counter() - t) * 1000, data

rows = []
for q in QUESTIONS:
    try:
        ask_ms, data = post("/api/ask", {"message": q})
        reply = json.loads(data)
        tts_ms = ""
        if reply.get("source") != "library" and reply.get("speech"):
            tts_ms, _ = post("/api/tts", {"text": reply["speech"]})
            tts_ms = round(tts_ms)
        rows.append({"question": q, "source": reply.get("source"), "how": reply.get("how"),
                     "answer_ms": round(ask_ms), "voice_ms": tts_ms,
                     "total_ms": round(ask_ms + (tts_ms or 0))})
        print(f"{rows[-1]['source']:8} {rows[-1]['total_ms']:6} ms  {q}")
    except Exception as e:
        print(f"ERROR    {q}: {e}")

with open("timings.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["question", "source", "how", "answer_ms", "voice_ms", "total_ms"])
    w.writeheader(); w.writerows(rows)

print("\nSummary (time until she can start answering):")
for src in ("library", "faq", "live"):
    t = [r["total_ms"] for r in rows if r["source"] == src]
    if t:
        print(f"  {src:8} n={len(t):2}  median {statistics.median(t):6.0f} ms   max {max(t):6.0f} ms")
print("\nSaved timings.csv. Run it twice: the second run shows times with the voice cache warm.")
