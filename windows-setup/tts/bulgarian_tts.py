import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import asyncio
import edge_tts
import threading
import tempfile
import ctypes
import os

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

busy = False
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


def stop():
    cancel_event.set()
    stop_audio()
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
    save_button.config(state=state)

    if value:
        progress.start(10)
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
    set_busy(False)
    remove_file(path)

    if cancel_event.is_set():
        status.set("Cancelled")
    else:
        status.set("Error")
        messagebox.showerror("Error", error)


def generate(playback):
    if busy:
        return

    content = text.get("1.0", "end-1c").strip()

    if not content:
        messagebox.showwarning(
            "Warning",
            "Enter some text first."
        )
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

    set_busy(True)
    status.set("Connecting to Microsoft Neural TTS...")

    def worker():
        try:
            async def synthesize():
                speech = edge_tts.Communicate(
                    content,
                    selected_voice,
                    rate=selected_rate,
                    pitch=selected_pitch,
                    volume=selected_volume
                )

                with open(path, "wb") as audio_file:
                    async for chunk in speech.stream():

                        if cancel_event.is_set():
                            return

                        if chunk["type"] == "audio":
                            audio_file.write(chunk["data"])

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
                root.after(0, completed, path, True)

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
            status.set("Playback finished")

    root.after(500, check_playback)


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
        cancel_event.set()
        status.set("Stopping...")
        root.after(200, close_app)
        return

    stop_audio()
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
