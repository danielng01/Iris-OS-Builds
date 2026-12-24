"""Local allowlisted tool executor for the Vrlin Model Lab.

This module starts a localhost-only HTTP server that:
  - serves standalone API status,
  - exposes an allowlisted tool API at /api/tools/execute,
  - stores execution history under history/,
  - serves generated artifacts under outputs/.

Python 3.9+.
"""

import ast
import codecs
import datetime as dt
import json
import math
import operator
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote, urlencode, urlsplit
from urllib.request import urlopen
from zoneinfo import ZoneInfo

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# Root directory of this project/module.
IS_FROZEN = getattr(sys, "frozen", False)
ROOT = Path(sys.executable if IS_FROZEN else __file__).resolve().parent

# Localhost-only port. Do not expose this server publicly without adding
# real authentication and stronger transport security.
PORT = 8768
ORIGIN = f"http://127.0.0.1:{PORT}"
ALLOWED_ORIGINS = {ORIGIN, "https://vrlin.co", "https://www.vrlin.co", "null"}


# Generated files are written here and served back through /outputs/.
OUTPUT = ROOT / "outputs"

# Execution history records are stored here as one JSON file per run.
HISTORY = ROOT / "history"

# MIME types for common generated artifacts.
# Unknown types are served as application/octet-stream and forced to download.
OUTPUT_MIME_TYPES = {
    ".glb": "model/gltf-binary",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".ogg": "audio/ogg",
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".pdf": "application/pdf",
}


# ---------------------------------------------------------------------------
# History storage
# ---------------------------------------------------------------------------

def new_id():
    """Return an id in the same format as job folders: YYYY_MM_DD_HH_MM-<uuid>."""
    return f"{dt.datetime.now().strftime('%Y_%m_%d_%H_%M')}-{uuid.uuid4().hex}"


def save_history(record):
    """Atomically write one history record as JSON.

    Writing to a temporary file first and then replacing the target avoids
    leaving partially written history files if the process is interrupted.
    """
    HISTORY.mkdir(exist_ok=True)
    target = HISTORY / (record["id"] + ".json")
    temp = target.with_suffix(".tmp")

    temp.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
    temp.replace(target)


# ---------------------------------------------------------------------------
# Tool schema helpers
# ---------------------------------------------------------------------------

def tool(name, description, properties):
    """Build an OpenAI-style function/tool schema entry."""
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": list(properties),
                "additionalProperties": False,
            },
        },
    }


# Only tools listed here are callable through /api/tools/execute.
TOOLS = [
    tool(
        "execute_python",
        "Execute Python code to generate files, images, audio, video, 3D models and documents. "
        "Save output files in the current working directory. Use print for text results. "
        "Installed libraries depend on local setup. Use GLB for 3D, PNG for images, "
        "WAV or MP3 for audio, MP4 for video. Each execution has a fresh working directory.",
        {"code": {"type": "string"}},
    ),
]


# ---------------------------------------------------------------------------
# Safe arithmetic helper
# ---------------------------------------------------------------------------
# NOTE: calculate() is currently not exposed as a tool, but it is kept here
# as a restricted numeric expression evaluator.

# Allowed binary arithmetic operations.
OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}


def checked(n):
    """Validate that a numeric value is finite and within a safe range."""
    if type(n) not in (int, float) or not math.isfinite(n) or abs(n) > 1e100:
        raise ValueError("Numeric result outside supported range")
    return n


def calculate(expression):
    """Evaluate a restricted numeric arithmetic expression.

    Only numbers, unary +/-, and basic arithmetic operators are allowed.
    """
    if not isinstance(expression, str) or not 1 <= len(expression) <= 256:
        raise ValueError("Expression must contain 1 to 256 characters")

    tree = ast.parse(expression.strip(), mode="eval")

    # Reject overly large expression trees to avoid abuse.
    if len(list(ast.walk(tree))) > 100:
        raise ValueError("Expression is too complex")

    def visit(node):
        # Numeric literal.
        if isinstance(node, ast.Constant):
            return checked(node.value)

        # Unary plus/minus.
        if isinstance(node, ast.UnaryOp) and type(node.op) in (ast.UAdd, ast.USub):
            sign = -1 if isinstance(node.op, ast.USub) else 1
            return checked(visit(node.operand) * sign)

        # Binary arithmetic.
        if isinstance(node, ast.BinOp) and type(node.op) in OPS:
            a = visit(node.left)
            b = visit(node.right)

            # Prevent huge exponentiation costs.
            if isinstance(node.op, ast.Pow) and abs(b) > 100:
                raise ValueError("Exponent too large")

            return checked(OPS[type(node.op)](a, b))

        raise ValueError("Only numeric arithmetic is allowed")

    return {
        "expression": expression,
        "result": visit(tree.body),
    }


# ---------------------------------------------------------------------------
# Miscellaneous helpers
# ---------------------------------------------------------------------------
# NOTE: The helpers below are currently not exposed as tools.

def get_local_time():
    """Return local, UTC, and Sofia time as ISO-8601 strings."""
    now = dt.datetime.now().astimezone()

    try:
        sofia = now.astimezone(ZoneInfo("Europe/Sofia")).isoformat()
    except Exception:
        sofia = None

    return {
        "local_time": now.isoformat(),
        "timezone": str(now.tzinfo),
        "utc_time": now.astimezone(dt.timezone.utc).isoformat(),
        "sofia_time": sofia,
    }


def get_json(url, params):
    """Fetch a JSON document from a URL with query parameters."""
    with urlopen(url + "?" + urlencode(params), timeout=12) as res:
        return json.loads(res.read(1_000_000))


def get_weather(city):
    """Get current weather for a city using the Open-Meteo API."""
    if not isinstance(city, str) or not 1 <= len(city.strip()) <= 100:
        raise ValueError("Invalid city")

    # Resolve city name to coordinates.
    geo = get_json(
        "https://geocoding-api.open-meteo.com/v1/search",
        {
            "name": city.strip(),
            "count": 1,
            "language": "en",
            "format": "json",
        },
    )

    if not geo.get("results"):
        raise ValueError("City not found")

    loc = geo["results"][0]

    # Fetch current weather for the resolved coordinates.
    weather = get_json(
        "https://api.open-meteo.com/v1/forecast",
        {
            "latitude": loc["latitude"],
            "longitude": loc["longitude"],
            "current": (
                "temperature_2m,relative_humidity_2m,apparent_temperature,"
                "precipitation,weather_code,wind_speed_10m"
            ),
            "timezone": "auto",
        },
    )

    return {
        "city": loc["name"],
        "country": loc.get("country"),
        "timezone": weather.get("timezone"),
        "current": weather["current"],
        "units": weather["current_units"],
        "source": "Open-Meteo",
    }


def create_box_glb(width, height, depth):
    """Create a simple GLB box mesh and save it under outputs/.

    The generated file is a minimal glTF binary asset containing one mesh:
    an axis-aligned box centered at the origin.
    """
    dims = [width, height, depth]

    if any(type(x) not in (int, float) or not 0.001 <= x <= 100 for x in dims):
        raise ValueError("Dimensions must be numbers between 0.001 and 100 meters")

    # Half-extents, so the box is centered at (0, 0, 0).
    x, y, z = [v / 2 for v in dims]

    # 8 box vertices.
    vertices = [
        (-x, -y, -z),
        (x, -y, -z),
        (x, y, -z),
        (-x, y, -z),
        (-x, -y, z),
        (x, -y, z),
        (x, y, z),
        (-x, y, z),
    ]

    # 12 triangles = 36 indices.
    indices = [
        0, 2, 1, 0, 3, 2,
        4, 5, 6, 4, 6, 7,
        0, 1, 5, 0, 5, 4,
        3, 7, 6, 3, 6, 2,
        0, 4, 7, 0, 7, 3,
        1, 2, 6, 1, 6, 5,
    ]

    # Binary buffer:
    #   - POSITION accessor: 8 vertices * 3 floats
    #   - indices accessor: 36 unsigned short values
    pos = struct.pack("<24f", *(v for xyz in vertices for v in xyz))
    ind = struct.pack("<36H", *indices)
    binary = pos + ind

    # glTF JSON document describing the buffer, buffer views, and accessors.
    doc = {
        "asset": {
            "version": "2.0",
            "generator": "Vrlin Tool Server",
        },
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0}],
        "meshes": [
            {
                "primitives": [
                    {
                        "attributes": {"POSITION": 0},
                        "indices": 1,
                    }
                ]
            }
        ],
        "buffers": [
            {"byteLength": len(binary)}
        ],
        "bufferViews": [
            {
                "buffer": 0,
                "byteOffset": 0,
                "byteLength": len(pos),
                "target": 34962,  # ARRAY_BUFFER
            },
            {
                "buffer": 0,
                "byteOffset": len(pos),
                "byteLength": len(ind),
                "target": 34963,  # ELEMENT_ARRAY_BUFFER
            },
        ],
        "accessors": [
            {
                "bufferView": 0,
                "componentType": 5126,  # FLOAT
                "count": 8,
                "type": "VEC3",
                "min": [-x, -y, -z],
                "max": [x, y, z],
            },
            {
                "bufferView": 1,
                "componentType": 5123,  # UNSIGNED_SHORT
                "count": 36,
                "type": "SCALAR",
                "min": [0],
                "max": [7],
            },
        ],
    }

    # GLB requires the JSON chunk to be space-padded to a multiple of 4 bytes.
    data = json.dumps(doc, separators=(",", ":")).encode()
    data += b" " * (-len(data) % 4)

    # GLB requires the binary chunk to be zero-padded to a multiple of 4 bytes.
    binary += b"\0" * (-len(binary) % 4)

    # Assemble the GLB file:
    #   12-byte GLB header
    #   JSON chunk header + JSON data
    #   BIN chunk header + binary data
    glb = (
        struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(data) + 8 + len(binary))
        + struct.pack("<I4s", len(data), b"JSON")
        + data
        + struct.pack("<I4s", len(binary), b"BIN\0")
        + binary
    )

    OUTPUT.mkdir(exist_ok=True)
    timestamp = dt.datetime.now().strftime("%Y_%m_%d_%H_%M")
    name = f"{timestamp}-box-{uuid.uuid4().hex}.glb"
    (OUTPUT / name).write_bytes(glb)

    return {
        "filename": name,
        "url": ORIGIN + "/outputs/" + name,
        "bytes": len(glb),
        "dimensions_m": dims,
    }


# ---------------------------------------------------------------------------
# Exposed tool implementations
# ---------------------------------------------------------------------------

def execute_python(code, emit=None):
    """Execute Python code in a fresh subdirectory under outputs/.

    The child process is allowed to write files into its working directory.
    stdout/stderr are captured, and generated files are listed in the result.

    IMPORTANT: This is not a sandbox. The code runs with the same OS user
    permissions as this server process.
    """
    if not isinstance(code, str) or not code.strip() or len(code) > 100000:
        raise ValueError("Invalid Python code")

    OUTPUT.mkdir(exist_ok=True)

    # Each execution gets its own job folder so runs do not overwrite each other.
    # Folder name format: YYYY_MM_DD_HH_MM-<uuid>
    timestamp = dt.datetime.now().strftime("%Y_%m_%d_%H_%M")
    job = f"{timestamp}-{uuid.uuid4().hex}"
    folder = OUTPUT / job
    folder.mkdir()

    timed_out = False

    # Write the user code to a temporary script outside the output folder.
    with tempfile.TemporaryDirectory() as tmp:
        script = Path(tmp) / "run.py"
        script.write_text(code, encoding="utf-8")

        # Use a non-interactive Matplotlib backend if matplotlib is installed.
        env = dict(os.environ, PYTHONIOENCODING="utf-8", MPLBACKEND="Agg")

        # Separate read/write handles let us poll subprocess output on Windows
        # and Linux without pipes blocking on large output or partial lines.
        stdout_path = Path(tmp) / "stdout.log"
        stderr_path = Path(tmp) / "stderr.log"
        with stdout_path.open("wb") as stdout, stderr_path.open("wb") as stderr:
            proc = subprocess.Popen(
                ([sys.executable, "--run-python", str(script)]
                 if IS_FROZEN else [sys.executable, "-u", str(script)]),
                cwd=folder, env=env, stdout=stdout, stderr=stderr,
            )
            with stdout_path.open("rb") as out_reader, stderr_path.open("rb") as err_reader:
                readers = {"stdout": out_reader, "stderr": err_reader}
                decoders = {key: codecs.getincrementaldecoder("utf-8")(errors="replace") for key in readers}
                chunks = {key: [] for key in readers}
                remaining = {key: 24000 for key in readers}

                def drain(final=False):
                    for key, reader in readers.items():
                        data = reader.read(remaining[key]) if remaining[key] else b""
                        remaining[key] -= len(data)
                        value = decoders[key].decode(data, final=final)
                        if value:
                            chunks[key].append(value)
                            if emit:
                                emit({"type": key, "text": value})

                deadline = time.monotonic() + 180
                while proc.poll() is None:
                    drain()
                    if time.monotonic() >= deadline:
                        proc.kill()
                        proc.wait()
                        timed_out = True
                        break
                    time.sleep(0.08)
                drain(final=True)
                out = "".join(chunks["stdout"])
                err = "".join(chunks["stderr"])

    # List generated files, but ignore symlinks and escape attempts.
    files = []
    for f in sorted(folder.rglob("*")):
        if len(files) >= 100:
            break

        if f.is_symlink() or not f.is_file():
            continue

        if not f.resolve().is_relative_to(folder.resolve()):
            continue

        rel = f.relative_to(folder).as_posix()
        files.append({
            "filename": rel,
            "url": ORIGIN + "/outputs/" + job + "/" + quote(rel),
            "bytes": f.stat().st_size,
        })

    return {
        "exit_code": proc.returncode,
        "timed_out": timed_out,
        "stdout": out,
        "stderr": err,
        "files": files,
    }


# Map tool name -> callable.
FUNCTIONS = {f.__name__: f for f in (execute_python,)}

# Map tool name -> required parameter schema.
SCHEMAS = {t["function"]["name"]: t["function"]["parameters"] for t in TOOLS}


def execute(name, args, emit=None):
    """Dispatch an allowlisted tool call."""
    if not isinstance(name, str) or name not in FUNCTIONS:
        raise ValueError("Unknown tool")

    # Require exactly the declared required arguments; no extras.
    if not isinstance(args, dict) or set(args) != set(SCHEMAS[name]["required"]):
        raise ValueError("Unexpected or missing tool arguments")

    return FUNCTIONS[name](**args, emit=emit)


# ---------------------------------------------------------------------------
# HTTP server
# ---------------------------------------------------------------------------

class Handler(BaseHTTPRequestHandler):
    """HTTP handler for the local Vrlin tool server."""

    def respond(self, code, body, content_type="application/json; charset=utf-8"):
        """Send a JSON or raw-bytes response with safe default headers."""
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False, allow_nan=False).encode("utf-8")

        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def end_headers(self):
        origin = self.headers.get("Origin")
        if origin in ALLOWED_ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
            if self.headers.get("Access-Control-Request-Private-Network") == "true":
                self.send_header("Access-Control-Allow-Private-Network", "true")
            self.send_header("Access-Control-Max-Age", "600")
            self.send_header("Vary", "Origin")
        super().end_headers()

    def authorized(self):
        origin = self.headers.get("Origin")
        return (
            self.headers.get("Host") == f"127.0.0.1:{PORT}"
            and (origin in ALLOWED_ORIGINS or (
                origin is None and (
                    self.headers.get("Sec-Fetch-Site") not in ("cross-site", "same-site")
                    or (self.command in ("GET", "HEAD") and urlsplit(self.path).path.startswith("/outputs/"))
                )
            ))
        )

    def do_OPTIONS(self):
        if not self.authorized():
            return self.respond(403, {"error": "Forbidden origin or host"})
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        """Handle read-only endpoints and artifact downloads."""
        if not self.authorized():
            return self.respond(403, {"error": "Forbidden origin or host"})

        path = urlsplit(self.path).path

        # Standalone API server status.
        if path in ("/", "/index.html"):
            return self.respond(200, {
                "name": "Vrlin Tool Server",
                "status": "ok",
                "automatic_execution": True,
                "sandbox": False,
                "endpoints": {
                    "health": "/health",
                    "tools": "/api/tools",
                    "execute": "/api/tools/execute",
                    "history": "/api/history",
                    "outputs": "/outputs/"
                }
            })

        # List available tools.
        if path == "/api/tools":
            return self.respond(200, {"tools": TOOLS})

        # List stored history records.
        if path == "/api/history":
            records = []
            for f in HISTORY.glob("*.json"):
                try:
                    record = json.loads(f.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    continue

                # Ignore malformed history entries that are not JSON objects.
                if isinstance(record, dict):
                    records.append(record)

            records.sort(key=lambda r: r.get("started", ""), reverse=True)
            return self.respond(200, {"history": records})

        # Simple health/status endpoint.
        if path == "/health":
            return self.respond(200, {"status": "ok", "tools": list(FUNCTIONS)})

        # Serve generated files.
        if path.startswith("/outputs/"):
            rel = unquote(path[len("/outputs/"):])
            parts = rel.split("/")

            # Require:
            #   - at least job_id/file_name (or just a top-level file like box-*.glb)
            #   - job_id is either:
            #       * 32 lowercase hex chars (legacy), OR
            #       * YYYY_MM_DD_HH_MM-<32 lowercase hex chars> (new format)
            #   - no empty parts, ".", "..", or backslashes
            job_pattern = r"(?:\d{4}_\d{2}_\d{2}_\d{2}_\d{2}-)?[0-9a-f]{32}"

            if (
                len(parts) >= 1
                and re.fullmatch(job_pattern, parts[0])
                and all(part not in ("", ".", "..") and "\\" not in part for part in parts)
            ):
                f = OUTPUT.joinpath(*parts)

                # If it's a job folder (new or legacy format), resolve within that folder.
                # If it's a top-level file (e.g. box-*.glb), resolve within OUTPUT.
                if re.fullmatch(r"\d{4}_\d{2}_\d{2}_\d{2}_\d{2}-[0-9a-f]{32}", parts[0]) or \
                   re.fullmatch(r"[0-9a-f]{32}", parts[0]):
                    job_dir = OUTPUT / parts[0]
                else:
                    job_dir = OUTPUT

                # Final guard against path traversal or symlink escapes.
                if (
                    f.is_file()
                    and not f.is_symlink()
                    and f.resolve().is_relative_to(job_dir.resolve())
                ):
                    mime = OUTPUT_MIME_TYPES.get(f.suffix.lower(), "application/octet-stream")

                    self.send_response(200)
                    self.send_header("Content-Type", mime)
                    self.send_header("Content-Length", str(f.stat().st_size))
                    self.send_header("X-Content-Type-Options", "nosniff")

                    # Serve generated content in a sandboxed CSP context.
                    self.send_header("Content-Security-Policy", "sandbox; default-src 'none'")

                    # Force download for unknown binary types.
                    if mime == "application/octet-stream":
                        self.send_header("Content-Disposition", "attachment")

                    self.end_headers()

                    with f.open("rb") as stream:
                        shutil.copyfileobj(stream, self.wfile)
                    return

        return self.respond(404, {"error": "Not found"})

    def do_POST(self):
        """Handle tool execution requests."""
        if not self.authorized():
            return self.respond(403, {"error": "Forbidden origin or host"})

        # Only one POST endpoint is supported.
        if self.path != "/api/tools/execute":
            return self.respond(404, {"error": "Not found"})

        if self.headers.get_content_type() != "application/json":
            return self.respond(415, {"error": "Expected application/json"})

        try:
            content_length = int(self.headers.get("Content-Length", "0"))

            # Keep request bodies bounded.
            if not 1 <= content_length <= 600_000:
                return self.respond(413, {"error": "Invalid request size"})

            req = json.loads(self.rfile.read(content_length))
            name = req["name"]
            args = req["arguments"]

            # Require an explicitly allowed browser origin for execution.
            if self.headers.get("Origin") not in ALLOWED_ORIGINS:
                return self.respond(403, {"error": "Forbidden origin"})

            # Record the attempt before execution so crashes/timeouts are visible.
            record = {
                "id": new_id(),
                "started": dt.datetime.now(dt.timezone.utc).isoformat(),
                "model": str(req.get("model", ""))[:200],
                "name": name,
                "arguments": args,
                "status": "running",
            }
            save_history(record)

            streaming = req.get("stream") is True
            disconnected = False
            if streaming:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache, no-store")
                self.send_header("X-Accel-Buffering", "no")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Connection", "close")
                self.end_headers()
                self.close_connection = True

            def emit(event):
                nonlocal disconnected
                if disconnected or not streaming:
                    return
                try:
                    data = json.dumps(event, ensure_ascii=False, allow_nan=False)
                    self.wfile.write(("data: " + data + "\n\n").encode("utf-8"))
                    self.wfile.flush()
                except OSError:
                    # A closed browser must not prevent history being saved.
                    disconnected = True

            try:
                if streaming:
                    emit({"type": "started"})
                result = execute(name, args, emit=emit if streaming else None)
                succeeded = result.get("exit_code") == 0 and not result.get("timed_out")
                record.update(result=result, status="success" if succeeded else "failed")
                reply = {"ok": succeeded, "result": result}
            except Exception as exc:
                record.update(status="failed", error=str(exc))
                reply = {"ok": False, "error": str(exc)[:500]}
            finally:
                record["finished"] = dt.datetime.now(dt.timezone.utc).isoformat()
                save_history(record)

            print(f"[TOOL] {name}: {record['status']}", flush=True)
            if streaming:
                emit({"type": "result", "value": reply})
                return
            return self.respond(200, reply)

        except Exception as exc:
            # Return tool errors as JSON instead of crashing the HTTP handler.
            print(f"[TOOL] Error: {type(exc).__name__}: {exc}", flush=True)
            return self.respond(200, {"ok": False, "error": str(exc)[:500]})


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()

    if len(sys.argv) >= 3 and sys.argv[1] == "--run-python":
        import runpy
        script_path = sys.argv[2]
        sys.argv = sys.argv[2:]
        sys.path.insert(0, str(Path(script_path).resolve().parent))
        for stream in (sys.stdout, sys.stderr):
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8", line_buffering=True, write_through=True)
        runpy.run_path(script_path, run_name="__main__")
        sys.exit(0)

    # Bind to loopback only.
    with ThreadingHTTPServer(("127.0.0.1", PORT), Handler) as server:
        print(f"Vrlin Tool Server: {ORIGIN} | AUTOMATIC EXECUTION: NOT A SANDBOX", flush=True)

        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
