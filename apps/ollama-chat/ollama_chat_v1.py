#!/usr/bin/env python3

import sys
import os
import json
import uuid
import subprocess
import time
import urllib.error
import urllib.request
import threading

from PySide6.QtCore import Qt, Signal, QObject, QTimer, QUrl
from PySide6.QtGui import QKeyEvent, QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget,
    QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QListWidget, QTextBrowser,
    QPlainTextEdit, QComboBox, QSplitter,
    QDialog, QFormLayout, QLineEdit,
    QSpinBox, QCheckBox, QProgressBar
)

LOCAL_OLLAMA_HOST = 'http://127.0.0.1:11434'
LOCAL_OLLAMA_HOSTS = {LOCAL_OLLAMA_HOST, 'http://localhost:11434'}

DOWNLOADABLE_MODELS = (
    'smollm:135m', 'smollm2:135m', 'smollm2:360m', 'smollm2:1.7b',
    'gemma3:1b', 'gemma3:4b', 'qwen2.5:1.5b', 'qwen2.5:3b',
    'qwen2.5:7b', 'llama3.2:1b', 'llama3.2:3b',
)

DATA_DIR = os.path.expanduser('~/.config/ollama-chat')
DATA_FILE = os.path.join(DATA_DIR, 'data.json')

os.makedirs(DATA_DIR, exist_ok=True)


class Events(QObject):
    token = Signal(str, str)
    finished = Signal(str)
    error = Signal(str, str)
    pull_progress = Signal(str, int)
    pull_finished = Signal(str, str, str)


class PromptInput(QPlainTextEdit):

    submitted = Signal()

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            if not event.modifiers() & Qt.ShiftModifier:
                self.submitted.emit()
                return

        super().keyPressEvent(event)


class OllamaChat(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle('Ollama')
        self.resize(1100, 750)

        self.events = Events()
        self.events.token.connect(self.on_token)
        self.events.finished.connect(self.on_finished)
        self.events.error.connect(self.on_error)
        self.events.pull_progress.connect(self.on_pull_progress)
        self.events.pull_finished.connect(self.on_pull_finished)
        self.download_dialog = None

        self.generating = False
        self.stop_event = threading.Event()
        self.current_id = None

        self.data = {
            'host': LOCAL_OLLAMA_HOST,
            'context': 8192,
            'dark': True,
            'model': '',
            'chats': []
        }

        self.ollama_process = None
        self.ollama_start_deadline = 0
        self.ollama_retry = QTimer(self)
        self.ollama_retry.setSingleShot(True)
        self.ollama_retry.timeout.connect(self.refresh_models)

        self.load()
        self.build_ui()
        self.apply_theme()
        self.refresh_models()

        if self.data['chats']:
            self.current_id = self.data['chats'][0]['id']
            self.refresh_history()
            self.render_chat()
        else:
            self.new_chat()

    def load(self):
        try:
            with open(DATA_FILE, 'r') as f:
                self.data.update(json.load(f))
        except (OSError, ValueError):
            pass

    def save(self):
        with open(DATA_FILE + '.tmp', 'w') as f:
            json.dump(
                self.data, f,
                ensure_ascii=False,
                indent=2
            )

        os.replace(DATA_FILE + '.tmp', DATA_FILE)

    def build_ui(self):
        splitter = QSplitter(Qt.Horizontal)
        self.setCentralWidget(splitter)

        sidebar = QWidget()
        sidebar.setObjectName('sidebar')
        sidebar.setMinimumWidth(210)

        side = QVBoxLayout(sidebar)
        side.setContentsMargins(14, 16, 14, 16)

        logo = QLabel('Ollama')
        logo.setStyleSheet(
            'font-size: 24px; font-weight: 600;'
        )

        side.addWidget(logo)

        new_button = QPushButton('+  New chat')
        new_button.clicked.connect(self.new_chat)
        side.addWidget(new_button)

        side.addSpacing(12)
        side.addWidget(QLabel('Recent chats'))

        self.history = QListWidget()
        self.history.currentRowChanged.connect(
            self.select_chat
        )

        side.addWidget(self.history, 1)

        delete_button = QPushButton('Delete chat')
        delete_button.clicked.connect(self.delete_chat)
        side.addWidget(delete_button)

        settings_button = QPushButton('Settings')
        settings_button.clicked.connect(self.settings)
        side.addWidget(settings_button)

        splitter.addWidget(sidebar)

        main = QWidget()
        layout = QVBoxLayout(main)
        layout.setContentsMargins(24, 16, 24, 16)

        header = QHBoxLayout()

        self.models = QComboBox()
        self.models.setMinimumWidth(220)
        self.models.setPlaceholderText('Select a model')
        self.models.currentTextChanged.connect(
            self.model_changed
        )

        header.addWidget(self.models)

        refresh = QPushButton('Refresh')
        refresh.clicked.connect(self.refresh_models)

        header.addWidget(refresh)

        download = QPushButton('Download Models')
        download.clicked.connect(self.show_download_models)
        header.addWidget(download)
        header.addStretch()

        self.status = QLabel('Ready')
        header.addWidget(self.status)

        layout.addLayout(header)

        self.chat_view = QTextBrowser()
        self.chat_view.setOpenExternalLinks(False)
        self.chat_view.setReadOnly(True)

        layout.addWidget(self.chat_view, 1)

        self.prompt = PromptInput()
        self.prompt.setPlaceholderText('Send a message...')
        self.prompt.setFixedHeight(100)
        self.prompt.submitted.connect(self.send)

        layout.addWidget(self.prompt)

        bottom = QHBoxLayout()

        self.context_label = QLabel()
        self.update_context_label()

        bottom.addWidget(self.context_label)
        bottom.addStretch()

        self.stop_button = QPushButton('Stop')
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self.stop)

        bottom.addWidget(self.stop_button)

        self.send_button = QPushButton('Send ↑')
        self.send_button.setObjectName('send')
        self.send_button.clicked.connect(self.send)

        bottom.addWidget(self.send_button)

        layout.addLayout(bottom)

        splitter.addWidget(main)
        splitter.setSizes([240, 860])

    def apply_theme(self):
        dark = self.data['dark']

        bg = '#181818' if dark else '#ffffff'
        panel = '#202020' if dark else '#f3f3f3'
        field = '#292929' if dark else '#ffffff'
        text = '#eeeeee' if dark else '#222222'
        border = '#3b3b3b' if dark else '#dddddd'
        hover = '#363636' if dark else '#e5e5e5'

        self.setStyleSheet(
            'QWidget {'
            'background: ' + bg + ';'
            'color: ' + text + ';'
            'font-size: 14px;'
            '}'

            'QWidget#sidebar {'
            'background: ' + panel + ';'
            '}'

            'QPushButton, QComboBox, QLineEdit, QSpinBox {'
            'background: ' + field + ';'
            'border: 1px solid ' + border + ';'
            'border-radius: 8px;'
            'padding: 9px;'
            '}'

            'QPushButton:hover {'
            'background: ' + hover + ';'
            '}'

            'QPushButton:disabled {'
            'color: #777777;'
            '}'

            'QPushButton#send {'
            'background: #eeeeee;'
            'color: #111111;'
            'font-weight: bold;'
            'padding: 9px 20px;'
            '}'

            'QListWidget {'
            'background: ' + panel + ';'
            'border: none;'
            'outline: none;'
            '}'

            'QListWidget::item {'
            'padding: 10px;'
            'border-radius: 6px;'
            '}'

            'QListWidget::item:selected {'
            'background: ' + hover + ';'
            '}'

            'QTextBrowser {'
            'border: none;'
            'padding: 14px;'
            '}'

            'QPlainTextEdit {'
            'background: ' + field + ';'
            'border: 1px solid ' + border + ';'
            'border-radius: 14px;'
            'padding: 12px;'
            'font-size: 15px;'
            '}'

            'QSplitter::handle {'
            'background: ' + border + ';'
            'width: 1px;'
            '}'
        )

        self.render_chat()

    def api_url(self, path):
        return self.data['host'].rstrip('/') + path

    def open_api(self, request, timeout):
        url = request if isinstance(request, str) else request.full_url
        if url.rsplit('/api/', 1)[0] in LOCAL_OLLAMA_HOSTS:
            return urllib.request.build_opener(
                urllib.request.ProxyHandler({})
            ).open(request, timeout=timeout)
        return urllib.request.urlopen(request, timeout=timeout)

    def start_local_ollama(self):
        if self.ollama_process is None or self.ollama_process.poll() is not None:
            try:
                self.ollama_process = subprocess.Popen(
                    ['ollama', 'serve'],
                    env={**os.environ, 'OLLAMA_HOST': '127.0.0.1:11434'},
                    stdin=subprocess.DEVNULL,
                    start_new_session=True
                )
            except FileNotFoundError:
                self.status.setText('Ollama executable not found')
                return
            except OSError as error:
                self.status.setText('Could not start Ollama: ' + str(error))
                return

        self.ollama_start_deadline = time.monotonic() + 8
        self.status.setText('Starting Ollama...')
        self.ollama_retry.start(250)

    def refresh_models(self):
        self.ollama_retry.stop()
        host = self.data['host'].rstrip('/')
        local_host = host in LOCAL_OLLAMA_HOSTS

        try:
            with self.open_api(self.api_url('/api/tags'), timeout=3) as response:
                result = json.load(response)
            names = [model.get('name') or model.get('model')
                     for model in result['models']]
            names = list(dict.fromkeys(name for name in names if name))
        except urllib.error.HTTPError as error:
            self.ollama_start_deadline = 0
            self.status.setText('Model list request failed (HTTP ' + str(error.code) + ')')
            return
        except urllib.error.URLError as error:
            if local_host and isinstance(error.reason, ConnectionRefusedError):
                if not self.ollama_start_deadline:
                    self.start_local_ollama()
                    return
                if time.monotonic() < self.ollama_start_deadline:
                    self.ollama_retry.start(250)
                    return
                self.status.setText('Ollama did not start')
            else:
                self.status.setText('Could not reach Ollama')
            self.ollama_start_deadline = 0
            return
        except (ValueError, KeyError, TypeError, AttributeError, OSError):
            self.ollama_start_deadline = 0
            self.status.setText('Could not read the model list from Ollama')
            return

        self.ollama_start_deadline = 0
        self.models.blockSignals(True)
        self.models.clear()
        self.models.addItems(names)
        if names:
            selected = self.data['model']
            self.models.setCurrentText(selected if selected in names else names[0])
        self.models.blockSignals(False)

        if not names:
            self.models.setPlaceholderText('No models on this server')
            self.status.setText('Ollama is running, but has no models')
            return

        self.models.setPlaceholderText('Select a model')
        self.data['model'] = self.models.currentText()
        self.status.setText(str(len(names)) + ' models available')
        self.save()

    def show_download_models(self):
        if self.download_dialog is None:
            dialog = QDialog(self)
            dialog.setWindowTitle('Download Models')
            dialog.setMinimumWidth(420)
            layout = QVBoxLayout(dialog)

            layout.addWidget(QLabel('Available models'))
            self.download_catalog = QComboBox()
            self.download_catalog.addItems(DOWNLOADABLE_MODELS)
            layout.addWidget(self.download_catalog)

            self.download_tag = QLineEdit(self.download_catalog.currentText())
            self.download_tag.setPlaceholderText('Model name or tag')
            self.download_catalog.currentTextChanged.connect(self.download_tag.setText)
            layout.addWidget(self.download_tag)

            browse = QPushButton('Browse full Ollama catalog')
            browse.clicked.connect(lambda: QDesktopServices.openUrl(
                QUrl('https://ollama.com/search')
            ))
            layout.addWidget(browse)

            self.download_target = QLabel()
            layout.addWidget(self.download_target)
            self.download_progress = QProgressBar()
            self.download_progress.hide()
            layout.addWidget(self.download_progress)
            self.download_status = QLabel()
            self.download_status.setWordWrap(True)
            self.download_status.setTextFormat(Qt.PlainText)
            layout.addWidget(self.download_status)

            self.pull_button = QPushButton('Download')
            self.pull_button.clicked.connect(self.start_model_download)
            layout.addWidget(self.pull_button)
            self.download_dialog = dialog

        if self.pull_button.isEnabled():
            self.download_target.setText('Server: ' + self.data['host'])
        self.download_dialog.show()
        self.download_dialog.raise_()
        self.download_dialog.activateWindow()

    def start_model_download(self):
        model = self.download_tag.text().strip()
        if not model:
            self.download_status.setText('Enter a model name or tag.')
            return

        url = self.api_url('/api/pull')
        self.download_target.setText('Server: ' + self.data['host'])
        self.pull_button.setEnabled(False)
        self.download_catalog.setEnabled(False)
        self.download_tag.setReadOnly(True)
        self.on_pull_progress('Starting download of ' + model + '…', -1)
        threading.Thread(
            target=self.download_model, args=(url, model), daemon=True
        ).start()

    def download_model(self, url, model):
        try:
            request = urllib.request.Request(
                url,
                data=json.dumps({'model': model, 'stream': True}).encode('utf-8'),
                headers={'Content-Type': 'application/json'},
                method='POST'
            )
            last_progress = None
            with self.open_api(request, timeout=300) as response:
                for line in response:
                    if not line.strip():
                        continue
                    update = json.loads(line)
                    if update.get('error'):
                        raise ValueError(update['error'])
                    status = update.get('status', 'Downloading')
                    if status == 'success':
                        self.events.pull_finished.emit(url, model, '')
                        return
                    total = update.get('total', 0)
                    completed = update.get('completed', 0)
                    percent = min(100, 100 * completed // total) if total else -1
                    progress = (status, percent)
                    if progress != last_progress:
                        self.events.pull_progress.emit(*progress)
                        last_progress = progress
            raise ValueError('Ollama closed the download before confirming success.')
        except urllib.error.HTTPError as error:
            with error:
                try:
                    message = json.load(error).get('error') or str(error)
                except (OSError, ValueError, AttributeError):
                    message = str(error)
            self.events.pull_finished.emit(url, model, message)
        except (OSError, ValueError, TypeError, AttributeError) as error:
            self.events.pull_finished.emit(url, model, str(error))

    def on_pull_progress(self, status, percent):
        self.download_status.setText(status)
        self.download_progress.setRange(0, 0 if percent < 0 else 100)
        if percent >= 0:
            self.download_progress.setValue(percent)
        self.download_progress.show()

    def on_pull_finished(self, url, model, error):
        self.pull_button.setEnabled(True)
        self.download_catalog.setEnabled(True)
        self.download_tag.setReadOnly(False)
        self.download_progress.hide()
        if error:
            self.download_status.setText('Download failed: ' + error)
            return

        self.download_status.setText('Downloaded ' + model)
        if url == self.api_url('/api/pull'):
            self.refresh_models()
            for name in (model, model + ':latest'):
                if self.models.findText(name) >= 0:
                    self.models.setCurrentText(name)
                    break

    def model_changed(self, model):
        self.data['model'] = model
        self.save()

    def update_context_label(self):
        self.context_label.setText(
            'Context: ' +
            format(self.data['context'], ',') +
            ' tokens'
        )

    def get_chat(self, chat_id=None):
        chat_id = chat_id or self.current_id

        for chat in self.data['chats']:
            if chat['id'] == chat_id:
                return chat

        return None

    def new_chat(self):
        chat = {
            'id': str(uuid.uuid4()),
            'title': 'New chat',
            'messages': []
        }

        self.data['chats'].insert(0, chat)
        self.current_id = chat['id']

        self.refresh_history()
        self.render_chat()
        self.save()
        self.prompt.setFocus()

    def refresh_history(self):
        self.history.blockSignals(True)
        self.history.clear()

        for i, chat in enumerate(self.data['chats']):
            self.history.addItem(chat['title'])

            if chat['id'] == self.current_id:
                self.history.setCurrentRow(i)

        self.history.blockSignals(False)

    def select_chat(self, row):
        if 0 <= row < len(self.data['chats']):
            self.current_id = self.data['chats'][row]['id']
            self.render_chat()

    def delete_chat(self):
        if self.generating:
            return

        self.data['chats'] = [
            chat for chat in self.data['chats']
            if chat['id'] != self.current_id
        ]

        if self.data['chats']:
            self.current_id = self.data['chats'][0]['id']
            self.refresh_history()
            self.render_chat()
            self.save()
        else:
            self.new_chat()

    def render_chat(self):
        if not hasattr(self, 'chat_view'):
            return

        chat = self.get_chat()

        if not chat or not chat['messages']:
            self.chat_view.setMarkdown(
                '\n\n\n# How can I help you?\n\n'
                'Select a model and start a conversation.'
            )
            return

        parts = []

        for message in chat['messages']:
            role = message['role']
            content = message['content']

            if role == 'user':
                parts.append(
                    '### You\n\n' + content
                )
            else:
                parts.append(
                    '### Ollama\n\n' + content
                )

        self.chat_view.setMarkdown(
            '\n\n---\n\n'.join(parts)
        )

        scrollbar = self.chat_view.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def send(self):
        if self.generating:
            return

        prompt = self.prompt.toPlainText().strip()
        model = self.models.currentText()

        if not prompt:
            return

        if not model:
            self.status.setText('Select a model first')
            return

        chat = self.get_chat()

        if chat is None:
            self.new_chat()
            chat = self.get_chat()

        chat['messages'].append({
            'role': 'user',
            'content': prompt
        })

        if chat['title'] == 'New chat':
            chat['title'] = prompt.replace('\n', ' ')[:40]

        payload = {
            'model': model,
            'messages': [
                dict(m) for m in chat['messages']
            ],
            'stream': True,
            'options': {
                'num_ctx': self.data['context']
            }
        }

        chat['messages'].append({
            'role': 'assistant',
            'content': ''
        })

        self.prompt.clear()
        self.generating = True
        self.stop_event.clear()

        self.send_button.setEnabled(False)
        self.stop_button.setEnabled(True)

        self.status.setText('Generating...')

        self.refresh_history()
        self.render_chat()
        self.save()

        threading.Thread(
            target=self.generate,
            args=(
                chat['id'],
                self.api_url('/api/chat'),
                payload
            ),
            daemon=True
        ).start()

    def generate(self, chat_id, url, payload):
        try:
            request = urllib.request.Request(
                url,
                data=json.dumps(payload).encode('utf-8'),
                headers={
                    'Content-Type': 'application/json'
                },
                method='POST'
            )

            with self.open_api(
                request,
                timeout=300
            ) as response:

                for line in response:
                    if self.stop_event.is_set():
                        break

                    if not line.strip():
                        continue

                    result = json.loads(line)

                    if result.get('error'):
                        raise RuntimeError(result['error'])

                    token = result.get(
                        'message', {}
                    ).get('content', '')

                    if token:
                        self.events.token.emit(
                            chat_id, token
                        )

                    if result.get('done'):
                        break

        except Exception as error:
            self.events.error.emit(
                chat_id, str(error)
            )

        finally:
            self.events.finished.emit(chat_id)

    def on_token(self, chat_id, token):
        chat = self.get_chat(chat_id)

        if not chat:
            return

        chat['messages'][-1]['content'] += token

        if chat_id == self.current_id:
            self.render_chat()

    def on_error(self, chat_id, error):
        chat = self.get_chat(chat_id)

        if chat:
            chat['messages'][-1]['content'] += (
                '\n\n**Error:** ' + error
            )

        if chat_id == self.current_id:
            self.render_chat()

    def on_finished(self, chat_id):
        self.generating = False

        self.send_button.setEnabled(True)
        self.stop_button.setEnabled(False)

        self.status.setText(
            'Stopped' if self.stop_event.is_set()
            else 'Ready'
        )

        self.save()

    def stop(self):
        self.stop_event.set()
        self.status.setText('Stopping...')

    def settings(self):
        dialog = QDialog(self)
        dialog.setWindowTitle('Settings')
        dialog.setMinimumWidth(400)

        layout = QFormLayout(dialog)

        host = QLineEdit(self.data['host'])

        context = QSpinBox()
        context.setRange(512, 1048576)
        context.setSingleStep(1024)
        context.setValue(self.data['context'])

        dark = QCheckBox()
        dark.setChecked(self.data['dark'])

        layout.addRow('Ollama API', host)
        layout.addRow('Context length', context)
        layout.addRow('Dark mode', dark)

        save_button = QPushButton('Save')
        save_button.clicked.connect(dialog.accept)

        layout.addRow(save_button)

        if dialog.exec():
            self.ollama_start_deadline = 0
            self.data['host'] = host.text().strip()
            self.data['context'] = context.value()
            self.data['dark'] = dark.isChecked()

            self.save()
            self.apply_theme()
            self.update_context_label()
            self.refresh_models()

    def closeEvent(self, event):
        self.stop_event.set()
        self.save()
        event.accept()


if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setApplicationName('Ollama')

    window = OllamaChat()
    window.show()

    sys.exit(app.exec())
