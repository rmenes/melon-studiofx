#!/usr/bin/env python3
"""Melon StudioFX status page (v0.1): http://127.0.0.1:8080, shown full screen by the kiosk.

Play page: presets (load / save), the chain (add, replace, move, remove, on/off), the selected block's
parameters, bypass. System page: Wi-Fi (scan, connect, forget), audio interface, computer, benchmark, power.

It talks to melon-pedald through the same remote API as the phone app (127.0.0.1:5601, one JSON
object per line; protocol at the top of melon_pedald/remote.py). Standard library only.
"""
import json
import os
import platform
import shutil
import socket
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
PEDAL_ADDR = ("127.0.0.1", 5601)
LISTEN = ("127.0.0.1", int(os.environ.get("MELON_STATUS_PORT", "8080")))
UNITS = ["melon-jack", "melon-modhost", "melon-pedald", "melon-bench"]
STATIC = {"/branding/": os.path.join(HERE, "branding"), "/fonts/": os.path.join(HERE, "fonts")}
CTYPES = {".svg": "image/svg+xml", ".png": "image/png", ".ttf": "font/ttf", ".woff2": "font/woff2",
          ".txt": "text/plain; charset=utf-8"}
# remote API ops the page may send as they are (see melon_pedald/remote.py)
PEDAL_OPS = {"set", "bypass", "load_plugin", "add_block", "remove_block", "move_block", "block_on",
             "select_block", "load_preset", "save_preset", "get",
             "wifi_status", "wifi_scan", "wifi_connect", "wifi_forget", "audio_set",
             "place_block", "path_add", "path_remove", "path_io", "branches", "branch_remove"}


def read_kv(path):
    out = {}
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    out[k.strip()] = v.strip().strip('"').strip("'")
    except OSError:
        pass
    return out


def read_text(path, default=""):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return default


class PedalLink:
    """Keeps one connection to melon-pedald and remembers the latest event of each kind."""

    def __init__(self):
        self.lock = threading.Lock()
        self.sock = None
        self.latest = {}
        self.errors = []
        self.error_id = 0
        self.result_id = 0
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        while True:
            try:
                s = socket.create_connection(PEDAL_ADDR, timeout=3)
                s.settimeout(None)
                with self.lock:
                    self.sock = s
                self.send({"op": "hello", "app": "studiofx-status", "proto": 1})
                buf = b""
                while True:
                    chunk = s.recv(65536)
                    if not chunk:
                        break
                    buf += chunk
                    while b"\n" in buf:
                        line, buf = buf.split(b"\n", 1)
                        self._event(line)
            except OSError:
                pass
            with self.lock:
                self.sock = None
                self.latest = {}
            time.sleep(2)

    def _event(self, line):
        try:
            msg = json.loads(line)
        except ValueError:
            return
        ev = msg.get("ev")
        if not ev:
            return
        with self.lock:
            st = self.latest.get("state")
            if ev == "error":
                self.error_id += 1
                self.errors = (self.errors + [{"id": self.error_id, "t": time.time(),
                                               "msg": msg.get("msg", "")}])[-5:]
            elif ev == "param":
                # a knob, MIDI or the phone moved a parameter of the selected block: keep the page in step
                if st and st.get("gen") == msg.get("gen"):
                    vals = st.get("values") or []
                    i = msg.get("i")
                    if isinstance(i, int) and 0 <= i < len(vals):
                        vals[i] = msg.get("v")
            elif ev == "bypass":
                if st:
                    st["bypass"] = bool(msg.get("on"))
            elif ev == "wifi":
                # each Wi-Fi message carries only the fields that changed (melon_pedald/wifi.py): merge them
                w = self.latest.setdefault("wifi", {})
                for k, v in msg.items():
                    if k == "ev":
                        continue
                    if k == "result" and v:
                        self.result_id += 1
                        v = dict(v, id=self.result_id)
                    w[k] = v
            else:
                self.latest[ev] = msg

    def send(self, msg):
        with self.lock:
            s = self.sock
        if not s:
            return False
        try:
            s.sendall((json.dumps(msg) + "\n").encode())
            return True
        except OSError:
            return False

    def snapshot(self):
        with self.lock:
            return {"connected": self.sock is not None, "latest": json.loads(json.dumps(self.latest)),
                    "errors": [e for e in self.errors if time.time() - e["t"] < 20]}


def cpu_info():
    model = ""
    for line in read_text("/proc/cpuinfo").splitlines():
        if line.startswith("model name"):
            model = line.split(":", 1)[1].strip()
            break
    cpus = read_kv("/run/melon-studiofx/cpus.env")
    uname = platform.uname()
    rt = os.path.exists("/sys/kernel/realtime") or "PREEMPT_RT" in uname.version
    return {"model": model or uname.machine, "threads": os.cpu_count(), "kernel": uname.release, "rt": rt,
            "audio_cpus": cpus.get("AUDIO_CPUS", ""), "ctrl_cpus": cpus.get("CTRL_CPUS", "")}


_units_cache = {"t": 0, "v": {}}


def unit_states():
    if time.time() - _units_cache["t"] < 2:
        return _units_cache["v"]
    v = {}
    try:
        out = subprocess.run(["systemctl", "is-active"] + UNITS, capture_output=True, text=True, timeout=3).stdout
        v = dict(zip(UNITS, out.split()))
    except (OSError, subprocess.SubprocessError):
        pass
    _units_cache.update(t=time.time(), v=v)
    return v


def storage():
    persistence = read_text("/run/melon-studiofx/persistence", "unknown")
    try:
        u = shutil.disk_usage("/data")
        free, total = u.free, u.total
    except OSError:
        free = total = 0

    def count(folder):
        n = 0
        for _root, _dirs, files in os.walk(folder):
            n += len(files)
        return n

    return {"persistence": persistence, "free_mb": free // 2**20, "total_mb": total // 2**20,
            "nam": count("/data/media/NAM"), "ir": count("/data/media/IR")}


def bench_info():
    path = "/data/plugin_costs.json"
    info = {"done": os.path.exists(path), "when": None, "plugins": 0, "log": []}
    if info["done"]:
        info["when"] = time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(path)))
        try:
            with open(path) as f:
                data = json.load(f)
            info["plugins"] = len(data.get("plugins") or {})
            info["buffer"] = data.get("buffer")
        except (OSError, ValueError):
            pass
    # the log of the last run: /run (this boot) or the newest copy in /data/logs
    log = "/run/melon-studiofx/bench.log"
    if not os.path.exists(log):
        try:
            old = sorted(f for f in os.listdir("/data/logs") if f.startswith("bench-"))
            log = os.path.join("/data/logs", old[-1]) if old else log
        except OSError:
            pass
    lines = read_text(log).splitlines()
    info["log"] = lines[-4:]
    info["exit"] = None
    for line in reversed(lines):
        if line.startswith("benchmark finished (exit "):
            try:
                info["exit"] = int(line.split("(exit ", 1)[1].split(")", 1)[0])
            except (IndexError, ValueError):
                pass
            break
    # the line that says why, for a failed run
    errs = [x for x in lines if x and not x.startswith(("benchmark ", "audio:", "cpu:", " ")) and
            any(w in x for w in ("Error", "error", "No LV2", "cannot", "can't", "not ", "fail", "Traceback"))]
    info["error"] = errs[-1][:160] if errs else ""
    return info


def status(link):
    audio = read_kv("/run/melon-pedal/audio.env")
    lat = None
    try:
        lat = round(1000 * int(audio["JACK_PERIOD"]) * int(audio["JACK_NPERIODS"]) / int(audio["JACK_RATE"]), 1)
    except (KeyError, ValueError, ZeroDivisionError):
        pass
    return {
        "version": read_text("/etc/melon-studiofx-version", "dev"),
        "host": platform.node(),
        "audio": {"card": audio.get("MELON_CARD", ""), "info": audio.get("MELON_CARD_INFO", ""),
                  "rate": audio.get("JACK_RATE"), "period": audio.get("JACK_PERIOD"),
                  "nperiods": audio.get("JACK_NPERIODS"), "buffer_ms": lat},
        "units": unit_states(),
        "cpu": cpu_info(),
        "storage": storage(),
        "bench": bench_info(),
        "pedal": link.snapshot(),
    }


AUDIO_CONF_DIR = "/data/config/audio.d"     # = /etc/melon-pedal/audio.d (symlink made by data-setup)
DEFAULTS = "/data/config/melon-pedal"      # = /etc/default/melon-pedal
PERIODS = (64, 128, 256, 512, 1024)


def set_kv(path, values):
    """Sets KEY=value lines in a shell-style settings file (keeps every other line and comment)."""
    lines = []
    try:
        with open(path) as f:
            lines = f.read().splitlines()
    except OSError:
        pass
    left = dict(values)
    for n, line in enumerate(lines):
        key = line.split("=", 1)[0].strip()
        if not line.lstrip().startswith("#") and key in left:
            lines[n] = f"{key}={left.pop(key)}"
    lines += [f"{k}={v}" for k, v in left.items()]
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.write("\n".join(lines) + "\n")
    os.replace(tmp, path)


def set_buffer(period, nperiods):
    """JACK buffer for the interface in use (remembered per interface), then restart the audio."""
    if period not in PERIODS or nperiods not in (2, 3):
        return False
    card = read_kv("/run/melon-pedal/audio.env").get("MELON_CARD", "")
    if card and card != "none" and "/" not in card:
        path = os.path.join(AUDIO_CONF_DIR, card + ".conf")
        if not os.path.exists(path):
            with open(path, "w") as f:
                f.write(f"# {card}: settings written by the Melon StudioFX GUI (System > Audio interface)\n")
        set_kv(path, {"PERIOD": period, "NPERIODS": nperiods})
    else:
        set_kv(DEFAULTS, {"JACK_PERIOD": period, "JACK_NPERIODS": nperiods})
    print(f"buffer: {period} x {nperiods} for {card or 'all interfaces'}", flush=True)
    sudo_systemctl("restart", "--no-block", "melon-pedal.target")
    return True


def sudo_systemctl(*args):
    subprocess.Popen(["sudo", "-n", "/usr/bin/systemctl"] + list(args),
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def pedal_op(link, req):
    """Forwards one remote-API message from the page to melon-pedald (whitelisted ops only)."""
    if not isinstance(req, dict) or req.get("op") not in PEDAL_OPS:
        return False
    if req["op"] == "save_preset":
        req = {"op": "save_preset", "slot": int(req["slot"]), "name": str(req.get("name", ""))[:32]}
    elif req["op"] == "wifi_connect":
        pw = req.get("password")
        req = {"op": "wifi_connect", "ssid": str(req.get("ssid", ""))[:64], "hidden": bool(req.get("hidden")),
               "password": None if pw in (None, "") else str(pw)[:63]}
    # the Wi-Fi password never goes to the log
    print("pedal:", json.dumps(dict(req, password="***") if req.get("password") else req), flush=True)
    return link.send(req)


def action(link, req):
    a = req.get("action")
    if a == "preset":
        return link.send({"op": "load_preset", "slot": int(req["slot"])})
    if a == "bypass":
        return link.send({"op": "bypass"})
    if a == "block":
        return link.send({"op": "block_on", "b": int(req["b"])})
    if a == "select":
        return link.send({"op": "select_block", "b": int(req["b"])})
    if a == "buffer":
        return set_buffer(int(req["period"]), int(req["nperiods"]))
    if a == "bench":
        sudo_systemctl("start", "--no-block", "melon-bench.service")
        return True
    if a == "restart":
        sudo_systemctl("restart", "--no-block", "melon-pedal.target")
        return True
    if a in ("poweroff", "reboot"):
        sudo_systemctl(a)
        return True
    return False


class Handler(BaseHTTPRequestHandler):
    link = None

    def log_message(self, *args):
        pass

    def _send(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            with open(os.path.join(HERE, "index.html"), "rb") as f:
                self._send(200, f.read(), "text/html; charset=utf-8")
        elif self.path == "/api/status":
            self._send(200, json.dumps(status(self.link)).encode(), "application/json")
        elif self._static():
            pass
        else:
            self._send(404, b"not found", "text/plain")

    def _static(self):
        for prefix, folder in STATIC.items():
            if self.path.startswith(prefix):
                name = os.path.basename(self.path[len(prefix):].split("?", 1)[0])   # no sub-folders, no ".."
                path = os.path.join(folder, name)
                if name and os.path.isfile(path):
                    with open(path, "rb") as f:
                        body = f.read()
                    ctype = CTYPES.get(os.path.splitext(name)[1].lower(), "application/octet-stream")
                    self.send_response(200)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Cache-Control", "max-age=86400")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return True
        return False

    def do_POST(self):
        if self.path not in ("/api/action", "/api/pedal"):
            return self._send(404, b"not found", "text/plain")
        try:
            n = int(self.headers.get("Content-Length", "0"))
            req = json.loads(self.rfile.read(n) or b"{}")
            ok = pedal_op(self.link, req) if self.path == "/api/pedal" else action(self.link, req)
        except (ValueError, KeyError, TypeError):
            ok = False
        self._send(200, json.dumps({"ok": bool(ok)}).encode(), "application/json")


def main():
    Handler.link = PedalLink()
    server = ThreadingHTTPServer(LISTEN, Handler)
    print(f"Melon StudioFX status page on http://{LISTEN[0]}:{LISTEN[1]}")
    server.serve_forever()


if __name__ == "__main__":
    main()
