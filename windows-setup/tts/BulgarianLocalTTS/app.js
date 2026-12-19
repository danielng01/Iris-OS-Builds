
'use strict';

// ============================================================
// DOM Elements
// ============================================================

const $ = id => document.getElementById(id);

const ui = Object.fromEntries(
    [
        'text',
        'file',
        'count',
        'clear',
        'model',
        'voice',
        'rate',
        'rateValue',
        'threads',
        'stress',
        'read',
        'generate',
        'stop',
        'status',
        'summary',
        'progress',
        'audio',
        'wav',
        'mp3'
    ].map(k => [k, $(k)])
);

// ============================================================
// Configuration and State
// ============================================================

const SR = 24000;

let activeParts = null;

let worker = null;
let workerKey = '';
let waiter = null;
let current = null;

let seq = 0;
let run = 0;
let busy = false;

let result = null;
let url = null;

let context = null;
let streamActive = false;
let sources = new Set();
let scheduled = 0;
let exporting = false;

// ============================================================
// User Interface
// ============================================================

const status = s => {
    ui.status.textContent = s;
};

function count() {
    const t = ui.text.value;

    const words = t.trim()
        ? t.trim().split(/\s+/u).length
        : 0;

    ui.count.textContent =
        `${words} думи · ${t.length.toLocaleString('bg-BG')} символа`;
}

function refresh() {
    const controls = [
        'read',
        'generate',
        'model',
        'voice',
        'rate',
        'threads',
        'stress',
        'file',
        'clear'
    ];

    for (const name of controls) {
        ui[name].disabled = busy || exporting;
    }

    ui.stop.disabled = !(busy || streamActive);

    ui.wav.disabled =
        ui.mp3.disabled =
        busy || !result || exporting;
}

// ============================================================
// Text Processing
// ============================================================

function splitText(t) {
    const groups = [];
    const limit = 700;

    for (const para of t.trim().split(/\n\s*\n/u)) {
        const sentences =
            typeof Intl.Segmenter === 'function'
                ? Array.from(
                    new Intl.Segmenter('bg', {
                        granularity: 'sentence'
                    }).segment(para),
                    s => s.segment
                )
                : para.match(/[^.!?…]+[.!?…]*|[.!?…]+/gu) || [para];

        let buffer = '';

        function push(s) {
            if (s.trim()) {
                groups.push(s.trim());
            }
        }

        for (let s of sentences) {
            s = s.trim();

            if (!s) {
                continue;
            }

            // Split sentences exceeding the character limit.
            if (s.length > limit) {
                push(buffer);
                buffer = '';

                while (s.length > limit) {
                    let ix = s.lastIndexOf(' ', limit);

                    if (ix < 100) {
                        ix = limit;
                    }

                    push(s.slice(0, ix));
                    s = s.slice(ix).trim();
                }
            }

            // Flush the buffer when the next sentence is too long.
            if (buffer.length + s.length + 1 > limit) {
                push(buffer);
                buffer = '';
            }

            if (s) {
                buffer += `${buffer ? ' ' : ''}${s}`;
            }
        }

        push(buffer);
    }

    return groups;
}

// ============================================================
// Web Worker Management
// ============================================================

function disposeWorker(reason = 'Синтезът е прекъснат.') {
    if (worker) {
        worker.terminate();
        worker = null;
        workerKey = '';
    }

    if (waiter) {
        const w = waiter;

        waiter = null;
        w.reject(new Error(reason));
    }

    if (current) {
        const c = current;

        current = null;
        c.reject(new Error(reason));
    }
}

function makeWorker(model, threads) {
    const key = `${model}:${threads}`;

    // Reuse an already initialized worker.
    if (worker && workerKey === key && !waiter) {
        return Promise.resolve();
    }

    disposeWorker();

    return new Promise((resolve, reject) => {
        const workerPath =
            model === 'fast'
                ? 'tts/js/worker_fast.js'
                : 'tts/js/worker.js';

        worker = new Worker(workerPath, {
            type: 'module'
        });

        workerKey = key;
        waiter = { resolve, reject };

        worker.onmessage = ({ data: m }) => {
            // Status messages.
            if (m.type === 'status') {
                if (busy) {
                    status(m.text);
                }

                return;
            }

            // Worker initialization completed.
            if (m.type === 'ready' && waiter) {
                const w = waiter;

                waiter = null;
                w.resolve(m);

                return;
            }

            // Worker or synthesis errors.
            if (m.type === 'error') {
                const e = new Error(
                    m.msg || 'Грешка в модела'
                );

                if (waiter) {
                    const w = waiter;

                    waiter = null;
                    w.reject(e);

                    return;
                }

                if (current && m.id === current.id) {
                    const c = current;

                    current = null;
                    c.reject(e);
                }

                return;
            }

            // Ignore messages from unrelated synthesis requests.
            if (!current || m.id !== current.id) {
                return;
            }

            // Synthesis progress.
            if (m.type === 'progress') {
                current.onProgress(m.i, m.n);
            }

            // Generated audio chunk.
            if (m.type === 'chunk') {
                const samples =
                    m.wav instanceof Float32Array
                        ? m.wav
                        : new Float32Array(m.wav);

                if (samples.length) {
                    current.onChunk(samples, m.sr || SR);
                }
            }

            // Synthesis completed.
            if (m.type === 'done') {
                const c = current;

                current = null;
                c.resolve(m);
            }
        };

        worker.onerror = e => {
            disposeWorker(
                e.message || 'Грешка в Web Worker.'
            );
        };

        // Initialize the selected TTS model.
        worker.postMessage({
            type: 'init',
            tts: model === 'fast'
                ? 'bgmtts3fq'
                : 'bgmtts3q',
            model: 'small',
            threads
        });
    });
}

// ============================================================
// Speech Synthesis
// ============================================================

function synth(t, opts, onChunk, onProgress) {
    return new Promise((resolve, reject) => {
        const id = ++seq;

        current = {
            id,
            resolve,
            reject,
            onChunk,
            onProgress
        };

        worker.postMessage({
            type: 'synth',
            id,
            text: t,
            voice: opts.voice,
            speed: opts.speed,
            useStress: opts.stress
        });
    });
}

// ============================================================
// Audio Processing
// ============================================================

function merge(parts) {
    const n = parts.reduce(
        (s, p) => s + p.length,
        0
    );

    const out = new Float32Array(n);

    let off = 0;

    for (const p of parts) {
        out.set(p, off);
        off += p.length;
    }

    return out;
}

function pcm16(a) {
    const out = new Int16Array(a.length);

    for (let i = 0; i < a.length; i++) {
        const x = Math.max(
            -1,
            Math.min(
                1,
                Number.isFinite(a[i]) ? a[i] : 0
            )
        );

        out[i] = x < 0
            ? x * 32768
            : x * 32767;
    }

    return out;
}

function wavBlob(a) {
    const b = new ArrayBuffer(44 + a.length * 2);
    const v = new DataView(b);

    // Write ASCII strings into the WAV header.
    const s = (o, t) => {
        for (let i = 0; i < t.length; i++) {
            v.setUint8(o + i, t.charCodeAt(i));
        }
    };

    // RIFF header.
    s(0, 'RIFF');
    v.setUint32(4, b.byteLength - 8, true);
    s(8, 'WAVE');

    // Audio format.
    s(12, 'fmt ');
    v.setUint32(16, 16, true);
    v.setUint16(20, 1, true);
    v.setUint16(22, 1, true);
    v.setUint32(24, SR, true);
    v.setUint32(28, SR * 2, true);
    v.setUint16(32, 2, true);
    v.setUint16(34, 16, true);

    // Audio data header.
    s(36, 'data');
    v.setUint32(40, a.length * 2, true);

    // Convert floating-point samples to 16-bit PCM.
    const p = pcm16(a);

    for (let i = 0; i < p.length; i++) {
        v.setInt16(44 + i * 2, p[i], true);
    }

    return new Blob([b], {
        type: 'audio/wav'
    });
}

function time(sec) {
    const m = Math.floor(sec / 60);
    const s = Math.floor(sec % 60);

    return `${m}:${String(s).padStart(2, '0')}`;
}

// ============================================================
// Audio Result
// ============================================================

function showResult(parts) {
    result = parts.length
        ? merge(parts)
        : null;

    if (url) {
        URL.revokeObjectURL(url);
    }

    url = null;

    ui.audio.pause();
    ui.audio.removeAttribute('src');

    if (result) {
        url = URL.createObjectURL(
            wavBlob(result)
        );

        ui.audio.src = url;

        ui.summary.textContent =
            `${time(result.length / SR)} · 24 kHz · mono`;
    } else {
        ui.audio.load();

        ui.summary.textContent = '24 kHz · mono';
    }

    refresh();
}

// ============================================================
// Streaming Audio Playback
// ============================================================

function stopStream() {
    streamActive = false;

    for (const s of sources) {
        try {
            s.stop();
        } catch {
            // Audio source may have already stopped.
        }
    }

    sources.clear();
    scheduled = 0;

    refresh();
}

async function startStream() {
    stopStream();

    if (!context) {
        context = new (
            window.AudioContext ||
            window.webkitAudioContext
        )();
    }

    await context.resume();

    streamActive = true;
    scheduled = context.currentTime + 0.05;

    refresh();
}

function playChunk(a, sr) {
    if (!streamActive || !context) {
        return;
    }

    const b = context.createBuffer(
        1,
        a.length,
        sr
    );

    b.copyToChannel(a, 0);

    const s = context.createBufferSource();

    s.buffer = b;
    s.connect(context.destination);

    sources.add(s);

    // Schedule playback immediately after the previous chunk.
    const start = Math.max(
        scheduled,
        context.currentTime + 0.035
    );

    scheduled = start + b.duration;

    s.start(start);

    s.onended = () => {
        sources.delete(s);

        if (!busy && sources.size === 0) {
            streamActive = false;
            refresh();
        }
    };
}

// ============================================================
// Main Generation Pipeline
// ============================================================

async function generate(autoplay) {
    if (busy || exporting) {
        return;
    }

    // ES modules and workers require an HTTP server.
    if (location.protocol === 'file:') {
        status(
            'Стартирай START.bat или python3 server.py. ' +
            'file:// не поддържа модулите.'
        );

        return;
    }

    const t = ui.text.value.trim();

    if (!t) {
        status('Въведи текст.');
        return;
    }

    // Reset previous playback and generated audio.
    ui.audio.pause();

    stopStream();
    showResult([]);

    const id = ++run;
    const parts = [];

    activeParts = parts;
    busy = true;

    refresh();

    ui.progress.value = 0;

    // Read synthesis settings.
    const opts = {
        voice: ui.voice.value,
        speed: Number(ui.rate.value),
        stress: ui.stress.checked
    };

    const model = ui.model.value;

    let threads =
        ui.threads.value === 'auto'
            ? Math.min(
                4,
                navigator.hardwareConcurrency || 1
            )
            : Number(ui.threads.value);

    // Multithreading requires cross-origin isolation.
    if (!crossOriginIsolated) {
        threads = 1;
    }

    const jobs = splitText(t);
    const start = performance.now();

    try {
        // Enable immediate playback when requested.
        if (autoplay) {
            await startStream();
        }

        if (id !== run) {
            stopStream();
            return;
        }

        const modelName =
            model === 'fast'
                ? 'BGM TTS 3FQ'
                : 'BGM TTS 3Q';

        status(
            `Зареждам ${modelName} (${threads} CPU нишки)…`
        );

        // Initialize the model.
        try {
            await makeWorker(model, threads);
        } catch (e) {
            if (id !== run || threads === 1) {
                throw e;
            }

            status(
                'Повторен опит с една CPU нишка…'
            );

            await makeWorker(model, 1);
        }

        // Generate each text segment sequentially.
        for (let i = 0; i < jobs.length; i++) {
            if (id !== run) {
                break;
            }

            status(
                `Генерирам част ${i + 1} от ${jobs.length}…`
            );

            await synth(
                jobs[i],
                opts,

                // Audio chunk callback.
                (a, sr) => {
                    if (id !== run) {
                        return;
                    }

                    // Cache audio for WAV and MP3 export.
                    parts.push(a);

                    if (autoplay) {
                        playChunk(a, sr);
                    }
                },

                // Progress callback.
                (n, total) => {
                    if (id === run) {
                        ui.progress.value =
                            (
                                i +
                                n / Math.max(1, total)
                            ) / jobs.length;
                    }
                }
            );

            if (id === run) {
                ui.progress.value =
                    (i + 1) / jobs.length;
            }
        }

        // Combine all generated audio chunks.
        if (id === run) {
            showResult(parts);

            const sec = result
                ? result.length / SR
                : 0;

            const elapsed = (
                (performance.now() - start) / 1000
            ).toFixed(1);

            status(
                result
                    ? `Готово: ${time(sec)} аудио за ${elapsed} s.`
                    : 'Няма генерирано аудио.'
            );
        }
    } catch (e) {
        if (id === run) {
            stopStream();
            showResult(parts);

            status('Грешка: ' + e.message);

            disposeWorker();
        }
    } finally {
        if (id === run) {
            busy = false;
            activeParts = null;

            if (!sources.size) {
                streamActive = false;
            }

            refresh();
        }
    }
}

// ============================================================
// Stop Generation or Playback
// ============================================================

function stop() {
    if (busy) {
        busy = false;

        ++run;

        disposeWorker();
        stopStream();

        // Preserve already generated audio.
        showResult(activeParts || []);

        activeParts = null;

        status(
            result
                ? 'Синтезът е спрян. Завършената част може да се запази.'
                : 'Синтезът е спрян.'
        );

        ui.progress.value = 0;

        refresh();
    } else {
        stopStream();
        ui.audio.pause();

        status('Възпроизвеждането е спряно.');
    }
}

// ============================================================
// File Download
// ============================================================

function download(blob, extension) {
    const a = document.createElement('a');
    const u = URL.createObjectURL(blob);

    a.href = u;
    a.download = `bulgarian-tts.${extension}`;

    document.body.append(a);

    a.click();
    a.remove();

    setTimeout(() => {
        URL.revokeObjectURL(u);
    }, 30000);
}

// ============================================================
// MP3 Export
// ============================================================

async function exportMP3() {
    if (!result || busy || exporting) {
        return;
    }

    exporting = true;

    refresh();

    try {
        if (typeof lamejs === 'undefined') {
            throw new Error(
                'MP3 енкодерът не е зареден.'
            );
        }

        status('Кодирам MP3…');

        const pcm = pcm16(result);

        const enc = new lamejs.Mp3Encoder(
            1,
            SR,
            96
        );

        const packets = [];

        // Encode PCM samples in MP3 frames.
        for (let i = 0; i < pcm.length; i += 1152) {
            const p = enc.encodeBuffer(
                pcm.subarray(i, i + 1152)
            );

            if (p.length) {
                packets.push(
                    new Uint8Array(p)
                );
            }

            // Periodically yield to keep the UI responsive.
            if (i % (1152 * 100) === 0) {
                await new Promise(
                    r => setTimeout(r, 0)
                );
            }
        }

        // Flush remaining encoded audio.
        const last = enc.flush();

        if (last.length) {
            packets.push(
                new Uint8Array(last)
            );
        }

        const blob = new Blob(packets, {
            type: 'audio/mpeg'
        });

        download(blob, 'mp3');

        status('MP3 файлът е готов.');
    } catch (e) {
        status('MP3 грешка: ' + e.message);
    } finally {
        exporting = false;

        refresh();
    }
}

// ============================================================
// Event Listeners
// ============================================================

// Playback speed.
ui.rate.oninput = () => {
    ui.rateValue.value =
        Number(ui.rate.value).toFixed(2) + '×';
};

// Text counter.
ui.text.oninput = count;

// Clear text.
ui.clear.onclick = () => {
    ui.text.value = '';

    count();

    ui.text.focus();
};

// Import text file.
ui.file.onchange = async () => {
    if (ui.file.files[0]) {
        ui.text.value =
            await ui.file.files[0].text();

        count();
    }

    ui.file.value = '';
};

// Generate and play audio.
ui.read.onclick = () => {
    generate(true);
};

// Generate audio without playback.
ui.generate.onclick = () => {
    generate(false);
};

// Stop generation or playback.
ui.stop.onclick = stop;

// Export WAV.
ui.wav.onclick = () => {
    if (result) {
        download(
            wavBlob(result),
            'wav'
        );
    }
};

// Export MP3.
ui.mp3.onclick = exportMP3;

// Prevent simultaneous streaming and audio player playback.
ui.audio.addEventListener('play', () => {
    if (streamActive) {
        stopStream();
    }
});

// Release resources before leaving the page.
window.addEventListener('beforeunload', () => {
    disposeWorker();

    if (url) {
        URL.revokeObjectURL(url);
    }
});

// ============================================================
// Initialization
// ============================================================

count();
refresh();

if (location.protocol === 'file:') {
    status(
        'За локално стартиране използвай START.bat ' +
        'или python3 server.py.'
    );
}
