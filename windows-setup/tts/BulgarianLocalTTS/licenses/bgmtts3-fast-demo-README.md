---
title: bgmtts3-fast demo
emoji: ⚡
colorFrom: green
colorTo: yellow
sdk: static
app_file: index.html
license: cc-by-4.0
pinned: false
models:
- monydochev/bgmtts3-fast
custom_headers:
  cross-origin-embedder-policy: require-corp
  cross-origin-opener-policy: same-origin
  cross-origin-resource-policy: cross-origin
short_description: Fast Bulgarian TTS in the browser, six voices (Glas BG)
---

# bgmtts3-fast — бърз български глас в браузъра

**🇧🇬 Част от проекта [Глас БГ](https://brainplusplus.bg/bg/glas-bg/)** — отворени и безплатни модели за български
език, които четат, слушат и говорят правилно (инициатива на BRAIN++ и партньори).

Type Bulgarian text (English words are fine too) and listen. Everything runs in your browser, no server. The six voices of
[bgmtts3](https://huggingface.co/spaces/monydochev/bgmtts3-demo), about twice as fast on phones. Two copies of the voice
model: small (33 MB, default) and full (59 MB).

Early release. Model and Python package: https://huggingface.co/monydochev/bgmtts3-fast

## Лицензи / Licenses

- **CC BY 4.0:** the voice model (`models/bgmtts3f*`), adapted from
  **[Kartoffel-TinyVoca-v0.4](https://huggingface.co/SebastianBodza/Kartoffel-TinyVoca-v0.4) by Sebastian Bodza** (CC BY 4.0). Changes:
  new symbol and voice tables, the text, prosody and acoustic parts trained further, the flow steps left out, the vocoder
  weights unchanged, exported to ONNX.
- **MIT:** the stress model and the code of this Space (`index.html`, `js/`, `g2p/`, `stress/`).
- **GPL-3.0-or-later:** `vendor/espeak-ng/phonemizer.js` = [espeak-ng](https://github.com/espeak-ng/espeak-ng)
  compiled to WebAssembly, unchanged from the npm package [phonemizer 1.2.1](https://www.npmjs.com/package/phonemizer/v/1.2.1)
  (build: https://github.com/xenova/phonemizer.js, Apache-2.0), used only to turn English words into IPA. Source code:
  https://github.com/espeak-ng/espeak-ng and https://github.com/xenova/phonemizer.js. See `vendor/espeak-ng/NOTICE.md`.
- **MIT:** `vendor/ort-1.20.1/` = [ONNX Runtime Web](https://github.com/microsoft/onnxruntime).

## Acknowledgements / Благодарности

Благодарим на **Sebastian Bodza** за отворения модел Kartoffel-TinyVoca. Моделът е обучен на
**[BRAIN++](https://brainplusplus.bg/)**, българската AI фабрика (EuroHPC). / Thanks to **Sebastian Bodza** for the open
Kartoffel-TinyVoca model. Trained on BRAIN++, the Bulgarian AI Factory (EuroHPC).
