---
title: bgmtts3 demo
emoji: 🗣️
colorFrom: green
colorTo: blue
sdk: static
app_file: index.html
license: mit
pinned: false
custom_headers:
  cross-origin-embedder-policy: require-corp
  cross-origin-opener-policy: same-origin
  cross-origin-resource-policy: cross-origin
short_description: Bulgarian + English TTS in the browser, six voices (Glas BG)
---

# bgmtts3 — шест гласа, български и английски, в браузъра

**🇧🇬 Част от проекта [Глас БГ](https://brainplusplus.bg/bg/glas-bg/)** — отворени и безплатни модели за български
език, които четат, слушат и говорят правилно (инициатива на BRAIN++ и партньори).

Type Bulgarian text (English words and sentences are fine too) and listen. Everything runs in your browser, no server:
the voice model, the stress model, the text normalization and the English pronunciation. Six voices: `[жена]`, `[мъж]`,
`[жена2]`, `[мъж2]`, `[жена3]`, `[мъж3]` in the text switch between them. Two copies of the voice model: small
(18 MB, default) and full (52 MB).

Early release. The more mature model is [bgmtts2](https://huggingface.co/spaces/monydochev/bgmtts2-demo); what differs
is listed on the model card.

Model and Python package: https://huggingface.co/monydochev/bgmtts3

## Лицензи / Licenses

- **MIT:** the bgmtts3 models, the stress model and all code of this Space (`index.html`, `js/`, `g2p/`, `models/`,
  `stress/`).
- **GPL-3.0-or-later:** `vendor/espeak-ng/phonemizer.js` = [espeak-ng](https://github.com/espeak-ng/espeak-ng)
  compiled to WebAssembly, unchanged from the npm package [phonemizer 1.2.1](https://www.npmjs.com/package/phonemizer/v/1.2.1)
  (build: https://github.com/xenova/phonemizer.js, Apache-2.0), used only to turn English words into IPA. It is not
  covered by the MIT license; it is distributed unchanged under its own licenses. Source code:
  https://github.com/espeak-ng/espeak-ng and https://github.com/xenova/phonemizer.js. See `vendor/espeak-ng/NOTICE.md`.
- **MIT:** `vendor/ort-1.20.1/` = [ONNX Runtime Web](https://github.com/microsoft/onnxruntime).

Демото съдържа програмата espeak-ng (лиценз GPL-3.0) за английското произношение. Тя не е под MIT като останалото;
разпространява се непроменена, под собствения си лиценз, с връзка към изходния код. Моделите и кодът на bgmtts3 са MIT.

## Acknowledgements / Благодарности

The models were trained on **[BRAIN++](https://brainplusplus.bg/)**, the Bulgarian AI Factory — a national and European
AI Factory (EuroHPC) that brings together AI compute, expertise, training and support for companies and researchers.

Моделите са обучени на **[BRAIN++](https://brainplusplus.bg/)**, българската AI фабрика — национална и европейска AI
фабрика (EuroHPC), която събира на едно място изчислителна мощ за изкуствен интелект, експертиза, обучение и подкрепа
за бизнеса и изследователите.

- [Глас БГ / Glas BG](https://brainplusplus.bg/bg/glas-bg/)
- [BRAIN++ — Bulgarian AI Factory](https://brainplusplus.bg/)
- [EuroHPC AI Factories](https://eurohpc-ju.europa.eu/ai-factories_en)
