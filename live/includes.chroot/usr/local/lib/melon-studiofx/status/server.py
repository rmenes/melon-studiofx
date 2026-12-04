#!/usr/bin/env python3
"""Melon StudioFX status page (v0.1): http://127.0.0.1:8080, shown full screen by the kiosk.

Shows the audio interface, the pedal (preset, chain, DSP load), the computer and the benchmark,
and offers a few actions: load a preset, bypass, block on/off, re-run the benchmark, restart audio, power off.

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
        if not ev or ev == "param":
            return
        with self.lock:
            if ev == "error":
                self.errors = (self.errors + [{"t": time.time(), "msg": msg.get("msg", "")}])[-5:]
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
            return {"connected": self.sock is not None, "latest": dict(self.latest),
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
    info["log"] = read_text("/run/melon-studiofx/bench.log").splitlines()[-4:]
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


def sudo_systemctl(*args):
    subprocess.Popen(["sudo", "-n", "/usr/bin/systemctl"] + list(args),
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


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
        else:
            self._send(404, b"not found", "text/plain")

    def do_POST(self):
        if self.path != "/api/action":
            return self._send(404, b"not found", "text/plain")
        try:
            n = int(self.headers.get("Content-Length", "0"))
            req = json.loads(self.rfile.read(n) or b"{}")
            ok = action(self.link, req)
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
