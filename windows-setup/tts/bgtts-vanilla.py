import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import asyncio
import urllib.request
import urllib.error
from xml.sax.saxutils import escape
import threading
import tempfile
import ctypes
import os
import re
import shutil
import hashlib
from collections import deque

VOICES = {
    "Kalina (Female)": "bg-BG-KalinaNeural",
    "Borislav (Male)": "bg-BG-BorislavNeural"
}

root = tk.Tk()
root.title("Bulgarian Neural TTS")
root.geometry("1000x750")
root.minsize(580, 420)

voice = tk.StringVar(value="Kalina (Female)")
rate = tk.IntVar(value=0)
pitch = tk.IntVar(value=0)
volume = tk.IntVar(value=0)
status = tk.StringVar(value="Ready")
azure_key = tk.StringVar(value=os.environ.get("AZURE_SPEECH_KEY", ""))
azure_region = tk.StringVar(value=os.environ.get("AZURE_SPEECH_REGION", "westeurope"))

busy = False
cache_path = None
cache_key = None
play_queue = deque()
streaming = False
stream_done = False
temp_path = None
cancel_event = threading.Event()

mci = ctypes.windll.winmm.mciSendStringW
mci.argtypes = [
    ctypes.c_wchar_p,
    ctypes.c_wchar_p,
    ctypes.c_uint,
    ctypes.c_void_p
]
mci.restype = ctypes.c_uint


def mci_command(command):
    result = mci(command, None, 0, None)
    if result:
        raise RuntimeError(f"MCI error: {result}")


def remove_file(path):
    if path:
        try:
            os.remove(path)
        except OSError:
            pass


def stop_audio():
    global temp_path

    mci("stop ttsaudio", None, 0, None)
    mci("close ttsaudio", None, 0, None)

    remove_file(temp_path)
    temp_path = None


def clear_queue():
    while play_queue:
        remove_file(play_queue.popleft())


def enqueue_audio(path):
    if cancel_event.is_set():
        remove_file(path)
        return
    play_queue.append(path)
    pump_audio()


def pump_audio():
    global temp_path, streaming
    if not streaming or cancel_event.is_set() or temp_path:
        return
    if play_queue:
        temp_path = play_queue.popleft()
        try:
            mci_command(f'open "{temp_path}" type mpegvideo alias ttsaudio')
            mci_command("play ttsaudio")
        except Exception as e:
            stop_audio()
            clear_queue()
            cancel_event.set()
            status.set("Playback error")
            messagebox.showerror("Error", str(e))
    elif stream_done:
        streaming = False
        set_busy(False)
        status.set("Playback finished")


def finish_stream():
    global stream_done
    stream_done = True
    if cancel_event.is_set():
        set_busy(False)
        status.set("Cancelled")
    else:
        pump_audio()


def stop():
    global streaming
    streaming = False
    clear_queue()
    cancel_event.set()
    stop_audio()
    if stream_done:
        set_busy(False)
    status.set("Stopping..." if busy else "Ready")


def open_text():
    path = filedialog.askopenfilename(
        filetypes=[
            ("Text files", "*.txt"),
            ("All files", "*.*")
        ]
    )

    if path:
        try:
            with open(path, "r", encoding="utf-8-sig") as f:
                text.delete("1.0", tk.END)
                text.insert("1.0", f.read())

            update_count()

        except Exception as e:
            messagebox.showerror("Error", str(e))


def paste_text():
    try:
        text.insert(tk.INSERT, root.clipboard_get())
        update_count()
    except tk.TclError:
        pass


def clear_text():
    text.delete("1.0", tk.END)
    update_count()


def set_busy(value):
    global busy

    busy = value
    state = "disabled" if value else "normal"

    play_button.config(state=state)
    save_button.config(state="normal" if not value or cache_path else "disabled")

    if value:
        progress.configure(mode="determinate", value=0, maximum=100)
    else:
        progress.stop()


def completed(path, playback):
    global temp_path

    set_busy(False)

    if cancel_event.is_set():
        remove_file(path)
        status.set("Cancelled")
        return

    if playback:
        temp_path = path

        try:
            mci_command(
                f'open "{path}" type mpegvideo alias ttsaudio'
            )
            mci_command("play ttsaudio")
            status.set("Playing...")

        except Exception as e:
            stop_audio()
            status.set("Playback error")
            messagebox.showerror("Error", str(e))

    else:
        status.set("MP3 saved successfully")
        messagebox.showinfo(
            "Success",
            f"Audio saved to:\n{path}"
        )


def failed(error, path):
    global streaming
    streaming = False
    stop_audio()
    clear_queue()
    set_busy(False)
    remove_file(path)

    if cancel_event.is_set():
        status.set("Cancelled")
    else:
        status.set("Error")
        messagebox.showerror("Error", error)


def split_text(content, target=100, minimum=50, maximum=150):
    words = list(re.finditer(r"\S+", content))
    parts = []
    i = 0
    while i < len(words):
        remaining = len(words) - i
        if remaining <= target:
            end = len(words)
        else:
            upper = min(i + maximum, len(words))
            candidates = [
                j for j in range(i + minimum, upper + 1)
                if re.search(r'\.[»”"’\')\]]*$', words[j - 1].group())
            ]
            if candidates:
                end = min(candidates, key=lambda j: (abs(j - i - target), j))
            else:
                end = upper
        parts.append(content[words[i].start():words[end - 1].end()])
        i = end
    return parts


def remember_audio(path, key):
    global cache_path, cache_key
    remove_file(cache_path)
    cache_path, cache_key = path, key
    save_button.config(state="normal")
    finish_stream()


def azure_fetch(part, selected_voice, selected_rate, selected_pitch, selected_volume, key, region):
    url = f"https://{region}.tts.speech.microsoft.com/cognitiveservices/v1"
    ssml = (f'<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="bg-BG">'
            f'<voice name="{selected_voice}"><prosody rate="{selected_rate}" '
            f'pitch="{selected_pitch}" volume="{selected_volume}">{escape(part)}</prosody></voice></speak>')
    request = urllib.request.Request(url, data=ssml.encode("utf-8"), method="POST", headers={
        "Ocp-Apim-Subscription-Key": key,
        "Content-Type": "application/ssml+xml",
        "X-Microsoft-OutputFormat": "audio-24khz-48kbitrate-mono-mp3",
        "User-Agent": "BulgarianTTS"
    })
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            data = response.read()
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"Azure HTTP {exc.code}: {exc.read(500).decode('utf-8', 'replace')}") from None
    if not data:
        raise RuntimeError("No audio received.")
    return data


def generate(playback):
    global streaming, stream_done

    content = text.get("1.0", "end-1c").strip()

    if not content:
        messagebox.showwarning(
            "Warning",
            "Enter some text first."
        )
        return

    key = hashlib.sha256(repr((content, VOICES[voice.get()],
                              rate.get(), pitch.get(), volume.get())).encode("utf-8")).hexdigest()
    if not playback and cache_key == key and cache_path and os.path.isfile(cache_path):
        destination = filedialog.asksaveasfilename(
            defaultextension=".mp3", filetypes=[("MP3 Audio", "*.mp3")],
            initialfile="speech.mp3")
        if destination:
            try:
                shutil.copyfile(cache_path, destination)
                messagebox.showinfo("Success", f"Saved from cache:\\n{destination}")
            except OSError as e:
                messagebox.showerror("Error", str(e))
        return
    if busy:
        messagebox.showinfo("Please wait", "Audio is still being generated.")
        return

    api_key = azure_key.get().strip()
    region = azure_region.get().strip().lower()
    if not api_key or not re.fullmatch(r"[a-z0-9]+", region):
        messagebox.showwarning("Azure settings", "Enter your Speech resource key and valid Azure region.")
        return
    stop_audio()
    cancel_event.clear()

    if playback:
        fd, path = tempfile.mkstemp(suffix=".mp3")
        os.close(fd)
        destination = path
    else:
        destination = filedialog.asksaveasfilename(
            defaultextension=".mp3",
            filetypes=[("MP3 Audio", "*.mp3")],
            initialfile="speech.mp3"
        )

        if not destination:
            return

        fd, path = tempfile.mkstemp(
            suffix=".mp3",
            dir=os.path.dirname(destination)
        )
        os.close(fd)

    selected_voice = VOICES[voice.get()]
    selected_rate = f"{rate.get():+d}%"
    selected_pitch = f"{pitch.get():+d}Hz"
    selected_volume = f"{volume.get():+d}%"

    streaming = playback
    stream_done = False
    set_busy(True)
    status.set("Connecting to Azure Speech REST API...")

    def worker():
        try:
            async def synthesize():
                parts = split_text(content)
                total = len(parts)

                async def fetch(part):
                    return await asyncio.to_thread(azure_fetch, part, selected_voice,
                                                   selected_rate, selected_pitch,
                                                   selected_volume, api_key, region)

                async def cancellable(part):
                    task = asyncio.create_task(fetch(part))
                    try:
                        while not task.done():
                            if cancel_event.is_set():
                                raise InterruptedError("Cancelled")
                            await asyncio.wait({task}, timeout=0.2)
                        return task.result()
                    finally:
                        if not task.done():
                            task.cancel()
                            await asyncio.gather(task, return_exceptions=True)

                def report(done, message):
                    root.after(0, progress.configure, {"value": done * 100 / total})
                    root.after(0, status.set, message)

                with open(path, "wb") as audio_file:
                    for index, part in enumerate(parts, 1):
                        for attempt in range(1, 4):
                            if cancel_event.is_set():
                                return
                            report(index - 1, f"Generating part {index}/{total} | Attempt {attempt}/3")
                            try:
                                data = await asyncio.wait_for(cancellable(part), timeout=120)
                                break
                            except Exception:
                                if cancel_event.is_set():
                                    return
                                if attempt == 3:
                                    raise
                                await asyncio.sleep(attempt)
                        audio_file.write(data)
                        if playback:
                            with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as part_file:
                                part_file.write(data)
                                part_path = part_file.name
                            root.after(0, enqueue_audio, part_path)
                        report(index, f"Completed {index}/{total} ({index * 100 // total}%)")

            asyncio.run(synthesize())

            if cancel_event.is_set():
                root.after(0, failed, "Cancelled", path)
                return

            if os.path.getsize(path) == 0:
                raise RuntimeError("No audio received.")

            if not playback:
                os.replace(path, destination)
                root.after(0, saved, destination)
            else:
                root.after(0, remember_audio, path, key)

        except Exception as e:
            root.after(0, failed, str(e), path)

    threading.Thread(
        target=worker,
        daemon=True
    ).start()


def saved(path):
    set_busy(False)
    status.set("MP3 saved successfully")
    messagebox.showinfo("Success", f"Saved:\n{path}")


def update_count(event=None):
    content = text.get("1.0", "end-1c")

    counter.config(
        text=f"{len(content):,} characters | "
             f"{len(content.split()):,} words"
    )


def text_modified(event=None):
    if text.edit_modified():
        update_count()
        text.edit_modified(False)


def check_playback():
    if temp_path:
        buffer = ctypes.create_unicode_buffer(128)

        result = mci(
            "status ttsaudio mode",
            buffer,
            len(buffer),
            None
        )

        if result == 0 and buffer.value == "stopped":
            stop_audio()
            if not streaming:
                status.set("Playback finished")

    pump_audio()
    root.after(100, check_playback)


# MAIN WINDOW LAYOUT

root.columnconfigure(0, weight=1)
root.rowconfigure(3, weight=1)

style = ttk.Style()
style.configure(
    "Action.TButton",
    font=("Segoe UI", 11, "bold"),
    padding=10
)


# ACTION BUTTONS - ALWAYS AT THE TOP

actions = ttk.Frame(root, padding=10)
actions.grid(row=0, column=0, sticky="ew")

play_button = ttk.Button(
    actions,
    text="Read aloud",
    style="Action.TButton",
    command=lambda: generate(True)
)
play_button.pack(side="left", padx=4)

save_button = ttk.Button(
    actions,
    text="Save MP3",
    style="Action.TButton",
    command=lambda: generate(False)
)
save_button.pack(side="left", padx=4)

stop_button = ttk.Button(
    actions,
    text="Stop",
    style="Action.TButton",
    command=stop
)
stop_button.pack(side="left", padx=4)


# VOICE SETTINGS

settings = ttk.LabelFrame(
    root,
    text="Voice settings",
    padding=10
)
settings.grid(
    row=1,
    column=0,
    sticky="ew",
    padx=10,
    pady=5
)

settings.columnconfigure(1, weight=1)

ttk.Label(settings, text="Voice:").grid(
    row=0,
    column=0,
    sticky="w"
)

voice_selector = ttk.Combobox(
    settings,
    textvariable=voice,
    values=list(VOICES.keys()),
    state="readonly",
    width=25
)

voice_selector.grid(
    row=0,
    column=1,
    sticky="w",
    padx=10
)


def add_slider(row, label, variable, minimum, maximum, unit):
    ttk.Label(
        settings,
        text=label
    ).grid(
        row=row,
        column=0,
        sticky="w"
    )

    slider = ttk.Scale(
        settings,
        from_=minimum,
        to=maximum,
        orient="horizontal",
        command=lambda value: variable.set(
            round(float(value))
        )
    )

    slider.set(variable.get())

    slider.grid(
        row=row,
        column=1,
        sticky="ew",
        padx=10,
        pady=3
    )

    value_label = ttk.Label(settings, width=9)

    value_label.grid(
        row=row,
        column=2,
        sticky="e"
    )

    def refresh(*args):
        value_label.config(
            text=f"{variable.get():+d}{unit}"
        )

    variable.trace_add("write", refresh)
    refresh()


add_slider(1, "Speed:", rate, -50, 100, "%")
add_slider(2, "Pitch:", pitch, -50, 50, "Hz")
add_slider(3, "Volume:", volume, -50, 50, "%")
ttk.Label(settings, text="Azure key:").grid(row=4, column=0, sticky="w")
ttk.Entry(settings, textvariable=azure_key, show="*").grid(row=4, column=1, sticky="ew", padx=10)
ttk.Label(settings, text="Azure region:").grid(row=5, column=0, sticky="w")
ttk.Entry(settings, textvariable=azure_region).grid(row=5, column=1, sticky="ew", padx=10)


# TEXT TOOLBAR

toolbar = ttk.Frame(root, padding=10)
toolbar.grid(row=2, column=0, sticky="ew")

ttk.Button(
    toolbar,
    text="Open TXT",
    command=open_text
).pack(side="left", padx=3)

ttk.Button(
    toolbar,
    text="Paste",
    command=paste_text
).pack(side="left", padx=3)

ttk.Button(
    toolbar,
    text="Clear",
    command=clear_text
).pack(side="left", padx=3)

counter = ttk.Label(toolbar, text="0 characters")
counter.pack(side="right")


# TEXT EDITOR - ONLY THIS AREA EXPANDS

editor = ttk.Frame(root)
editor.grid(
    row=3,
    column=0,
    sticky="nsew",
    padx=10,
    pady=5
)

editor.columnconfigure(0, weight=1)
editor.rowconfigure(0, weight=1)

scrollbar = ttk.Scrollbar(editor)
scrollbar.grid(row=0, column=1, sticky="ns")

text = tk.Text(
    editor,
    wrap="word",
    font=("Segoe UI", 13),
    undo=True,
    padx=12,
    pady=12,
    yscrollcommand=scrollbar.set
)

text.grid(row=0, column=0, sticky="nsew")
scrollbar.config(command=text.yview)

text.bind("<<Modified>>", text_modified)


# STATUS BAR

bottom = ttk.Frame(root, padding=10)
bottom.grid(row=4, column=0, sticky="ew")
bottom.columnconfigure(0, weight=1)

progress = ttk.Progressbar(
    bottom,
    mode="indeterminate"
)

progress.grid(
    row=0,
    column=0,
    sticky="ew",
    pady=(0, 5)
)

ttk.Label(
    bottom,
    textvariable=status
).grid(
    row=1,
    column=0,
    sticky="w"
)


# KEYBOARD SHORTCUTS

def keyboard_shortcuts(event):
    if event.keycode == 65:
        text.tag_add(tk.SEL, "1.0", "end-1c")
        text.mark_set(tk.INSERT, "end-1c")
        text.see(tk.INSERT)
        return "break"

    action = {
        67: "<<Copy>>",
        86: "<<Paste>>",
        88: "<<Cut>>",
        90: "<<Undo>>",
        89: "<<Redo>>"
    }.get(event.keycode)

    if action:
        text.event_generate(action)
        return "break"


text.bind("<Control-KeyPress>", keyboard_shortcuts)
text.focus_set()



root.bind(
    "<Control-o>",
    lambda event: open_text()
)

root.bind(
    "<Control-s>",
    lambda event: generate(False)
)

root.bind(
    "<Control-Return>",
    lambda event: generate(True)
)

root.bind(
    "<Escape>",
    lambda event: stop()
)


def close_app():
    if busy:
        stop()
        root.after(200, close_app)
        return

    stop_audio()
    remove_file(cache_path)
    root.destroy()


root.protocol("WM_DELETE_WINDOW", close_app)

text.insert(
    "1.0",
    "Здравейте! Това е тест на българските "
    "онлайн гласове на Майкрософт. "
    "Можете да поставите произволно дълъг текст "
    "и да го прослушате или запазите като MP3 файл."
)

update_count()
check_playback()

root.mainloop()
