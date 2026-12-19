BULGARIAN LOCAL TTS
==================
1. Разархивирай ZIP файла в отделна папка.
2. Windows: стартирай START.bat (необходими са Python 3 и браузър Chrome/Edge).
   Linux/macOS: изпълни ./start.sh или python3 server.py.
3. Браузърът отваря http://127.0.0.1:8765/ автоматично (или друг свободен порт).
4. Избери модел и глас, въведи текст и натисни „Чети на глас“ или „Генерирай аудио“.
5. Запази WAV или MP3 след генерирането. Синтезът не се повтаря при експортиране.
6. За спиране на локалния HTTP сървър натисни Ctrl+C в терминала.

Всички ресурси за синтез се намират в ZIP файла. Няма нужда от интернет, API ключ,
инсталиране на ONNX Runtime или npm. Python се използва само за локален HTTP сървър.
HTML, JavaScript, Web Workers и WebAssembly извършват самата инференция в браузъра.
При отваряне на index.html директно с file:// модулите и WASM могат да бъдат блокирани.

Моделите са BGM TTS 3Q (18.24 MB, MIT) и BGM TTS 3FQ (33.44 MB, CC BY 4.0).
Има шест гласа, локален модел за ударения, ONNX Runtime Web 1.20.1 и английски фонемизатор.
Аудио: 24 kHz mono. Експорт: PCM 16-bit WAV и MP3 96 kbps.
Главният интерфейс, launcher и логиката на приложението са нови.

ИЗТОЧНИЦИ И ЛИЦЕНЗИ
--------------------
BGM TTS 3 / demo: Mony Dochev, Glas BG, BRAIN++ (MIT).
https://huggingface.co/monydochev/bgmtts3
https://huggingface.co/spaces/monydochev/bgmtts3-demo
BGM TTS 3 Fast / demo: Mony Dochev, Glas BG, BRAIN++ (CC BY 4.0).
https://huggingface.co/monydochev/bgmtts3-fast
https://huggingface.co/spaces/monydochev/bgmtts3-fast-demo
Основан на Kartoffel-TinyVoca v0.4 от Sebastian Bodza:
https://huggingface.co/SebastianBodza/Kartoffel-TinyVoca-v0.4
CC BY 4.0: https://creativecommons.org/licenses/by/4.0/
ONNX Runtime Web: Microsoft, MIT; https://github.com/microsoft/onnxruntime
Phonemizer.js/eSpeak NG: виж tts/vendor/espeak-ng/NOTICE.md и лицензите там.
LameJS 1.2.1 (LGPL): https://github.com/zhuker/lamejs ; архив с изходния код и лиценз в licenses/.
В папката licenses/ са приложени лицензите на моделите и библиотеките.
Пакетът съдържа оригиналните квантизирани ONNX файлове без промени.
