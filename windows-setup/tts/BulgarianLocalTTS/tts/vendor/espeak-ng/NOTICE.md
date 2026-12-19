# phonemizer.js / espeak-ng

`phonemizer.js` in this folder is, unchanged, `dist/phonemizer.js` of the npm package
**[phonemizer 1.2.1](https://www.npmjs.com/package/phonemizer/v/1.2.1)**
(source and build scripts: https://github.com/xenova/phonemizer.js; MD5 8aec1388800cbe30f5aca93135d5159a).
It is **espeak-ng** (text to phonemes) compiled to WebAssembly, with its language data. The demo uses it only to turn
English words into IPA, in the browser.

- **espeak-ng: GNU General Public License v3.0 or later** (https://www.gnu.org/licenses/gpl-3.0.html).
  Source code: https://github.com/espeak-ng/espeak-ng
- **The phonemizer.js wrapper and build: Apache-2.0** (its license: `LICENSE-phonemizer.js-Apache-2.0.txt`).
- This file is NOT covered by the MIT license of bgmtts3. It is distributed unchanged, under its own licenses.
- The bgmtts3 models, the Python package and the rest of this Space (index.html, js/, g2p/, models/, stress/) are MIT.
  The worker loads phonemizer.js as a separate file and only reads the phoneme strings it returns.
- The Python package does not include espeak-ng: the user installs it separately (`brew install espeak-ng`,
  `apt install espeak-ng`).
