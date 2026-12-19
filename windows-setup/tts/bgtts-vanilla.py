# -*- coding: utf-8 -*-
"""BulgarianTTS, single-file application with vendored upstream TTS package.

Upstream: https://github.com/rany2/edge-tts (release 7.4.2, published wheel).
The embedded sources are unmodified; they are loaded under a private namespace.
The original application and the embedded library remain separate components.
The full upstream LGPL-3.0 and MIT license notices and GPL-3.0 text are below.
The library may be modified or replaced by editing the embedded source mapping.
This application needs Internet access for the online voice service.
Runtime dependencies: aiohttp, certifi, typing-extensions; tabulate for upstream CLI.
"""
import importlib.abc as _import_abc
import importlib.util as _import_util
import sys as _sys

_EMBEDDED_SOURCES = {
    '_bulgarian_tts_vendor': (
        '"""edge-tts allows you to use Microsoft Edge\'s online text-to-speech service without\n'
        'needing Windows or the Edge browser."""\n'
        '\n'
        'from . import exceptions\n'
        'from .communicate import Communicate\n'
        'from .submaker import SubMaker\n'
        'from .version import __version__, __version_info__\n'
        'from .voices import VoicesManager, list_voices\n'
        '\n'
        '__all__ = [\n'
        '    "Communicate",\n'
        '    "SubMaker",\n'
        '    "VoicesManager",\n'
        '    "__version__",\n'
        '    "__version_info__",\n'
        '    "exceptions",\n'
        '    "list_voices",\n'
        ']\n'
    ),
    '_bulgarian_tts_vendor.__main__': (
        '"""Main entrypoint for the edge-tts package."""\n'
        '\n'
        'from .cli import main\n'
        '\n'
        'if __name__ == "__main__":\n'
        '    main()\n'
    ),
    '_bulgarian_tts_vendor.cli': (
        '"""The edge-tts command line interface."""\n'
        '\n'
        'import argparse\n'
        'import asyncio\n'
        'import sys\n'
        'from typing import BinaryIO, Optional, TextIO\n'
        '\n'
        'from tabulate import tabulate\n'
        '\n'
        'from . import Communicate, SubMaker, list_voices\n'
        'from .constants import DEFAULT_VOICE\n'
        'from .progress import ProgressBar\n'
        'from .version import __version__\n'
        '\n'
        '\n'
        'class CLIArgs(argparse.Namespace):\n'
        '    """CLI arguments."""\n'
        '\n'
        '    text: str\n'
        '    file: str\n'
        '    voice: str\n'
        '    list_voices: bool\n'
        '    rate: str\n'
        '    volume: str\n'
        '    pitch: str\n'
        '    write_media: Optional[str]\n'
        '    write_subtitles: Optional[str]\n'
        '    proxy: Optional[str]\n'
        '    no_progress: bool\n'
        '\n'
        '\n'
        'async def _print_voices(*, proxy: Optional[str]) -> None:\n'
        '    """Print all available voices."""\n'
        '    voices = await list_voices(proxy=proxy)\n'
        '    voices = sorted(voices, key=lambda voice: voice["ShortName"])\n'
        '    headers = ["Name", "Gender", "ContentCategories", "VoicePersonalities"]\n'
        '    table = [\n'
        '        [\n'
        '            voice["ShortName"],\n'
        '            voice["Gender"],\n'
        '            ", ".join(voice["VoiceTag"]["ContentCategories"]),\n'
        '            ", ".join(voice["VoiceTag"]["VoicePersonalities"]),\n'
        '        ]\n'
        '        for voice in voices\n'
        '    ]\n'
        '    print(tabulate(table, headers))\n'
        '\n'
        '\n'
        'def _should_show_progress(args: CLIArgs) -> bool:\n'
        '    """\n'
        '    Decides whether to draw a progress bar for this run.\n'
        '\n'
        '    The bar is drawn on stderr, so anything else that wants stderr wins, and\n'
        '    there is no point drawing it when stderr is not a terminal.\n'
        '\n'
        '    Args:\n'
        '        args (CLIArgs): The parsed command line arguments.\n'
        '\n'
        '    Returns:\n'
        '        bool: True if the progress bar should be drawn.\n'
        '    """\n'
        '    if args.no_progress:\n'
        '        return False\n'
        '    if args.write_subtitles == "-":\n'
        '        return False\n'
        '    return sys.stderr.isatty()\n'
        '\n'
        '\n'
        'async def _run_tts(args: CLIArgs) -> None:\n'
        '    """Run TTS after parsing arguments from command line."""\n'
        '\n'
        '    try:\n'
        '        if sys.stdin.isatty() and sys.stdout.isatty() and not args.write_media:\n'
        '            print(\n'
        '                "Warning: TTS output will be written to the terminal. "\n'
        '                "Use --write-media to write to a file.\\n"\n'
        '                "Press Ctrl+C to cancel the operation. "\n'
        '                "Press Enter to continue.",\n'
        '                file=sys.stderr,\n'
        '            )\n'
        '            input()\n'
        '    except KeyboardInterrupt:\n'
        '        print("\\nOperation canceled.", file=sys.stderr)\n'
        '        return\n'
        '\n'
        '    communicate = Communicate(\n'
        '        args.text,\n'
        '        args.voice,\n'
        '        rate=args.rate,\n'
        '        volume=args.volume,\n'
        '        pitch=args.pitch,\n'
        '        proxy=args.proxy,\n'
        '    )\n'
        '    submaker = SubMaker()\n'
        '    progress = ProgressBar(args.text) if _should_show_progress(args) else None\n'
        '    audio_file: Optional[BinaryIO] = None\n'
        '    sub_file: Optional[TextIO] = None\n'
        '    try:\n'
        '        audio_file = (\n'
        '            open(args.write_media, "wb")\n'
        '            if args.write_media is not None and args.write_media != "-"\n'
        '            else sys.stdout.buffer\n'
        '        )\n'
        '        sub_file = (\n'
        '            open(args.write_subtitles, "w", encoding="utf-8")\n'
        '            if args.write_subtitles is not None and args.write_subtitles != "-"\n'
        '            else None\n'
        '        )\n'
        '        if sub_file is None and args.write_subtitles == "-":\n'
        '            sub_file = sys.stderr\n'
        '\n'
        '        async for chunk in communicate.stream():\n'
        '            if chunk["type"] == "audio":\n'
        '                audio_file.write(chunk["data"])\n'
        '                if progress is not None:\n'
        '                    progress.add_audio_bytes(len(chunk["data"]))\n'
        '            elif chunk["type"] in ("WordBoundary", "SentenceBoundary"):\n'
        '                submaker.feed(chunk)\n'
        '                if progress is not None:\n'
        '                    progress.advance(chunk["text"])\n'
        '                    progress.set_audio_timeline(\n'
        '                        int(chunk["offset"] + chunk["duration"])\n'
        '                    )\n'
        '            if progress is not None:\n'
        '                progress.render()\n'
        '\n'
        '        if progress is not None:\n'
        '            progress.finish()\n'
        '\n'
        '        if sub_file is not None:\n'
        '            sub_file.write(submaker.get_srt())\n'
        '    finally:\n'
        '        # No-op if the run already completed; this is for the paths where it\n'
        '        # did not, so a failed run does not leave a bar sitting at 99%.\n'
        '        if progress is not None:\n'
        '            progress.close()\n'
        '        if audio_file is not None and audio_file is not sys.stdout.buffer:\n'
        '            audio_file.close()\n'
        '        if sub_file is not None and sub_file is not sys.stderr:\n'
        '            sub_file.close()\n'
        '\n'
        '\n'
        'async def amain() -> None:\n'
        '    """Async main function"""\n'
        '    parser = argparse.ArgumentParser(\n'
        '        description="Text-to-speech using Microsoft Edge\'s online TTS service."\n'
        '    )\n'
        '    group = parser.add_mutually_exclusive_group(required=True)\n'
        '    group.add_argument("-t", "--text", help="what TTS will say")\n'
        '    group.add_argument("-f", "--file", help="same as --text but read from file")\n'
        '    parser.add_argument(\n'
        '        "-v",\n'
        '        "--voice",\n'
        '        help=f"voice for TTS. Default: {DEFAULT_VOICE}",\n'
        '        default=DEFAULT_VOICE,\n'
        '    )\n'
        '    group.add_argument(\n'
        '        "-l",\n'
        '        "--list-voices",\n'
        '        help="lists available voices and exits",\n'
        '        action="store_true",\n'
        '    )\n'
        '    parser.add_argument("--rate", help="set TTS rate. Default +0%%.", default="+0%")\n'
        '    parser.add_argument("--volume", help="set TTS volume. Default +0%%.", default="+0%")\n'
        '    parser.add_argument("--pitch", help="set TTS pitch. Default +0Hz.", default="+0Hz")\n'
        '    parser.add_argument(\n'
        '        "--write-media", help="send media output to file instead of stdout"\n'
        '    )\n'
        '    parser.add_argument(\n'
        '        "--write-subtitles",\n'
        '        help="send subtitle output to provided file instead of stderr",\n'
        '    )\n'
        '    parser.add_argument("--proxy", help="use a proxy for TTS and voice list.")\n'
        '    parser.add_argument(\n'
        '        "--no-progress",\n'
        '        help="do not show the progress bar on stderr",\n'
        '        action="store_true",\n'
        '    )\n'
        '    parser.add_argument(\n'
        '        "--version", action="version", version=f"edge-tts {__version__}"\n'
        '    )\n'
        '    args = parser.parse_args(namespace=CLIArgs())\n'
        '\n'
        '    if args.list_voices:\n'
        '        await _print_voices(proxy=args.proxy)\n'
        '        sys.exit(0)\n'
        '\n'
        '    if args.file is not None:\n'
        '        if args.file in ("-", "/dev/stdin"):\n'
        '            args.text = sys.stdin.read()\n'
        '        else:\n'
        '            with open(args.file, encoding="utf-8") as file:\n'
        '                args.text = file.read()\n'
        '\n'
        '    if args.text is not None:\n'
        '        await _run_tts(args)\n'
        '\n'
        '\n'
        'def main() -> None:\n'
        '    """Run the main function using asyncio."""\n'
        '    asyncio.run(amain())\n'
        '\n'
        '\n'
        'if __name__ == "__main__":\n'
        '    main()\n'
    ),
    '_bulgarian_tts_vendor.communicate': (
        '"""Communicate with the service. Only the Communicate class should be used by\n'
        'end-users."""\n'
        '\n'
        'import asyncio\n'
        'import concurrent.futures\n'
        'import json\n'
        'from collections.abc import AsyncGenerator, Generator\n'
        'from contextlib import AbstractContextManager, nullcontext\n'
        'from io import TextIOWrapper\n'
        'from queue import Queue\n'
        'from typing import Optional, Union\n'
        'from xml.sax.saxutils import escape, unescape\n'
        '\n'
        'import aiohttp\n'
        'from typing_extensions import Literal\n'
        '\n'
        'from .config import TTSConfig\n'
        'from .constants import (\n'
        '    DEFAULT_VOICE,\n'
        '    MP3_BITRATE_BPS,\n'
        '    SEC_MS_GEC_VERSION,\n'
        '    TICKS_PER_SECOND,\n'
        '    TROUBLESHOOTING_URL,\n'
        '    WSS_HEADERS,\n'
        '    WSS_URL,\n'
        ')\n'
        'from .drm import DRM\n'
        'from .exceptions import (\n'
        '    ConnectionClosedBeforeAudio,\n'
        '    IncompleteAudio,\n'
        '    NoAudioReceived,\n'
        '    UnexpectedResponse,\n'
        '    UnknownResponse,\n'
        '    WebSocketError,\n'
        ')\n'
        'from .network import SSL_CTX, ws_receive_timeout\n'
        'from .protocol import (\n'
        '    connect_id,\n'
        '    date_to_string,\n'
        '    get_headers_and_data,\n'
        '    mkssml,\n'
        '    ssml_headers_plus_data,\n'
        ')\n'
        'from .text import remove_incompatible_characters, split_text_by_byte_length\n'
        'from .typing import CommunicateState, TTSChunk\n'
        '\n'
        '\n'
        'def check_response(\n'
        '    received: tuple[str, ...],\n'
        '    *,\n'
        '    turn_ended: bool,\n'
        '    audio_was_received: bool,\n'
        '    close_code: Optional[int],\n'
        ') -> None:\n'
        '    """Raise if a turn with the service ended without complete audio."""\n'
        '    if not turn_ended:\n'
        '        details = (\n'
        '            f"close code {close_code}, received: "\n'
        '            f"{\', \'.join(received) if received else \'nothing\'}"\n'
        '        )\n'
        '        if audio_was_received:\n'
        '            raise IncompleteAudio(\n'
        '                "The service closed the connection before it finished "\n'
        '                f"sending the audio, so the audio is truncated ({details}). "\n'
        '                f"See {TROUBLESHOOTING_URL}",\n'
        '                close_code=close_code,\n'
        '                received=received,\n'
        '            )\n'
        '        raise ConnectionClosedBeforeAudio(\n'
        '            "The service closed the connection before sending any audio "\n'
        '            f"({details}). This is usually a temporary problem with the "\n'
        '            "voice on the service side, or rate limiting or blocking of "\n'
        '            "your IP address; try again later, or use a different voice "\n'
        '            f"or network. See {TROUBLESHOOTING_URL}",\n'
        '            close_code=close_code,\n'
        '            received=received,\n'
        '        )\n'
        '    if not audio_was_received:\n'
        '        raise NoAudioReceived(\n'
        '            "The service finished the request without sending any audio. "\n'
        '            "The voice may not be able to speak this text (for example, "\n'
        '            "characters it can\'t pronounce) or may be unavailable. "\n'
        '            f"See {TROUBLESHOOTING_URL}",\n'
        '            received=received,\n'
        '        )\n'
        '\n'
        '\n'
        'class Communicate:\n'
        '    """\n'
        '    Communicate with the service.\n'
        '\n'
        '    If a connector is passed in, it is left open after streaming and the\n'
        '    caller is responsible for closing it.\n'
        '    """\n'
        '\n'
        '    # pylint: disable=too-many-arguments\n'
        '    def __init__(  # noqa: PLR0913\n'
        '        self,\n'
        '        text: str,\n'
        '        voice: str = DEFAULT_VOICE,\n'
        '        *,\n'
        '        rate: str = "+0%",\n'
        '        volume: str = "+0%",\n'
        '        pitch: str = "+0Hz",\n'
        '        boundary: Literal["WordBoundary", "SentenceBoundary"] = "SentenceBoundary",\n'
        '        connector: Optional[aiohttp.BaseConnector] = None,\n'
        '        proxy: Optional[str] = None,\n'
        '        connect_timeout: Optional[int] = 10,\n'
        '        receive_timeout: Optional[int] = 60,\n'
        '        max_retries: int = 2,\n'
        '        retry_delay: float = 1.0,\n'
        '    ):\n'
        '        # Validate TTS settings and store the TTSConfig object.\n'
        '        self.tts_config = TTSConfig(voice, rate, volume, pitch, boundary)\n'
        '\n'
        '        # Validate the text parameter.\n'
        '        if not isinstance(text, str):\n'
        '            raise TypeError("text must be str")\n'
        '\n'
        '        # Split the text into multiple strings and store them.\n'
        '        self.texts = split_text_by_byte_length(\n'
        '            escape(remove_incompatible_characters(text)),\n'
        '            4096,\n'
        '        )\n'
        '\n'
        '        # Validate the proxy parameter.\n'
        '        if proxy is not None and not isinstance(proxy, str):\n'
        '            raise TypeError("proxy must be str")\n'
        '        self.proxy: Optional[str] = proxy\n'
        '\n'
        '        # Validate the timeout parameters.\n'
        '        if not isinstance(connect_timeout, int):\n'
        '            raise TypeError("connect_timeout must be int")\n'
        '        if not isinstance(receive_timeout, int):\n'
        '            raise TypeError("receive_timeout must be int")\n'
        '        self.session_timeout = aiohttp.ClientTimeout(\n'
        '            total=None,\n'
        '            connect=None,\n'
        '            sock_connect=connect_timeout,\n'
        '            sock_read=receive_timeout,\n'
        '        )\n'
        '        self.receive_timeout: int = receive_timeout\n'
        '\n'
        '        # Validate the connector parameter.\n'
        '        if connector is not None and not isinstance(connector, aiohttp.BaseConnector):\n'
        '            raise TypeError("connector must be aiohttp.BaseConnector")\n'
        '        self.connector: Optional[aiohttp.BaseConnector] = connector\n'
        '\n'
        '        # Validate the retry parameters.\n'
        '        if (\n'
        '            not isinstance(max_retries, int)\n'
        '            or isinstance(max_retries, bool)\n'
        '            or max_retries < 0\n'
        '        ):\n'
        '            raise TypeError("max_retries must be a non-negative int")\n'
        '        if (\n'
        '            not isinstance(retry_delay, (int, float))\n'
        '            or isinstance(retry_delay, bool)\n'
        '            or retry_delay < 0\n'
        '        ):\n'
        '            raise TypeError("retry_delay must be a non-negative number")\n'
        '        self.max_retries: int = max_retries\n'
        '        self.retry_delay: float = float(retry_delay)\n'
        '\n'
        '        # Store current state of TTS.\n'
        '        self.state: CommunicateState = {\n'
        '            "partial_text": b"",\n'
        '            "offset_compensation": 0,\n'
        '            "last_duration_offset": 0,\n'
        '            "stream_was_called": False,\n'
        '            "chunk_audio_bytes": 0,\n'
        '            "cumulative_audio_bytes": 0,\n'
        '        }\n'
        '\n'
        '    def __parse_metadata(self, data: bytes) -> TTSChunk:\n'
        '        for meta_obj in json.loads(data)["Metadata"]:\n'
        '            meta_type = meta_obj["Type"]\n'
        '            if meta_type in ("WordBoundary", "SentenceBoundary"):\n'
        '                current_offset = (\n'
        '                    meta_obj["Data"]["Offset"] + self.state["offset_compensation"]\n'
        '                )\n'
        '                current_duration = meta_obj["Data"]["Duration"]\n'
        '                return {\n'
        '                    "type": meta_type,\n'
        '                    "offset": current_offset,\n'
        '                    "duration": current_duration,\n'
        '                    "text": unescape(meta_obj["Data"]["text"]["Text"]),\n'
        '                }\n'
        '            if meta_type in ("SessionEnd",):\n'
        '                continue\n'
        '            raise UnknownResponse(f"Unknown metadata type: {meta_type}")\n'
        '        raise UnexpectedResponse("No WordBoundary metadata found")\n'
        '\n'
        '    def __compensate_offset(self) -> None:\n'
        '        """Update inter-chunk offset_compensation from cumulative CBR audio bytes.\n'
        '\n'
        '        The output format is audio-24khz-48kbitrate-mono-mp3 (48 kbps CBR).\n'
        '        For any CBR stream the byte-to-tick conversion is exact integer\n'
        '        arithmetic:  ticks = total_bytes * 8 * 10_000_000 // 48_000.\n'
        '\n'
        '        This replaces the previous metadata-based accumulation which drifted\n'
        "        on long texts due to variable AI silence and Microsoft's integer\n"
        '        overflow in reported offsets.\n'
        '        """\n'
        '        self.state["cumulative_audio_bytes"] += self.state["chunk_audio_bytes"]\n'
        '        self.state["offset_compensation"] = (\n'
        '            self.state["cumulative_audio_bytes"]\n'
        '            * 8\n'
        '            * TICKS_PER_SECOND\n'
        '            // MP3_BITRATE_BPS\n'
        '        )\n'
        '        self.state["chunk_audio_bytes"] = 0\n'
        '\n'
        '    async def __stream(self) -> AsyncGenerator[TTSChunk, None]:\n'
        '        async def send_command_request() -> None:\n'
        '            """Sends the command request to the service."""\n'
        '            word_boundary = self.tts_config.boundary == "WordBoundary"\n'
        '            wd = "true" if word_boundary else "false"\n'
        '            sq = "true" if not word_boundary else "false"\n'
        '            await websocket.send_str(\n'
        '                f"X-Timestamp:{date_to_string()}\\r\\n"\n'
        '                "Content-Type:application/json; charset=utf-8\\r\\n"\n'
        '                "Path:speech.config\\r\\n\\r\\n"\n'
        '                \'{"context":{"synthesis":{"audio":{"metadataoptions":{\'\n'
        '                f\'"sentenceBoundaryEnabled":"{sq}","wordBoundaryEnabled":"{wd}"\'\n'
        '                "},"\n'
        '                \'"outputFormat":"audio-24khz-48kbitrate-mono-mp3"\'\n'
        '                "}}}}\\r\\n"\n'
        '            )\n'
        '\n'
        '        async def send_ssml_request() -> None:\n'
        '            """Sends the SSML request to the service."""\n'
        '            await websocket.send_str(\n'
        '                ssml_headers_plus_data(\n'
        '                    connect_id(),\n'
        '                    date_to_string(),\n'
        '                    mkssml(\n'
        '                        self.tts_config,\n'
        '                        self.state["partial_text"],\n'
        '                    ),\n'
        '                )\n'
        '            )\n'
        '\n'
        '        # audio_was_received indicates whether we have received audio data\n'
        '        # from the websocket. This is so we can raise an exception if we\n'
        "        # don't receive any audio data.\n"
        '        audio_was_received = False\n'
        '\n'
        '        # turn_ended indicates whether the service finished the request.\n'
        '        # If the connection closes before that, the response is incomplete.\n'
        '        turn_ended = False\n'
        '\n'
        '        # The paths of the text messages received, for error reporting.\n'
        '        received_paths: list[str] = []\n'
        '\n'
        '        # Create a new connection to the service.\n'
        '        async with (\n'
        '            aiohttp.ClientSession(\n'
        '                connector=self.connector,\n'
        '                # Every request opens its own session, and closing a session\n'
        "                # that owns the caller's connector would break the next one.\n"
        '                connector_owner=self.connector is None,\n'
        '                trust_env=True,\n'
        '                timeout=self.session_timeout,\n'
        '            ) as session,\n'
        '            session.ws_connect(\n'
        '                f"{WSS_URL}&ConnectionId={connect_id()}"\n'
        '                f"&Sec-MS-GEC={DRM.generate_sec_ms_gec()}"\n'
        '                f"&Sec-MS-GEC-Version={SEC_MS_GEC_VERSION}",\n'
        '                compress=15,\n'
        '                proxy=self.proxy,\n'
        '                headers=DRM.headers_with_muid(WSS_HEADERS),\n'
        '                ssl=SSL_CTX,\n'
        '                **ws_receive_timeout(self.receive_timeout),\n'
        '            ) as websocket,\n'
        '        ):\n'
        '            await send_command_request()\n'
        '\n'
        '            await send_ssml_request()\n'
        '\n'
        '            async for received in websocket:\n'
        '                if received.type == aiohttp.WSMsgType.TEXT:\n'
        '                    encoded_data: bytes = received.data.encode("utf-8")\n'
        '                    parameters, data = get_headers_and_data(\n'
        '                        encoded_data, encoded_data.find(b"\\r\\n\\r\\n")\n'
        '                    )\n'
        '\n'
        '                    path = parameters.get(b"Path", None)\n'
        '                    if path is not None:\n'
        '                        received_paths.append(path.decode("utf-8", "replace"))\n'
        '                    if path == b"audio.metadata":\n'
        '                        # Parse the metadata and yield it.\n'
        '                        parsed_metadata = self.__parse_metadata(data)\n'
        '                        yield parsed_metadata\n'
        '\n'
        '                        # Update the last duration offset for use by the next SSML request.\n'
        '                        self.state["last_duration_offset"] = (\n'
        '                            parsed_metadata["offset"] + parsed_metadata["duration"]\n'
        '                        )\n'
        '                    elif path == b"turn.end":\n'
        '                        # Compute inter-chunk offset from actual CBR\n'
        '                        # audio bytes (see __compensate_offset).\n'
        '                        self.__compensate_offset()\n'
        '                        turn_ended = True\n'
        '                        break\n'
        '                    elif path not in (b"response", b"turn.start"):\n'
        '                        raise UnknownResponse("Unknown path received")\n'
        '                elif received.type == aiohttp.WSMsgType.BINARY:\n'
        '                    # Message is too short to contain header length.\n'
        '                    if len(received.data) < 2:\n'
        '                        raise UnexpectedResponse(\n'
        '                            "We received a binary message, but it is missing the header length."\n'
        '                        )\n'
        '\n'
        '                    # The first two bytes of the binary message contain the header length.\n'
        '                    header_length = int.from_bytes(received.data[:2], "big")\n'
        '                    if header_length > len(received.data):\n'
        '                        raise UnexpectedResponse(\n'
        '                            "The header length is greater than the length of the data."\n'
        '                        )\n'
        '\n'
        '                    # Parse the headers and data from the binary message.\n'
        '                    parameters, data = get_headers_and_data(\n'
        '                        received.data, header_length\n'
        '                    )\n'
        '\n'
        '                    # Check if the path is audio.\n'
        '                    if parameters.get(b"Path") != b"audio":\n'
        '                        raise UnexpectedResponse(\n'
        '                            "Received binary message, but the path is not audio."\n'
        '                        )\n'
        '\n'
        '                    # At termination of the stream, the service sends a binary message\n'
        '                    # with no Content-Type; this is expected. What is not expected is for\n'
        '                    # an audio stream to be sent with no data.\n'
        '                    content_type = parameters.get(b"Content-Type", None)\n'
        '                    if content_type not in (b"audio/mpeg", None):\n'
        '                        raise UnexpectedResponse(\n'
        '                            "Received binary message, but with an unexpected Content-Type."\n'
        '                        )\n'
        '\n'
        '                    # We only allow no Content-Type if there is no data.\n'
        '                    if content_type is None:\n'
        '                        if len(data) == 0:\n'
        '                            continue\n'
        '\n'
        '                        # If the data is not empty, then we need to raise an exception.\n'
        '                        raise UnexpectedResponse(\n'
        '                            "Received binary message with no Content-Type, but with data."\n'
        '                        )\n'
        '\n'
        '                    # If the data is empty now, then we need to raise an exception.\n'
        '                    if len(data) == 0:\n'
        '                        raise UnexpectedResponse(\n'
        '                            "Received binary message, but it is missing the audio data."\n'
        '                        )\n'
        '\n'
        '                    # Yield the audio data and count bytes for offset compensation.\n'
        '                    audio_was_received = True\n'
        '                    self.state["chunk_audio_bytes"] += len(data)\n'
        '                    yield {"type": "audio", "data": data}\n'
        '                elif received.type == aiohttp.WSMsgType.ERROR:\n'
        '                    raise WebSocketError(\n'
        '                        received.data if received.data else "Unknown error"\n'
        '                    )\n'
        '\n'
        '            check_response(\n'
        '                tuple(received_paths),\n'
        '                turn_ended=turn_ended,\n'
        '                audio_was_received=audio_was_received,\n'
        '                close_code=websocket.close_code,\n'
        '            )\n'
        '\n'
        '    async def stream(\n'
        '        self,\n'
        '    ) -> AsyncGenerator[TTSChunk, None]:\n'
        '        """\n'
        '        Streams audio and metadata from the service.\n'
        '\n'
        '        Raises:\n'
        '            NoAudioReceived: If no audio is received from the service.\n'
        '            ConnectionClosedBeforeAudio: If the service keeps closing the\n'
        '                connection before sending audio after max_retries retries.\n'
        "                It's a subclass of NoAudioReceived.\n"
        '            IncompleteAudio: If the service closes the connection after\n'
        '                sending part of the audio.\n'
        '            UnexpectedResponse: If the response from the service is unexpected.\n'
        '            UnknownResponse: If the response from the service is unknown.\n'
        '            WebSocketError: If there is an error with the websocket.\n'
        '        """\n'
        '\n'
        '        # Check if stream was called before.\n'
        '        if self.state["stream_was_called"]:\n'
        '            raise RuntimeError("stream can only be called once.")\n'
        '        self.state["stream_was_called"] = True\n'
        '\n'
        '        # Stream the audio and metadata from the service.\n'
        '        for self.state["partial_text"] in self.texts:  # noqa: B020\n'
        '            drm_retried = False\n'
        '            retries = 0\n'
        '            while True:\n'
        '                self.state["chunk_audio_bytes"] = 0\n'
        '                yielded = False\n'
        '                try:\n'
        '                    async for message in self.__stream():\n'
        '                        yielded = True\n'
        '                        yield message\n'
        '                    break\n'
        '                except aiohttp.ClientResponseError as e:\n'
        '                    if e.status != 403 or drm_retried:\n'
        '                        raise\n'
        '                    DRM.handle_client_response_error(e)\n'
        '                    drm_retried = True\n'
        '                except ConnectionClosedBeforeAudio:\n'
        '                    # Nothing was yielded for this chunk, so it can be\n'
        '                    # requested again without duplicating any output.\n'
        '                    if yielded or retries >= self.max_retries:\n'
        '                        raise\n'
        '                    await asyncio.sleep(self.retry_delay * 2**retries)\n'
        '                    retries += 1\n'
        '\n'
        '    async def save(\n'
        '        self,\n'
        '        audio_fname: Union[str, bytes],\n'
        '        metadata_fname: Optional[Union[str, bytes]] = None,\n'
        '    ) -> None:\n'
        '        """\n'
        '        Save the audio and metadata to the specified files.\n'
        '        """\n'
        '        metadata: Union[TextIOWrapper, AbstractContextManager[None]] = (\n'
        '            open(metadata_fname, "w", encoding="utf-8")\n'
        '            if metadata_fname is not None\n'
        '            else nullcontext()\n'
        '        )\n'
        '        with metadata, open(audio_fname, "wb") as audio:\n'
        '            async for message in self.stream():\n'
        '                if message["type"] == "audio":\n'
        '                    audio.write(message["data"])\n'
        '                elif isinstance(metadata, TextIOWrapper) and message["type"] in (\n'
        '                    "WordBoundary",\n'
        '                    "SentenceBoundary",\n'
        '                ):\n'
        '                    json.dump(message, metadata)\n'
        '                    metadata.write("\\n")\n'
        '\n'
        '    def stream_sync(self) -> Generator[TTSChunk, None, None]:\n'
        '        """Synchronous interface for async stream method"""\n'
        '\n'
        '        def fetch_async_items(queue: Queue) -> None:  # type: ignore\n'
        '            async def get_items() -> None:\n'
        '                async for item in self.stream():\n'
        '                    queue.put(item)\n'
        '\n'
        '            loop = asyncio.new_event_loop()\n'
        '            asyncio.set_event_loop(loop)\n'
        '            try:\n'
        '                loop.run_until_complete(get_items())\n'
        '            except BaseException as exc:  # pylint: disable=broad-exception-caught\n'
        '                # Hand the error to the consumer, otherwise it would wait forever.\n'
        '                queue.put(exc)\n'
        '            finally:\n'
        '                queue.put(None)\n'
        '                loop.close()\n'
        '\n'
        '        queue: Queue = Queue()  # type: ignore\n'
        '\n'
        '        with concurrent.futures.ThreadPoolExecutor() as executor:\n'
        '            executor.submit(fetch_async_items, queue)\n'
        '\n'
        '            while True:\n'
        '                item = queue.get()\n'
        '                if item is None:\n'
        '                    break\n'
        '                if isinstance(item, BaseException):\n'
        '                    raise item\n'
        '                yield item\n'
        '\n'
        '    def save_sync(\n'
        '        self,\n'
        '        audio_fname: Union[str, bytes],\n'
        '        metadata_fname: Optional[Union[str, bytes]] = None,\n'
        '    ) -> None:\n'
        '        """Synchronous interface for async save method."""\n'
        '        with concurrent.futures.ThreadPoolExecutor() as executor:\n'
        '            future = executor.submit(\n'
        '                asyncio.run, self.save(audio_fname, metadata_fname)\n'
        '            )\n'
        '            future.result()\n'
    ),
    '_bulgarian_tts_vendor.config': (
        '"""Validated configuration for a TTS request."""\n'
        '\n'
        '# pylint: disable=too-few-public-methods\n'
        '\n'
        'import re\n'
        'from dataclasses import dataclass\n'
        '\n'
        'from typing_extensions import Literal\n'
        '\n'
        '\n'
        '@dataclass\n'
        'class TTSConfig:\n'
        '    """\n'
        "    Represents the internal TTS configuration for edge-tts's Communicate class.\n"
        '    """\n'
        '\n'
        '    voice: str\n'
        '    rate: str\n'
        '    volume: str\n'
        '    pitch: str\n'
        '    boundary: Literal["WordBoundary", "SentenceBoundary"]\n'
        '\n'
        '    @staticmethod\n'
        '    def validate_string_param(param_name: str, param_value: str, pattern: str) -> str:\n'
        '        """\n'
        '        Validates the given string parameter based on type and pattern.\n'
        '\n'
        '        Args:\n'
        '            param_name (str): The name of the parameter.\n'
        '            param_value (str): The value of the parameter.\n'
        '            pattern (str): The pattern to validate the parameter against.\n'
        '\n'
        '        Returns:\n'
        '            str: The validated parameter.\n'
        '        """\n'
        '        if not isinstance(param_value, str):\n'
        '            raise TypeError(f"{param_name} must be str")\n'
        '        if re.fullmatch(pattern, param_value) is None:\n'
        '            raise ValueError(f"Invalid {param_name} \'{param_value}\'.")\n'
        '        return param_value\n'
        '\n'
        '    def __post_init__(self) -> None:\n'
        '        """\n'
        '        Validates the TTSConfig object after initialization.\n'
        '        """\n'
        '\n'
        '        # Possible values for voice are:\n'
        '        # - Microsoft Server Speech Text to Speech Voice (cy-GB, NiaNeural)\n'
        '        # - cy-GB-NiaNeural\n'
        '        # - fil-PH-AngeloNeural\n'
        '        # Always send the first variant as that is what Microsoft Edge does.\n'
        '        if not isinstance(self.voice, str):\n'
        '            raise TypeError("voice must be str")\n'
        '        match = re.fullmatch(r"^([a-z]{2,})-([A-Z]{2,})-(.+Neural)$", self.voice)\n'
        '        if match is not None:\n'
        '            lang = match.group(1)\n'
        '            region = match.group(2)\n'
        '            name = match.group(3)\n'
        '            if name.find("-") != -1:\n'
        '                region = f"{region}-{name[: name.find(\'-\')]}"\n'
        '                name = name[name.find("-") + 1 :]\n'
        '            self.voice = (\n'
        '                "Microsoft Server Speech Text to Speech Voice"\n'
        '                + f" ({lang}-{region}, {name})"\n'
        '            )\n'
        '\n'
        '        # Validate the rate, volume, and pitch parameters.\n'
        '        self.validate_string_param(\n'
        '            "voice",\n'
        '            self.voice,\n'
        '            r"^Microsoft Server Speech Text to Speech Voice \\(.+,.+\\)$",\n'
        '        )\n'
        '        self.validate_string_param("rate", self.rate, r"^[+-]\\d+%$")\n'
        '        self.validate_string_param("volume", self.volume, r"^[+-]\\d+%$")\n'
        '        self.validate_string_param("pitch", self.pitch, r"^[+-]\\d+Hz$")\n'
    ),
    '_bulgarian_tts_vendor.constants': (
        '"""Constants for the edge_tts package."""\n'
        '\n'
        'BASE_URL = "speech.platform.bing.com/consumer/speech/synthesize/readaloud"\n'
        'TRUSTED_CLIENT_TOKEN = "6A5AA1D4EAFF4E9FB37E23D68491D6F4"\n'
        '\n'
        'WSS_URL = f"wss://{BASE_URL}/edge/v1?TrustedClientToken={TRUSTED_CLIENT_TOKEN}"\n'
        'VOICE_LIST = f"https://{BASE_URL}/voices/list?trustedclienttoken={TRUSTED_CLIENT_TOKEN}"\n'
        '\n'
        'DEFAULT_VOICE = "en-US-EmmaMultilingualNeural"\n'
        '\n'
        'CHROMIUM_FULL_VERSION = "143.0.3650.75"\n'
        'CHROMIUM_MAJOR_VERSION = CHROMIUM_FULL_VERSION.split(".", maxsplit=1)[0]\n'
        'SEC_MS_GEC_VERSION = f"2-{CHROMIUM_FULL_VERSION}"\n'
        'BASE_HEADERS = {\n'
        '    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"\n'
        '    f" (KHTML, like Gecko) Chrome/{CHROMIUM_MAJOR_VERSION}.0.0.0 Safari/537.36"\n'
        '    f" Edg/{CHROMIUM_MAJOR_VERSION}.0.0.0",\n'
        '    "Accept-Encoding": "gzip, deflate, br, zstd",\n'
        '    "Accept-Language": "en-US,en;q=0.9",\n'
        '}\n'
        'WSS_HEADERS = {\n'
        '    "Pragma": "no-cache",\n'
        '    "Cache-Control": "no-cache",\n'
        '    "Origin": "chrome-extension://jdiccldimpdaibmpdkjnbmckianbfold",\n'
        '    "Sec-WebSocket-Version": "13",\n'
        '}\n'
        'WSS_HEADERS.update(BASE_HEADERS)\n'
        'VOICE_HEADERS = {\n'
        '    "Authority": "speech.platform.bing.com",\n'
        '    "Sec-CH-UA": f\'" Not;A Brand";v="99", "Microsoft Edge";v="{CHROMIUM_MAJOR_VERSION}",\'\n'
        '    f\' "Chromium";v="{CHROMIUM_MAJOR_VERSION}"\',\n'
        '    "Sec-CH-UA-Mobile": "?0",\n'
        '    "Accept": "*/*",\n'
        '    "Sec-Fetch-Site": "none",\n'
        '    "Sec-Fetch-Mode": "cors",\n'
        '    "Sec-Fetch-Dest": "empty",\n'
        '}\n'
        'VOICE_HEADERS.update(BASE_HEADERS)\n'
        '\n'
        '# Audio timing constants for CBR-based offset compensation.\n'
        '# The output format "audio-24khz-48kbitrate-mono-mp3" is a 48 kbps constant\n'
        "# bitrate stream.  Microsoft's offset/duration metadata uses 100-nanosecond\n"
        '# ticks, so 1 second = 10,000,000 ticks.\n'
        'TICKS_PER_SECOND = 10_000_000\n'
        'MP3_BITRATE_BPS = 48_000\n'
        '\n'
        'TROUBLESHOOTING_URL = "https://github.com/rany2/edge-tts/blob/master/TROUBLESHOOTING.md"\n'
    ),
    '_bulgarian_tts_vendor.drm': (
        '"""DRM module is used to handle DRM operations with clock skew correction.\n'
        'Currently the only DRM operation is generating the Sec-MS-GEC token value\n'
        'used in all API requests to Microsoft Edge\'s online text-to-speech service."""\n'
        '\n'
        'import secrets\n'
        'import struct\n'
        'from datetime import datetime as dt\n'
        'from datetime import timezone as tz\n'
        'from email.utils import parsedate_to_datetime\n'
        'from functools import lru_cache\n'
        'from typing import Optional\n'
        '\n'
        'import aiohttp\n'
        '\n'
        'from .constants import TRUSTED_CLIENT_TOKEN\n'
        'from .exceptions import SkewAdjustmentError\n'
        '\n'
        'WIN_EPOCH = 11644473600\n'
        'S_TO_NS = 1e9\n'
        '\n'
        '# FIPS 180-4:\n'
        '# https://nvlpubs.nist.gov/nistpubs/FIPS/NIST.FIPS.180-4.pdf\n'
        '_SHA256_INITIAL = (\n'
        '    0x6A09E667,\n'
        '    0xBB67AE85,\n'
        '    0x3C6EF372,\n'
        '    0xA54FF53A,\n'
        '    0x510E527F,\n'
        '    0x9B05688C,\n'
        '    0x1F83D9AB,\n'
        '    0x5BE0CD19,\n'
        ')\n'
        '_SHA256_STATE = (\n'
        '    0xFD9FBEA2,\n'
        '    0x91243CE7,\n'
        '    0xBE499094,\n'
        '    0xCD2E1E0A,\n'
        '    0x6C006F49,\n'
        '    0x04BD35AB,\n'
        '    0xFEB0A7E4,\n'
        '    0x03EFFBD2,\n'
        ')\n'
        '_SHA256_SCHEDULE = (\n'
        '    0xEB24BF9E,\n'
        '    0x1558691F,\n'
        '    0xA0C09EE2,\n'
        '    0x0CFA32BA,\n'
        '    0xA622EE8C,\n'
        '    0xD1DD9491,\n'
        '    0xC0DD25A0,\n'
        '    0xF9E70AB6,\n'
        '    0xF0C31573,\n'
        '    0x7058CE4E,\n'
        '    0x7188E606,\n'
        '    0x00E5AB33,\n'
        '    0xD258B060,\n'
        '    0x72766564,\n'
        ')\n'
        '_SHA256_ROUND_CONSTANTS = (\n'
        '    0x428A2F98,\n'
        '    0x71374491,\n'
        '    0xB5C0FBCF,\n'
        '    0xE9B5DBA5,\n'
        '    0x3956C25B,\n'
        '    0x59F111F1,\n'
        '    0x923F82A4,\n'
        '    0xAB1C5ED5,\n'
        '    0xD807AA98,\n'
        '    0x12835B01,\n'
        '    0x243185BE,\n'
        '    0x550C7DC3,\n'
        '    0x72BE5D74,\n'
        '    0x80DEB1FE,\n'
        '    0x9BDC06A7,\n'
        '    0xC19BF174,\n'
        '    0xE49B69C1,\n'
        '    0xEFBE4786,\n'
        '    0x0FC19DC6,\n'
        '    0x240CA1CC,\n'
        '    0x2DE92C6F,\n'
        '    0x4A7484AA,\n'
        '    0x5CB0A9DC,\n'
        '    0x76F988DA,\n'
        '    0x983E5152,\n'
        '    0xA831C66D,\n'
        '    0xB00327C8,\n'
        '    0xBF597FC7,\n'
        '    0xC6E00BF3,\n'
        '    0xD5A79147,\n'
        '    0x06CA6351,\n'
        '    0x14292967,\n'
        '    0x27B70A85,\n'
        '    0x2E1B2138,\n'
        '    0x4D2C6DFC,\n'
        '    0x53380D13,\n'
        '    0x650A7354,\n'
        '    0x766A0ABB,\n'
        '    0x81C2C92E,\n'
        '    0x92722C85,\n'
        '    0xA2BFE8A1,\n'
        '    0xA81A664B,\n'
        '    0xC24B8B70,\n'
        '    0xC76C51A3,\n'
        '    0xD192E819,\n'
        '    0xD6990624,\n'
        '    0xF40E3585,\n'
        '    0x106AA070,\n'
        '    0x19A4C116,\n'
        '    0x1E376C08,\n'
        '    0x2748774C,\n'
        '    0x34B0BCB5,\n'
        '    0x391C0CB3,\n'
        '    0x4ED8AA4A,\n'
        '    0x5B9CCA4F,\n'
        '    0x682E6FF3,\n'
        '    0x748F82EE,\n'
        '    0x78A5636F,\n'
        '    0x84C87814,\n'
        '    0x8CC70208,\n'
        '    0x90BEFFFA,\n'
        '    0xA4506CEB,\n'
        '    0xBEF9A3F7,\n'
        '    0xC67178F2,\n'
        ')\n'
        '_SHA256_ADJUSTMENT = 0xC9DC06A7\n'
        '_SHA256_BLOCK_CONSTANTS = (\n'
        '    *_SHA256_ROUND_CONSTANTS[:14],\n'
        '    _SHA256_ADJUSTMENT,\n'
        '    *_SHA256_ROUND_CONSTANTS[15:],\n'
        ')\n'
        '_SHA256_SIGMA0_ADJUSTMENT = 0x059C0B80\n'
        '_SHA256_SIGMA1_ADJUSTMENT = 0x000B92C0\n'
        '\n'
        '_CS64_COEFFICIENTS = (\n'
        '    (0xE82E91B1, 0xB32700D0),\n'
        '    (0x44DE24C6, 0x88DFF51D),\n'
        '    (0x3BEB65BC, 0x29514038),\n'
        '    (0xC89C5933, 0xB328CBDF),\n'
        '    (0x8D1EC211, 0xD405B4D5),\n'
        '    (0x314EF5D5, 0x26E55F3C),\n'
        '    (0xE92491B1, 0x607801C6),\n'
        '    (0xF0A5B9D5, 0x82B2C1FB),\n'
        '    (0x06064CF3, 0xFA51A3DA),\n'
        '    (0xDA79FA60, 0x207CC464),\n'
        '    (0xBED20560, 0x3C3C74F3),\n'
        '    (0x89F9C9F8, 0xD2D14B61),\n'
        '    (0x35FA38C6, 0xBB04A2C1),\n'
        '    (0xCB49E3C6, 0xC5626167),\n'
        ')\n'
        '_CS64_FACTOR = 0x82893933\n'
        '_CS64_ADJUSTMENT0 = 0xF2F90B1A\n'
        '_CS64_ADJUSTMENT1 = 0x0B1A0000\n'
        '\n'
        '_U32_MASK = 0xFFFFFFFF\n'
        '\n'
        '\n'
        'def _rol16(value: int) -> int:\n'
        '    """Rotate a 32-bit value left by 16 bits."""\n'
        '    value &= _U32_MASK\n'
        '    return ((value << 16) | (value >> 16)) & _U32_MASK\n'
        '\n'
        '\n'
        'def _words_le4_even(data: bytes) -> list[int]:\n'
        '    """Split data into little-endian 32-bit words, zero-padded to an even count."""\n'
        '    padded = data + b"\\x00" * ((-len(data)) % 4)\n'
        '    if not padded:\n'
        '        return []\n'
        '    words = list(struct.unpack(f"<{len(padded) // 4}I", padded))\n'
        '    if len(words) % 2:\n'
        '        words.append(0)\n'
        '    return words\n'
        '\n'
        '\n'
        'def _sigma0(value: int) -> int:\n'
        '    """SHA-256 small sigma zero, truncating the combined rotations once."""\n'
        '    return (\n'
        '        (value >> 7) ^ (value << 25) ^ (value >> 18) ^ (value << 14) ^ (value >> 3)\n'
        '    ) & _U32_MASK\n'
        '\n'
        '\n'
        'def _sigma1(value: int) -> int:\n'
        '    """SHA-256 small sigma one, truncating the combined rotations once."""\n'
        '    return (\n'
        '        (value >> 17) ^ (value << 15) ^ (value >> 19) ^ (value << 13) ^ (value >> 10)\n'
        '    ) & _U32_MASK\n'
        '\n'
        '\n'
        'def _sha256_rounds(\n'
        '    state: tuple[int, ...], words: list[int], first_round: int = 0\n'
        ') -> tuple[int, ...]:\n'
        '    """Run SHA-256 rounds, optionally resuming inside the first block."""\n'
        '    a, b, c, d, e, f, g, h = state\n'
        '    mask = _U32_MASK\n'
        '    constants = (\n'
        '        _SHA256_BLOCK_CONSTANTS if first_round == 14 else _SHA256_ROUND_CONSTANTS\n'
        '    )\n'
        '    # Multiplying a 32-bit word by 2**32 + 1 repeats it in 64 bits.\n'
        "    # A right shift then has ROTR's low 32 bits, with no separate left shift.\n"
        '    # The final additions mask off the unused high bits.\n'
        '    aligned = min(64, ((first_round + 7) // 8) * 8)\n'
        '    for index in range(first_round, aligned):\n'
        '        rot_e = e * 0x100000001\n'
        '        rot_a = a * 0x100000001\n'
        '        t1 = (\n'
        '            h\n'
        '            + ((rot_e >> 6) ^ (rot_e >> 11) ^ (rot_e >> 25))\n'
        '            + (g ^ (e & (f ^ g)))\n'
        '            + constants[index]\n'
        '            + words[index]\n'
        '        )\n'
        '        t2 = ((rot_a >> 2) ^ (rot_a >> 13) ^ (rot_a >> 22)) + ((a & b) | (c & (a | b)))\n'
        '        a, b, c, d, e, f, g, h = (t1 + t2) & mask, a, b, c, (d + t1) & mask, e, f, g\n'
        '    # Eight rounds return the working-register names to their original order.\n'
        '    # Rotate their roles in the expressions instead of moving eight values\n'
        '    # after every round; only the two updated registers need assignments.\n'
        '    for index in range(aligned, 64, 8):\n'
        '        rot_e = e * 0x100000001\n'
        '        rot_a = a * 0x100000001\n'
        '        t1 = (\n'
        '            h\n'
        '            + ((rot_e >> 6) ^ (rot_e >> 11) ^ (rot_e >> 25))\n'
        '            + (g ^ (e & (f ^ g)))\n'
        '            + constants[index]\n'
        '            + words[index]\n'
        '        )\n'
        '        d = (d + t1) & mask\n'
        '        h = (\n'
        '            t1\n'
        '            + ((rot_a >> 2) ^ (rot_a >> 13) ^ (rot_a >> 22))\n'
        '            + ((a & b) | (c & (a | b)))\n'
        '        ) & mask\n'
        '        rot_e = d * 0x100000001\n'
        '        rot_a = h * 0x100000001\n'
        '        t1 = (\n'
        '            g\n'
        '            + ((rot_e >> 6) ^ (rot_e >> 11) ^ (rot_e >> 25))\n'
        '            + (f ^ (d & (e ^ f)))\n'
        '            + constants[index + 1]\n'
        '            + words[index + 1]\n'
        '        )\n'
        '        c = (c + t1) & mask\n'
        '        g = (\n'
        '            t1\n'
        '            + ((rot_a >> 2) ^ (rot_a >> 13) ^ (rot_a >> 22))\n'
        '            + ((h & a) | (b & (h | a)))\n'
        '        ) & mask\n'
        '        rot_e = c * 0x100000001\n'
        '        rot_a = g * 0x100000001\n'
        '        t1 = (\n'
        '            f\n'
        '            + ((rot_e >> 6) ^ (rot_e >> 11) ^ (rot_e >> 25))\n'
        '            + (e ^ (c & (d ^ e)))\n'
        '            + constants[index + 2]\n'
        '            + words[index + 2]\n'
        '        )\n'
        '        b = (b + t1) & mask\n'
        '        f = (\n'
        '            t1\n'
        '            + ((rot_a >> 2) ^ (rot_a >> 13) ^ (rot_a >> 22))\n'
        '            + ((g & h) | (a & (g | h)))\n'
        '        ) & mask\n'
        '        rot_e = b * 0x100000001\n'
        '        rot_a = f * 0x100000001\n'
        '        t1 = (\n'
        '            e\n'
        '            + ((rot_e >> 6) ^ (rot_e >> 11) ^ (rot_e >> 25))\n'
        '            + (d ^ (b & (c ^ d)))\n'
        '            + constants[index + 3]\n'
        '            + words[index + 3]\n'
        '        )\n'
        '        a = (a + t1) & mask\n'
        '        e = (\n'
        '            t1\n'
        '            + ((rot_a >> 2) ^ (rot_a >> 13) ^ (rot_a >> 22))\n'
        '            + ((f & g) | (h & (f | g)))\n'
        '        ) & mask\n'
        '        rot_e = a * 0x100000001\n'
        '        rot_a = e * 0x100000001\n'
        '        t1 = (\n'
        '            d\n'
        '            + ((rot_e >> 6) ^ (rot_e >> 11) ^ (rot_e >> 25))\n'
        '            + (c ^ (a & (b ^ c)))\n'
        '            + constants[index + 4]\n'
        '            + words[index + 4]\n'
        '        )\n'
        '        h = (h + t1) & mask\n'
        '        d = (\n'
        '            t1\n'
        '            + ((rot_a >> 2) ^ (rot_a >> 13) ^ (rot_a >> 22))\n'
        '            + ((e & f) | (g & (e | f)))\n'
        '        ) & mask\n'
        '        rot_e = h * 0x100000001\n'
        '        rot_a = d * 0x100000001\n'
        '        t1 = (\n'
        '            c\n'
        '            + ((rot_e >> 6) ^ (rot_e >> 11) ^ (rot_e >> 25))\n'
        '            + (b ^ (h & (a ^ b)))\n'
        '            + constants[index + 5]\n'
        '            + words[index + 5]\n'
        '        )\n'
        '        g = (g + t1) & mask\n'
        '        c = (\n'
        '            t1\n'
        '            + ((rot_a >> 2) ^ (rot_a >> 13) ^ (rot_a >> 22))\n'
        '            + ((d & e) | (f & (d | e)))\n'
        '        ) & mask\n'
        '        rot_e = g * 0x100000001\n'
        '        rot_a = c * 0x100000001\n'
        '        t1 = (\n'
        '            b\n'
        '            + ((rot_e >> 6) ^ (rot_e >> 11) ^ (rot_e >> 25))\n'
        '            + (a ^ (g & (h ^ a)))\n'
        '            + constants[index + 6]\n'
        '            + words[index + 6]\n'
        '        )\n'
        '        f = (f + t1) & mask\n'
        '        b = (\n'
        '            t1\n'
        '            + ((rot_a >> 2) ^ (rot_a >> 13) ^ (rot_a >> 22))\n'
        '            + ((c & d) | (e & (c | d)))\n'
        '        ) & mask\n'
        '        rot_e = f * 0x100000001\n'
        '        rot_a = b * 0x100000001\n'
        '        t1 = (\n'
        '            a\n'
        '            + ((rot_e >> 6) ^ (rot_e >> 11) ^ (rot_e >> 25))\n'
        '            + (h ^ (f & (g ^ h)))\n'
        '            + constants[index + 7]\n'
        '            + words[index + 7]\n'
        '        )\n'
        '        e = (e + t1) & mask\n'
        '        a = (\n'
        '            t1\n'
        '            + ((rot_a >> 2) ^ (rot_a >> 13) ^ (rot_a >> 22))\n'
        '            + ((b & c) | (d & (b | c)))\n'
        '        ) & mask\n'
        '    return a, b, c, d, e, f, g, h\n'
        '\n'
        '\n'
        'def _expand_sha256_schedule(words: list[int], first_word: int = 16) -> None:\n'
        '    """Expand SHA-256 words, combining rotations before modular addition."""\n'
        '    mask = _U32_MASK\n'
        '    for index in range(first_word, 64):\n'
        '        x, y = words[index - 2], words[index - 15]\n'
        '        # Rotations can retain their high bits until the final sum is masked.\n'
        '        sigma1 = (x >> 17) ^ (x << 15) ^ (x >> 19) ^ (x << 13) ^ (x >> 10)\n'
        '        sigma0 = (y >> 7) ^ (y << 25) ^ (y >> 18) ^ (y << 14) ^ (y >> 3)\n'
        '        words.append((sigma1 + words[index - 7] + sigma0 + words[index - 16]) & mask)\n'
        '\n'
        '\n'
        '@lru_cache(maxsize=1)\n'
        'def _sha256_init(data: bytes) -> tuple[int, ...]:\n'
        '    """Compute the initial SHA-256 state for token data."""\n'
        '    mask = _U32_MASK\n'
        '    words = [0] * 14 + [int.from_bytes(data[:3], "big")]\n'
        '    words.append(int.from_bytes(data[3:7], "big"))\n'
        '    for index in range(16, 30):\n'
        '        value = _SHA256_SCHEDULE[index - 16]\n'
        '        if index - 2 >= 14:\n'
        '            value += (\n'
        '                (_sigma1(words[index - 2]) ^ _SHA256_SIGMA1_ADJUSTMENT)\n'
        '                if index == 16\n'
        '                else _sigma1(words[index - 2])\n'
        '            )\n'
        '        if index - 7 >= 14:\n'
        '            value += words[index - 7]\n'
        '        if index - 15 >= 14:\n'
        '            value += (\n'
        '                (_sigma0(words[index - 15]) ^ _SHA256_SIGMA0_ADJUSTMENT)\n'
        '                if index == 29\n'
        '                else _sigma0(words[index - 15])\n'
        '            )\n'
        '        words.append(value & mask)\n'
        '    words.append(\n'
        '        (\n'
        '            _sigma1(words[28])\n'
        '            + words[23]\n'
        '            + _sigma0(words[15])\n'
        '            + words[14]\n'
        '            + _SHA256_ADJUSTMENT\n'
        '            - _SHA256_ROUND_CONSTANTS[14]\n'
        '        )\n'
        '        & mask\n'
        '    )\n'
        '    _expand_sha256_schedule(words, 31)\n'
        '    working = _sha256_rounds(_SHA256_STATE, words, 14)\n'
        '    return tuple((x + y) & mask for x, y in zip(_SHA256_INITIAL, working))\n'
        '\n'
        '\n'
        'def _sha256_digest(data: bytes) -> bytes:\n'
        '    """Compute the SHA-256 digest for token data."""\n'
        '    if len(data) < 7:\n'
        '        raise ValueError("Token salt must contain at least seven bytes")\n'
        '    mask = _U32_MASK\n'
        '    length = 57 + len(data)\n'
        '    padded = data[7:] + b"\\x80" + b"\\x00" * ((55 - length) % 64)\n'
        '    padded += struct.pack(">Q", length * 8)\n'
        '    state = _sha256_init(data[:7])\n'
        '    for offset in range(0, len(padded), 64):\n'
        '        words = list(struct.unpack(">16I", padded[offset : offset + 64]))\n'
        '        _expand_sha256_schedule(words)\n'
        '        working = _sha256_rounds(state, words)\n'
        '        state = tuple((x + y) & mask for x, y in zip(state, working))\n'
        '    return struct.pack(">8I", *state)\n'
        '\n'
        '\n'
        'def _cs64_digest(data: bytes, digest: bytes) -> tuple[int, int]:\n'
        '    """Compute the CS64 digest words for token data."""\n'
        '    mask = _U32_MASK\n'
        '    key_a, key_b = struct.unpack_from("<II", digest)\n'
        '    key_a |= 1\n'
        '    key_b |= 1\n'
        '    factors = (\n'
        '        (key_a * _CS64_FACTOR) & mask,\n'
        '        (key_b * _CS64_FACTOR) & mask,\n'
        '    )\n'
        '    terms = [\n'
        '        (coefficient * factors[index % 2]) & mask\n'
        '        for index, (coefficient, _) in enumerate(_CS64_COEFFICIENTS)\n'
        '    ]\n'
        '    offsets = [offset for _, offset in _CS64_COEFFICIENTS]\n'
        '    for index, word in enumerate(_words_le4_even(b"\\x00" + data)):\n'
        '        term = word * (key_a if index % 2 == 0 else key_b)\n'
        '        offset = _rol16(word) * (0xEF0569FB if index % 2 == 0 else 0xC31713DB)\n'
        '        if index == 0:\n'
        '            term += _CS64_ADJUSTMENT0 * factors[0]\n'
        '            offset += _CS64_ADJUSTMENT1\n'
        '        terms.append(term & mask)\n'
        '        offsets.append(offset & mask)\n'
        '    swap_acc = swap_last = state = acc = 0\n'
        '    for index in range(0, len(terms), 2):\n'
        '        x, y = terms[index], terms[index + 1]\n'
        '        t = _rol16((offsets[index] + x) & mask)\n'
        '        q = (t * 0x76F50F34) & mask\n'
        '        swap_acc += (_rol16(q) * 0xC3EFEA97 + q) & mask\n'
        '        t = _rol16((offsets[index + 1] + y) & mask)\n'
        '        q = (t * 0x1881CE3C) & mask\n'
        '        swap_last = (_rol16(q) * 0x35BD1EC9 + q) & mask\n'
        '        swap_acc = (swap_acc + swap_last) & mask\n'
        '\n'
        '        state = (state * key_a + x) & mask\n'
        '        state = (_rol16(state) * 0xCF98B111) & mask\n'
        '        state = (_rol16(state) * 0x87085B9F) & mask\n'
        '        state = (_rol16(state) * 0x12CEB96D) & mask\n'
        '        state = (_rol16(state) * 0x257E1D83) & mask\n'
        '        acc += state\n'
        '        t = (state * key_b + y) & mask\n'
        '        t = (_rol16(t) * 0xA27416F5) & mask\n'
        '        t = (_rol16(t) * 0xD38396FF) & mask\n'
        '        state = (_rol16((_rol16(t) * 0x7C932B89) & mask) * 0xBFA49F69) & mask\n'
        '        acc = (acc + state) & mask\n'
        '    return swap_last ^ state, swap_acc ^ acc\n'
        '\n'
        '\n'
        '@lru_cache(maxsize=1)\n'
        'def _token_hash(data: bytes) -> tuple[str, str]:\n'
        '    """Compute the token hash components."""\n'
        '    digest = _sha256_digest(data)\n'
        '    cs64 = struct.pack("<II", *_cs64_digest(data, digest)).hex().upper()\n'
        '    return cs64, digest.hex().upper()\n'
        '\n'
        '\n'
        'def generate_sec_ms_gec_v2(unix_timestamp: Optional[float] = None) -> str:\n'
        '    """\n'
        '    Generates a v2 Sec-MS-GEC token value.\n'
        '\n'
        '    The token combines CS64 and SHA256 digests in the format\n'
        '    "<16 hex>-<64 hex>".\n'
        '\n'
        '    Args:\n'
        '        unix_timestamp (float): Value to use instead of the current time, for\n'
        '            testing.\n'
        '\n'
        '    Returns:\n'
        '        str: The generated v2 token value.\n'
        '    """\n'
        '    if unix_timestamp is None:\n'
        '        ticks = DRM.get_unix_timestamp()\n'
        '    else:\n'
        '        ticks = float(unix_timestamp)\n'
        '    ticks += WIN_EPOCH\n'
        '    ticks -= ticks % 300\n'
        '    ticks *= S_TO_NS / 100\n'
        '    str_to_hash = f"{ticks:.0f}{TRUSTED_CLIENT_TOKEN}".encode("ascii")\n'
        '    cs64, sha256 = _token_hash(str_to_hash)\n'
        '    return f"{cs64}-{sha256}"\n'
        '\n'
        '\n'
        'class DRM:\n'
        '    """\n'
        '    Class to handle DRM operations with clock skew correction.\n'
        '    """\n'
        '\n'
        '    clock_skew_seconds: float = 0.0\n'
        '\n'
        '    @staticmethod\n'
        '    def adj_clock_skew_seconds(skew_seconds: float) -> None:\n'
        '        """\n'
        '        Adjust the clock skew in seconds in case the system clock is off.\n'
        '\n'
        '        This method updates the `clock_skew_seconds` attribute of the DRM class\n'
        '        to the specified number of seconds.\n'
        '\n'
        '        Args:\n'
        '            skew_seconds (float): The number of seconds to adjust the clock skew to.\n'
        '\n'
        '        Returns:\n'
        '            None\n'
        '        """\n'
        '        DRM.clock_skew_seconds += skew_seconds\n'
        '\n'
        '    @staticmethod\n'
        '    def get_unix_timestamp() -> float:\n'
        '        """\n'
        '        Gets the current timestamp in Unix format with clock skew correction.\n'
        '\n'
        '        Returns:\n'
        '            float: The current timestamp in Unix format with clock skew correction.\n'
        '        """\n'
        '        return dt.now(tz.utc).timestamp() + DRM.clock_skew_seconds\n'
        '\n'
        '    @staticmethod\n'
        '    def parse_rfc2616_date(date: str) -> Optional[float]:\n'
        '        """\n'
        '        Parses an RFC 2616 date string into a Unix timestamp.\n'
        '\n'
        '        This function parses an RFC 2616 date string into a Unix timestamp.\n'
        '\n'
        '        Args:\n'
        '            date (str): RFC 2616 date string to parse.\n'
        '\n'
        '        Returns:\n'
        '            Optional[float]: Unix timestamp of the parsed date string, or None if parsing failed.\n'
        '        """\n'
        '        try:\n'
        '            parsed = parsedate_to_datetime(date)\n'
        '            if parsed.tzinfo is None:\n'
        '                parsed = parsed.replace(tzinfo=tz.utc)\n'
        '            return parsed.timestamp()\n'
        '        except (TypeError, ValueError, OverflowError):\n'
        '            return None\n'
        '\n'
        '    @staticmethod\n'
        '    def handle_client_response_error(e: aiohttp.ClientResponseError) -> None:\n'
        '        """\n'
        '        Handle a client response error.\n'
        '\n'
        '        This method adjusts the clock skew based on the server date in the response headers\n'
        '        and raises a SkewAdjustmentError if the server date is missing or invalid.\n'
        '\n'
        '        Args:\n'
        '            e (Exception): The client response error to handle.\n'
        '\n'
        '        Returns:\n'
        '            None\n'
        '        """\n'
        '        if e.headers is None:\n'
        '            raise SkewAdjustmentError("No server date in headers.") from e\n'
        '        server_date: Optional[str] = e.headers.get("Date", None)\n'
        '        if server_date is None or not isinstance(server_date, str):\n'
        '            raise SkewAdjustmentError("No server date in headers.") from e\n'
        '        server_date_parsed: Optional[float] = DRM.parse_rfc2616_date(server_date)\n'
        '        if server_date_parsed is None or not isinstance(server_date_parsed, float):\n'
        '            raise SkewAdjustmentError(\n'
        '                f"Failed to parse server date: {server_date}"\n'
        '            ) from e\n'
        '        client_date = DRM.get_unix_timestamp()\n'
        '        DRM.adj_clock_skew_seconds(server_date_parsed - client_date)\n'
        '\n'
        '    @staticmethod\n'
        '    def generate_sec_ms_gec() -> str:\n'
        '        """\n'
        '        Generates the Sec-MS-GEC token value.\n'
        '\n'
        '        The token is derived from the current time in Windows file time format, adjusted for\n'
        '        clock skew and rounded down to the nearest 5 minutes. See\n'
        '        generate_sec_ms_gec_v2 for the v2 digest format.\n'
        '\n'
        '        Returns:\n'
        '            str: The generated Sec-MS-GEC token value.\n'
        '\n'
        '        See Also:\n'
        '            https://github.com/rany2/edge-tts/issues/290#issuecomment-2464956570\n'
        '        """\n'
        '\n'
        '        return generate_sec_ms_gec_v2()\n'
        '\n'
        '    @staticmethod\n'
        '    def generate_muid() -> str:\n'
        '        """\n'
        '        Generates a random MUID.\n'
        '\n'
        '        Returns:\n'
        '            str: The generated MUID.\n'
        '        """\n'
        '        return secrets.token_hex(16).upper()\n'
        '\n'
        '    @staticmethod\n'
        '    def headers_with_muid(headers: dict[str, str]) -> dict[str, str]:\n'
        '        """\n'
        '        Returns a copy of the given headers with the MUID header added.\n'
        '\n'
        '        Args:\n'
        '            headers (dict): The original headers.\n'
        '\n'
        '        Returns:\n'
        '            dict: The headers with the MUID header added.\n'
        '        """\n'
        '        combined_headers = headers.copy()\n'
        '        assert "Cookie" not in combined_headers\n'
        '        combined_headers["Cookie"] = f"muid={DRM.generate_muid()};"\n'
        '        return combined_headers\n'
    ),
    '_bulgarian_tts_vendor.exceptions': (
        '"""Custom exceptions for the edge-tts package."""\n'
        '\n'
        'from typing import Optional\n'
        '\n'
        '\n'
        'class EdgeTTSException(Exception):\n'
        '    """Base exception for the edge-tts package."""\n'
        '\n'
        '\n'
        'class UnknownResponse(EdgeTTSException):\n'
        '    """Raised when an unknown response is received from the server."""\n'
        '\n'
        '\n'
        'class UnexpectedResponse(EdgeTTSException):\n'
        '    """Raised when an unexpected response is received from the server.\n'
        '\n'
        "    This hasn't happened yet, but it's possible that the server will\n"
        '    change its response format in the future."""\n'
        '\n'
        '\n'
        'class NoAudioReceived(EdgeTTSException):\n'
        '    """Raised when no audio is received from the server.\n'
        '\n'
        '    Attributes:\n'
        '        close_code: The WebSocket close code if the server closed the\n'
        '            connection before finishing the request, otherwise None.\n'
        '        received: The paths of the text messages received before the\n'
        '            failure, in order (for example ``("response", "turn.start")``).\n'
        '    """\n'
        '\n'
        '    def __init__(\n'
        '        self,\n'
        '        message: str,\n'
        '        *,\n'
        '        close_code: Optional[int] = None,\n'
        '        received: tuple[str, ...] = (),\n'
        '    ) -> None:\n'
        '        super().__init__(message)\n'
        '        self.close_code = close_code\n'
        '        self.received = received\n'
        '\n'
        '\n'
        'class ConnectionClosedBeforeAudio(NoAudioReceived):\n'
        '    """Raised when the server closes the connection before sending any audio.\n'
        '\n'
        '    This is usually a temporary problem on the service side (an overloaded\n'
        "    voice) or rate limiting or blocking of the client's IP address, not a\n"
        '    problem with the request. Communicate retries it automatically."""\n'
        '\n'
        '\n'
        'class IncompleteAudio(EdgeTTSException):\n'
        '    """Raised when the server closes the connection after some audio was\n'
        '    sent but before the request was finished, so the audio is truncated.\n'
        '\n'
        '    Attributes:\n'
        '        close_code: The WebSocket close code, if any.\n'
        '        received: The paths of the text messages received before the\n'
        '            connection was closed, in order.\n'
        '    """\n'
        '\n'
        '    def __init__(\n'
        '        self,\n'
        '        message: str,\n'
        '        *,\n'
        '        close_code: Optional[int] = None,\n'
        '        received: tuple[str, ...] = (),\n'
        '    ) -> None:\n'
        '        super().__init__(message)\n'
        '        self.close_code = close_code\n'
        '        self.received = received\n'
        '\n'
        '\n'
        'class WebSocketError(EdgeTTSException):\n'
        '    """Raised when a WebSocket error occurs."""\n'
        '\n'
        '\n'
        'class SkewAdjustmentError(EdgeTTSException):\n'
        '    """Raised when an error occurs while adjusting the clock skew."""\n'
    ),
    '_bulgarian_tts_vendor.network': (
        '"""Networking helpers shared by the TTS and voice list clients."""\n'
        '\n'
        'import ssl\n'
        'from typing import Any\n'
        '\n'
        'import aiohttp\n'
        'import certifi\n'
        '\n'
        'SSL_CTX = ssl.create_default_context(cafile=certifi.where())\n'
        '\n'
        '\n'
        'def ws_receive_timeout(receive_timeout: int) -> dict[str, Any]:\n'
        '    """Keyword arguments that apply receive_timeout to WebSocket reads.\n'
        '\n'
        "    Since aiohttp 3.10, ws_connect() replaces the session's sock_read timeout\n"
        '    with its own receive timeout (None by default) once the connection is\n'
        '    upgraded, so without this a silent server makes the stream hang forever.\n'
        '    """\n'
        '    if hasattr(aiohttp, "ClientWSTimeout"):  # aiohttp >= 3.11\n'
        '        return {\n'
        '            "timeout": aiohttp.ClientWSTimeout(\n'
        '                ws_receive=receive_timeout,\n'
        "                ws_close=10.0,  # aiohttp's default\n"
        '            )\n'
        '        }\n'
        '    return {"receive_timeout": receive_timeout}\n'
    ),
    '_bulgarian_tts_vendor.progress': (
        '"""Terminal progress bar for the command line interface.\n'
        '\n'
        'This module knows nothing about TTS. It is fed the source text up front, then\n'
        'told which parts of it have been spoken, how far the audio timeline those parts\n'
        'describe reaches, and how many audio bytes have actually arrived.\n'
        '\n'
        'Progress is measured in audio, not in text. The service sends its boundary\n'
        'metadata far ahead of the audio it describes -- in a measured run the text\n'
        'cursor reached 67% after 0.6 seconds while only 7 of the eventual 382 seconds\n'
        'of audio had arrived -- so the text cursor is useless as a progress bar on its\n'
        'own. What it is good for is a ratio: the audio timeline covered by the metadata\n'
        'received so far, divided by the fraction of the text that metadata covers,\n'
        'extrapolates to the total length of the audio. In that same run the estimate\n'
        'settled within 1% of the true total after 0.6 seconds of a 3.9 second job.\n'
        '"""\n'
        '\n'
        'import shutil\n'
        'import sys\n'
        'import time\n'
        'from typing import Callable, Optional, TextIO\n'
        '\n'
        'from .constants import MP3_BITRATE_BPS, TICKS_PER_SECOND\n'
        '\n'
        'FULL_BLOCK = "█"\n'
        '# Index i holds the glyph filling i/8 of a cell; index 0 is blank.\n'
        'PARTIAL_BLOCKS = " ▏▎▍▌▋▊▉"\n'
        '\n'
        '# Keep a usable bar even in a very narrow terminal.\n'
        'MIN_BAR_WIDTH = 3\n'
        'DEFAULT_WIDTH = 80\n'
        '\n'
        '\n'
        'def format_time(seconds: float) -> str:\n'
        '    """\n'
        '    Formats a duration as MM:SS, or H:MM:SS once it reaches an hour.\n'
        '\n'
        '    Args:\n'
        '        seconds (float): The duration in seconds. Truncated, not rounded, so\n'
        '                         the displayed time never runs ahead of the real one.\n'
        '\n'
        '    Returns:\n'
        '        str: The formatted duration.\n'
        '    """\n'
        '    minutes, secs = divmod(int(seconds), 60)\n'
        '    hours, minutes = divmod(minutes, 60)\n'
        '    if hours:\n'
        '        return f"{hours:d}:{minutes:02d}:{secs:02d}"\n'
        '    return f"{minutes:02d}:{secs:02d}"\n'
        '\n'
        '\n'
        'def format_bytes(num_bytes: int) -> str:\n'
        '    """\n'
        '    Formats a byte count as a short human readable string.\n'
        '\n'
        '    Args:\n'
        '        num_bytes (int): The number of bytes.\n'
        '\n'
        '    Returns:\n'
        '        str: The byte count in KB below one megabyte, otherwise in MB.\n'
        '    """\n'
        '    if num_bytes < 1024 * 1024:\n'
        '        return f"{num_bytes // 1024}KB"\n'
        '    return f"{num_bytes / 1024 / 1024:.1f}MB"\n'
        '\n'
        '\n'
        'def render_bar(fraction: float, width: int) -> str:\n'
        '    """\n'
        '    Renders the bar body for the given fill fraction.\n'
        '\n'
        '    Args:\n'
        '        fraction (float): The fill fraction, between 0 and 1.\n'
        '        width (int): The width of the bar in characters.\n'
        '\n'
        '    Returns:\n'
        '        str: The bar body, always exactly `width` characters long.\n'
        '    """\n'
        '    filled = fraction * width\n'
        '    whole = int(filled)\n'
        '    if whole >= width:\n'
        '        return FULL_BLOCK * width\n'
        '    partial = PARTIAL_BLOCKS[min(len(PARTIAL_BLOCKS) - 1, int((filled - whole) * 8))]\n'
        '    return FULL_BLOCK * whole + partial + " " * (width - whole - 1)\n'
        '\n'
        '\n'
        'class ProgressBar:\n'
        '    """\n'
        '    A single line, in place progress bar for a TTS run.\n'
        '\n'
        '    Fed by `advance`, `set_audio_timeline` and `add_audio_bytes`; drawn by\n'
        '    `render`; ended by `finish` on success or `close` on failure.\n'
        '    """\n'
        '\n'
        '    # pylint: disable=too-many-arguments,too-many-instance-attributes\n'
        '    def __init__(\n'
        '        self,\n'
        '        text: str,\n'
        '        stream: Optional[TextIO] = None,\n'
        '        width: Optional[int] = None,\n'
        '        min_interval: float = 0.1,\n'
        '        time_fn: Callable[[], float] = time.monotonic,\n'
        '    ) -> None:\n'
        '        self._text = text\n'
        '        self._stream: TextIO = stream if stream is not None else sys.stderr\n'
        '        if width is None:\n'
        '            width = shutil.get_terminal_size((DEFAULT_WIDTH, 24)).columns - 1\n'
        '        self._width = width\n'
        '        self._min_interval = min_interval\n'
        '        self._time_fn = time_fn\n'
        '\n'
        '        self._cursor = 0\n'
        '        self._audio_bytes = 0\n'
        '        self._timeline_ticks = 0\n'
        '        self._start = time_fn()\n'
        '        self._last_render: Optional[float] = None\n'
        '        self._fraction = 0.0\n'
        '        self._complete = False\n'
        '        self._finished = False\n'
        '\n'
        '    @property\n'
        '    def text_fraction(self) -> float:\n'
        '        """The fraction of the source text spoken so far, between 0 and 1."""\n'
        '        if not self._text:\n'
        '            return 0.0\n'
        '        return min(1.0, self._cursor / len(self._text))\n'
        '\n'
        '    @property\n'
        '    def fraction(self) -> float:\n'
        '        """\n'
        '        The fraction of the audio received so far, between 0 and 1.\n'
        '\n'
        '        Zero until the first boundary event arrives, since until then there is\n'
        '        nothing to estimate the total length from. Never decreases: when the\n'
        '        remaining text turns out to speak for longer than extrapolated, the bar\n'
        '        holds rather than rewinding.\n'
        '        """\n'
        '        if self._complete:\n'
        '            return 1.0\n'
        '        estimated_total = self._estimated_total_seconds()\n'
        '        if estimated_total > 0:\n'
        '            self._fraction = max(\n'
        '                self._fraction, min(1.0, self._received_seconds() / estimated_total)\n'
        '            )\n'
        '        return self._fraction\n'
        '\n'
        '    def _received_seconds(self) -> float:\n'
        '        """Seconds of audio received, by exact CBR byte arithmetic."""\n'
        '        return self._audio_bytes * 8 / MP3_BITRATE_BPS\n'
        '\n'
        '    def _estimated_total_seconds(self) -> float:\n'
        '        """\n'
        '        Estimated length of the complete audio, or 0 if not yet knowable.\n'
        '\n'
        '        The metadata received so far describes the audio up to\n'
        '        `_timeline_ticks` and covers `text_fraction` of the text, so the whole\n'
        '        text extrapolates to `timeline / text_fraction`. Once the metadata\n'
        '        covers all of the text this stops being an extrapolation and becomes\n'
        '        the exact total.\n'
        '        """\n'
        '        text_fraction = self.text_fraction\n'
        '        if text_fraction <= 0 or self._timeline_ticks <= 0:\n'
        '            return 0.0\n'
        '        return self._timeline_ticks / TICKS_PER_SECOND / text_fraction\n'
        '\n'
        '    def advance(self, spoken_text: str) -> None:\n'
        '        """\n'
        '        Moves the cursor past the given piece of spoken text.\n'
        '\n'
        '        The piece is searched for from the current cursor onwards, so repeated\n'
        '        words advance to their next occurrence and the cursor never moves\n'
        '        backwards. Text that cannot be found is ignored.\n'
        '\n'
        '        Args:\n'
        '            spoken_text (str): The text from a boundary event.\n'
        '\n'
        '        Returns:\n'
        '            None\n'
        '        """\n'
        '        if not spoken_text:\n'
        '            return\n'
        '        found = self._text.find(spoken_text, self._cursor)\n'
        '        if found >= 0:\n'
        '            self._cursor = found + len(spoken_text)\n'
        '\n'
        '    def set_audio_timeline(self, ticks: int) -> None:\n'
        '        """\n'
        '        Records how far into the audio the metadata received so far reaches.\n'
        '\n'
        '        Args:\n'
        '            ticks (int): The end of the latest boundary event on the audio\n'
        '                         timeline, in 100-nanosecond ticks; that is, its\n'
        '                         offset plus its duration.\n'
        '\n'
        '        Returns:\n'
        '            None\n'
        '        """\n'
        '        self._timeline_ticks = max(self._timeline_ticks, ticks)\n'
        '\n'
        '    def add_audio_bytes(self, num_bytes: int) -> None:\n'
        '        """\n'
        '        Adds to the count of audio bytes received.\n'
        '\n'
        '        Args:\n'
        '            num_bytes (int): The number of bytes in the latest audio chunk.\n'
        '\n'
        '        Returns:\n'
        '            None\n'
        '        """\n'
        '        self._audio_bytes += num_bytes\n'
        '\n'
        '    def render(self) -> None:\n'
        '        """\n'
        '        Redraws the bar in place, at most once per `min_interval` seconds.\n'
        '\n'
        '        Returns:\n'
        '            None\n'
        '        """\n'
        '        now = self._time_fn()\n'
        '        if (\n'
        '            self._last_render is not None\n'
        '            and now - self._last_render < self._min_interval\n'
        '        ):\n'
        '            return\n'
        '        self._last_render = now\n'
        '        self._write(self._line())\n'
        '\n'
        '    def finish(self) -> None:\n'
        '        """\n'
        '        Fills the bar to 100%, ends the line and stops further drawing.\n'
        '\n'
        '        The estimated total is never exactly right, so a completed run is\n'
        '        declared complete rather than left a percent short.\n'
        '\n'
        '        Returns:\n'
        '            None\n'
        '        """\n'
        '        if self._finished:\n'
        '            return\n'
        '        self._finished = True\n'
        '        self._complete = True\n'
        '        self._write(self._line(), end="\\n")\n'
        '\n'
        '    def close(self) -> None:\n'
        '        """\n'
        '        Ends the line without claiming the run completed.\n'
        '\n'
        '        Used when the run is abandoned, so a failed run is not left showing a\n'
        '        bar filled in to 100%.\n'
        '\n'
        '        Returns:\n'
        '            None\n'
        '        """\n'
        '        if self._finished:\n'
        '            return\n'
        '        self._finished = True\n'
        '        if self._last_render is not None:\n'
        '            self._stream.write("\\n")\n'
        '            self._stream.flush()\n'
        '\n'
        '    def _line(self) -> str:\n'
        '        fraction = self.fraction\n'
        '        elapsed = self._time_fn() - self._start\n'
        '        eta = format_time(elapsed / fraction - elapsed) if fraction > 0 else "--:--"\n'
        '        prefix = f"{int(fraction * 100):3d}%|"\n'
        '        suffix = f"| {format_bytes(self._audio_bytes)}  {format_time(elapsed)}<{eta}"\n'
        '        bar_width = max(MIN_BAR_WIDTH, self._width - len(prefix) - len(suffix))\n'
        '        return prefix + render_bar(fraction, bar_width) + suffix\n'
        '\n'
        '    def _write(self, line: str, end: str = "") -> None:\n'
        '        self._stream.write("\\r" + line.ljust(self._width) + end)\n'
        '        self._stream.flush()\n'
    ),
    '_bulgarian_tts_vendor.protocol': (
        '"""Building and parsing the messages exchanged with the TTS WebSocket service."""\n'
        '\n'
        'import time\n'
        'import uuid\n'
        'from typing import Union\n'
        '\n'
        'from .config import TTSConfig\n'
        '\n'
        '\n'
        'def get_headers_and_data(\n'
        '    data: bytes, header_length: int\n'
        ') -> tuple[dict[bytes, bytes], bytes]:\n'
        '    """\n'
        '    Returns the headers and data from the given data.\n'
        '\n'
        '    Args:\n'
        '        data (bytes): The data to be parsed.\n'
        '        header_length (int): The length of the header.\n'
        '\n'
        '    Returns:\n'
        '        tuple: The headers and data to be used in the request.\n'
        '    """\n'
        '    if not isinstance(data, bytes):\n'
        '        raise TypeError("data must be bytes")\n'
        '\n'
        '    headers = {}\n'
        '    for line in data[:header_length].split(b"\\r\\n"):\n'
        '        key, value = line.split(b":", 1)\n'
        '        headers[key] = value\n'
        '\n'
        '    return headers, data[header_length + 2 :]\n'
        '\n'
        '\n'
        'def connect_id() -> str:\n'
        '    """\n'
        '    Returns a UUID without dashes.\n'
        '\n'
        '    Returns:\n'
        '        str: A UUID without dashes.\n'
        '    """\n'
        '    return uuid.uuid4().hex\n'
        '\n'
        '\n'
        'def mkssml(tc: TTSConfig, escaped_text: Union[str, bytes]) -> str:\n'
        '    """\n'
        '    Creates a SSML string from the given parameters.\n'
        '\n'
        '    Args:\n'
        '        tc (TTSConfig): The TTS configuration.\n'
        '        escaped_text (str or bytes): The escaped text. If bytes, it must be UTF-8 encoded.\n'
        '\n'
        '    Returns:\n'
        '        str: The SSML string.\n'
        '    """\n'
        '    if isinstance(escaped_text, bytes):\n'
        '        escaped_text = escaped_text.decode("utf-8")\n'
        '\n'
        '    return (\n'
        '        "<speak version=\'1.0\' xmlns=\'http://www.w3.org/2001/10/synthesis\' xml:lang=\'en-US\'>"\n'
        '        f"<voice name=\'{tc.voice}\'>"\n'
        '        f"<prosody pitch=\'{tc.pitch}\' rate=\'{tc.rate}\' volume=\'{tc.volume}\'>"\n'
        '        f"{escaped_text}"\n'
        '        "</prosody>"\n'
        '        "</voice>"\n'
        '        "</speak>"\n'
        '    )\n'
        '\n'
        '\n'
        'def date_to_string() -> str:\n'
        '    """\n'
        '    Return Javascript-style date string.\n'
        '\n'
        '    Returns:\n'
        '        str: Javascript-style date string.\n'
        '    """\n'
        "    # %Z is not what we want, but it's the only way to get the timezone\n"
        "    # without having to use a library. We'll just use UTC and hope for the best.\n"
        '    # For example, right now %Z would return EEST when we need it to return\n'
        '    # Eastern European Summer Time.\n'
        '    return time.strftime(\n'
        '        "%a %b %d %Y %H:%M:%S GMT+0000 (Coordinated Universal Time)", time.gmtime()\n'
        '    )\n'
        '\n'
        '\n'
        'def ssml_headers_plus_data(request_id: str, timestamp: str, ssml: str) -> str:\n'
        '    """\n'
        '    Returns the headers and data to be used in the request.\n'
        '\n'
        '    Returns:\n'
        '        str: The headers and data to be used in the request.\n'
        '    """\n'
        '\n'
        '    return (\n'
        '        f"X-RequestId:{request_id}\\r\\n"\n'
        '        "Content-Type:application/ssml+xml\\r\\n"\n'
        '        f"X-Timestamp:{timestamp}Z\\r\\n"  # This is not a mistake, Microsoft Edge bug.\n'
        '        "Path:ssml\\r\\n\\r\\n"\n'
        '        f"{ssml}"\n'
        '    )\n'
    ),
    '_bulgarian_tts_vendor.srt': (
        '"""Minimal SRT subtitle writer.\n'
        '\n'
        'Derived from https://github.com/cdown/srt, trimmed down to the composing\n'
        'functionality edge-tts needs (see https://github.com/rany2/edge-tts/issues/383).\n'
        '\n'
        'Copyright (c) 2014-2023 Christopher Down\n'
        'Copyright (c) 2025- rany <rany@riseup.net>\n'
        '\n'
        'This file is licensed under the MIT License (MIT).\n'
        'See the LICENSE file for details.\n'
        '"""\n'
        '\n'
        'import re\n'
        'from collections.abc import Iterable\n'
        'from dataclasses import dataclass, replace\n'
        'from datetime import timedelta\n'
        '\n'
        '_BLANK_LINES = re.compile(r"\\n\\n+")\n'
        '\n'
        '\n'
        '@dataclass(frozen=True)\n'
        'class Subtitle:\n'
        '    """A single subtitle cue."""\n'
        '\n'
        '    index: int\n'
        '    start: timedelta\n'
        '    end: timedelta\n'
        '    content: str\n'
        '\n'
        '    def to_srt(self) -> str:\n'
        '        """Format this cue as an SRT block."""\n'
        '        return (\n'
        '            f"{self.index}\\n"\n'
        '            f"{format_timestamp(self.start)} --> {format_timestamp(self.end)}\\n"\n'
        '            f"{clean_content(self.content)}\\n\\n"\n'
        '        )\n'
        '\n'
        '\n'
        'def format_timestamp(delta: timedelta) -> str:\n'
        '    """Format a timedelta as an SRT timestamp (HH:MM:SS,mmm)."""\n'
        '    total_ms = delta // timedelta(milliseconds=1)\n'
        '    secs, msecs = divmod(total_ms, 1000)\n'
        '    mins, secs = divmod(secs, 60)\n'
        '    hrs, mins = divmod(mins, 60)\n'
        '    return f"{hrs:02}:{mins:02}:{secs:02},{msecs:03}"\n'
        '\n'
        '\n'
        'def clean_content(content: str) -> str:\n'
        '    """Strip leading/trailing blank lines and collapse blank lines inside,\n'
        '    since a blank line ends an SRT block."""\n'
        '    return _BLANK_LINES.sub("\\n", content.strip("\\n"))\n'
        '\n'
        '\n'
        'def _is_useful(sub: Subtitle) -> bool:\n'
        '    return bool(sub.content.strip()) and timedelta(0) <= sub.start < sub.end\n'
        '\n'
        '\n'
        'def compose(subtitles: Iterable[Subtitle]) -> str:\n'
        '    """\n'
        '    Build an SRT document from subtitles.\n'
        '\n'
        '    Cues are sorted by start time, cues that are empty, start before zero or\n'
        '    have no duration are dropped, and the rest are renumbered from 1.\n'
        '    """\n'
        '    ordered = sorted(subtitles, key=lambda sub: (sub.start, sub.end, sub.index))\n'
        '    useful = (sub for sub in ordered if _is_useful(sub))\n'
        '    return "".join(\n'
        '        replace(sub, index=index).to_srt() for index, sub in enumerate(useful, 1)\n'
        '    )\n'
    ),
    '_bulgarian_tts_vendor.submaker': (
        '"""Generate subtitles from WordBoundary and SentenceBoundary events."""\n'
        '\n'
        'from datetime import timedelta\n'
        'from typing import Optional\n'
        '\n'
        'from .constants import TICKS_PER_SECOND\n'
        'from .srt import Subtitle, compose\n'
        'from .typing import TTSChunk\n'
        '\n'
        '\n'
        'def _ticks_to_timedelta(ticks: float) -> timedelta:\n'
        '    """Convert the service\'s 100-nanosecond ticks to a timedelta."""\n'
        '    return timedelta(microseconds=ticks * 1_000_000 / TICKS_PER_SECOND)\n'
        '\n'
        '\n'
        'class SubMaker:\n'
        '    """\n'
        '    SubMaker is used to generate subtitles from WordBoundary and SentenceBoundary messages.\n'
        '    """\n'
        '\n'
        '    def __init__(self) -> None:\n'
        '        self.cues: list[Subtitle] = []\n'
        '        self.type: Optional[str] = None\n'
        '\n'
        '    def feed(self, msg: TTSChunk) -> None:\n'
        '        """\n'
        '        Feed a WordBoundary or SentenceBoundary message to the SubMaker object.\n'
        '\n'
        '        Args:\n'
        '            msg (dict): The WordBoundary or SentenceBoundary message.\n'
        '\n'
        '        Returns:\n'
        '            None\n'
        '        """\n'
        '        if msg["type"] not in ("WordBoundary", "SentenceBoundary"):\n'
        '            raise ValueError(\n'
        '                "Invalid message type, expected \'WordBoundary\' or \'SentenceBoundary\'."\n'
        '            )\n'
        '\n'
        '        if self.type is None:\n'
        '            self.type = msg["type"]\n'
        '        elif self.type != msg["type"]:\n'
        '            raise ValueError(\n'
        '                f"Expected message type \'{self.type}\', but got \'{msg[\'type\']}\'."\n'
        '            )\n'
        '\n'
        '        self.cues.append(\n'
        '            Subtitle(\n'
        '                index=len(self.cues) + 1,\n'
        '                start=_ticks_to_timedelta(msg["offset"]),\n'
        '                end=_ticks_to_timedelta(msg["offset"] + msg["duration"]),\n'
        '                content=msg["text"],\n'
        '            )\n'
        '        )\n'
        '\n'
        '    def get_srt(self) -> str:\n'
        '        """\n'
        '        Get the SRT formatted subtitles from the SubMaker object.\n'
        '\n'
        '        Returns:\n'
        '            str: The SRT formatted subtitles.\n'
        '        """\n'
        '        return compose(self.cues)\n'
        '\n'
        '    def __str__(self) -> str:\n'
        '        return self.get_srt()\n'
    ),
    '_bulgarian_tts_vendor.text': (
        '"""Text preprocessing: cleaning input and splitting it into request-sized chunks."""\n'
        '\n'
        'from collections.abc import Generator\n'
        'from typing import Union\n'
        '\n'
        '\n'
        'def remove_incompatible_characters(string: Union[str, bytes]) -> str:\n'
        '    """\n'
        '    The service does not support a couple character ranges.\n'
        '    Most important being the vertical tab character which is\n'
        '    commonly present in OCR-ed PDFs. Not doing this will\n'
        '    result in an error from the service.\n'
        '\n'
        '    Args:\n'
        '        string (str or bytes): The string to be cleaned.\n'
        '\n'
        '    Returns:\n'
        '        str: The cleaned string.\n'
        '    """\n'
        '    if isinstance(string, bytes):\n'
        '        string = string.decode("utf-8")\n'
        '    if not isinstance(string, str):\n'
        '        raise TypeError("string must be str or bytes")\n'
        '\n'
        '    chars: list[str] = list(string)\n'
        '\n'
        '    for idx, char in enumerate(chars):\n'
        '        code: int = ord(char)\n'
        '        if (0 <= code <= 8) or (11 <= code <= 12) or (14 <= code <= 31):\n'
        '            chars[idx] = " "\n'
        '\n'
        '    return "".join(chars)\n'
        '\n'
        '\n'
        'def _find_last_newline_or_space_within_limit(text: bytes, limit: int) -> int:\n'
        '    """\n'
        '    Finds the index of the rightmost preferred split character (newline or space)\n'
        '    within the initial `limit` bytes of the text.\n'
        '\n'
        '    This helps find a natural word or sentence boundary for splitting, prioritizing\n'
        '    newlines over spaces.\n'
        '\n'
        '    Args:\n'
        '        text (bytes): The byte string to search within.\n'
        '        limit (int): The maximum index (exclusive) to search up to.\n'
        '\n'
        '    Returns:\n'
        '        int: The index of the last found newline or space within the limit,\n'
        '             or -1 if neither is found in that range.\n'
        '    """\n'
        '    # Prioritize finding a newline character\n'
        '    split_at = text.rfind(b"\\n", 0, limit)\n'
        '    # If no newline is found, search for a space\n'
        '    if split_at < 0:\n'
        '        split_at = text.rfind(b" ", 0, limit)\n'
        '    return split_at\n'
        '\n'
        '\n'
        'def _find_safe_utf8_split_point(text_segment: bytes) -> int:\n'
        '    """\n'
        '    Finds the rightmost possible byte index such that the\n'
        '    segment `text_segment[:index]` is a valid UTF-8 sequence.\n'
        '\n'
        '    This prevents splitting in the middle of a multi-byte UTF-8 character.\n'
        '\n'
        '    Args:\n'
        '        text_segment (bytes): The byte segment being considered for splitting.\n'
        '\n'
        '    Returns:\n'
        '        int: The index of the safe split point. Returns 0 if no valid split\n'
        '             point is found (e.g., if the first byte is part of a multi-byte\n'
        '             sequence longer than the limit allows).\n'
        '    """\n'
        '    split_at = len(text_segment)\n'
        '    while split_at > 0:\n'
        '        try:\n'
        '            text_segment[:split_at].decode("utf-8")\n'
        '            # Found the largest valid UTF-8 sequence\n'
        '            return split_at\n'
        '        except UnicodeDecodeError:\n'
        '            # The byte at split_at-1 is part of an incomplete multi-byte char, try earlier\n'
        '            split_at -= 1\n'
        '\n'
        '    return split_at\n'
        '\n'
        '\n'
        'def _adjust_split_point_for_xml_entity(text: bytes, split_at: int) -> int:\n'
        '    """\n'
        '    Adjusts a proposed split point backward to prevent splitting inside an XML entity.\n'
        '\n'
        '    For example, if `text` is `b"this &amp; that"` and `split_at` falls between\n'
        '    `&` and `;`, this function moves `split_at` to the index before `&`.\n'
        '\n'
        '    Args:\n'
        '        text (bytes): The text segment being considered.\n'
        '        split_at (int): The proposed split point index, determined by whitespace\n'
        '                        or UTF-8 safety.\n'
        '\n'
        '    Returns:\n'
        "        int: The adjusted split point index. It will be moved to the '&'\n"
        '             if an unterminated entity is detected right before the original `split_at`.\n'
        '             Otherwise, the original `split_at` is returned.\n'
        '    """\n'
        '    while split_at > 0 and b"&" in text[:split_at]:\n'
        '        ampersand_index = text.rindex(b"&", 0, split_at)\n'
        '        # Check if a semicolon exists between the ampersand and the split point\n'
        '        if text.find(b";", ampersand_index, split_at) != -1:\n'
        '            # Found a terminated entity (like &amp;), safe to break at original split_at\n'
        '            break\n'
        '\n'
        '        # Ampersand is not terminated before split_at, move split_at to it\n'
        '        split_at = ampersand_index\n'
        '\n'
        '    return split_at\n'
        '\n'
        '\n'
        'def split_text_by_byte_length(\n'
        '    text: Union[str, bytes], byte_length: int\n'
        ') -> Generator[bytes, None, None]:\n'
        '    """\n'
        '    Splits text into chunks, each not exceeding a maximum byte length.\n'
        '\n'
        '    This function prioritizes splitting at natural boundaries (newlines, spaces)\n'
        '    while ensuring that:\n'
        '    1. No chunk exceeds `byte_length` bytes.\n'
        '    2. Chunks do not end with an incomplete UTF-8 multi-byte character.\n'
        '    3. Chunks do not split XML entities (like `&amp;`) in the middle.\n'
        '\n'
        '    Args:\n'
        "        text (str or bytes): The input text. If str, it's encoded to UTF-8.\n"
        '        byte_length (int): The maximum allowed byte length for any yielded chunk.\n'
        '                           Must be positive.\n'
        '\n'
        '    Yields:\n'
        '        bytes: Text chunks (UTF-8 encoded, stripped of leading/trailing whitespace)\n'
        '               that conform to the byte length and integrity constraints.\n'
        '\n'
        '    Raises:\n'
        '        TypeError: If `text` is not str or bytes.\n'
        '        ValueError: If `byte_length` is not positive, or if a split point\n'
        '                    cannot be determined (e.g., due to extremely small byte_length\n'
        '                    relative to character/entity sizes).\n'
        '    """\n'
        '    if isinstance(text, str):\n'
        '        text = text.encode("utf-8")\n'
        '    if not isinstance(text, bytes):\n'
        '        raise TypeError("text must be str or bytes")\n'
        '\n'
        '    if byte_length <= 0:\n'
        '        raise ValueError("byte_length must be greater than 0")\n'
        '\n'
        '    while len(text) > byte_length:\n'
        '        # Find the initial split point based on whitespace or UTF-8 boundary\n'
        '        split_at = _find_last_newline_or_space_within_limit(text, byte_length)\n'
        '\n'
        '        if split_at < 0:\n'
        '            ## No newline or space found, so we need to find a safe UTF-8 split point\n'
        '            split_at = _find_safe_utf8_split_point(text[:byte_length])\n'
        '\n'
        "        # Adjust the split point to avoid cutting in the middle of an xml entity, such as '&amp;'\n"
        '        split_at = _adjust_split_point_for_xml_entity(text, split_at)\n'
        '\n'
        '        if split_at < 0 or (split_at == 0 and not text[:1].isspace()):\n'
        '            # This should not happen if byte_length is reasonable,\n'
        '            # but guards against edge cases. Skipping a byte here would\n'
        '            # silently drop part of a character or entity.\n'
        '            raise ValueError(\n'
        '                "Maximum byte length is too small or "\n'
        '                "invalid text structure near \'&\' or invalid UTF-8"\n'
        '            )\n'
        '\n'
        '        # Yield the chunk\n'
        '        chunk = text[:split_at].strip()\n'
        '        if chunk:\n'
        '            yield chunk\n'
        '\n'
        '        # Prepare for the next iteration\n'
        '        # If split_at is 0, the text starts with whitespace that strip() would\n'
        '        # remove anyway, so advance by 1 to avoid an infinite loop\n'
        '        text = text[split_at if split_at > 0 else 1 :]\n'
        '\n'
        '    # Yield the remaining part\n'
        '    remaining_chunk = text.strip()\n'
        '    if remaining_chunk:\n'
        '        yield remaining_chunk\n'
    ),
    '_bulgarian_tts_vendor.typing': (
        '"""Custom types for edge-tts."""\n'
        '\n'
        '# pylint: disable=too-few-public-methods\n'
        '\n'
        'from typing_extensions import Literal, NotRequired, TypedDict\n'
        '\n'
        '\n'
        'class TTSChunk(TypedDict):\n'
        '    """TTS chunk data."""\n'
        '\n'
        '    type: Literal["audio", "WordBoundary", "SentenceBoundary"]\n'
        '    data: NotRequired[bytes]  # only for audio\n'
        '    duration: NotRequired[float]  # only for WordBoundary and SentenceBoundary\n'
        '    offset: NotRequired[float]  # only for WordBoundary and SentenceBoundary\n'
        '    text: NotRequired[str]  # only for WordBoundary and SentenceBoundary\n'
        '\n'
        '\n'
        'class VoiceTag(TypedDict):\n'
        '    """VoiceTag data."""\n'
        '\n'
        '    ContentCategories: list[str]\n'
        '    VoicePersonalities: list[str]\n'
        '\n'
        '\n'
        'class Voice(TypedDict):\n'
        '    """Voice data."""\n'
        '\n'
        '    Name: str\n'
        '    ShortName: str\n'
        '    Gender: Literal["Female", "Male"]\n'
        '    Locale: str\n'
        '    SuggestedCodec: str\n'
        '    FriendlyName: str\n'
        '    Status: Literal["Deprecated", "GA", "Preview"]\n'
        '    VoiceTag: VoiceTag\n'
        '\n'
        '\n'
        'class VoicesManagerVoice(Voice):\n'
        '    """Voice data for VoicesManager."""\n'
        '\n'
        '    Language: str\n'
        '\n'
        '\n'
        'class VoicesManagerFind(TypedDict):\n'
        '    """Voice data for VoicesManager.find()."""\n'
        '\n'
        '    Name: NotRequired[str]\n'
        '    ShortName: NotRequired[str]\n'
        '    Gender: NotRequired[Literal["Female", "Male"]]\n'
        '    Locale: NotRequired[str]\n'
        '    Language: NotRequired[str]\n'
        '\n'
        '\n'
        'class CommunicateState(TypedDict):\n'
        '    """Communicate state data."""\n'
        '\n'
        '    partial_text: bytes\n'
        '    offset_compensation: float\n'
        '    last_duration_offset: float\n'
        '    stream_was_called: bool\n'
        '    chunk_audio_bytes: int  # bytes received in the current chunk\n'
        '    cumulative_audio_bytes: int  # bytes received across all completed chunks\n'
    ),
    '_bulgarian_tts_vendor.version': (
        '"""Version information for the edge_tts package."""\n'
        '\n'
        '__version__ = "7.4.2"\n'
        '__version_info__ = tuple(int(num) for num in __version__.split("."))\n'
    ),
    '_bulgarian_tts_vendor.voices': (
        '"""This module contains functions to list all available voices and a class to find the\n'
        'correct voice based on their attributes."""\n'
        '\n'
        'import json\n'
        'import ssl\n'
        'from typing import Any, Optional\n'
        '\n'
        'import aiohttp\n'
        'from typing_extensions import Self, Unpack\n'
        '\n'
        'from .constants import SEC_MS_GEC_VERSION, VOICE_HEADERS, VOICE_LIST\n'
        'from .drm import DRM\n'
        'from .network import SSL_CTX\n'
        'from .typing import Voice, VoicesManagerFind, VoicesManagerVoice\n'
        '\n'
        '\n'
        'async def __list_voices(\n'
        '    session: aiohttp.ClientSession, ssl_ctx: ssl.SSLContext, proxy: Optional[str]\n'
        ') -> list[Voice]:\n'
        '    """\n'
        '    Private function that makes the request to the voice list URL and parses the\n'
        '    JSON response. This function is used by list_voices() and makes it easier to\n'
        '    handle client response errors related to clock skew.\n'
        '\n'
        '    Args:\n'
        '        session (aiohttp.ClientSession): The aiohttp session to use for the request.\n'
        '        ssl_ctx (ssl.SSLContext): The SSL context to use for the request.\n'
        '        proxy (Optional[str]): The proxy to use for the request.\n'
        '\n'
        '    Returns:\n'
        '        List[Voice]: A list of voices and their attributes.\n'
        '    """\n'
        '    async with session.get(\n'
        '        f"{VOICE_LIST}&Sec-MS-GEC={DRM.generate_sec_ms_gec()}"\n'
        '        f"&Sec-MS-GEC-Version={SEC_MS_GEC_VERSION}",\n'
        '        headers=DRM.headers_with_muid(VOICE_HEADERS),\n'
        '        proxy=proxy,\n'
        '        ssl=ssl_ctx,\n'
        '        raise_for_status=True,\n'
        '    ) as url:\n'
        '        data: list[Any] = json.loads(await url.text())\n'
        '\n'
        '    for voice in data:\n'
        '        if "VoiceTag" not in voice:\n'
        '            voice["VoiceTag"] = {}\n'
        '\n'
        '        if "ContentCategories" not in voice["VoiceTag"]:\n'
        '            voice["VoiceTag"]["ContentCategories"] = []\n'
        '\n'
        '        if "VoicePersonalities" not in voice["VoiceTag"]:\n'
        '            voice["VoiceTag"]["VoicePersonalities"] = []\n'
        '\n'
        '    return data\n'
        '\n'
        '\n'
        'async def list_voices(\n'
        '    *, connector: Optional[aiohttp.BaseConnector] = None, proxy: Optional[str] = None\n'
        ') -> list[Voice]:\n'
        '    """\n'
        '    List all available voices and their attributes.\n'
        '\n'
        '    This pulls data from the URL used by Microsoft Edge to return a list of\n'
        '    all available voices.\n'
        '\n'
        '    Args:\n'
        '        connector (Optional[aiohttp.BaseConnector]): The connector to use for the request.\n'
        '            It is left open afterwards and the caller is responsible for closing it.\n'
        '        proxy (Optional[str]): The proxy to use for the request.\n'
        '\n'
        '    Returns:\n'
        '        List[Voice]: A list of voices and their attributes.\n'
        '    """\n'
        '    async with aiohttp.ClientSession(\n'
        '        connector=connector, connector_owner=connector is None, trust_env=True\n'
        '    ) as session:\n'
        '        try:\n'
        '            data = await __list_voices(session, SSL_CTX, proxy)\n'
        '        except aiohttp.ClientResponseError as e:\n'
        '            if e.status != 403:\n'
        '                raise\n'
        '\n'
        '            DRM.handle_client_response_error(e)\n'
        '            data = await __list_voices(session, SSL_CTX, proxy)\n'
        '    return data\n'
        '\n'
        '\n'
        'class VoicesManager:\n'
        '    """\n'
        '    A class to find the correct voice based on their attributes.\n'
        '    """\n'
        '\n'
        '    def __init__(self) -> None:\n'
        '        self.voices: list[VoicesManagerVoice] = []\n'
        '        self.called_create: bool = False\n'
        '\n'
        '    @classmethod\n'
        '    async def create(cls, custom_voices: Optional[list[Voice]] = None) -> Self:\n'
        '        """\n'
        '        Creates a VoicesManager object and populates it with all available voices.\n'
        '        """\n'
        '        self = cls()\n'
        '        voices = await list_voices() if custom_voices is None else custom_voices\n'
        '        self.voices = [\n'
        '            {**voice, "Language": voice["Locale"].split("-")[0]} for voice in voices\n'
        '        ]\n'
        '        self.called_create = True\n'
        '        return self\n'
        '\n'
        '    def find(self, **kwargs: Unpack[VoicesManagerFind]) -> list[VoicesManagerVoice]:\n'
        '        """\n'
        '        Finds all matching voices based on the provided attributes.\n'
        '        """\n'
        '        if not self.called_create:\n'
        '            raise RuntimeError(\n'
        '                "VoicesManager.find() called before VoicesManager.create()"\n'
        '            )\n'
        '\n'
        '        matching_voices = [\n'
        '            voice for voice in self.voices if kwargs.items() <= voice.items()\n'
        '        ]\n'
        '        return matching_voices\n'
    ),
}

class _EmbeddedLibraryFinder(_import_abc.MetaPathFinder, _import_abc.Loader):
    """Expose the bundled source modules without installing a package."""
    def find_spec(self, fullname, path=None, target=None):
        if fullname not in _EMBEDDED_SOURCES:
            return None
        return _import_util.spec_from_loader(
            fullname, self, is_package=(fullname == "_bulgarian_tts_vendor")
        )

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        source = _EMBEDDED_SOURCES[module.__name__]
        code = compile(source, "<embedded " + module.__name__ + ">", "exec")
        exec(code, module.__dict__)


_sys.meta_path.insert(0, _EmbeddedLibraryFinder())

if __name__ == "__main__" and _sys.argv[1:] == ["--vendor-info"]:
    from _bulgarian_tts_vendor import __version__ as _vendor_version
    from _bulgarian_tts_vendor import Communicate as _vendor_communicate
    print("Embedded TTS version:", _vendor_version)
    print("Client module:", _vendor_communicate.__module__)
    print("No separately installed edge-tts package required.")
    raise SystemExit(0)

# ===== Original BulgarianTTS application (only two integration lines changed) =====
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import asyncio
from _bulgarian_tts_vendor import Communicate
import threading
import tempfile
import ctypes
import os
import re
import io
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
    status.set("Connecting to Microsoft Neural TTS...")

    def worker():
        try:
            async def synthesize():
                parts = split_text(content)
                total = len(parts)

                async def fetch(part):
                    speech = Communicate(
                        part, selected_voice,
                        rate=selected_rate, pitch=selected_pitch,
                        volume=selected_volume
                    )
                    audio = io.BytesIO()
                    async for chunk in speech.stream():
                        if chunk["type"] == "audio":
                            audio.write(chunk["data"])
                    if not audio.tell():
                        raise RuntimeError("No audio received.")
                    return audio.getvalue()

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
