"""Optional per-watch MQTT Discovery. No audio, transcripts or credentials on MQTT."""
import json
import os
import re
import threading
import uuid
import time
from datetime import datetime, timezone

DEFAULT = "Home Assistant default"
PROFILE = "assistant"
HEARTBEAT = 300
# Delivery timer only: never cancel Assist, discard results or change HTTP responses.
DELIVERY_TIMEOUT = 30

METRICS = {
    "total_ms": "Total processing time",
    "stt_wait_ms": "Speech recognition wait",
    "intent_ms": "Intent processing",
    "tts_ms": "Text-to-speech",
}


def save_state(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        os.fchmod(f.fileno(), 0o600)
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, path)


def broker(options):
    return [options.get("host", "core-mosquitto"), int(options.get("port", 1883)),
            bool(options.get("tls")), options.get("discovery_prefix", "homeassistant")]


def client_for(options, instance):
    from paho.mqtt import client as mqtt
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="aa_" + instance, clean_session=True)
    if options.get("username"):
        client.username_pw_set(options["username"], options.get("password", ""))
    if options.get("tls"):
        client.tls_set()
    return client


def remove_discovery(options, path="/data/aa_mqtt_v1.json"):
    # No broker access on a fresh install or once cleanup has succeeded.
    try:
        with open(path, encoding="utf-8") as f:
            saved = json.load(f)
    except FileNotFoundError:
        return
    if not saved.get("discovered", bool(saved.get("users"))):
        return
    if saved.get("broker", broker(options)) != broker(options):
        print("MQTT: restore the previous broker and prefix for cleanup", flush=True)
        return
    host, port, _, prefix = broker(options)
    base = "amazassist/" + saved["id"]
    ids = {x["id"] for x in saved["users"].values()} | set(saved["removed"])
    topics = []
    for uid in ids:
        topics.append(prefix + "/device/amazassist_" + uid + "/config")
        topics.extend(base + "/" + uid + "/" + suffix for suffix in ("stats", "state/assistant", "state/response"))
    topics.append(base + "/status")

    def cleanup():
        client = None
        try:
            client = client_for(options, saved["id"])
            connected = threading.Event()
            def ready(client, userdata, flags, reason, properties):
                if reason == 0:
                    connected.set()
            client.on_connect = ready
            client.connect_async(host, port, keepalive=30)
            client.loop_start()
            if not connected.wait(8):
                raise TimeoutError
            sends = [client.publish(t, b"", qos=1, retain=True) for t in topics]
            cutoff = time.monotonic() + 8
            for send in sends:
                send.wait_for_publish(timeout=max(.01, cutoff - time.monotonic()))
                if not send.is_published():
                    raise TimeoutError
            saved.update(discovered=False, removed=[])
            save_state(path, saved)
            print("MQTT: discovery cleared; disabled", flush=True)
        except Exception:
            print("MQTT: cleanup incomplete; check broker and restart Bridge to retry", flush=True)
        finally:
            if client is not None:
                client.disconnect()
                client.loop_stop()

    task = threading.Thread(target=cleanup, daemon=True, name="aa-cleanup")
    task.start()
    return task


def compact(payload):
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def labels(rows):
    result = {DEFAULT: None}
    for item in rows:
        if not isinstance(item, dict):
            continue
        key = item.get("id")
        name = item.get("name")
        if not isinstance(key, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,96}", key):
            continue
        if not isinstance(name, str) or not name.strip() or not item.get("stt_engine") or not item.get("conversation_engine"):
            continue
        if key in result.values():
            continue
        clean = " ".join(name.split())[:72]
        label = clean
        suffix = 2
        while label in result:
            label = f"{clean} ({suffix})"
            suffix += 1
        result[label] = key
    return result


class WatchMQTT:
    def __init__(self, names, options, provider, path="/data/aa_mqtt_v1.json"):
        self.lock = threading.RLock()
        self.path = path
        self.provider = provider
        self.online = False
        self.refresh = threading.Event()
        self.data = {}
        self.commands = {}
        self.prefix = options.get("discovery_prefix", "homeassistant")
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", self.prefix):
            raise ValueError("invalid discovery prefix")
        try:
            with open(path, encoding="utf-8") as f:
                self.saved = json.load(f)
        except FileNotFoundError:
            self.saved = {"id": uuid.uuid4().hex[:12], "users": {}, "removed": []}
        self.base = "amazassist/" + self.saved["id"]
        self.online_topic = self.base + "/status"
        self.birth = self.prefix + "/status"
        if self.saved.get("discovered") and self.saved.get("broker") != broker(options):
            raise ValueError("disable Discovery with previous broker settings first")
        self.saved.update(discovered=True, broker=broker(options))
        registry = self.saved["users"]
        for name in list(registry):
            if name not in names:
                self.saved["removed"].append(registry.pop(name)["id"])
        for name in names:
            row = registry.setdefault(name, {"id": uuid.uuid4().hex[:16], "pipeline": None, "last_seen": None})
            row.pop("quiet", None)
            self.data[name] = {"row": row, "choices": {DEFAULT: None}, "active": {},
                               "stats": {"status": "idle", "last": row.get("last_seen"), **dict.fromkeys(METRICS)}}
            self.commands[self.root(name) + "/set/" + PROFILE] = (name, PROFILE)
        self.save()
        self.client = client_for(options, self.saved["id"])
        self.client.max_queued_messages_set(200)
        self.client.reconnect_delay_set(min_delay=2, max_delay=60)
        self.client.will_set(self.online_topic, "offline", qos=1, retain=True)
        self.client.on_connect = self.on_connect
        self.client.on_disconnect = self.on_disconnect
        self.client.on_message = self.on_message
        self.client.on_connect_fail = lambda *_: print("MQTT: connection failed, retrying in background", flush=True)
        self.client.connect_async(options.get("host", "core-mosquitto"), int(options.get("port", 1883)), keepalive=45)
        self.client.loop_start()
        threading.Thread(target=self.periodic, daemon=True, name="aa-stats").start()
        threading.Thread(target=self.worker, daemon=True, name="aa-pipelines").start()

    def save(self):
        save_state(self.path, self.saved)

    def root(self, name):
        return self.base + "/" + self.data[name]["row"]["id"]

    def put(self, topic, payload, retain=True):
        if self.online:
            try:
                self.client.publish(topic, compact(payload) if isinstance(payload, dict) else payload,
                                    qos=1 if retain else 0, retain=retain)
            except Exception:
                print("MQTT: could not publish", flush=True)

    def config_topic(self, uid):
        return self.prefix + "/device/amazassist_" + uid + "/config"

    def discover(self, name):
        state = self.data[name]
        uid = state["row"]["id"]
        root = self.root(name)
        parts = {}

        def add(key, kind, title, topic="stats", **extra):
            parts[key] = {"platform": kind, "unique_id": "amazassist_" + uid + "_" + key,
                          "name": title, "state_topic": root + "/" + topic, **extra}

        def stat(key, label, **attrs):
            add(key, "sensor", label, value_template="{{ value_json." + key + " }}", **attrs)

        stat("last", "Last seen", device_class="timestamp")
        stat("status", "Assist status", icon="mdi:microphone")
        for key, title in METRICS.items():
            extra = {} if key == "total_ms" else {"entity_category": "diagnostic"}
            stat(key, title, device_class="duration", unit_of_measurement="ms",
                 state_class="measurement", **extra)
        add(PROFILE, "select", "Assist pipeline", "state/" + PROFILE,
            options=list(state["choices"]), retain=False,
            command_topic=root + "/set/" + PROFILE, entity_category="config")
        payload = {
            "device": {"identifiers": ["amazassist_" + uid], "name": "AmazAssist – " + name,
                       "manufacturer": "AmazAssist", "model": "Amazfit watch"},
            "origin": {"name": "AmazAssist Bridge", "sw_version": "1.1.8b"},
            "availability_topic": self.online_topic, "components": parts,
        }
        if not state["row"].get("layout_v8"):
            # Explicit removal for old HA device discovery, then send the clean config.
            if "last_seen" not in state["row"]:
                legacy = {"battery": {"platform": "sensor"}, "wear": {"platform": "binary_sensor"},
                          "response": {"platform": "select"}}
                self.put(self.config_topic(uid), {**payload, "components": {**parts, **legacy}})
                self.put(root + "/state/response", "")
            state["row"]["layout_v8"] = True
        self.put(self.config_topic(uid), payload)
        self.put(root + "/stats", state["stats"])
        self.controls(name)

    def controls(self, name):
        state = self.data[name]
        item = state["row"]
        label = next((k for k, v in state["choices"].items() if v == item["pipeline"]), DEFAULT)
        self.put(self.root(name) + "/state/" + PROFILE, label)

    def advertise(self):
        with self.lock:
            for uid in self.saved["removed"]:
                self.put(self.config_topic(uid), "")
                for suffix in ("stats", "state/assistant", "state/response"):
                    self.put(self.base + "/" + uid + "/" + suffix, "")
            for name in self.data:
                self.discover(name)
            self.put(self.online_topic, "online")
            self.refresh.set()

    def on_connect(self, client, userdata, flags, reason, properties):
        if reason != 0:
            print("MQTT: broker rejected connection", flush=True)
            return
        with self.lock:
            self.online = True
            client.subscribe([(self.birth, 0)] + [(topic, 1) for topic in self.commands])
            self.advertise()
        print("MQTT: connected; watches:", len(self.data), flush=True)

    def on_disconnect(self, client, userdata, flags, reason, properties):
        with self.lock:
            self.online = False
        print("MQTT: disconnected; Assist continues", flush=True)

    def on_message(self, client, userdata, message):
        try:
            if len(message.payload) > 512:
                return
            value = message.payload.decode("utf-8")
            if message.topic == self.birth:
                if value == "online":
                    self.advertise()
                return
            if message.retain or message.topic not in self.commands or not self.online:
                return
            name, key = self.commands[message.topic]
            with self.lock:
                device = self.data[name]
                row = device["row"]
                if key == PROFILE and value in device["choices"]:
                    field, setting = "pipeline", device["choices"][value]
                else:
                    self.controls(name)
                    return
                before = row[field]
                row[field] = setting
                try:
                    self.save()
                except Exception:
                    row[field] = before
                    print("MQTT: cannot save preference", flush=True)
                self.controls(name)
        except Exception:
            print("MQTT: ignored invalid command", flush=True)

    def sync_pipelines(self, name):
        # Never execute HA calls in the MQTT network thread or voice thread.
        rows = self.provider(name)["pipelines"]
        if not isinstance(rows, list):
            raise ValueError("invalid pipeline list")
        choices = labels(rows)
        with self.lock:
            device = self.data[name]
            if choices != device["choices"]:
                device["choices"] = choices
                self.discover(name)

    def worker(self):
        while True:
            self.refresh.wait(900)
            self.refresh.clear()
            for name in self.data:
                if not self.online:
                    break
                try:
                    self.sync_pipelines(name)
                except Exception:
                    print("MQTT: cannot update Assist choices; check HA connection and account", flush=True)

    def preferences(self, name):
        with self.lock:
            d = self.data[name]
            chosen = d["row"]["pipeline"]
            return chosen if chosen in d["choices"].values() else None

    def seen(self, name):
        # A real, authenticated app request, not the MQTT timer or a Bluetooth check.
        with self.lock:
            d = self.data[name]
            stamp = utc_now()
            if d["stats"]["last"] != stamp:
                d["stats"]["last"] = stamp
                self.put(self.root(name) + "/stats", d["stats"])

    def checkpoint(self):
        changed = False
        for d in self.data.values():
            if d["row"].get("last_seen") != d["stats"]["last"]:
                d["row"]["last_seen"] = d["stats"]["last"]
                changed = True
        if changed:
            try:
                self.save()
            except OSError:
                print("MQTT: cannot persist last contact", flush=True)

    def heartbeat(self):
        with self.lock:
            self.checkpoint()
            for name, d in self.data.items():
                self.put(self.root(name) + "/stats", d["stats"])

    def periodic(self):
        while True:
            time.sleep(HEARTBEAT)
            self.heartbeat()

    def _publish_status(self, name, fallback="idle"):
        # The newest outstanding request takes priority on a shared account.
        device = self.data[name]
        active = device["active"]
        latest = active.get(device.get("latest"))
        state = latest["phase"] if latest else device.get("finished", fallback)
        device["stats"]["status"] = state
        self.put(self.root(name) + "/stats", device["stats"])

    def start(self, name, request_id, mode=None):
        with self.lock:
            active = self.data[name]["active"]
            if request_id in active:
                return
            d = self.data[name]
            d["latest"] = request_id
            d.pop("finished", None)
            d["stats"]["total_ms"] = None
            active[request_id] = {"phase": "processing", "timer": None, "mode": mode}
            self._publish_status(name)

    def end(self, name, request_id, ok, timings, has_audio=False):
        # Called before the final HTTP result becomes visible to a polling client.
        with self.lock:
            d = self.data[name]
            pending = d["active"].get(request_id)
            if not pending or pending["phase"] != "processing":
                return
            # Server timings never substitute for watch latency, even on legacy clients.
            if d.get("latest") == request_id:
                d["stats"].update({k: timings.get(k) for k in METRICS if k != "total_ms"})
            if ok:
                pending.update(phase="responding", audio=has_audio)
                self._arm(name, request_id, pending)
            else:
                del d["active"][request_id]
                if d.get("latest") == request_id:
                    d["finished"] = "error"
            self._publish_status(name, "error")
            self.checkpoint()

    def _arm(self, name, request_id, pending):
        # A cancelled timer may already be waiting for the lock: check its identity.
        def expire():
            with self.lock:
                active = self.data[name]["active"]
                item = active.get(request_id)
                if item is not None and item["timer"] is timer:
                    del active[request_id]
                    if self.data[name].get("latest") == request_id:
                        self.data[name]["finished"] = "error"
                    self._publish_status(name, "error")

        timer = threading.Timer(DELIVERY_TIMEOUT, expire)
        timer.daemon = True
        timer.name = "aa-delivery"
        old = pending["timer"]
        if old is not None:
            old.cancel()
        pending["timer"] = timer
        timer.start()

    def delivered(self, name, request_id, part):
        # Successful HTTP write to the phone, not confirmation of watch playback.
        with self.lock:
            active = self.data[name]["active"]
            pending = active.get(request_id)
            if not pending or pending["phase"] != "responding":
                return
            if part == "result" and pending["audio"]:
                # Allow time to fetch MP3, but duplicate JSON polls cannot extend it.
                if not pending.get("json_sent"):
                    pending["json_sent"] = True
                    self._arm(name, request_id, pending)
                return
            if part != ("tts" if pending["audio"] else "result"):
                return
            if pending["mode"] and not (pending["mode"] == "voice" and not pending["audio"]):
                if not pending.get("sent"):
                    pending["sent"] = True
                    self._arm(name, request_id, pending)
                return
            # Legacy phone, or voice unavailable: finish without a duration.
            pending["timer"].cancel()
            del active[request_id]
            if self.data[name].get("latest") == request_id:
                self.data[name]["finished"] = "idle"
            self._publish_status(name)
            self.checkpoint()

    def confirmed(self, name, request_id, mode, watch_ms):
        with self.lock:
            d = self.data[name]
            pending = d["active"].get(request_id)
            if (not pending or pending["phase"] != "responding"
                    or pending["mode"] != mode or pending["audio"] != (mode == "voice")):
                return False
            pending["timer"].cancel()
            del d["active"][request_id]
            if d.get("latest") == request_id:
                d["finished"] = "idle"
                d["stats"]["total_ms"] = watch_ms
            self._publish_status(name)
            self.checkpoint()
            return True


def setup(config, names, provider):
    if not config or config.get("enabled") is not True:
        return None
    return WatchMQTT(names, config, provider)
