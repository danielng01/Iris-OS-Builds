// bgmtts3-fast in the browser: text -> stress -> IPA -> text.onnx + sound.onnx -> 24 kHz audio, all in this worker.
// Built by fast/build_space.py from the bgmtts3 demo's worker. Mirrors bgmtts3_fast/tts.py.
import * as ort from "../vendor/ort-1.20.1/ort.wasm.min.mjs";
import { Lexicon } from "./g2p/lexicon.js";
import { createG2P, parseMultiLex } from "./g2p/text.js";
import { aloneText } from "./g2p/normalize.js";
import { createStress } from "./stress.js";

// NONE: the sign "no stress on purpose" (U+0331) after a word; it stays in the text the voice reads, never in what is shown
const CACHE = "bgmtts3-stress-v1", SR = 24000, NONE = "\u0331";
const VOICE_ORDER = ["woman", "man", "woman2", "man2", "woman3", "man3"];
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

let g2p, lex, SYM, SYM_LIST, textSess, soundSess, stressSess, stress, stressP, stressModel = "small";
const MODELS = {
  bgmtts3fq: [["models/bgmtts3fq/text.q8.onnx", 13961718], ["models/bgmtts3fq/sound.q8.onnx", 19477533]],
  bgmtts3f: [["models/bgmtts3f/text.fp16.onnx", 26058166], ["models/bgmtts3f/sound.fp16.onnx", 32451906]],
};

// The rules after the model. Same as bgmtts3_fast/tts.py.
export const DEFAULTS = {
  endPause: {".": 0.65, "?": 0.8, "!": 0.8, "…": 1.05, "": 0.65},
  splitMarks: ".!?…",
  joinMin: 20,
  trimKeepMs: 60,
  trimThr: 0.01,
  peakMax: 0.97,
  stretchAbove: 1.4,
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
const MV = "1797604108", mv = u => u + (u.includes("?") ? "&" : "?") + "v=" + MV;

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

// ---- bgmtts3-fast: two graphs (text -> hidden states + durations, sound -> waveform). Mirrors bgmtts3_fast/tts.py.
const HOP = 256;
async function loadTTS(name, t0 = performance.now()) {
  const key = MODELS[name] ? name : "bgmtts3fq", files = MODELS[key], total = files.reduce((a, f) => a + f[1], 0), got = files.map(() => 0);
  const bytes = await Promise.all(files.map(([u], i) => fetchBytes(mv(u), g => {
    got[i] = g; status("Тегля модела…", Math.min(0.95, 0.95 * got.reduce((a, x) => a + x, 0) / total));
  })));
  status("Подготвям модела…", 0.96);
  for (const s of [textSess, soundSess]) try { s && await s.release(); } catch {}
  textSess = await ort.InferenceSession.create(bytes[0]);
  soundSess = await ort.InferenceSession.create(bytes[1]);
  post({type: "ready", secs: sec(t0), voices: VOICES, model: key, defaults: DEFAULTS});
}

// the vocoder's noise: the same for every sentence, so the same text always sounds the same
function gauss(n) {
  let x = 123456789; const u = () => { x ^= x << 13; x ^= x >>> 17; x ^= x << 5; return ((x >>> 0) + 1) / 4294967297; }, out = new Float32Array(n);
  for (let i = 0; i < n; i += 2) { const r = Math.sqrt(-2 * Math.log(u())), a = 2 * Math.PI * u(); out[i] = r * Math.cos(a); if (i + 1 < n) out[i + 1] = r * Math.sin(a); }
  return out;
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
  const L = ids.length;
  const r1 = await textSess.run({tokens: I64(ids, [1, L]), voice: I64([VOICE_ORDER.indexOf(pubVoice)], [1])});
  const dout = r1.dout.data, dur = new Int32Array(L);
  for (let i = 0; i < L; i++) dur[i] = dout[2 * i + 1] > 0 ? Math.max(1, roundEven(Math.expm1(Math.min(5.5, Math.max(0, dout[2 * i]))) / speed)) : 0;
  dur[0] = Math.max(dur[0], 1);
  let T = 0; for (let i = 0; i < L; i++) T += dur[i];
  const idx = new BigInt64Array(T), pos = new Float32Array(4 * T);   // the token of each frame, the place of the frame in it
  for (let i = 0, f = 0; i < L; i++) for (let k = 0; k < dur[i]; k++, f++) {
    const r = k / dur[i]; idx[f] = BigInt(i);
    pos[4 * f] = r; pos[4 * f + 1] = 1 - r; pos[4 * f + 2] = Math.sin(Math.PI * r); pos[4 * f + 3] = Math.log1p(dur[i]) / 4;
  }
  const raw = (await soundSess.run({h: r1.h, style: r1.style, idx: new ort.Tensor("int64", idx, [T]), pos: new ort.Tensor("float32", pos, [T, 4]),
    noise: new ort.Tensor("float32", gauss(T * HOP), [1, T * HOP])})).wav.data;
  let pk = 0; for (let i = 0; i < raw.length; i++) { const x = Math.abs(raw[i]); if (x > pk) pk = x; }
  const sc = pk > p.peakMax ? p.peakMax / pk : 1, wOut = new Float32Array(raw.length);
  for (let i = 0; i < raw.length; i++) wOut[i] = raw[i] * sc;
  const fit = pauseFit(wOut, s, speed, p, endPauseOverride);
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
