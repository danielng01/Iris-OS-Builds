import asyncio, argparse, ctypes, hashlib, io, json, os, re, secrets, shutil, ssl, struct, sys, tempfile, threading, time, uuid
from collections import deque; from datetime import datetime as dt, timezone as tz, timedelta; from email.utils import parsedate_to_datetime
from functools import lru_cache; from xml.sax.saxutils import escape, unescape; import aiohttp, certifi; from contextlib import nullcontext
from io import TextIOWrapper; __version__ = '7.4.2'; __version_info__ = tuple((int(num) for num in __version__.split('.')))
BASE_URL = 'speech.platform.bing.com/consumer/speech/synthesize/readaloud'; TRUSTED_CLIENT_TOKEN = '6A5AA1D4EAFF4E9FB37E23D68491D6F4'
WSS_URL = f'wss://{BASE_URL}/edge/v1?TrustedClientToken={TRUSTED_CLIENT_TOKEN}'
VOICE_LIST = f'https://{BASE_URL}/voices/list?trustedclienttoken={TRUSTED_CLIENT_TOKEN}'; DEFAULT_VOICE = 'en-US-EmmaMultilingualNeural'
CHROMIUM_FULL_VERSION = '143.0.3650.75'; CHROMIUM_MAJOR_VERSION = CHROMIUM_FULL_VERSION.split('.', maxsplit=1)[0]
SEC_MS_GEC_VERSION = f'2-{CHROMIUM_FULL_VERSION}'
BASE_HEADERS = {'User-Agent': f'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{CHROMIUM_MAJOR_VERSION}.0.0.0 Safari/537.36 Edg/{CHROMIUM_MAJOR_VERSION}.0.0.0', 'Accept-Encoding': 'gzip, deflate, br, zstd', 'Accept-Language': 'en-US,en;q=0.9'}
WSS_HEADERS = {'Pragma': 'no-cache', 'Cache-Control': 'no-cache', 'Origin': 'chrome-extension://jdiccldimpdaibmpdkjnbmckianbfold', 'Sec-WebSocket-Version': '13'}
WSS_HEADERS.update(BASE_HEADERS)
VOICE_HEADERS = {'Authority': 'speech.platform.bing.com', 'Sec-CH-UA': f'" Not;A Brand";v="99", "Microsoft Edge";v="{CHROMIUM_MAJOR_VERSION}", "Chromium";v="{CHROMIUM_MAJOR_VERSION}"', 'Sec-CH-UA-Mobile': '?0', 'Accept': '*/*', 'Sec-Fetch-Site': 'none', 'Sec-Fetch-Mode': 'cors', 'Sec-Fetch-Dest': 'empty'}
VOICE_HEADERS.update(BASE_HEADERS); TICKS_PER_SECOND = 10000000; MP3_BITRATE_BPS = 48000
TROUBLESHOOTING_URL = 'https://github.com/rany2/edge-tts/blob/master/TROUBLESHOOTING.md'; SSL_CTX = ssl.create_default_context(cafile=certifi.where())
def ws_receive_timeout(receive_timeout):
    if hasattr(aiohttp, 'ClientWSTimeout'): return {'timeout': aiohttp.ClientWSTimeout(ws_receive=receive_timeout, ws_close=10.0)}
    return {'receive_timeout': receive_timeout}
def get_headers_and_data(data, header_length):
    if not isinstance(data, bytes): raise TypeError('data must be bytes')
    headers = {}
    for line in data[:header_length].split(b'\r\n'): key, value = line.split(b':', 1); headers[key] = value
    return (headers, data[header_length + 2:])
def connect_id(): return uuid.uuid4().hex
def mkssml(tc, escaped_text):
    if isinstance(escaped_text, bytes): escaped_text = escaped_text.decode('utf-8')
    return f"<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' xml:lang='en-US'><voice name='{tc['voice']}'><prosody pitch='{tc['pitch']}' rate='{tc['rate']}' volume='{tc['volume']}'>{escaped_text}</prosody></voice></speak>"
def date_to_string(): return time.strftime('%a %b %d %Y %H:%M:%S GMT+0000 (Coordinated Universal Time)', time.gmtime())
def ssml_headers_plus_data(request_id, timestamp, ssml): return f'X-RequestId:{request_id}\r\nContent-Type:application/ssml+xml\r\nX-Timestamp:{timestamp}Z\r\nPath:ssml\r\n\r\n{ssml}'
def remove_incompatible_characters(string):
    if isinstance(string, bytes): string = string.decode('utf-8')
    if not isinstance(string, str): raise TypeError('string must be str or bytes')
    chars = list(string)
    for idx, char in enumerate(chars):
        code = ord(char)
        if 0 <= code <= 8 or 11 <= code <= 12 or 14 <= code <= 31: chars[idx] = ' '
    return ''.join(chars)
def _find_last_newline_or_space_within_limit(text, limit):
    split_at = text.rfind(b'\n', 0, limit)
    if split_at < 0: split_at = text.rfind(b' ', 0, limit)
    return split_at
def _find_safe_utf8_split_point(text_segment):
    split_at = len(text_segment)
    while split_at > 0:
        try: text_segment[:split_at].decode('utf-8'); return split_at
        except UnicodeDecodeError: split_at -= 1
    return split_at
def _adjust_split_point_for_xml_entity(text, split_at):
    while split_at > 0 and b'&' in text[:split_at]:
        ampersand_index = text.rindex(b'&', 0, split_at)
        if text.find(b';', ampersand_index, split_at) != -1: break
        split_at = ampersand_index
    return split_at
def split_text_by_byte_length(text, byte_length):
    if isinstance(text, str): text = text.encode('utf-8')
    if not isinstance(text, bytes): raise TypeError('text must be str or bytes')
    if byte_length <= 0: raise ValueError('byte_length must be greater than 0')
    while len(text) > byte_length:
        split_at = _find_last_newline_or_space_within_limit(text, byte_length)
        if split_at < 0: split_at = _find_safe_utf8_split_point(text[:byte_length])
        split_at = _adjust_split_point_for_xml_entity(text, split_at)
        if split_at < 0 or (split_at == 0 and (not text[:1].isspace())): raise ValueError("Maximum byte length is too small or invalid text structure near '&' or invalid UTF-8")
        chunk = text[:split_at].strip()
        if chunk: yield chunk
        text = text[split_at if split_at > 0 else 1:]
    remaining_chunk = text.strip()
    if remaining_chunk: yield remaining_chunk
WIN_EPOCH = 11644473600; S_TO_NS = 1000000000.0
_SHA256_INITIAL = (1779033703, 3144134277, 1013904242, 2773480762, 1359893119, 2600822924, 528734635, 1541459225)
_SHA256_STATE = (4255104674, 2435071207, 3192492180, 3442351626, 1811967817, 79508907, 4272990180, 66059218)
_SHA256_SCHEDULE = (3945054110, 358115615, 2696978146, 217723578, 2787307148, 3520959633, 3235718560, 4192668342, 4039316851, 1884868174, 1904797190, 15051571, 3529027680, 1920361828)
_SHA256_ROUND_CONSTANTS = (1116352408, 1899447441, 3049323471, 3921009573, 961987163, 1508970993, 2453635748, 2870763221, 3624381080, 310598401, 607225278, 1426881987, 1925078388, 2162078206, 2614888103, 3248222580, 3835390401, 4022224774, 264347078, 604807628, 770255983, 1249150122, 1555081692, 1996064986, 2554220882, 2821834349, 2952996808, 3210313671, 3336571891, 3584528711, 113926993, 338241895, 666307205, 773529912, 1294757372, 1396182291, 1695183700, 1986661051, 2177026350, 2456956037, 2730485921, 2820302411, 3259730800, 3345764771, 3516065817, 3600352804, 4094571909, 275423344, 430227734, 506948616, 659060556, 883997877, 958139571, 1322822218, 1537002063, 1747873779, 1955562222, 2024104815, 2227730452, 2361852424, 2428436474, 2756734187, 3204031479, 3329325298)
_SHA256_ADJUSTMENT = 3386640039; _SHA256_BLOCK_CONSTANTS = (*_SHA256_ROUND_CONSTANTS[:14], _SHA256_ADJUSTMENT, *_SHA256_ROUND_CONSTANTS[15:])
_SHA256_SIGMA0_ADJUSTMENT = 94112640; _SHA256_SIGMA1_ADJUSTMENT = 758464
_CS64_COEFFICIENTS = ((3895366065, 3005677776), (1155409094, 2296378653), (1005282748, 693190712), (3365689651, 3005795295), (2367603217, 3557143765), (827258325, 652566332), (3911487921, 1618477510), (4037392853, 2192753147), (101076211, 4199654362), (3665427040, 545047652), (3201434976, 1010595059), (2314848760, 3536931681), (905590982, 3137643201), (3410617286, 3311559015))
_CS64_FACTOR = 2190031155; _CS64_ADJUSTMENT0 = 4076407578; _CS64_ADJUSTMENT1 = 186253312; _U32_MASK = 4294967295
def _rol16(value): value &= _U32_MASK; return (value << 16 | value >> 16) & _U32_MASK
def _words_le4_even(data):
    padded = data + b'\x00' * (-len(data) % 4)
    if not padded: return []
    words = list(struct.unpack(f'<{len(padded) // 4}I', padded))
    if len(words) % 2: words.append(0)
    return words
def _sigma0(value): return (value >> 7 ^ value << 25 ^ value >> 18 ^ value << 14 ^ value >> 3) & _U32_MASK
def _sigma1(value): return (value >> 17 ^ value << 15 ^ value >> 19 ^ value << 13 ^ value >> 10) & _U32_MASK
def _sha256_rounds(state, words, first_round=0):
    a, b, c, d, e, f, g, h = state; mask = _U32_MASK; constants = _SHA256_BLOCK_CONSTANTS if first_round == 14 else _SHA256_ROUND_CONSTANTS
    aligned = min(64, (first_round + 7) // 8 * 8)
    for index in range(first_round, aligned):
        rot_e = e * 4294967297; rot_a = a * 4294967297
        t1 = h + (rot_e >> 6 ^ rot_e >> 11 ^ rot_e >> 25) + (g ^ e & (f ^ g)) + constants[index] + words[index]
        t2 = (rot_a >> 2 ^ rot_a >> 13 ^ rot_a >> 22) + (a & b | c & (a | b))
        a, b, c, d, e, f, g, h = (t1 + t2 & mask, a, b, c, d + t1 & mask, e, f, g)
    for index in range(aligned, 64, 8):
        rot_e = e * 4294967297; rot_a = a * 4294967297
        t1 = h + (rot_e >> 6 ^ rot_e >> 11 ^ rot_e >> 25) + (g ^ e & (f ^ g)) + constants[index] + words[index]; d = d + t1 & mask
        h = t1 + (rot_a >> 2 ^ rot_a >> 13 ^ rot_a >> 22) + (a & b | c & (a | b)) & mask; rot_e = d * 4294967297; rot_a = h * 4294967297
        t1 = g + (rot_e >> 6 ^ rot_e >> 11 ^ rot_e >> 25) + (f ^ d & (e ^ f)) + constants[index + 1] + words[index + 1]; c = c + t1 & mask
        g = t1 + (rot_a >> 2 ^ rot_a >> 13 ^ rot_a >> 22) + (h & a | b & (h | a)) & mask; rot_e = c * 4294967297; rot_a = g * 4294967297
        t1 = f + (rot_e >> 6 ^ rot_e >> 11 ^ rot_e >> 25) + (e ^ c & (d ^ e)) + constants[index + 2] + words[index + 2]; b = b + t1 & mask
        f = t1 + (rot_a >> 2 ^ rot_a >> 13 ^ rot_a >> 22) + (g & h | a & (g | h)) & mask; rot_e = b * 4294967297; rot_a = f * 4294967297
        t1 = e + (rot_e >> 6 ^ rot_e >> 11 ^ rot_e >> 25) + (d ^ b & (c ^ d)) + constants[index + 3] + words[index + 3]; a = a + t1 & mask
        e = t1 + (rot_a >> 2 ^ rot_a >> 13 ^ rot_a >> 22) + (f & g | h & (f | g)) & mask; rot_e = a * 4294967297; rot_a = e * 4294967297
        t1 = d + (rot_e >> 6 ^ rot_e >> 11 ^ rot_e >> 25) + (c ^ a & (b ^ c)) + constants[index + 4] + words[index + 4]; h = h + t1 & mask
        d = t1 + (rot_a >> 2 ^ rot_a >> 13 ^ rot_a >> 22) + (e & f | g & (e | f)) & mask; rot_e = h * 4294967297; rot_a = d * 4294967297
        t1 = c + (rot_e >> 6 ^ rot_e >> 11 ^ rot_e >> 25) + (b ^ h & (a ^ b)) + constants[index + 5] + words[index + 5]; g = g + t1 & mask
        c = t1 + (rot_a >> 2 ^ rot_a >> 13 ^ rot_a >> 22) + (d & e | f & (d | e)) & mask; rot_e = g * 4294967297; rot_a = c * 4294967297
        t1 = b + (rot_e >> 6 ^ rot_e >> 11 ^ rot_e >> 25) + (a ^ g & (h ^ a)) + constants[index + 6] + words[index + 6]; f = f + t1 & mask
        b = t1 + (rot_a >> 2 ^ rot_a >> 13 ^ rot_a >> 22) + (c & d | e & (c | d)) & mask; rot_e = f * 4294967297; rot_a = b * 4294967297
        t1 = a + (rot_e >> 6 ^ rot_e >> 11 ^ rot_e >> 25) + (h ^ f & (g ^ h)) + constants[index + 7] + words[index + 7]; e = e + t1 & mask
        a = t1 + (rot_a >> 2 ^ rot_a >> 13 ^ rot_a >> 22) + (b & c | d & (b | c)) & mask
    return (a, b, c, d, e, f, g, h)
def _expand_sha256_schedule(words, first_word=16):
    mask = _U32_MASK
    for index in range(first_word, 64):
        x, y = (words[index - 2], words[index - 15]); sigma1 = x >> 17 ^ x << 15 ^ x >> 19 ^ x << 13 ^ x >> 10
        sigma0 = y >> 7 ^ y << 25 ^ y >> 18 ^ y << 14 ^ y >> 3; words.append(sigma1 + words[index - 7] + sigma0 + words[index - 16] & mask)
@lru_cache(maxsize=1)
def _sha256_init(data):
    mask = _U32_MASK; words = [0] * 14 + [int.from_bytes(data[:3], 'big')]; words.append(int.from_bytes(data[3:7], 'big'))
    for index in range(16, 30):
        value = _SHA256_SCHEDULE[index - 16]
        if index - 2 >= 14: value += _sigma1(words[index - 2]) ^ _SHA256_SIGMA1_ADJUSTMENT if index == 16 else _sigma1(words[index - 2])
        if index - 7 >= 14: value += words[index - 7]
        if index - 15 >= 14: value += _sigma0(words[index - 15]) ^ _SHA256_SIGMA0_ADJUSTMENT if index == 29 else _sigma0(words[index - 15])
        words.append(value & mask)
    words.append(_sigma1(words[28]) + words[23] + _sigma0(words[15]) + words[14] + _SHA256_ADJUSTMENT - _SHA256_ROUND_CONSTANTS[14] & mask)
    _expand_sha256_schedule(words, 31); working = _sha256_rounds(_SHA256_STATE, words, 14)
    return tuple((x + y & mask for x, y in zip(_SHA256_INITIAL, working)))
def _sha256_digest(data):
    if len(data) < 7: raise ValueError('Token salt must contain at least seven bytes')
    mask = _U32_MASK; length = 57 + len(data); padded = data[7:] + b'\x80' + b'\x00' * ((55 - length) % 64); padded += struct.pack('>Q', length * 8)
    state = _sha256_init(data[:7])
    for offset in range(0, len(padded), 64):
        words = list(struct.unpack('>16I', padded[offset:offset + 64])); _expand_sha256_schedule(words); working = _sha256_rounds(state, words)
        state = tuple((x + y & mask for x, y in zip(state, working)))
    return struct.pack('>8I', *state)
def _cs64_digest(data, digest):
    mask = _U32_MASK; key_a, key_b = struct.unpack_from('<II', digest); key_a |= 1; key_b |= 1
    factors = (key_a * _CS64_FACTOR & mask, key_b * _CS64_FACTOR & mask)
    terms = [coefficient * factors[index % 2] & mask for index, (coefficient, _) in enumerate(_CS64_COEFFICIENTS)]
    offsets = [offset for _, offset in _CS64_COEFFICIENTS]
    for index, word in enumerate(_words_le4_even(b'\x00' + data)):
        term = word * (key_a if index % 2 == 0 else key_b); offset = _rol16(word) * (4010109435 if index % 2 == 0 else 3273069531)
        if index == 0: term += _CS64_ADJUSTMENT0 * factors[0]; offset += _CS64_ADJUSTMENT1
        terms.append(term & mask); offsets.append(offset & mask)
    swap_acc = swap_last = state = acc = 0
    for index in range(0, len(terms), 2):
        x, y = (terms[index], terms[index + 1]); t = _rol16(offsets[index] + x & mask); q = t * 1995771700 & mask
        swap_acc += _rol16(q) * 3287280279 + q & mask; t = _rol16(offsets[index + 1] + y & mask); q = t * 411160124 & mask
        swap_last = _rol16(q) * 901586633 + q & mask; swap_acc = swap_acc + swap_last & mask; state = state * key_a + x & mask
        state = _rol16(state) * 3482890513 & mask; state = _rol16(state) * 2265471903 & mask; state = _rol16(state) * 315537773 & mask
        state = _rol16(state) * 629022083 & mask; acc += state; t = state * key_b + y & mask; t = _rol16(t) * 2725517045 & mask
        t = _rol16(t) * 3548616447 & mask; state = _rol16(_rol16(t) * 2090019721 & mask) * 3215236969 & mask; acc = acc + state & mask
    return (swap_last ^ state, swap_acc ^ acc)
@lru_cache(maxsize=1)
def _token_hash(data): digest = _sha256_digest(data); cs64 = struct.pack('<II', *_cs64_digest(data, digest)).hex().upper(); return (cs64, digest.hex().upper())
def generate_sec_ms_gec_v2(unix_timestamp=None):
    if unix_timestamp is None: ticks = get_unix_timestamp()
    else: ticks = float(unix_timestamp)
    ticks += WIN_EPOCH; ticks -= ticks % 300; ticks *= S_TO_NS / 100; str_to_hash = f'{ticks:.0f}{TRUSTED_CLIENT_TOKEN}'.encode('ascii')
    cs64, sha256 = _token_hash(str_to_hash); return f'{cs64}-{sha256}'
clock_skew_seconds = 0.0
def adj_clock_skew_seconds(skew_seconds): global clock_skew_seconds; clock_skew_seconds += skew_seconds
def get_unix_timestamp(): return dt.now(tz.utc).timestamp() + clock_skew_seconds
def parse_rfc2616_date(date):
    try:
        parsed = parsedate_to_datetime(date)
        if parsed.tzinfo is None: parsed = parsed.replace(tzinfo=tz.utc)
        return parsed.timestamp()
    except (TypeError, ValueError, OverflowError): return None
def handle_client_response_error(e):
    if e.headers is None: raise RuntimeError('No server date in headers.') from e
    server_date = e.headers.get('Date', None)
    if server_date is None or not isinstance(server_date, str): raise RuntimeError('No server date in headers.') from e
    server_date_parsed = parse_rfc2616_date(server_date)
    if server_date_parsed is None or not isinstance(server_date_parsed, float): raise RuntimeError(f'Failed to parse server date: {server_date}') from e
    client_date = get_unix_timestamp(); adj_clock_skew_seconds(server_date_parsed - client_date)
def generate_sec_ms_gec(): return generate_sec_ms_gec_v2()
def generate_muid(): return secrets.token_hex(16).upper()
def headers_with_muid(headers):
    combined_headers = headers.copy(); assert 'Cookie' not in combined_headers; combined_headers['Cookie'] = f'muid={generate_muid()};'
    return combined_headers
def tts_config(voice, rate, volume, pitch, boundary):
    match = re.fullmatch('([a-z]{2,})-([A-Z]{2,})-(.+Neural)', voice)
    if match:
        lang, region, name = match.groups()
        if '-' in name: extra, name = name.split('-', 1); region += '-' + extra
        voice = f'Microsoft Server Speech Text to Speech Voice ({lang}-{region}, {name})'
    for value, pattern in [(voice, 'Microsoft Server Speech Text to Speech Voice \\(.+,.+\\)'), (rate, '[+-]\\d+%'), (volume, '[+-]\\d+%'), (pitch, '[+-]\\d+Hz')]:
        if not re.fullmatch(pattern, value): raise ValueError(f'Invalid TTS parameter: {value}')
    if boundary not in ('WordBoundary', 'SentenceBoundary'): raise ValueError('Invalid boundary')
    return dict(voice=voice, rate=rate, volume=volume, pitch=pitch, boundary=boundary)
def check_response(received, *, turn_ended, audio_was_received, close_code):
    if not turn_ended:
        details = f'close code {close_code}, received: {received}'
        if audio_was_received: raise RuntimeError(f'The service returned truncated audio ({details})')
        raise ConnectionAbortedError(f'The service closed before sending audio ({details})')
    if not audio_was_received: raise RuntimeError(f'No audio received: {received}')
def tts_create(text, voice=DEFAULT_VOICE, *, rate='+0%', volume='+0%', pitch='+0Hz', boundary='SentenceBoundary', connector=None, proxy=None, connect_timeout=10, receive_timeout=60, max_retries=2, retry_delay=1.0):
    s = {}; s['tts_config'] = tts_config(voice, rate, volume, pitch, boundary)
    if not isinstance(text, str): raise TypeError('text must be str')
    s['texts'] = split_text_by_byte_length(escape(remove_incompatible_characters(text)), 4096)
    if proxy is not None and (not isinstance(proxy, str)): raise TypeError('proxy must be str')
    s['proxy'] = proxy
    if not isinstance(connect_timeout, int): raise TypeError('connect_timeout must be int')
    if not isinstance(receive_timeout, int): raise TypeError('receive_timeout must be int')
    s['session_timeout'] = aiohttp.ClientTimeout(total=None, connect=None, sock_connect=connect_timeout, sock_read=receive_timeout)
    s['receive_timeout'] = receive_timeout
    if connector is not None and (not isinstance(connector, aiohttp.BaseConnector)): raise TypeError('connector must be aiohttp.BaseConnector')
    s['connector'] = connector
    if not isinstance(max_retries, int) or isinstance(max_retries, bool) or max_retries < 0: raise TypeError('max_retries must be a non-negative int')
    if not isinstance(retry_delay, (int, float)) or isinstance(retry_delay, bool) or retry_delay < 0: raise TypeError('retry_delay must be a non-negative number')
    s['max_retries'] = max_retries; s['retry_delay'] = float(retry_delay)
    s['state'] = {'partial_text': b'', 'offset_compensation': 0, 'last_duration_offset': 0, 'stream_was_called': False, 'chunk_audio_bytes': 0, 'cumulative_audio_bytes': 0}
    return s
def tts_parse_metadata(s, data):
    for meta_obj in json.loads(data)['Metadata']:
        meta_type = meta_obj['Type']
        if meta_type in ('WordBoundary', 'SentenceBoundary'):
            current_offset = meta_obj['Data']['Offset'] + s['state']['offset_compensation']; current_duration = meta_obj['Data']['Duration']
            return {'type': meta_type, 'offset': current_offset, 'duration': current_duration, 'text': unescape(meta_obj['Data']['text']['Text'])}
        if meta_type in ('SessionEnd',): continue
        raise RuntimeError(f'Unknown metadata type: {meta_type}')
    raise RuntimeError('No WordBoundary metadata found')
def tts_compensate_offset(s):
    s['state']['cumulative_audio_bytes'] += s['state']['chunk_audio_bytes']
    s['state']['offset_compensation'] = s['state']['cumulative_audio_bytes'] * 8 * TICKS_PER_SECOND // MP3_BITRATE_BPS
    s['state']['chunk_audio_bytes'] = 0
async def tts_turn(s):
    async def send_command_request():
        word_boundary = s['tts_config']['boundary'] == 'WordBoundary'; wd = 'true' if word_boundary else 'false'
        sq = 'true' if not word_boundary else 'false'
        await websocket.send_str(f'X-Timestamp:{date_to_string()}\r\nContent-Type:application/json; charset=utf-8\r\nPath:speech.config\r\n\r\n{{"context":{{"synthesis":{{"audio":{{"metadataoptions":{{"sentenceBoundaryEnabled":"{sq}","wordBoundaryEnabled":"{wd}"}},"outputFormat":"audio-24khz-48kbitrate-mono-mp3"}}}}}}}}\r\n')
    async def send_ssml_request(): await websocket.send_str(ssml_headers_plus_data(connect_id(), date_to_string(), mkssml(s['tts_config'], s['state']['partial_text'])))
    audio_was_received = False; turn_ended = False; received_paths = []
    async with aiohttp.ClientSession(connector=s['connector'], connector_owner=s['connector'] is None, trust_env=True, timeout=s['session_timeout']) as session, session.ws_connect(f'{WSS_URL}&ConnectionId={connect_id()}&Sec-MS-GEC={generate_sec_ms_gec()}&Sec-MS-GEC-Version={SEC_MS_GEC_VERSION}', compress=15, proxy=s['proxy'], headers=headers_with_muid(WSS_HEADERS), ssl=SSL_CTX, **ws_receive_timeout(s['receive_timeout'])) as websocket:
        await send_command_request(); await send_ssml_request()
        async for received in websocket:
            if received.type == aiohttp.WSMsgType.TEXT:
                encoded_data = received.data.encode('utf-8'); parameters, data = get_headers_and_data(encoded_data, encoded_data.find(b'\r\n\r\n'))
                path = parameters.get(b'Path', None)
                if path is not None: received_paths.append(path.decode('utf-8', 'replace'))
                if path == b'audio.metadata':
                    parsed_metadata = tts_parse_metadata(s, data); yield parsed_metadata
                    s['state']['last_duration_offset'] = parsed_metadata['offset'] + parsed_metadata['duration']
                elif path == b'turn.end': tts_compensate_offset(s); turn_ended = True; break
                elif path not in (b'response', b'turn.start'): raise RuntimeError('Unknown path received')
            elif received.type == aiohttp.WSMsgType.BINARY:
                if len(received.data) < 2: raise RuntimeError('We received a binary message, but it is missing the header length.')
                header_length = int.from_bytes(received.data[:2], 'big')
                if header_length > len(received.data): raise RuntimeError('The header length is greater than the length of the data.')
                parameters, data = get_headers_and_data(received.data, header_length)
                if parameters.get(b'Path') != b'audio': raise RuntimeError('Received binary message, but the path is not audio.')
                content_type = parameters.get(b'Content-Type', None)
                if content_type not in (b'audio/mpeg', None): raise RuntimeError('Received binary message, but with an unexpected Content-Type.')
                if content_type is None:
                    if len(data) == 0: continue
                    raise RuntimeError('Received binary message with no Content-Type, but with data.')
                if len(data) == 0: raise RuntimeError('Received binary message, but it is missing the audio data.')
                audio_was_received = True; s['state']['chunk_audio_bytes'] += len(data); yield {'type': 'audio', 'data': data}
            elif received.type == aiohttp.WSMsgType.ERROR: raise RuntimeError(received.data if received.data else 'Unknown error')
        check_response(tuple(received_paths), turn_ended=turn_ended, audio_was_received=audio_was_received, close_code=websocket.close_code)
async def tts_stream(s):
    if s['state']['stream_was_called']: raise RuntimeError('stream can only be called once.')
    s['state']['stream_was_called'] = True
    for s['state']['partial_text'] in s['texts']:
        drm_retried = False; retries = 0
        while True:
            s['state']['chunk_audio_bytes'] = 0; yielded = False
            try:
                async for message in tts_turn(s): yielded = True; yield message
                break
            except aiohttp.ClientResponseError as e:
                if e.status != 403 or drm_retried: raise
                handle_client_response_error(e); drm_retried = True
            except ConnectionAbortedError:
                if yielded or retries >= s['max_retries']: raise
                await asyncio.sleep(s['retry_delay'] * 2 ** retries); retries += 1
async def tts_save(s, audio_fname, metadata_fname=None):
    metadata = open(metadata_fname, 'w', encoding='utf-8') if metadata_fname is not None else nullcontext()
    with metadata, open(audio_fname, 'wb') as audio:
        async for message in tts_stream(s):
            if message['type'] == 'audio': audio.write(message['data'])
            elif isinstance(metadata, TextIOWrapper) and message['type'] in ('WordBoundary', 'SentenceBoundary'): json.dump(message, metadata); metadata.write('\n')
_BLANK_LINES = re.compile('\\n\\n+')
def format_timestamp(delta):
    total_ms = delta // timedelta(milliseconds=1); secs, msecs = divmod(total_ms, 1000); mins, secs = divmod(secs, 60); hrs, mins = divmod(mins, 60)
    return f'{hrs:02}:{mins:02}:{secs:02},{msecs:03}'
def clean_content(content): return _BLANK_LINES.sub('\n', content.strip('\n'))
def _ticks_to_timedelta(ticks): return timedelta(microseconds=ticks * 1000000 / TICKS_PER_SECOND)
def subtitles(cues):
    ordered = sorted(cues, key=lambda msg: (msg['offset'], msg['duration']))
    useful = (msg for msg in ordered if msg['text'].strip() and msg['offset'] >= 0 and (msg['duration'] > 0))
    return ''.join((f"{i}\n{format_timestamp(_ticks_to_timedelta(msg['offset']))} --> {format_timestamp(_ticks_to_timedelta(msg['offset'] + msg['duration']))}\n{clean_content(msg['text'])}\n\n" for i, msg in enumerate(useful, 1)))
async def __list_voices(session, ssl_ctx, proxy):
    async with session.get(f'{VOICE_LIST}&Sec-MS-GEC={generate_sec_ms_gec()}&Sec-MS-GEC-Version={SEC_MS_GEC_VERSION}', headers=headers_with_muid(VOICE_HEADERS), proxy=proxy, ssl=ssl_ctx, raise_for_status=True) as url: data = json.loads(await url.text())
    for voice in data:
        if 'VoiceTag' not in voice: voice['VoiceTag'] = {}
        if 'ContentCategories' not in voice['VoiceTag']: voice['VoiceTag']['ContentCategories'] = []
        if 'VoicePersonalities' not in voice['VoiceTag']: voice['VoiceTag']['VoicePersonalities'] = []
    return data
async def list_voices(*, connector=None, proxy=None):
    async with aiohttp.ClientSession(connector=connector, connector_owner=connector is None, trust_env=True) as session:
        try: data = await __list_voices(session, SSL_CTX, proxy)
        except aiohttp.ClientResponseError as e:
            if e.status != 403: raise
            handle_client_response_error(e); data = await __list_voices(session, SSL_CTX, proxy)
    return data
async def _print_voices(*, proxy):
    from tabulate import tabulate; voices = await list_voices(proxy=proxy); voices = sorted(voices, key=lambda voice: voice['ShortName'])
    headers = ['Name', 'Gender', 'ContentCategories', 'VoicePersonalities']
    table = [[voice['ShortName'], voice['Gender'], ', '.join(voice['VoiceTag']['ContentCategories']), ', '.join(voice['VoiceTag']['VoicePersonalities'])] for voice in voices]
    print(tabulate(table, headers))
def _should_show_progress(args):
    if args.no_progress: return False
    if args.write_subtitles == '-': return False
    return sys.stderr.isatty()
async def _run_tts(args):
    if sys.stdin.isatty() and sys.stdout.isatty() and (not args.write_media): print('Audio will be written to the terminal. Press Enter to continue or Ctrl+C to cancel.', file=sys.stderr); input()
    s = tts_create(args.text, args.voice, rate=args.rate, volume=args.volume, pitch=args.pitch, proxy=args.proxy); cues, received, cursor = ([], 0, 0)
    show = _should_show_progress(args); audio = open(args.write_media, 'wb') if args.write_media not in (None, '-') else sys.stdout.buffer
    try:
        async for chunk in tts_stream(s):
            if chunk['type'] == 'audio': audio.write(chunk['data']); received += len(chunk['data'])
            else:
                cues.append(chunk); index = args.text.find(chunk['text'], cursor)
                if index >= 0: cursor = index + len(chunk['text'])
            if show: print(f'\r{cursor * 100 // max(1, len(args.text)):3d}% | {received:,} bytes', end='', file=sys.stderr, flush=True)
        if show: print('\r100% | Complete', file=sys.stderr)
        if args.write_subtitles == '-': sys.stderr.write(subtitles(cues))
        elif args.write_subtitles:
            with open(args.write_subtitles, 'w', encoding='utf-8') as f: f.write(subtitles(cues))
    finally:
        if show: print(file=sys.stderr)
        if audio is not sys.stdout.buffer: audio.close()
async def amain():
    parser = argparse.ArgumentParser(description="Text-to-speech using Microsoft Edge's online TTS service.")
    group = parser.add_mutually_exclusive_group(required=True); group.add_argument('-t', '--text', help='what TTS will say')
    group.add_argument('-f', '--file', help='same as --text but read from file')
    parser.add_argument('-v', '--voice', help=f'voice for TTS. Default: {DEFAULT_VOICE}', default=DEFAULT_VOICE)
    group.add_argument('-l', '--list-voices', help='lists available voices and exits', action='store_true')
    parser.add_argument('--rate', help='set TTS rate. Default +0%%.', default='+0%')
    parser.add_argument('--volume', help='set TTS volume. Default +0%%.', default='+0%')
    parser.add_argument('--pitch', help='set TTS pitch. Default +0Hz.', default='+0Hz')
    parser.add_argument('--write-media', help='send media output to file instead of stdout')
    parser.add_argument('--write-subtitles', help='send subtitle output to provided file instead of stderr')
    parser.add_argument('--proxy', help='use a proxy for TTS and voice list.')
    parser.add_argument('--no-progress', help='do not show the progress bar on stderr', action='store_true')
    parser.add_argument('--version', action='version', version=f'edge-tts {__version__}'); args = parser.parse_args()
    if args.list_voices: await _print_voices(proxy=args.proxy); sys.exit(0)
    if args.file is not None:
        if args.file in ('-', '/dev/stdin'): args.text = sys.stdin.read()
        else:
            with open(args.file, encoding='utf-8') as file: args.text = file.read()
    if args.text is not None: await _run_tts(args)
def main(): asyncio.run(amain())
def split_text(content, target=100, minimum=50, maximum=150):
    words = list(re.finditer('\\S+', content)); parts = []; i = 0
    while i < len(words):
        remaining = len(words) - i
        if remaining <= target: end = len(words)
        else:
            upper = min(i + maximum, len(words))
            candidates = [j for j in range(i + minimum, upper + 1) if re.search('\\.[»”"’\\\')\\]]*$', words[j - 1].group())]
            if candidates: end = min(candidates, key=lambda j: (abs(j - i - target), j))
            else: end = upper
        parts.append(content[words[i].start():words[end - 1].end()]); i = end
    return parts
if __name__ == '__main__':
    if sys.argv[1:] == ['--vendor-info']:
        print('Embedded TTS version:', __version__); print('Client module:', __name__)
        print('Static Python definitions; no separate edge-tts package required.'); raise SystemExit(0)
    if len(sys.argv) > 1 and sys.argv[1] == '--tts-cli': del sys.argv[1]; main(); raise SystemExit(0)
    import tkinter as tk; from tkinter import ttk, filedialog, messagebox; import asyncio; import threading; import tempfile; import ctypes; import os
    import re; import io; import shutil; import hashlib; from collections import deque
    VOICES = {'Kalina (Female)': 'bg-BG-KalinaNeural', 'Borislav (Male)': 'bg-BG-BorislavNeural'}; root = tk.Tk(); root.title('Bulgarian Neural TTS')
    root.geometry('1000x750'); root.minsize(580, 420); voice = tk.StringVar(value='Kalina (Female)'); rate = tk.IntVar(value=0)
    pitch = tk.IntVar(value=0); volume = tk.IntVar(value=0); status = tk.StringVar(value='Ready'); busy = False; cache_path = None; cache_key = None
    play_queue = deque(); streaming = False; stream_done = False; temp_path = None; cancel_event = threading.Event()
    mci = ctypes.windll.winmm.mciSendStringW; mci.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_void_p]
    mci.restype = ctypes.c_uint
    def mci_command(command):
        result = mci(command, None, 0, None)
        if result: raise RuntimeError(f'MCI error: {result}')
    def remove_file(path):
        if path:
            try: os.remove(path)
            except OSError: pass
    def stop_audio(): global temp_path; mci('stop ttsaudio', None, 0, None); mci('close ttsaudio', None, 0, None); remove_file(temp_path); temp_path = None
    def clear_queue():
        while play_queue: remove_file(play_queue.popleft())
    def enqueue_audio(path):
        if cancel_event.is_set(): remove_file(path); return
        play_queue.append(path); pump_audio()
    def pump_audio():
        global temp_path, streaming
        if not streaming or cancel_event.is_set() or temp_path: return
        if play_queue:
            temp_path = play_queue.popleft()
            try: mci_command(f'open "{temp_path}" type mpegvideo alias ttsaudio'); mci_command('play ttsaudio')
            except Exception as e: stop_audio(); clear_queue(); cancel_event.set(); status.set('Playback error'); messagebox.showerror('Error', str(e))
        elif stream_done: streaming = False; set_busy(False); status.set('Playback finished')
    def finish_stream():
        global stream_done; stream_done = True
        if cancel_event.is_set(): set_busy(False); status.set('Cancelled')
        else: pump_audio()
    def stop():
        global streaming; streaming = False; clear_queue(); cancel_event.set(); stop_audio()
        if stream_done: set_busy(False)
        status.set('Stopping...' if busy else 'Ready')
    def open_text():
        path = filedialog.askopenfilename(filetypes=[('Text files', '*.txt'), ('All files', '*.*')])
        if path:
            try:
                with open(path, 'r', encoding='utf-8-sig') as f: text.delete('1.0', tk.END); text.insert('1.0', f.read())
                update_count()
            except Exception as e: messagebox.showerror('Error', str(e))
    def paste_text():
        try: text.insert(tk.INSERT, root.clipboard_get()); update_count()
        except tk.TclError: pass
    def clear_text(): text.delete('1.0', tk.END); update_count()
    def set_busy(value):
        global busy; busy = value; state = 'disabled' if value else 'normal'; play_button.config(state=state)
        save_button.config(state='normal' if not value or cache_path else 'disabled')
        if value: progress.configure(mode='determinate', value=0, maximum=100)
        else: progress.stop()
    def failed(error, path):
        global streaming; streaming = False; stop_audio(); clear_queue(); set_busy(False); remove_file(path)
        if cancel_event.is_set(): status.set('Cancelled')
        else: status.set('Error'); messagebox.showerror('Error', error)
    def remember_audio(path, key):
        global cache_path, cache_key; remove_file(cache_path); cache_path, cache_key = (path, key); save_button.config(state='normal')
        finish_stream()
    def generate(playback):
        global streaming, stream_done; content = text.get('1.0', 'end-1c').strip()
        if not content: messagebox.showwarning('Warning', 'Enter some text first.'); return
        key = hashlib.sha256(repr((content, VOICES[voice.get()], rate.get(), pitch.get(), volume.get())).encode('utf-8')).hexdigest()
        if not playback and cache_key == key and cache_path and os.path.isfile(cache_path):
            destination = filedialog.asksaveasfilename(defaultextension='.mp3', filetypes=[('MP3 Audio', '*.mp3')], initialfile='speech.mp3')
            if destination:
                try: shutil.copyfile(cache_path, destination); messagebox.showinfo('Success', f'Saved from cache:\\n{destination}')
                except OSError as e: messagebox.showerror('Error', str(e))
            return
        if busy: messagebox.showinfo('Please wait', 'Audio is still being generated.'); return
        stop_audio(); cancel_event.clear()
        if playback: fd, path = tempfile.mkstemp(suffix='.mp3'); os.close(fd); destination = path
        else:
            destination = filedialog.asksaveasfilename(defaultextension='.mp3', filetypes=[('MP3 Audio', '*.mp3')], initialfile='speech.mp3')
            if not destination: return
            fd, path = tempfile.mkstemp(suffix='.mp3', dir=os.path.dirname(destination)); os.close(fd)
        selected_voice = VOICES[voice.get()]; selected_rate = f'{rate.get():+d}%'; selected_pitch = f'{pitch.get():+d}Hz'
        selected_volume = f'{volume.get():+d}%'; streaming = playback; stream_done = False; set_busy(True)
        status.set('Connecting to Microsoft Neural TTS...')
        def worker():
            try:
                async def synthesize():
                    parts = split_text(content); total = len(parts)
                    async def fetch(part):
                        speech = tts_create(part, selected_voice, rate=selected_rate, pitch=selected_pitch, volume=selected_volume)
                        audio = io.BytesIO()
                        async for chunk in tts_stream(speech):
                            if chunk['type'] == 'audio': audio.write(chunk['data'])
                        if not audio.tell(): raise RuntimeError('No audio received.')
                        return audio.getvalue()
                    async def cancellable(part):
                        task = asyncio.create_task(fetch(part))
                        try:
                            while not task.done():
                                if cancel_event.is_set(): raise InterruptedError('Cancelled')
                                await asyncio.wait({task}, timeout=0.2)
                            return task.result()
                        finally:
                            if not task.done(): task.cancel(); await asyncio.gather(task, return_exceptions=True)
                    def report(done, message): root.after(0, progress.configure, {'value': done * 100 / total}); root.after(0, status.set, message)
                    with open(path, 'wb') as audio_file:
                        for index, part in enumerate(parts, 1):
                            for attempt in range(1, 4):
                                if cancel_event.is_set(): return
                                report(index - 1, f'Generating part {index}/{total} | Attempt {attempt}/3')
                                try: data = await asyncio.wait_for(cancellable(part), timeout=120); break
                                except Exception:
                                    if cancel_event.is_set(): return
                                    if attempt == 3: raise
                                    await asyncio.sleep(attempt)
                            audio_file.write(data)
                            if playback:
                                with tempfile.NamedTemporaryFile(suffix='.mp3', delete=False) as part_file: part_file.write(data); part_path = part_file.name
                                root.after(0, enqueue_audio, part_path)
                            report(index, f'Completed {index}/{total} ({index * 100 // total}%)')
                asyncio.run(synthesize())
                if cancel_event.is_set(): root.after(0, failed, 'Cancelled', path); return
                if os.path.getsize(path) == 0: raise RuntimeError('No audio received.')
                if not playback: os.replace(path, destination); root.after(0, saved, destination)
                else: root.after(0, remember_audio, path, key)
            except Exception as e: root.after(0, failed, str(e), path)
        threading.Thread(target=worker, daemon=True).start()
    def saved(path): set_busy(False); status.set('MP3 saved successfully'); messagebox.showinfo('Success', f'Saved:\n{path}')
    def update_count(event=None): content = text.get('1.0', 'end-1c'); counter.config(text=f'{len(content):,} characters | {len(content.split()):,} words')
    def text_modified(event=None):
        if text.edit_modified(): update_count(); text.edit_modified(False)
    def check_playback():
        if temp_path:
            buffer = ctypes.create_unicode_buffer(128); result = mci('status ttsaudio mode', buffer, len(buffer), None)
            if result == 0 and buffer.value == 'stopped':
                stop_audio()
                if not streaming: status.set('Playback finished')
        pump_audio(); root.after(100, check_playback)
    root.columnconfigure(0, weight=1); root.rowconfigure(3, weight=1); style = ttk.Style()
    style.configure('Action.TButton', font=('Segoe UI', 11, 'bold'), padding=10); actions = ttk.Frame(root, padding=10)
    actions.grid(row=0, column=0, sticky='ew')
    play_button = ttk.Button(actions, text='Read aloud', style='Action.TButton', command=lambda: generate(True))
    play_button.pack(side='left', padx=4); save_button = ttk.Button(actions, text='Save MP3', style='Action.TButton', command=lambda: generate(False))
    save_button.pack(side='left', padx=4); stop_button = ttk.Button(actions, text='Stop', style='Action.TButton', command=stop)
    stop_button.pack(side='left', padx=4); settings = ttk.LabelFrame(root, text='Voice settings', padding=10)
    settings.grid(row=1, column=0, sticky='ew', padx=10, pady=5); settings.columnconfigure(1, weight=1)
    ttk.Label(settings, text='Voice:').grid(row=0, column=0, sticky='w')
    voice_selector = ttk.Combobox(settings, textvariable=voice, values=list(VOICES.keys()), state='readonly', width=25)
    voice_selector.grid(row=0, column=1, sticky='w', padx=10)
    def add_slider(row, label, variable, minimum, maximum, unit):
        ttk.Label(settings, text=label).grid(row=row, column=0, sticky='w')
        slider = ttk.Scale(settings, from_=minimum, to=maximum, orient='horizontal', command=lambda value: variable.set(round(float(value))))
        slider.set(variable.get()); slider.grid(row=row, column=1, sticky='ew', padx=10, pady=3); value_label = ttk.Label(settings, width=9)
        value_label.grid(row=row, column=2, sticky='e')
        def refresh(*args): value_label.config(text=f'{variable.get():+d}{unit}')
        variable.trace_add('write', refresh); refresh()
    add_slider(1, 'Speed:', rate, -50, 100, '%'); add_slider(2, 'Pitch:', pitch, -50, 50, 'Hz'); add_slider(3, 'Volume:', volume, -50, 50, '%')
    toolbar = ttk.Frame(root, padding=10); toolbar.grid(row=2, column=0, sticky='ew')
    ttk.Button(toolbar, text='Open TXT', command=open_text).pack(side='left', padx=3)
    ttk.Button(toolbar, text='Paste', command=paste_text).pack(side='left', padx=3)
    ttk.Button(toolbar, text='Clear', command=clear_text).pack(side='left', padx=3); counter = ttk.Label(toolbar, text='0 characters')
    counter.pack(side='right'); editor = ttk.Frame(root); editor.grid(row=3, column=0, sticky='nsew', padx=10, pady=5)
    editor.columnconfigure(0, weight=1); editor.rowconfigure(0, weight=1); scrollbar = ttk.Scrollbar(editor)
    scrollbar.grid(row=0, column=1, sticky='ns')
    text = tk.Text(editor, wrap='word', font=('Segoe UI', 13), undo=True, padx=12, pady=12, yscrollcommand=scrollbar.set)
    text.grid(row=0, column=0, sticky='nsew'); scrollbar.config(command=text.yview); text.bind('<<Modified>>', text_modified)
    bottom = ttk.Frame(root, padding=10); bottom.grid(row=4, column=0, sticky='ew'); bottom.columnconfigure(0, weight=1)
    progress = ttk.Progressbar(bottom, mode='indeterminate'); progress.grid(row=0, column=0, sticky='ew', pady=(0, 5))
    ttk.Label(bottom, textvariable=status).grid(row=1, column=0, sticky='w')
    def keyboard_shortcuts(event):
        if event.keycode == 65: text.tag_add(tk.SEL, '1.0', 'end-1c'); text.mark_set(tk.INSERT, 'end-1c'); text.see(tk.INSERT); return 'break'
        action = {67: '<<Copy>>', 86: '<<Paste>>', 88: '<<Cut>>', 90: '<<Undo>>', 89: '<<Redo>>'}.get(event.keycode)
        if action: text.event_generate(action); return 'break'
    text.bind('<Control-KeyPress>', keyboard_shortcuts); text.focus_set(); root.bind('<Control-o>', lambda event: open_text())
    root.bind('<Control-s>', lambda event: generate(False)); root.bind('<Control-Return>', lambda event: generate(True))
    root.bind('<Escape>', lambda event: stop())
    def close_app():
        if busy: stop(); root.after(200, close_app); return
        stop_audio(); remove_file(cache_path); root.destroy()
    root.protocol('WM_DELETE_WINDOW', close_app)
    text.insert('1.0', 'Здравейте! Това е тест на българските онлайн гласове на Майкрософт. Можете да поставите произволно дълъг текст и да го прослушате или запазите като MP3 файл.')
    update_count(); check_playback(); root.mainloop()
