// bgmtts3 in the browser: text -> stress -> IPA -> text.onnx + prosody.onnx + decoder.onnx -> 24 kHz audio,
// all in this worker. Mirrors bgmtts3/tts.py (six voices, 3-stage ONNX + prosody glue, de-esser, gain, pause fit, WSOLA).
import * as ort from "../vendor/ort-1.20.1/ort.wasm.min.mjs";
import { Lexicon } from "./g2p/lexicon.js";
import { createG2P, parseMultiLex } from "./g2p/text.js";
import { aloneText } from "./g2p/normalize.js";
import { createStress } from "./stress.js";

// NONE: the sign "no stress on purpose" (U+0331) after a word; it stays in the text the voice reads, never in what is shown
const CACHE = "bgmtts3-stress-v1", SR = 24000, NONE = "\u0331";
const VOICE_ORDER = ["woman", "man", "woman2", "man2", "woman3", "man3"];
const VOICE_MAP = {woman: "woman1", man: "man1", woman2: "woman2", man2: "man2", woman3: "woman3", man3: "man3"};
const VOWELS = new Set("aɛɔiuɤeoɪʊæɑɒʌəɚɜɝɐᵻ");
const SEP_OK = new Set("ˈˌːʲɤɛɔɫʃʒɡŋθðɹæʊɪʌɑɚɜᵻɐəɾʧʤʦ");
const ALPHA = /^\p{L}$/u;
const EN_MAP = {r: "ɹ", "ɬ": "l", "ç": "h", "ʍ": "w", "ɣ": "ɡ", g: "ɡ", "\u0361": "", "\u035c": ""};
const EN_CACHE = new Map();
let espeakP = null;
// The phonemizer unpacks its data with `for await` over a stream; Safari has no such iterator (seen on iOS 18 and 26), the
// error is lost inside it and the wait for English never ended. Give the stream one before loading it.
if (typeof ReadableStream !== "undefined" && !ReadableStream.prototype[Symbol.asyncIterator]) {
  ReadableStream.prototype[Symbol.asyncIterator] = async function* () {
    const r = this.getReader();
    try { for (;;) { const {done, value} = await r.read(); if (done) return; yield value; } } finally { r.releaseLock(); }
  };
}
const loadEspeak = () => (espeakP ||= import("../vendor/espeak-ng/phonemizer.js"));
const cleanEnIpa = raw => {
  let s = "";
  for (const ch of raw.trim().replace(/\s+/g, " ")) {
    const m = ch in EN_MAP ? EN_MAP[ch] : ch;
    for (const c of m) if (c === " " || SYM.has(c)) s += c;
  }
  return s.trim().replaceAll("tʃ", "ʧ").replaceAll("dʒ", "ʤ");
};
async function prepEn(text) {
  const need = g2p.enChunks(text).filter(c => !EN_CACHE.has(c));
  if (!need.length) return;
  const ph = await loadEspeak();
  for (const c of need) {
    try {
      const raw = (await ph.phonemize(c, "en-us")).join(" ");
      EN_CACHE.set(c, cleanEnIpa(raw));
    } catch {}
  }
}

let g2p, lex, SYM, SYM_LIST, textSess, prosSess, decSess, stressSess, stress, stressP, stressModel = "small";
let VMETA = {decoder: {}, text: {}, mean_hz: {}};

const MODELS = {
  bgmtts3q: {
    text: ["models/bgmtts3q/text.fp16.onnx", 4080000],
    pros: ["models/bgmtts3q/prosody.fp16.onnx", 2250000],
    dec: [["models/bgmtts3q/decoder.mix.onnx", 11910000]],
    voices: "models/bgmtts3q/voices.json",
  },
  bgmtts3: {
    text: ["models/bgmtts3/text.onnx", 8130968],
    pros: ["models/bgmtts3/prosody.onnx", 4492362],
    dec: [["models/bgmtts3/decoder.onnx.part00", 19500000], ["models/bgmtts3/decoder.onnx.part01", 19506456]],
    voices: "models/bgmtts3/voices.json",
  },
};

// The rules after the model. Same as bgmtts3/tts.py.
export const DEFAULTS = {
  endPause: {".": 0.65, "?": 0.8, "!": 0.8, "…": 1.05, "": 0.65},
  splitMarks: ".!?…",
  joinMin: 20,
  trimKeepMs: 60,
  trimThr: 0.01,
  tailCut: 50,
  melody: 1.0,
  deEssDb: 6, deEssHz: 4500, deEssRatio: 0.35,
  gainDb: {woman: 4.1, man: 2.0, woman2: -1.3, man2: 2.1, woman3: -0.6, man3: 0.2},
  peakMax: 0.97,
  stretchAbove: 1.2,
};
// (plain data; not structuredClone: Chrome before 98 and Safari before 15.4 have none, and the voice did not start there)
const defaults = () => JSON.parse(JSON.stringify(DEFAULTS));
let P = defaults();
const params = o => { const p = defaults(); for (const [k, v] of Object.entries(o || {})) if (k in p) p[k] = v; return p; };

let VOICES = [...VOICE_ORDER], cancelled = -1;
const VTAG = /\[\s*(мъж\s?[123]?|жена\s?[123]?|man[123]?|woman[123]?|мъжки|женски)\s*\]/gi;
const tagVoice = t => {
  t = t.toLowerCase().replace(/\s/g, "");
  if (/^(мъж3|man3)$/.test(t)) return "man3";
  if (/^(мъж2|man2)$/.test(t)) return "man2";
  if (/^(жена3|woman3)$/.test(t)) return "woman3";
  if (/^(жена2|woman2)$/.test(t)) return "woman2";
  if (/^(мъжки|мъж1?|man1?)$/.test(t)) return "man";
  return "woman";
};
const post = (m, tr) => self.postMessage(m, tr || []);
const status = (text, frac) => post({type: "status", text, frac});
const ROOT = new URL("../", import.meta.url), G2PV = "20261210c";
const MV = "300", mv = u => u + (u.includes("?") ? "&" : "?") + "v=" + MV;

async function fetchBytes(url, onProg) {
  const r = await fetch(new URL(url, ROOT)); if (!r.ok) throw new Error(url + " " + r.status);
  const rd = r.body.getReader(), parts = []; let got = 0;
  for (;;) { const {done, value} = await rd.read(); if (done) break; parts.push(value); got += value.length; onProg && onProg(got); }
  return concat(parts);
}
function concat(arrs) { const n = arrs.reduce((a, x) => a + x.length, 0), out = new Uint8Array(n); let o = 0; for (const a of arrs) { out.set(a, o); o += a.length; } return out; }
async function cachedBytes(url, onProg) {
  let c = null;
  try { c = await caches.open(CACHE); const hit = await c.match(new URL(url, ROOT)); if (hit) { const b = new Uint8Array(await hit.arrayBuffer()); onProg && onProg(b.length); return b; } } catch {}
  const b = await fetchBytes(url, onProg);
  try { c && await c.put(new URL(url, ROOT), new Response(b)); } catch {}
  return b;
}
const gunzip = async b => new Uint8Array(await new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer());
const sec = t0 => ((performance.now() - t0) / 1e3).toFixed(1).replace(".", ",");

async function loadTTS(name, t0 = performance.now()) {
  const key = MODELS[name] ? name : "bgmtts3q", m = MODELS[key];
  const files = [m.text, m.pros, ...m.dec], total = files.reduce((a, f) => a + f[1], 0), got = files.map(() => 0);
  const [textB, prosB, ...dB] = await Promise.all(files.map(([u], i) => fetchBytes(mv(u), g => {
    got[i] = g; status("Тегля модела…", Math.min(0.95, 0.95 * got.reduce((a, x) => a + x, 0) / total));
  })));
  const v = await fetch(new URL(mv(m.voices), ROOT)).then(r => r.json());
  VMETA = {
    decoder: Object.fromEntries(v.decoder.map((k, i) => [k, i])),
    text: v.text,
    mean_hz: v.mean_hz,
  };
  VOICES = VOICE_ORDER.filter(pub => VOICE_MAP[pub] in VMETA.decoder && VOICE_MAP[pub] in VMETA.text);
  status("Подготвям модела…", 0.96);
  for (const s of [textSess, prosSess, decSess]) try { s && await s.release(); } catch {}
  [textSess, prosSess, decSess] = await Promise.all([
    ort.InferenceSession.create(textB),
    ort.InferenceSession.create(prosB),
    ort.InferenceSession.create(concat(dB)),
  ]);
  post({type: "ready", secs: sec(t0), voices: VOICES, model: key, defaults: DEFAULTS});
}

function ensureStress() {
  if (stressP) return stressP;
  stressP = (async () => {
    const t0 = performance.now(), name = stressModel;
    const m = (await fetch(new URL("stress/models.json", ROOT), {cache: "no-cache"}).then(r => r.json()))[name];
    const v = m.sha256.slice(0, 12), got = new Array(m.parts).fill(0), parts = new Array(m.parts);
    for (let i = 0; i < m.parts; i += 4)
      await Promise.all([...Array(Math.min(4, m.parts - i)).keys()].map(async k => {
        parts[i + k] = await cachedBytes(`stress/${name}.onnx.part${String(i + k).padStart(2, "0")}?v=${v}`, g => {
          got[i + k] = g; status(`Тегля модела за ударения (${name}, ${Math.round(m.bytes / 1e6)} MB)…`, Math.min(0.99, got.reduce((a, x) => a + x, 0) / m.bytes));
        });
      }));
    const vocab = new TextDecoder().decode(await fetchBytes("stress/vocab.txt"));
    status("Подготвям модела за ударения…", 1);
    const all = concat(parts); parts.length = 0;
    stressSess = await ort.InferenceSession.create(all);
    stress = createStress({vocabText: vocab, lex, g2p, names: null});
    status(`Моделът за ударения е готов (${sec(t0)} s)`, 1);
    try {
      await caches.delete("bgmtts-stress-v1");
      await caches.delete("bgmtts2-stress-v1");
      const c = await caches.open(CACHE);
      for (const req of await c.keys()) if (req.url.includes(`/stress/${name}.onnx.`) && !req.url.endsWith("v=" + v)) await c.delete(req);
    } catch {}
  })();
  stressP.catch(e => { stressP = null; status("Моделът за ударения не се зареди: " + (e.message || e)); });
  return stressP;
}

const I64 = (a, dims) => new ort.Tensor("int64", BigInt64Array.from(a.flat(), BigInt), dims);
async function stressText(text, noLex = false) {
  await ensureStress();
  const {feats, state} = stress.prepare(text, {noLex}), preds = [];
  for (const f of feats) {
    if (!f) { preds.push(null); continue; }
    const T = f.ids.length, {Nw, V} = f;
    const lg = (await stressSess.run({
      ids: I64(f.ids, [1, T]), att: I64(new Array(T).fill(1), [1, T]), tok_word: I64(f.tok_word, [1, T]),
      chars: I64(f.chars, [Nw, f.L]), vpos: I64(f.vpos, [Nw, V]), vmask: new ort.Tensor("bool", Uint8Array.from(f.vmask.flat()), [Nw, V]),
      cap: new ort.Tensor("float32", Float32Array.from(f.cap), [Nw]),
    })).logits.data, p = [];
    for (let w = 0; w < Nw; w++) {
      let m = -Infinity, k = 0; for (let v = 0; v < V; v++) if (lg[w * V + v] > m) { m = lg[w * V + v]; k = v; }
      let z = 0; for (let v = 0; v < V; v++) z += Math.exp(lg[w * V + v] - m);
      p.push([k, 1 / z]);
    }
    preds.push(p);
  }
  return stress.finish(state, preds);
}

// Half-to-even rounding (matches numpy.round)
function roundEven(x) {
  const fl = Math.floor(x), fr = x - fl;
  return fr > 0.5 ? fl + 1 : fr < 0.5 ? fl : (fl & 1) === 0 ? fl : fl + 1;
}

// Mirrors bgmtts3/tts.py units(): token ids -> {word, syl} per token; -1 = space / punctuation / pad.
function units(tokens, sym) {
  const L = tokens.length, word = new Int32Array(L).fill(-1), syl = new Int32Array(L).fill(-1);
  let w = -1, sNext = 0, cur = [];
  const close = (arr, s0) => {
    const vow = [];
    for (const k of arr) if (VOWELS.has(sym[tokens[k]])) vow.push(k);
    if (!vow.length) {
      for (const k of arr) syl[k] = s0;
      return s0 + 1;
    }
    const ids = new Map(vow.map((v, i) => [v, s0 + i]));
    for (const k of arr) {
      let target = vow[vow.length - 1];
      for (const v of vow) if (v >= k) { target = v; break; }
      syl[k] = ids.get(target);
    }
    return s0 + vow.length;
  };
  for (let k = 0; k < L; k++) {
    const c = tokens[k] < sym.length ? sym[tokens[k]] : " ";
    if (k === 0 || !(ALPHA.test(c) || SEP_OK.has(c))) {
      if (cur.length) { sNext = close(cur, sNext); cur = []; }
      continue;
    }
    if (!cur.length) w++;
    word[k] = w;
    cur.push(k);
  }
  if (cur.length) close(cur, sNext);
  return {word, syl};
}

// Mirrors bgmtts3/tts.py _unit_mean()
function unitMean(x, ids) {
  const L = x.length, out = new Float32Array(L);
  let maxId = -1;
  for (let i = 0; i < L; i++) if (ids[i] > maxId) maxId = ids[i];
  if (maxId < 0) return out;
  const sum = new Float64Array(maxId + 1), cnt = new Int32Array(maxId + 1);
  for (let i = 0; i < L; i++) { const u = ids[i]; if (u >= 0) { sum[u] += x[i]; cnt[u]++; } }
  for (let i = 0; i < L; i++) { const u = ids[i]; if (u >= 0 && cnt[u]) out[i] = sum[u] / cnt[u]; }
  return out;
}

function deEss(x, p) {
  if (!(p.deEssDb > 0) || x.length < 64) return x;
  const w = Math.tan(Math.PI * p.deEssHz / SR), q = Math.SQRT1_2, n = 1 / (1 + w / q + w * w);
  const b0 = n, b1 = -2 * n, b2 = n, a1 = 2 * (w * w - 1) * n, a2 = (1 - w / q + w * w) * n;
  const bq = (src, dst, rev) => { let x1 = 0, x2 = 0, y1 = 0, y2 = 0; const N = src.length;
    for (let k = 0; k < N; k++) { const i = rev ? N - 1 - k : k, v = src[i], y = b0 * v + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2; x2 = x1; x1 = v; y2 = y1; y1 = y; dst[i] = y; } };
  const hb = new Float32Array(x.length); bq(x, hb, false); bq(hb, hb, true);
  const sm = (e, ms) => { const a = Math.exp(-1 / (ms / 1e3 * SR)); let v = 0; for (let i = 0; i < e.length; i++) e[i] = v = a * v + (1 - a) * e[i]; v = 0; for (let i = e.length - 1; i >= 0; i--) e[i] = v = a * v + (1 - a) * e[i]; return e; };
  const eb = sm(hb.map(v => v * v), 4), ex = sm(Array.from(x, v => v * v), 4);
  const lo = p.deEssRatio, hi = Math.min(0.95, lo + 0.3), out = new Float32Array(x.length);
  for (let i = 0; i < x.length; i++) {
    const r = eb[i] / (ex[i] + 1e-9), t = Math.min(1, Math.max(0, (r - lo) / (hi - lo)));
    out[i] = x[i] - (1 - 10 ** (-p.deEssDb * t * t * (3 - 2 * t) / 20)) * hb[i];
  }
  return out;
}

function pauseFit(w, s, speed, p, endPauseOverride) {
  const B = 240, nb = Math.floor(w.length / B);
  if (nb < 3) return {w: w.slice(), a: 0, z: w.length, pad: 0, mark: ""};
  let peak = 0; for (let i = 0; i < w.length; i++) { const x = Math.abs(w[i]); if (x > peak) peak = x; }
  const rms = new Float32Array(nb);
  for (let b = 0; b < nb; b++) { let e = 0; for (let i = b * B; i < b * B + B; i++) e += w[i] * w[i]; rms[b] = Math.sqrt(e / B); }
  const loud = b => Math.sqrt(((b > 0 ? rms[b - 1] ** 2 : 0) / 2 + rms[b] ** 2 + (b < nb - 1 ? rms[b + 1] ** 2 : 0) / 2) / 2) > p.trimThr * peak;
  let first = 0; while (first < nb && !loud(first)) first++;
  if (first >= nb) return {w: w.slice(), a: 0, z: w.length, pad: 0, mark: ""};
  let last = nb - 1; while (last > first && !loud(last)) last--;
  const keep = Math.round(p.trimKeepMs / 1e3 * SR);
  const a = Math.max(0, first * B - keep), z = Math.min(w.length, (last + 1) * B + keep);
  const mark = s.replace(/["»“”'\s]+$/, "").slice(-1);
  const sec_ = endPauseOverride != null ? Math.max(0, +endPauseOverride) : (p.endPause[mark] ?? p.endPause[""] ?? 0.65);
  const pad = Math.round(SR * sec_ / speed);
  const out = new Float32Array(z - a + pad); out.set(w.subarray(a, z));
  return {w: out, a, z, pad, mark};
}

async function synthSentence(s, speed, pubVoice, p, wantInfo, ipaIn, endPauseOverride) {
  if (ipaIn == null) await prepEn(s);
  const ipa = ipaIn ?? g2p.textToIpa(s), ids = [0], toks = ["∅"], skipped = [];
  for (const ch of ipa.replaceAll("-", " ")) { const i = SYM.get(ch); if (i !== undefined) { ids.push(i); toks.push(ch); } else if (ipaIn != null && ch !== "\u0301") skipped.push(ch); }
  if (ids.length < 2) return {wav: new Float32Array(0), ipa, info: null, skipped, cuts: []};
  const mv = VOICE_MAP[pubVoice] || "woman2", L = ids.length;
  const tokT = I64(ids, [1, L]);
  const r1 = await textSess.run({tokens: tokT, voice: I64([VMETA.text[mv]], [1])});
  const ld = r1.logdur.data, dur = new Int32Array(L);
  for (let i = 0; i < L; i++) dur[i] = Math.max(0, roundEven(Math.expm1(ld[i]) / speed));
  dur[0] = Math.max(dur[0], 1);
  let T = 0; for (let i = 0; i < L; i++) T += dur[i];
  const alnArr = new Float32Array(L * T);
  let f = 0;
  for (let i = 0; i < L; i++) for (let k = 0; k < dur[i]; k++) alnArr[i * T + f++] = 1;
  const alnT = new ort.Tensor("float32", alnArr, [1, L, T]);
  const r2 = await prosSess.run({h: r1.h, aln: alnT});
  const res = r2.f0res.data, uv = r2.uv.data;
  const {word, syl} = units(ids, SYM_LIST);
  const wo = unitMean(r1.word.data, word), so = unitMean(r1.syl.data, syl);
  const T2 = 2 * T, f0 = new Float32Array(T2), sent0 = r1.sent.data[0], meanHz = VMETA.mean_hz[mv];
  let idx2 = 0;
  for (let i = 0; i < L; i++) {
    const wv = word[i] >= 0 ? wo[i] : 0, sv = syl[i] >= 0 ? so[i] : 0, base = sent0 + wv + sv;
    const rep = dur[i] * 2;
    for (let k = 0; k < rep; k++, idx2++) {
      const voiced = (1 / (1 + Math.exp(-uv[idx2]))) > 0.5;
      f0[idx2] = voiced ? meanHz * Math.pow(2, (base + res[idx2]) / 12) : 0;
    }
  }
  if (p.melody !== 1) {
    let cnt = 0, sumLog = 0;
    for (let i = 0; i < T2; i++) if (f0[i] > 50) { sumLog += Math.log(f0[i]); cnt++; }
    if (cnt > 5) {
      const meanLog = sumLog / cnt;
      for (let i = 0; i < T2; i++) if (f0[i] > 50) f0[i] = Math.exp(meanLog + p.melody * (Math.log(f0[i]) - meanLog));
    }
  }
  const r3 = await decSess.run({
    tokens: tokT, voice: I64([VMETA.decoder[mv]], [1]), aln: alnT,
    f0: new ort.Tensor("float32", f0, [1, T2]), n: r2.n,
  });
  const raw = r3.wav.data, wTrim = raw.subarray(0, Math.max(0, raw.length - p.tailCut));
  const wDe = deEss(wTrim, p);
  const gn = 10 ** ((p.gainDb[pubVoice] ?? 0) / 20);
  let pk = 0; for (let i = 0; i < wDe.length; i++) { const x = Math.abs(wDe[i] * gn); if (x > pk) pk = x; }
  const sc = pk > p.peakMax ? gn * p.peakMax / pk : gn;
  const wGain = new Float32Array(wDe.length);
  for (let i = 0; i < wDe.length; i++) wGain[i] = wDe[i] * sc;
  const fit = pauseFit(wGain, s, speed, p, endPauseOverride);
  // Exact timestamps (seconds inside fit.w) of internal sentence boundaries (.!?… followed by space), for multi-sentence blocks.
  const cuts = [];
  if (T > 0) {
    const spf = raw.length / T;
    let cf = 0;
    for (let i = 0; i < L; i++) {
      cf += dur[i];
      if (".!?…".includes(toks[i])) {
        let j = i + 1;
        while (j < L && ".!?…\"»“”'".includes(toks[j])) { cf += dur[j]; j++; }
        if (j < L && toks[j] === " ") {
          cf += dur[j];
          const secAt = Math.max(0, (cf * spf - fit.a) / SR);
          if (secAt > 0 && secAt < fit.w.length / SR) cuts.push(secAt);
          i = j;
        } else {
          i = j - 1;
        }
      }
    }
  }
  const info = wantInfo ? {toks, frames: Array.from(dur), decLen: raw.length, trimA: fit.a, trimZ: fit.z, pad: fit.pad, mark: fit.mark} : null;
  return {wav: fit.w, ipa, info, skipped, cuts};
}

function wsola(x, rate, win = 720, tol = 240) {
  const nOut = Math.floor(x.length / rate);
  if (rate === 1) return x;
  if (!nOut) return x.subarray(0, 0);
  const hop = win >> 1, w = new Float32Array(win);
  for (let i = 0; i < win; i++) w[i] = 0.5 - 0.5 * Math.cos(2 * Math.PI * i / win);
  const xp = new Float32Array(tol + x.length + win + tol + Math.floor(hop * rate) + 1); xp.set(x, tol);
  const out = new Float32Array(nOut + win); let prev = tol;
  for (let k = 0; k * hop < nOut; k++) {
    const target = tol + Math.round(k * hop * rate); let best = target;
    if (k > 0) {
      const lo = Math.max(0, target - tol), hi = target + tol; let bc = -Infinity;
      for (let s = lo; s <= hi; s++) { let c = 0; for (let j = 0; j < win; j++) c += xp[s + j] * xp[prev + hop + j]; if (c > bc) { bc = c; best = s; } }
    }
    for (let j = 0; j < win; j++) out[k * hop + j] += xp[best + j] * w[j];
    prev = best;
  }
  return out.subarray(0, nOut);
}

function pieces(text, p) {
  const m = p.splitMarks.replace(/[\\\]^-]/g, "\\$&");
  const parts = text.replace(/\s+/g, " ").trim().match(new RegExp(`[^${m}]+[${m}]*["»“”]?\\s*`, "g")) || [], out = [];
  let cur = "";
  for (const s of parts) { cur = (cur + " " + s).trim(); if (cur.length >= p.joinMin) { out.push(cur); cur = ""; } }
  if (cur) out.push(cur);
  return out;
}

async function synth({id, text, speed, useStress, noLex, voice, params: over, info: wantInfo, phon, ipaOnly, whole, endPause}) {
  const p = over ? params(over) : P;
  const stopped = () => cancelled === id;
  const segs = [], push = (v, s) => { if (s.trim()) segs.push({v, s: s.trim()}); };
  let v = VOICES.includes(voice) ? voice : VOICES[0], last = 0;
  for (const m of text.matchAll(VTAG)) { push(v, text.slice(last, m.index)); v = tagVoice(m[1]); last = m.index + m[0].length; }
  push(v, text.slice(last));
  if (!phon) for (const g of segs) g.s = aloneText(g.s) ?? g.s;
  if (useStress && !phon) {
    const sts = [];
    for (const g of segs) { if (stopped()) return post({type: "done", id, stopped: true}); const st = await stressText(g.s, !!noLex); g.s = st.voice ?? st.text; delete st.voice; sts.push({v: g.v, st}); }
    post({type: "stress", id, st: sts});
  }
  const ss = segs.flatMap(g => (phon ? g.s.split(/\n+/).map(x => x.trim()).filter(Boolean) : whole ? [g.s] : pieces(g.s, p))
    .map(s => ({s, v: g.v, ipa: phon ? s : undefined})));
  if (ipaOnly) {
    for (const x of ss) if (x.ipa == null) await prepEn(x.s);
    post({type: "ipa", id, pieces: ss.map(x => ({v: x.v, text: x.s.replaceAll(NONE, ""), ipa: x.ipa ?? g2p.textToIpa(x.s)}))});
    return post({type: "done", id});
  }
  for (let i = 0; i < ss.length; i++) {
    if (stopped()) return post({type: "done", id, stopped: true});
    post({type: "progress", id, i, n: ss.length});
    speed = Number.isFinite(speed) && speed > 0 ? speed : 1;
    const stretch = p.stretchAbove != null && speed > p.stretchAbove;
    const ep = i === ss.length - 1 ? endPause : undefined;
    let {wav, ipa, info, skipped, cuts} = await synthSentence(ss[i].s, stretch ? 1 : speed, ss[i].v, p, wantInfo, ss[i].ipa, ep);
    if (stretch) { wav = wsola(wav, speed).slice(); cuts = cuts.map(t => t / speed); }
    post({type: "chunk", id, i, n: ss.length, wav, ipa, cuts, v: ss[i].v, sr: SR, text: ss[i].s.replaceAll(NONE, ""), info: info && {...info, stretch: stretch ? speed : 0}, ...(phon ? {skipped} : {})}, [wav.buffer]);
  }
  post({type: "done", id});
}

async function init({threads, model, tts}) {
  const t0 = performance.now();
  stressModel = model;
  ort.env.wasm.wasmPaths = new URL("vendor/ort-1.20.1/", ROOT).href;
  ort.env.wasm.numThreads = threads;
  const files = [
    ["g2p/num_stress.json?v=" + G2PV, 2e4],
    ["g2p/acronyms.json?v=" + G2PV, 3e5],
    ["g2p/multi_stress.tsv.gz?v=" + G2PV, 1e5],
    ["stress/vocab.txt?v=" + G2PV, 6e5],
  ];
  const [lexB, acrB, multiB, vocB, sym] = await Promise.all([
    ...files.map(([u]) => fetchBytes(u)),
    fetch(new URL("models/symbols.json?v=" + G2PV, ROOT)).then(r => r.json()),
  ]);
  SYM_LIST = sym;
  SYM = new Map(sym.map((s, i) => [s, i]));
  lex = new Lexicon(JSON.parse(new TextDecoder().decode(lexB)), new TextDecoder().decode(vocB));
  const acr = JSON.parse(new TextDecoder().decode(acrB));
  const multi = parseMultiLex(new TextDecoder().decode(await gunzip(multiB)));
  g2p = createG2P({lex, enIpa: EN_CACHE, multi, acr: {bg: new Map(Object.entries(acr.bg)), latin: new Map(Object.entries(acr.latin))}});
  g2p.textToIpa("Проба.");
  await loadTTS(tts, t0);
}

self.onmessage = async ({data: m}) => {
  try {
    if (m.type === "init") await init(m);
    else if (m.type === "stress") await ensureStress();
    else if (m.type === "synth") await synth(m);
    else if (m.type === "cancel") cancelled = m.id;
    else if (m.type === "model") await loadTTS(m.tts);
    else if (m.type === "params") { P = params(m.params); post({type: "params", params: P}); }
  } catch (e) { post({type: "error", id: m.id, where: m.type, msg: e.message || String(e)}); }
};
