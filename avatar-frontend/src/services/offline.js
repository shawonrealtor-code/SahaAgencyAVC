// Offline answers: used when the office PC (backend) can't be reached.
// Same matching as backend/app/faq.py (TF-IDF over prepared questions), with the
// word lists exported by tools/build_offline.py into public/offline.json.

let loading = null;

export function loadOffline() {
  if (!loading) {
    loading = fetch(`/offline.json?v=${Math.floor(Date.now() / 3600000)}`, { cache: 'no-cache' })
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => (data ? new Matcher(data) : null))
      .catch(() => null);
  }
  return loading;
}

function normalize(text) {
  return text.toLowerCase().replace(/&/g, ' and ').replace(/['’]/g, '')
    .replace(/[^a-z0-9 ]+/g, ' ').replace(/\s+/g, ' ').trim();
}

class Matcher {
  constructor(data) {
    this.strong = data.strong;
    this.stop = new Set(data.stop);
    this.syn = data.synonyms;
    this.topics = new Set(data.topics);
    this.phrases = data.phrases;
    const docs = [];
    this.exact = new Map();
    for (const a of data.answers) for (const q of a.questions) {
      docs.push([this.features(q), a]);
      const key = normalize(q);
      if (!this.exact.has(key)) this.exact.set(key, a);
    }
    const df = new Map();
    for (const [f] of docs) for (const t of new Set(f)) df.set(t, (df.get(t) || 0) + 1);
    const n = Math.max(docs.length, 1);
    this.idf = new Map([...df].map(([t, c]) => [t, Math.log((n + 1) / (c + 0.5)) + 1]));
    this.defaultIdf = Math.log(n + 1) + 1;
    this.docs = docs.map(([f, a]) => {
      const vec = this.vector(f);
      const norm = Math.sqrt([...vec.values()].reduce((s, v) => s + v * v, 0)) || 1;
      return { vec, norm, a, topics: new Set(f.filter((t) => this.topics.has(t))) };
    });
  }

  syno(w) { return Object.prototype.hasOwnProperty.call(this.syn, w) ? this.syn[w] : w; }

  tokens(text) {
    let s = ` ${normalize(text)} `;
    for (const [phrase, word] of this.phrases) s = s.split(` ${phrase} `).join(` ${word} `);
    const out = [];
    for (let w of s.split(' ')) {
      if (!w) continue;
      w = this.syno(w);
      if (this.stop.has(w) || w.length < 2) continue;
      if (w.length > 4 && w.endsWith('s') && !w.endsWith('ss')) w = this.syno(w.slice(0, -1));
      else if (w.length > 6 && w.endsWith('ing')) w = this.syno(w.slice(0, -3));
      else if (w.length > 5 && w.endsWith('ed')) w = this.syno(w.slice(0, -2));
      out.push(w);
    }
    return out;
  }

  features(text) {
    const t = this.tokens(text);
    return t.concat(t.slice(1).map((b, i) => `${t[i]}_${b}`));
  }

  vector(feats) {
    const counts = new Map();
    for (const f of feats) counts.set(f, (counts.get(f) || 0) + 1);
    const vec = new Map();
    for (const [t, c] of counts) vec.set(t, (1 + Math.log(c)) * (this.idf.get(t) ?? this.defaultIdf));
    return vec;
  }

  // Best prepared answer for a question, or null if nothing is close enough.
  find(question) {
    const same = this.exact.get(normalize(question));
    if (same) return { ...same, score: 1 };
    const qf = this.features(question);
    const q = this.vector(qf);
    const qt = new Set(qf.filter((t) => this.topics.has(t)));
    const qn = Math.sqrt([...q.values()].reduce((s, v) => s + v * v, 0)) || 1;
    let best = null;
    let bestScore = 0;
    for (const d of this.docs) {
      let dot = 0;
      for (const [t, w] of q) { const v = d.vec.get(t); if (v) dot += w * v; }
      if (!dot) continue;
      let score = dot / (qn * d.norm);
      score *= 0.8 ** [...qt].filter((t) => !d.topics.has(t)).length;
      score *= 0.9 ** [...d.topics].filter((t) => !qt.has(t)).length;
      if (score > bestScore) { bestScore = score; best = d.a; }
    }
    return bestScore >= this.strong ? { ...best, score: bestScore } : null;
  }

  // Every premade video, for preloading when the backend is away.
  videos() {
    return [...new Set(this.docs.flatMap((d) => d.a.videos))];
  }
}

// Browser's own voice, for prepared answers that have no video.
export function speakWithBrowser(text, { onStart, onEnd } = {}) {
  if (!('speechSynthesis' in window)) { onEnd?.(); return false; }
  window.speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.lang = 'en-US';
  u.rate = 1;
  const voices = window.speechSynthesis.getVoices();
  const pick = voices.find((v) => /en-US/i.test(v.lang) && /female|samantha|aria|jenny|zira|google us english/i.test(v.name))
    || voices.find((v) => /^en/i.test(v.lang));
  if (pick) u.voice = pick;
  u.onstart = () => onStart?.();
  u.onend = () => onEnd?.();
  u.onerror = () => onEnd?.();
  window.speechSynthesis.speak(u);
  return true;
}

export function stopBrowserVoice() {
  if ('speechSynthesis' in window) window.speechSynthesis.cancel();
}
