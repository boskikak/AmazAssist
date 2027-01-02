
import base64
import binascii
import ctypes
import ctypes.util
import json
import os
import time
import wave
import threading
import hmac
import hashlib
import unicodedata
from datetime import datetime, timezone
import uuid
import http.client
import subprocess
import re
from urllib.parse import urlsplit, parse_qs

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# ============================================
# CONFIGURATION
# ============================================

OPTIONS_PATH = "/data/options.json"
RECORDINGS_DIR = "/data/recordings"

OPUS_PATH = os.path.join(
    RECORDINGS_DIR, "command.opus"
)

WAV_PATH = os.path.join(
    RECORDINGS_DIR, "command.wav"
)

RECORDING_LOCK = threading.RLock()
RESULT_LOCK = threading.RLock()
RESULTS = {}
LAST_RECORDING_OWNER = None
RESULT_TTL_SECONDS = 600
MAX_RESULTS = 100
MAX_TTS_SOURCE_BYTES = 4 * 1024 * 1024
MAX_TTS_MP3_BYTES = 256 * 1024
MAX_TTS_TEXT_CHARS = 1000


MAX_BODY_BYTES = 20 * 1024 * 1024

SAMPLE_RATE = 16000
CHANNELS = 1
MAX_FRAME_SAMPLES = 960
MAX_PACKET_BYTES = 1275

DEFAULT_HA_URL = "http://homeassistant:8123"
ACCOUNT_KEYS = {}


def ha_origin(url):
    # Plain HTTP is only accepted on the internal HA OS / Supervisor network.
    url = str(url).strip().rstrip("/")
    if url == DEFAULT_HA_URL:
        return url
    if not re.fullmatch(r"https://[A-Za-z0-9._-]+(?::[0-9]{1,5})?", url):
        raise ValueError("ha_url must be http://homeassistant:8123 or a verified HTTPS origin.")
    try:
        if urlsplit(url).port == 0:
            raise ValueError()
    except ValueError:
        raise ValueError("Invalid HA port.") from None
    return url


# Same constant and encoding as in the Zepp settings page. The full HA
# credential is for HA Core only. Never accept it in the X-Token header.
BRIDGE_CONTEXT = b"AmazAssist/Bridge/X-Token/v1"


def bridge_key(account):
    return "aa1_" + hmac.new(account.encode("ascii"), BRIDGE_CONTEXT, hashlib.sha256).hexdigest()


def load_accounts(options):
    users = options.get("users") if isinstance(options, dict) else None
    if not isinstance(users, list) or not users:
        raise ValueError("Configure at least one entry under users (name + ha_token).")
    names = set()
    credentials = {}
    accounts = {}
    for number, row in enumerate(users, start=1):
        field = f"users[{number}]"
        if not isinstance(row, dict):
            raise ValueError(f"{field}: expected name and ha_token.")
        name = row.get("name")
        if not isinstance(name, str) or not name.strip() or len(name) > 80 or not name.isprintable():
            raise ValueError(f"{field}: enter a name of 1-80 printable characters.")
        name = unicodedata.normalize("NFC", name.strip())
        if name.casefold() in names:
            raise ValueError(f"{field}: duplicate name.")
        account = row.get("ha_token")
        if not isinstance(account, str) or not 32 <= len(account) <= 1024 or not re.fullmatch(
                r"[a-zA-Z0-9_-]+[.][a-zA-Z0-9_-]+[.][a-zA-Z0-9_-]+", account):
            raise ValueError(f"{field}: missing or malformed HA long-lived access token.")
        key = bridge_key(account)
        if key in credentials:
            raise ValueError(f"{field}: HA token already assigned to another person.")
        names.add(name.casefold())
        credentials[key] = name
        accounts[name] = account
    return credentials, accounts, ha_origin(options.get("ha_url", DEFAULT_HA_URL))


def identify_user(value):
    if not isinstance(value, str) or not re.fullmatch(r"aa1_[a-f0-9]{64}", value):
        return None
    for key, name in USERS.items():
        if hmac.compare_digest(key, value):
            return name
    return None


def source_log(request_id, name):
    print("WATCH SOURCE:", json.dumps({
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "request_id": request_id, "user": name,
    }, ensure_ascii=False), flush=True)


try:
    with open(OPTIONS_PATH, "r", encoding="utf-8") as f:
        opts = json.load(f)
        USERS, ACCOUNT_KEYS, HA_ORIGIN = load_accounts(opts)
        mqtt_options = dict(opts.get("mqtt") or {})
        mqtt_options["enabled"] = opts.get("discover_mqtt") is True
        del opts
except json.JSONDecodeError:
    raise SystemExit("CONFIG ERROR: invalid options JSON") from None
except ValueError as error:
    raise SystemExit(f"CONFIG ERROR: {error}") from None

os.makedirs(RECORDINGS_DIR, exist_ok=True)


# ============================================
# OPUS DECODER
# ============================================

def load_opus_library():
    for name in [
        ctypes.util.find_library("opus"),
        "libopus.so.0",
        "libopus.so",
    ]:
        if not name:
            continue

        try:
            lib = ctypes.CDLL(name)

            lib.opus_decoder_create.argtypes = [
                ctypes.c_int,
                ctypes.c_int,
                ctypes.POINTER(ctypes.c_int),
            ]

            lib.opus_decoder_create.restype = (
                ctypes.c_void_p
            )

            lib.opus_decode.argtypes = [
                ctypes.c_void_p,
                ctypes.POINTER(ctypes.c_ubyte),
                ctypes.c_int,
                ctypes.POINTER(ctypes.c_int16),
                ctypes.c_int,
                ctypes.c_int,
            ]

            lib.opus_decode.restype = ctypes.c_int

            lib.opus_decoder_destroy.argtypes = [
                ctypes.c_void_p
            ]

            lib.opus_decoder_destroy.restype = None

            return lib

        except OSError:
            continue

    raise RuntimeError(
        "The libopus library is not available"
    )


def extract_packets(data):
    packets = []
    offset = 0

    while offset < len(data):
        if offset + 8 > len(data):
            raise ValueError(
                "Incomplete OPUS packet header"
            )

        size = int.from_bytes(
            data[offset:offset + 4],
            "big"
        )

        if size < 1 or size > MAX_PACKET_BYTES:
            raise ValueError(
                f"Invalid OPUS packet size: {size}"
            )

        start = offset + 8
        end = start + size

        if end > len(data):
            raise ValueError(
                "Incomplete OPUS packet"
            )

        packets.append(data[start:end])
        offset = end

    if not packets:
        raise ValueError(
            "No OPUS packets found"
        )

    return packets


def decode_audio(data, wav_path):
    print(
        "OPUS DECODING: Started",
        flush=True
    )

    decoder = None
    opus = None
    temp_path = wav_path + ".part"

    try:
        packets = extract_packets(data)
        opus = load_opus_library()

        error = ctypes.c_int(0)

        decoder = opus.opus_decoder_create(
            SAMPLE_RATE,
            CHANNELS,
            ctypes.byref(error)
        )

        if not decoder or error.value != 0:
            raise RuntimeError(
                f"OPUS decoder error: {error.value}"
            )

        pcm = bytearray()
        total_samples = 0

        for index, packet in enumerate(packets):
            input_buffer = (
                ctypes.c_ubyte * len(packet)
            ).from_buffer_copy(packet)

            output_buffer = (
                ctypes.c_int16 * MAX_FRAME_SAMPLES
            )()

            samples = opus.opus_decode(
                decoder,
                input_buffer,
                len(packet),
                output_buffer,
                MAX_FRAME_SAMPLES,
                0
            )

            if samples <= 0:
                raise RuntimeError(
                    f"OPUS packet {index + 1} "
                    f"decoding error: {samples}"
                )

            pcm.extend(
                ctypes.string_at(
                    ctypes.addressof(output_buffer),
                    samples * 2
                )
            )

            total_samples += samples

        with wave.open(temp_path, "wb") as wav:
            wav.setnchannels(CHANNELS)
            wav.setsampwidth(2)
            wav.setframerate(SAMPLE_RATE)
            wav.writeframes(pcm)

        os.replace(temp_path, wav_path)

        print(
            "OPUS DECODING SUCCESS:",
            len(packets),
            "packets |",
            round(
                total_samples / SAMPLE_RATE,
                2
            ),
            "seconds",
            flush=True
        )

        print(
            "WAV SAVED:",
            wav_path,
            flush=True
        )

        return True

    except Exception as error:
        print(
            "OPUS DECODING ERROR:",
            repr(error),
            flush=True
        )

        return False

    finally:
        if decoder and opus:
            opus.opus_decoder_destroy(decoder)

        if os.path.exists(temp_path):
            os.remove(temp_path)


# ============================================
# HOME ASSISTANT WEBSOCKET
# ============================================

def account_token(owner):
    if not owner or owner not in ACCOUNT_KEYS:
        raise RuntimeError("HA account not assigned. No fallback.")
    return ACCOUNT_KEYS[owner]


def connect_ha(owner):
    """Authenticate directly to Core. Never retry a failed command as the app."""
    import websocket
    key = account_token(owner)
    endpoint = HA_ORIGIN.replace("http", "ws", 1) + "/api/websocket"
    try:
        ws = websocket.create_connection(
            endpoint, timeout=30, redirect_limit=0,
            http_no_proxy=[urlsplit(HA_ORIGIN).hostname], suppress_origin=True
        )
    except Exception:
        raise RuntimeError("Cannot connect to HA Core. Check ha_url, port and TLS.") from None
    try:
        if ws.getstatus() != 101 or json.loads(ws.recv()).get("type") != "auth_required":
            raise RuntimeError("Invalid HA handshake.")
        ws.send(json.dumps({"type": "auth", "access_token": key}))
        if json.loads(ws.recv()).get("type") != "auth_ok":
            raise RuntimeError("HA rejected this account token. No fallback.")
        # Get the actual account on the same connection as the pipeline.
        ws.send(json.dumps({"id": 1, "type": "auth/current_user"}))
        reply = json.loads(ws.recv())
        user = reply.get("result") or {}
        uid = user.get("id")
        if (reply.get("id") != 1 or reply.get("type") != "result" or reply.get("success") is not True
                or not isinstance(uid, str) or not uid or not isinstance(user.get("name"), str)):
            raise RuntimeError("HA account not verified. No Assist command sent.")
        print("HA ACCOUNT:", json.dumps({
            "watch": owner, "ha_name": user["name"], "ha_id_suffix": uid[-6:]
        }, ensure_ascii=False), flush=True)
        return ws
    except Exception:
        ws.close()
        raise


WATCH_MQTT = None


def watch_call(method, *args):
    """Keep the original voice path even if telemetry fails."""
    if WATCH_MQTT is not None:
        try:
            return getattr(WATCH_MQTT, method)(*args)
        except Exception:
            print("MQTT: skipped", method, flush=True)
    return None


def get_assist_pipelines(owner):
    ws = connect_ha(owner)

    try:
        ws.send(json.dumps({
            "id": 2,
            "type": "assist_pipeline/pipeline/list"
        }))

        while True:
            message = json.loads(ws.recv())

            if (
                message.get("type") == "result"
                and message.get("id") == 2
            ):
                if not message.get("success"):
                    raise RuntimeError(
                        str(message.get("error"))
                    )

                result = message.get(
                    "result", {}
                )

                return {
                    "pipeline_count": len(
                        result.get("pipelines", [])
                    ),
                    "preferred_pipeline": result.get(
                        "preferred_pipeline"
                    ),
                    "pipelines": result.get(
                        "pipelines", []
                    )
                }

    finally:
        ws.close()


# ============================================
# AUDIO AND ASSIST PIPELINE
# ============================================

def get_latest_wav():
    if not os.path.isfile(WAV_PATH):
        raise RuntimeError(
            "Recording not found: " + WAV_PATH
        )

    return WAV_PATH


def read_pcm_snapshot(path):
    with wave.open(path, "rb") as wav:
        if (
            wav.getframerate() != SAMPLE_RATE
            or wav.getnchannels() != CHANNELS
            or wav.getsampwidth() != 2
        ):
            raise RuntimeError(
                "Invalid WAV format. "
                "Expected 16 kHz, mono, 16-bit PCM"
            )

        return wav.readframes(
            wav.getnframes()
        )


def valid_conversation_id(value):
    """Only accept a short identifier, never arbitrary objects or free text."""
    return isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9._:-]{1,128}", value) is not None


def test_stt(owner, end_stage="stt", pcm_override=None, timings=None, conversation_id=None, watch_pipeline=None):
    import websocket

    if end_stage not in ("stt", "intent"):
        raise ValueError(
            "Invalid Assist pipeline end stage"
        )

    started_at = time.monotonic()
    if timings is None:
        timings = {}
    sent_at = None

    wav_path = (
        get_latest_wav()
        if pcm_override is None
        else WAV_PATH
    )

    print(
        "ASSIST PIPELINE: Recording:",
        wav_path,
        flush=True
    )

    if pcm_override is None:
        pcm = read_pcm_snapshot(wav_path)
    else:
        pcm = pcm_override

    if not pcm:
        raise RuntimeError(
            "PCM audio is empty"
        )

    print(
        "ASSIST PIPELINE: PCM size:",
        len(pcm),
        "bytes",
        flush=True
    )

    ws = connect_ha(owner)

    try:
        ws.settimeout(40)

        command = {
            "id": 10,
            "type": "assist_pipeline/run",
            "start_stage": "stt",
            "end_stage": end_stage,
            "input": {
                "sample_rate": SAMPLE_RATE
            }
        }

        # No global conversation: the calling phone supplies its own ID.
        if end_stage == "intent" and watch_pipeline:
            command["pipeline"] = watch_pipeline

        if end_stage == "intent" and valid_conversation_id(conversation_id):
            command["conversation_id"] = conversation_id

        print(
            "ASSIST PIPELINE: Starting",
            flush=True
        )

        ws.send(json.dumps(command))

        handler_id = None
        stt_started = False
        audio_sent = False
        recognized_text = None

        events = []
        errors = []

        pipeline_id = None
        run_conversation_id = None
        intent_result = None
        intent_started_at = None
        intent_elapsed_ms = None

        deadline = time.monotonic() + 40

        while time.monotonic() < deadline:
            message = json.loads(ws.recv())
            msg_type = message.get("type")

            if msg_type == "result":
                if message.get("id") == 10:
                    if not message.get("success"):
                        raise RuntimeError(
                            "Assist pipeline rejected: "
                            + str(message.get("error"))
                        )

                    print(
                        "ASSIST PIPELINE: Accepted",
                        flush=True
                    )

                continue

            if msg_type != "event":
                continue

            if message.get("id") != 10:
                continue

            event = message.get(
                "event", {}
            )

            event_type = event.get("type")
            data = event.get("data", {})

            events.append(event_type)

            print(
                "ASSIST EVENT:",
                event_type,
                flush=True
            )

            if event_type == "run-start":
                run_conversation_id = data.get("conversation_id")
                pipeline_id = data.get(
                    "pipeline"
                )

                runner = data.get(
                    "runner_data", {}
                )

                handler_id = runner.get(
                    "stt_binary_handler_id"
                )

                if (
                    not isinstance(handler_id, int)
                    or not 0 <= handler_id <= 255
                ):
                    raise RuntimeError(
                        "Invalid or missing "
                        "stt_binary_handler_id"
                    )

                print(
                    "ASSIST: Binary handler ID:",
                    handler_id,
                    flush=True
                )

            elif event_type == "stt-start":
                stt_started = True

            elif event_type == "stt-end":
                if sent_at is not None:
                    timings["stt_wait_ms"] = round((time.monotonic() - sent_at) * 1000)
                output = (
                    data.get("stt_output") or {}
                )

                recognized_text = output.get(
                    "text"
                )

                print(
                    "STT RECOGNIZED:",
                    recognized_text,
                    flush=True
                )

            elif event_type == "intent-start":
                intent_started_at = (
                    time.monotonic()
                )

                print(
                    "ASSIST: Processing intent",
                    flush=True
                )

            elif event_type == "intent-end":
                intent_result = data.get(
                    "intent_output"
                )

                if intent_started_at is not None:
                    intent_elapsed_ms = round(
                        (
                            time.monotonic()
                            - intent_started_at
                        ) * 1000
                    )

                print(
                    "ASSIST INTENT RESULT:",
                    json.dumps(
                        intent_result,
                        ensure_ascii=False
                    ),
                    flush=True
                )

            elif event_type == "error":
                errors.append(data)

                print(
                    "ASSIST PIPELINE ERROR:",
                    json.dumps(
                        data,
                        ensure_ascii=False
                    ),
                    flush=True
                )

            if (
                stt_started
                and handler_id is not None
                and not audio_sent
            ):
                audio_sent = True

                print(
                    "ASSIST: Streaming PCM audio",
                    flush=True
                )

                # The recording is complete. Send 100 ms frames back-to-back.
                send_started = time.monotonic()
                timings["ha_start_ms"] = round((send_started - started_at) * 1000)
                chunk_size = 3200

                for offset in range(
                    0,
                    len(pcm),
                    chunk_size
                ):
                    chunk = pcm[
                        offset:offset + chunk_size
                    ]

                    ws.send(
                        bytes([handler_id]) + chunk,
                        opcode=websocket.ABNF.OPCODE_BINARY
                    )

                # Signal the end of the audio stream
                ws.send(
                    bytes([handler_id]),
                    opcode=websocket.ABNF.OPCODE_BINARY
                )

                sent_at = time.monotonic()
                timings["send_ms"] = round((sent_at - send_started) * 1000)
                print(
                    "ASSIST: PCM stream completed",
                    flush=True
                )

            if event_type == "run-end":
                return {
                    "ok": len(errors) == 0,
                    "file": os.path.basename(
                        wav_path
                    ),
                    "pipeline": pipeline_id,
                    "binary_sent": audio_sent,
                    "recognized_text": recognized_text,
                    "end_stage": end_stage,
                    "intent_result": intent_result,
                    "conversation_id": run_conversation_id,
                    "intent_elapsed_ms": intent_elapsed_ms,
                    "total_elapsed_ms": round(
                        (
                            time.monotonic()
                            - started_at
                        ) * 1000
                    ),
                    "events": events,
                    "errors": errors
                }

        raise RuntimeError(
            "Assist pipeline timed out"
        )

    finally:
        ws.close()


# ============================================
# ASSIST RESULTS
# ============================================

def extract_speech(intent_result):
    """Read speech returned by Assist without inventing a confirmation."""
    if not isinstance(intent_result, dict):
        return ""

    # The usual HA intent-end payload contains response.speech.plain.speech.
    # Some integrations wrap the response once more in an intent result.
    candidates = [intent_result]
    nested = intent_result.get("intent_output")
    if isinstance(nested, dict):
        candidates.append(nested)

    for candidate in candidates:
        response = candidate.get("response")
        if not isinstance(response, dict):
            continue
        speech = response.get("speech")
        if isinstance(speech, dict):
            plain = speech.get("plain")
            if isinstance(plain, dict):
                value = plain.get("speech")
                if isinstance(value, str) and value.strip():
                    return value.strip()
            elif isinstance(plain, str) and plain.strip():
                return plain.strip()
        elif isinstance(speech, str) and speech.strip():
            return speech.strip()
    return ""



def generate_tts(text, pipeline_id, owner):
    """Use a separate TTS-only run, never repeat the conversation intent."""
    if not pipeline_id or not text or len(text) > MAX_TTS_TEXT_CHARS:
        raise RuntimeError("No pipeline or suitable text for TTS")

    ws = connect_ha(owner)
    output = None
    try:
        deadline = time.monotonic() + 25
        ws.send(json.dumps({
            "id": 11,
            "type": "assist_pipeline/run",
            "pipeline": pipeline_id,
            "start_stage": "tts",
            "end_stage": "tts",
            "input": {"text": text},
            "timeout": 25,
        }))
        while time.monotonic() < deadline:
            ws.settimeout(max(0.1, deadline - time.monotonic()))
            message = json.loads(ws.recv())
            if message.get("id") != 11:
                continue
            if message.get("type") == "result" and not message.get("success"):
                raise RuntimeError("TTS pipeline rejected")
            if message.get("type") != "event":
                continue
            event = message.get("event") or {}
            kind = event.get("type")
            if kind == "error":
                raise RuntimeError("TTS pipeline error: " + str((event.get("data") or {}).get("code", "unknown")))
            if kind == "tts-end":
                output = (event.get("data") or {}).get("tts_output")
            if kind == "run-end":
                break
        if not isinstance(output, dict):
            raise RuntimeError("TTS output unavailable or timed out")
    finally:
        ws.close()

    # Only accept HA's own TTS proxy path, never follow an external URL.
    url = output.get("url") or ""
    path = urlsplit(url).path
    if not re.fullmatch(r"/api/tts_proxy/[A-Za-z0-9._~-]+", path):
        raise RuntimeError("Unsupported HA TTS URL")
    token = account_token(owner)
    dest = urlsplit(HA_ORIGIN)
    cls = http.client.HTTPSConnection if dest.scheme == "https" else http.client.HTTPConnection
    connection = cls(dest.hostname, dest.port, timeout=10)
    try:
        connection.request("GET", path, headers={
            "Authorization": "Bearer " + token,
        })
        response = connection.getresponse()
        if response.status != 200:
            raise RuntimeError("TTS download HTTP " + str(response.status))
        source = response.read(MAX_TTS_SOURCE_BYTES + 1)
        if not source or len(source) > MAX_TTS_SOURCE_BYTES:
            raise RuntimeError("Invalid or oversized TTS source")
    finally:
        connection.close()

    # Standard MP3 file rather than Zepp's proprietary recorded OPUS framing.
    # Limit the size; if a response exceeds the budget, keep text only.
    completed = subprocess.run([
        "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
        "-i", "pipe:0", "-map", "0:a:0", "-vn",
        "-ac", "1", "-ar", "16000", "-c:a", "libmp3lame",
        "-b:a", "32k", "-fs", str(MAX_TTS_MP3_BYTES),
        "-f", "mp3", "pipe:1",
    ], input=source, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        timeout=15, check=True)
    mp3 = completed.stdout
    # FFmpeg may stop at -fs rather than reporting an error.
    # Leave enough margin to reject potentially truncated output.
    if not mp3 or len(mp3) >= MAX_TTS_MP3_BYTES - 4096:
        raise RuntimeError("TTS MP3 exceeds transfer budget")
    return mp3


def clean_results():
    now = time.monotonic()
    with RESULT_LOCK:
        for key, value in list(RESULTS.items()):
            if now - value["created_at"] > RESULT_TTL_SECONDS:
                del RESULTS[key]
        if len(RESULTS) >= MAX_RESULTS:
            oldest = sorted(RESULTS, key=lambda k: RESULTS[k]["created_at"])
            for key in oldest[:len(RESULTS) - MAX_RESULTS + 1]:
                del RESULTS[key]


def store_result(request_id, **changes):
    with RESULT_LOCK:
        if request_id in RESULTS:
            RESULTS[request_id].update(changes)


# ============================================
# AUTOMATIC ASSIST EXECUTION
# ============================================

def auto_assist_worker(pcm, received_at, request_id, voice_response=False, conversation_id=None, watch_pipeline=None):
    with RESULT_LOCK:
        source = RESULTS.get(request_id, {}).get("_owner")
    timings = {}
    ok = False
    try:
        print("AUTO ASSIST: Started", request_id, flush=True)
        timings = {
            "audio_ms": round(len(pcm) * 1000 / (SAMPLE_RATE * 2)),
            "prepare_ms": round((time.monotonic() - received_at) * 1000),
            "ha_start_ms": None,
            "send_ms": None,
            "stt_wait_ms": None,
        }
        result = test_stt(owner=source, end_stage="intent", pcm_override=pcm, timings=timings,
                          conversation_id=conversation_id,
                          **({"watch_pipeline": watch_pipeline} if watch_pipeline else {}))
        timings["intent_ms"] = result.get("intent_elapsed_ms")
        timings["tts_ms"] = 0
        speech = extract_speech(result.get("intent_result"))
        if not speech:
            print(
                "AUTO ASSIST: Empty speech in intent result:",
                json.dumps(result.get("intent_result"), ensure_ascii=False),
                flush=True
            )
        recognized = result.get("recognized_text") or ""
        intent_output = result.get("intent_result") or {}
        if isinstance(intent_output, dict):
            nested_output = intent_output.get("intent_output")
            if isinstance(nested_output, dict):
                intent_output = nested_output
        response = intent_output.get("response") if isinstance(intent_output, dict) else None
        response_type = response.get("response_type") if isinstance(response, dict) else None
        ok = (
            bool(result.get("ok"))
            and result.get("intent_result") is not None
            and response_type != "error"
        )
        # Prefer the final ID returned by the agent, even for one-shot answers
        # (continue_conversation=false). Never use the separate TTS run's ID.
        reply_id = intent_output.get("conversation_id") if isinstance(intent_output, dict) else None
        if not valid_conversation_id(reply_id):
            reply_id = result.get("conversation_id")
        # Keep the existing intent outcome even if optional TTS fails.
        tts_audio = None
        if voice_response and speech:
            tts_started = time.monotonic()
            try:
                print("TTS: Starting", request_id, flush=True)
                tts_audio = generate_tts(speech, result.get("pipeline"), source)
                print("TTS: MP3 ready", request_id, len(tts_audio), "bytes", flush=True)
            except Exception as error:
                print("TTS: Text-only fallback", request_id, type(error).__name__, flush=True)
            finally:
                timings["tts_ms"] = round((time.monotonic() - tts_started) * 1000)
        total_ms = round((time.monotonic() - received_at) * 1000)
        # Empty speech is valid for commands such as turning lights off.
        # Mark the response ready before any GET can return a final result.
        # Keep the original /result statuses for Zepp and earlier clients.
        timings["total_ms"] = total_ms
        watch_call("end", source, request_id, ok, timings, bool(tts_audio))
        store_result(
            request_id,
            status="done" if ok else "error",
            ok=ok,
            text=speech,
            error=speech if not ok else "",
            recognized_text=recognized,
            response_type=response_type,
            errors=result.get("errors", []),
            elapsed_ms=total_ms,
            **({"conversation_id": reply_id} if ok and valid_conversation_id(reply_id) else {}),
            **({"tts_available": bool(tts_audio), "_tts_audio": tts_audio} if voice_response else {}),
        )
        print("TIMING:", json.dumps(timings), flush=True)
        print("AUTO ASSIST RESULT:", json.dumps({
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "user": source,
            "request_id": request_id,
            "ok": ok,
            "recognized_text": recognized,
            "text": speech,
            "response_type": response_type,
            "conversation_id_sent": valid_conversation_id(conversation_id),
            "conversation_id_returned": bool(ok and valid_conversation_id(reply_id)),
            "elapsed_ms": total_ms,
            "errors": result.get("errors", []),
        }, ensure_ascii=False), flush=True)
    except Exception as error:
        ok = False
        timings.setdefault("total_ms", round((time.monotonic() - received_at) * 1000))
        watch_call("end", source, request_id, False, timings)
        store_result(
            request_id,
            status="error",
            ok=False,
            text="",
            error=str(error),
        )
        print("AUTO ASSIST ERROR:", request_id, repr(error), flush=True)


# ============================================
# HTTP SERVER
# ============================================

class Handler(BaseHTTPRequestHandler):

    def is_authorized(self):
        values = self.headers.get_all("X-Token", [])
        self.owner = identify_user(values[0]) if len(values) == 1 else None
        return self.owner is not None

    def require_token(self):
        if self.is_authorized():
            watch_call("seen", self.owner)
            return True

        self.send_json(403, {
            "ok": False,
            "error": "forbidden"
        })

        return False

    def do_GET(self):

        parsed = urlsplit(self.path)
        if parsed.path == "/tts":
            if not self.require_token():
                return
            request_id = parse_qs(parsed.query).get("id", [""])[0]
            clean_results()
            with RESULT_LOCK:
                item = RESULTS.get(request_id, {})
                audio = item.get("_tts_audio") if item.get("_owner") == self.owner else None
            if not audio:
                return self.send_json(404, {"ok": False, "error": "TTS unavailable"})
            self.send_response(200)
            self.send_header("Content-Type", "audio/mpeg")
            self.send_header("Content-Length", str(len(audio)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(audio)
            watch_call("delivered", self.owner, request_id, "tts")
            return
        if parsed.path == "/result":
            if not self.require_token():
                return
            request_id = parse_qs(parsed.query).get("id", [""])[0]
            if not request_id:
                return self.send_json(400, {"ok": False, "error": "missing id"})
            clean_results()
            with RESULT_LOCK:
                item = RESULTS.get(request_id)
                if item is None or item.get("_owner") != self.owner:
                    return self.send_json(404, {"ok": False, "error": "unknown request_id"})
                result = {key: value for key, value in item.items() if key != "created_at" and not key.startswith("_")}
            self.send_json(200, result)
            if result.get("status") == "done":
                watch_call("delivered", self.owner, request_id, "result")
            return

        if self.path == "/health":
            return self.send_json(200, {
                "ok": True,
                "service": "amazassist-bridge",
                "mode": "opus-wav-auto-assist",
                "directory": RECORDINGS_DIR
            })

        if self.path == "/assist-test":
            if not self.require_token():
                return

            try:
                result = get_assist_pipelines(self.owner)

                return self.send_json(200, {
                    "ok": True,
                    "assist": result
                })

            except Exception as error:
                print(
                    "ASSIST TEST ERROR:",
                    repr(error),
                    flush=True
                )

                return self.send_json(500, {
                    "ok": False,
                    "error": str(error)
                })

        if self.path == "/assist-run":
            if not self.require_token():
                return

            try:
                with RECORDING_LOCK:
                    if LAST_RECORDING_OWNER != self.owner:
                        return self.send_json(404, {"ok": False, "error": "No recording"})
                    pcm = read_pcm_snapshot(
                        get_latest_wav()
                    )

                result = test_stt(
                    owner=self.owner,
                    end_stage="intent",
                    pcm_override=pcm
                )

                return self.send_json(
                    200 if result["ok"] else 422,
                    result
                )

            except Exception as error:
                print(
                    "ASSIST RUN ERROR:",
                    repr(error),
                    flush=True
                )

                return self.send_json(500, {
                    "ok": False,
                    "error": str(error)
                })

        if self.path == "/stt-test":
            if not self.require_token():
                return

            try:
                with RECORDING_LOCK:
                    if LAST_RECORDING_OWNER != self.owner:
                        return self.send_json(404, {"ok": False, "error": "No recording"})
                    pcm = read_pcm_snapshot(
                        get_latest_wav()
                    )

                result = test_stt(
                    owner=self.owner,
                    end_stage="stt",
                    pcm_override=pcm
                )

                return self.send_json(
                    200 if result["ok"] else 422,
                    result
                )

            except Exception as error:
                print(
                    "STT TEST ERROR:",
                    repr(error),
                    flush=True
                )

                return self.send_json(500, {
                    "ok": False,
                    "error": str(error)
                })

        return self.send_json(404, {
            "error": "not found"
        })

    def receive_watch_ack(self):
        if not self.require_token():
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 512:
                raise ValueError()
            report = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(report, dict):
                raise ValueError()
            rid, session = report.get("request_id"), report.get("watch_session")
            ms, mode = report.get("watch_ms"), report.get("mode")
            if (not isinstance(rid, str) or not re.fullmatch(r"[a-f0-9]{32}", rid)
                    or not isinstance(session, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{6,48}", session)
                    or type(ms) is not int or not 1 <= ms <= 360000 or mode not in ("text", "voice")):
                raise ValueError()
        except (ValueError, TypeError, RecursionError):
            return self.send_json(400, {"error": "invalid watch timing"})
        with RESULT_LOCK:
            item = RESULTS.get(rid)
            if (not item or item.get("_owner") != self.owner
                    or item.get("watch_session") != session):
                return self.send_json(404, {"error": "unknown request"})
            # Zepp measures only the time the Processing screen was visible.
            # Bridge starts on HTTP receipt; the watch may still show Sending.
            # Neither duration is a lower bound for the other.
            if (item.get("status") != "done" or item.get("watch_mode") != mode
                    or (mode == "voice" and not item.get("_tts_audio"))):
                return self.send_json(409, {"error": "inconsistent timing"})
            if "_watch_ms" in item:
                if item["_watch_ms"] != ms:
                    return self.send_json(409, {"error": "already reported"})
                return self.send_json(200, {"ok": True})
            item["_watch_ms"] = ms
            bridge_ms = item.get("elapsed_ms")
        accepted = watch_call("confirmed", self.owner, rid, mode, ms)
        print("WATCH TIMING:", json.dumps({"request_id": rid, "mode": mode,
              "watch_ms": ms, "bridge_ms": bridge_ms, "mqtt": accepted}), flush=True)
        return self.send_json(200, {"ok": True})

    def do_POST(self):
        if self.path == "/watch_ack":
            return self.receive_watch_ack()

        if self.path != "/audio":
            return self.send_json(404, {
                "error": "not found"
            })

        if not self.require_token():
            return

        global LAST_RECORDING_OWNER
        received_at = time.monotonic()

        try:
            length = int(
                self.headers.get(
                    "Content-Length", "0"
                )
            )

            if length <= 0:
                return self.send_json(400, {
                    "error": "empty request"
                })

            if length > MAX_BODY_BYTES:
                return self.send_json(413, {
                    "error": "request too large"
                })

            raw_body = self.rfile.read(
                length
            )

            if len(raw_body) != length:
                return self.send_json(400, {
                    "error": "incomplete request"
                })

            payload = json.loads(
                raw_body.decode("utf-8")
            )

            if not isinstance(payload, dict):
                return self.send_json(400, {
                    "error": "invalid JSON object"
                })

            voice_response = payload.get("voice_response") is True
            session = payload.get("watch_session")
            if not isinstance(session, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{6,48}", session):
                session = None
            mode = ("voice" if voice_response else "text") if session else None
            watch_pipeline = watch_call("preferences", self.owner)
            conversation_id = payload.get("conversation_id")
            if not valid_conversation_id(conversation_id):
                conversation_id = None
            else:
                # A watch may only continue its own recent Assist session.
                clean_results()
                with RESULT_LOCK:
                    if not any(r.get("_owner") == self.owner and r.get("conversation_id") == conversation_id
                               and r.get("_watch_pipeline") == watch_pipeline for r in RESULTS.values()):
                        conversation_id = None
            audio_b64 = payload.get(
                "audio"
            )

            if (
                not isinstance(audio_b64, str)
                or not audio_b64
            ):
                return self.send_json(400, {
                    "error": "missing audio"
                })

            try:
                audio = base64.b64decode(
                    audio_b64,
                    validate=True
                )

            except (
                binascii.Error,
                ValueError
            ):
                return self.send_json(400, {
                    "error": "invalid base64"
                })

            if not audio:
                return self.send_json(400, {
                    "error": "empty audio"
                })

            pcm_snapshot = None

            # Keep only the latest OPUS and WAV files.
            # Prepare temporary files before replacing
            # the previous recording.

            with RECORDING_LOCK:
                opus_temp = (
                    OPUS_PATH + ".part"
                )

                wav_temp = (
                    WAV_PATH + ".new"
                )

                try:
                    with open(
                        opus_temp, "wb"
                    ) as f:
                        f.write(audio)
                        f.flush()
                        os.fsync(
                            f.fileno()
                        )

                    decoded = decode_audio(
                        audio,
                        wav_temp
                    )

                    LAST_RECORDING_OWNER = None
                    os.replace(
                        opus_temp,
                        OPUS_PATH
                    )

                    if decoded:
                        os.replace(
                            wav_temp,
                            WAV_PATH
                        )

                    elif os.path.exists(
                        WAV_PATH
                    ):
                        os.remove(
                            WAV_PATH
                        )

                    print(
                        "OPUS SAVED:",
                        OPUS_PATH,
                        "|",
                        len(audio),
                        "bytes",
                        flush=True
                    )

                    if decoded:
                        print(
                            "WAV SAVED:",
                            WAV_PATH,
                            flush=True
                        )

                        LAST_RECORDING_OWNER = self.owner
                        pcm_snapshot = (
                            read_pcm_snapshot(
                                WAV_PATH
                            )
                        )

                finally:
                    for temporary in (
                        opus_temp,
                        wav_temp,
                        wav_temp + ".part"
                    ):
                        if os.path.exists(
                            temporary
                        ):
                            os.remove(
                                temporary
                            )

            # Create a result entry before starting the worker.
            request_id = uuid.uuid4().hex
            source_log(request_id, self.owner)
            clean_results()
            with RESULT_LOCK:
                RESULTS[request_id] = {
                    "_owner": self.owner,
                    "_watch_pipeline": watch_pipeline,
                    "user": self.owner,
                    "request_id": request_id,
                    "created_at": time.monotonic(),
                    "status": "processing" if pcm_snapshot else "error",
                    "ok": False,
                    "text": "",
                    "recognized_text": "",
                }
                if session:
                    RESULTS[request_id].update(watch_session=session, watch_mode=mode)
                if not pcm_snapshot:
                    RESULTS[request_id]["error"] = "Audio decoding failed"

            # Execute Assist asynchronously so the
            # HTTP upload response is not delayed.

            watch_call("start", self.owner, request_id, mode)
            if not pcm_snapshot:
                watch_call("end", self.owner, request_id, False,
                           {"total_ms": round((time.monotonic() - received_at) * 1000)})

            if pcm_snapshot:
                threading.Thread(
                    target=auto_assist_worker,
                    args=(
                        pcm_snapshot,
                        received_at,
                        request_id,
                        voice_response,
                        conversation_id,
                        watch_pipeline
                    ),
                    daemon=True
                ).start()

            else:
                print(
                    "AUTO ASSIST: Skipped - "
                    "no valid WAV recording",
                    flush=True
                )

            return self.send_json(200, {
                "ok": True,
                "saved": True,
                "decoded": decoded,
                "assist_started": bool(
                    pcm_snapshot
                ),
                "request_id": request_id,
                **({"watch_session": session} if session else {}),
                "opus": OPUS_PATH,
                "wav": (
                    WAV_PATH
                    if decoded
                    else None
                ),
                "bytes": len(audio)
            })

        except (
            json.JSONDecodeError,
            UnicodeDecodeError
        ):
            return self.send_json(400, {
                "error": "invalid JSON"
            })

        except ValueError as error:
            print(
                "REQUEST ERROR:",
                repr(error),
                flush=True
            )

            return self.send_json(400, {
                "error": "invalid request"
            })

        except Exception as error:
            print(
                "SERVER ERROR:",
                repr(error),
                flush=True
            )

            return self.send_json(500, {
                "error": "internal server error"
            })

    def send_json(self, status, payload):
        body = json.dumps(
            payload,
            ensure_ascii=False
        ).encode("utf-8")

        self.send_response(status)

        self.send_header(
            "Content-Type",
            "application/json; charset=utf-8"
        )

        self.send_header(
            "Content-Length",
            str(len(body))
        )

        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        print(
            "HTTP:",
            self.command, self.path.split("?", 1)[0], args[1] if len(args) > 1 else "",
            flush=True
        )


# ============================================
# STARTUP
# ============================================

print(
    "AmazAssist Bridge started",
    flush=True
)

print(
    "Mode: OPUS + WAV + Automatic Assist",
    flush=True
)

print(
    "Recording directory:",
    RECORDINGS_DIR,
    flush=True
)

print(
    "Authentication: derived Bridge key (v1)",
    flush=True
)

print("Configured users:", len(USERS), "| Assist: individual HA accounts, no fallback", flush=True)

if isinstance(mqtt_options, dict) and mqtt_options.get("enabled") is True:
    try:
        from aa_mqtt import setup
        WATCH_MQTT = setup(mqtt_options, list(ACCOUNT_KEYS), get_assist_pipelines)
        print("MQTT: enabled; connecting asynchronously", flush=True)
    except Exception as error:
        print("MQTT: startup failed, voice still enabled:", type(error).__name__, flush=True)
else:
    print("MQTT: disabled", flush=True)
    try:
        from aa_mqtt import remove_discovery
        remove_discovery(mqtt_options)
    except Exception as error:
        print("MQTT: cleanup skipped:", type(error).__name__, flush=True)
del mqtt_options

ThreadingHTTPServer(
    ("0.0.0.0", 8765),
    Handler
).serve_forever()
