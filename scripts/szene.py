"""Animierte Szenen: Eine Webseite wird Bild fuer Bild in ein Video verwandelt. Braucht nur Edge oder Chrome."""
import base64
import json
import math
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

from basis import Fehler, ffmpeg, load, show, tool
from klang import effect_file

ROOT = Path(__file__).resolve().parent.parent
SCENES = ROOT / "programm" / "szenen"
SHAPES = {"long": (1920, 1080), "short": (1080, 1920), "square": (1080, 1080), "portrait": (1080, 1350)}
HIDDEN = {"creationflags": 0x08000000} if os.name == "nt" else {}


def browsers():
    """Edge und Chrome an den ueblichen Stellen."""
    spots = [os.environ.get("CUTPILOT_BROWSER")]
    spots += [shutil.which(n) for n in ("msedge", "google-chrome", "chrome", "chromium", "chromium-browser", "brave-browser")]
    if os.name == "nt":
        for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
            if base:
                spots += [f"{base}\\Microsoft\\Edge\\Application\\msedge.exe", f"{base}\\Google\\Chrome\\Application\\chrome.exe"]
    if sys.platform == "darwin":
        spots += ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"]
    return [p for p in spots if p and Path(p).is_file()]


class Page:
    """Eine Seite im unsichtbaren Browser, gesteuert ueber dessen Entwickler-Schnittstelle."""

    def __init__(self, port):
        ask = urllib.request.Request(f"http://127.0.0.1:{port}/json/new?about:blank", method="PUT")
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(ask, timeout=20) as answer:
            link = json.loads(answer.read())["webSocketDebuggerUrl"]
        self.count, self.rest, self.events = 0, b"", []
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=60)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        key = base64.b64encode(secrets.token_bytes(16)).decode()
        self.sock.sendall((f"GET {link.split(str(port), 1)[1]} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                           f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        while b"\r\n\r\n" not in self.rest:
            self.rest += self.more()
        head, self.rest = self.rest.split(b"\r\n\r\n", 1)
        if b" 101 " not in head.split(b"\r\n")[0]:
            raise Fehler("Der Browser lässt sich nicht steuern.")

    def more(self):
        data = self.sock.recv(1 << 20)
        if not data:
            raise Fehler("Der Browser hat sich unerwartet beendet.")
        return data

    def take(self, n):
        parts, have = [self.rest], len(self.rest)
        while have < n:
            parts.append(self.more())
            have += len(parts[-1])
        whole = b"".join(parts)
        self.rest = whole[n:]
        return whole[:n]

    def message(self):
        out = b""
        while True:
            a, b = self.take(2)
            long = b & 127
            if long == 126:
                long = int.from_bytes(self.take(2), "big")
            elif long == 127:
                long = int.from_bytes(self.take(8), "big")
            data = self.take(long)
            if a & 15 == 8:
                raise Fehler("Der Browser hat die Verbindung beendet.")
            if a & 15 in (9, 10):
                continue
            out += data
            if a & 128:
                return json.loads(out)

    def call(self, method, **params):
        self.count += 1
        data = json.dumps({"id": self.count, "method": method, "params": params}).encode()
        mask = secrets.token_bytes(4)
        size = len(data)
        head = bytes([129]) + (bytes([128 | size]) if size < 126 else bytes([254]) + size.to_bytes(2, "big") if size < 65536
                               else bytes([255]) + size.to_bytes(8, "big"))
        stretched = (mask * (size // 4 + 1))[:size]
        self.sock.sendall(head + mask + (int.from_bytes(data, "big") ^ int.from_bytes(stretched, "big")).to_bytes(size, "big"))
        while True:
            got = self.message()
            if got.get("id") == self.count:
                if "error" in got:
                    raise Fehler(f"Browser: {got['error'].get('message')}")
                return got["result"]
            self.events.append(got.get("method"))

    def run(self, code):
        got = self.call("Runtime.evaluate", expression=code, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in got:
            d = got["exceptionDetails"]
            raise Fehler(f"Fehler in der Szene: {(d.get('exception') or {}).get('description') or d.get('text')}"[:900])
        return got["result"].get("value")


class Browser:
    def __enter__(self):
        spots = browsers()
        if not spots:
            raise Fehler("Für Szenen braucht Cut Pilot Edge oder Chrome. Unter Windows ist Edge normalerweise schon da.")
        self.box = tempfile.mkdtemp(prefix="cutpilot-szene-")
        # ohne Internet, damit eine Szene nichts nachladen oder verschicken kann
        cmd = [spots[0], "--headless=new", "--remote-debugging-port=0", f"--user-data-dir={self.box}", "--no-first-run", "--no-default-browser-check",
               "--disable-extensions", "--mute-audio", "--hide-scrollbars", "--allow-file-access-from-files", "--host-resolver-rules=MAP * ~NOTFOUND",
               "--proxy-server=direct://", "--disable-background-timer-throttling", "--disable-renderer-backgrounding", "--disable-backgrounding-occluded-windows",
               "--force-color-profile=srgb", "--disable-background-networking", "--disable-component-update", "about:blank"]
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            cmd.insert(1, "--no-sandbox")
        self.p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **HIDDEN)
        note, stop = Path(self.box) / "DevToolsActivePort", time.time() + 40
        while time.time() < stop:
            try:
                self.port = int(note.read_text().split()[0])
                return self
            except (OSError, ValueError, IndexError):
                time.sleep(0.05)
        self.__exit__()
        raise Fehler("Der Browser ist nicht gestartet.")

    def __exit__(self, *_):
        self.p.kill()
        self.p.wait()
        for _ in range(20):  # Windows gibt die Dateien erst kurz danach frei
            shutil.rmtree(self.box, ignore_errors=True)
            if not Path(self.box).exists():
                break
            time.sleep(0.1)


def templates():
    out = []
    for f in sorted(SCENES.glob("*.html")):
        m = re.search(r'<script type="application/json" id="vorlage">(.*?)</script>', f.read_text("utf-8"), re.S)
        if m:
            out.append({"id": f.stem, **json.loads(m[1])})
    return sorted(out, key=lambda x: x.get("reihe", 99))


def find(what):
    if what.startswith("vorlage:"):
        path = SCENES / f"{what[8:]}.html"
        if not re.fullmatch(r"[\w-]+", what[8:]) or not path.is_file():
            raise Fehler(f"Die Vorlage {what[8:]!r} gibt es nicht. Es gibt: " + ", ".join(t["id"] for t in templates()))
        return path, next((t for t in templates() if t["id"] == what[8:]), {})
    path = Path(what).resolve()
    if path.suffix.lower() not in (".html", ".htm") or not path.is_file():
        raise Fehler(f"Szene nicht gefunden: {path}. Erwartet wird eine .html-Datei oder vorlage:NAME.")
    return path, {}


def open_page(browser, path, size, data, seconds, clear, scale=1.0):
    page = Page(browser.port)
    page.call("Page.enable")
    page.call("Runtime.enable")
    page.call("Emulation.setDeviceMetricsOverride", width=size[0], height=size[1], deviceScaleFactor=scale, mobile=False)
    if clear:
        page.call("Emulation.setDefaultBackgroundColorOverride", color={"r": 0, "g": 0, "b": 0, "a": 0})
    about = {"daten": data, "dauer": seconds, "breite": size[0], "hoehe": size[1], "ordner": SCENES.parent.as_uri(), "durchsichtig": clear}
    kit = (SCENES / "baukasten.js").read_text("utf-8")
    page.call("Page.addScriptToEvaluateOnNewDocument", source=f"window.__szene={json.dumps(about)};\n{kit}")
    page.call("Page.navigate", url=path.as_uri())
    stop = time.time() + 60
    while page.run("document.readyState") != "complete" or page.run("location.href") == "about:blank":
        if time.time() > stop:
            raise Fehler("Die Szene laedt nicht.")
        time.sleep(0.03)
    page.run("__uhr.bereit()")
    bad = page.run("__uhr.fehler")
    if bad:
        raise Fehler("Fehler in der Szene: " + " | ".join(bad)[:900])
    return page


def picture(page, clear, quality=92):
    how = {"format": "png"} if clear else {"format": "jpeg", "quality": quality}
    return base64.b64decode(page.call("Page.captureScreenshot", optimizeForSpeed=True, **how)["data"])


COLOR = ["-vf", "scale=in_color_matrix=bt601:in_range=pc:out_color_matrix=bt709:out_range=tv,format=yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]


def film(what, target, size=(1920, 1080), seconds=None, data=None, fps=30, clear=None, scale=1.0, tell=True, silent=False):
    path, about = find(what)
    data = {**{k: v.get("wert") for k, v in (about.get("felder") or {}).items()}, **(data or {})}
    seconds = float(seconds or about.get("dauer") or 5)
    clear = bool(about.get("durchsichtig")) if clear is None else clear
    if not 0.2 <= seconds <= 180:
        raise Fehler("Eine Szene dauert 0.2 bis 180 Sekunden. Längere Videos aus mehreren Szenen zusammensetzen.")
    target = Path(target)
    if target.suffix.lower() != (".mov" if clear else ".mp4"):
        raise Fehler("Durchsichtige Szenen enden auf .mov, normale auf .mp4.")
    target.parent.mkdir(parents=True, exist_ok=True)
    frames = max(1, round(seconds * fps))
    crew = 1 if frames < 45 else max(1, min(4, (os.cpu_count() or 2)))
    cuts = [round(i * frames / crew) for i in range(crew + 1)]
    done, bad, lock, tones = [0], [], threading.Lock(), []
    with tempfile.TemporaryDirectory(prefix="cutpilot-") as box:
        box = Path(box)
        kind = ["-f", "image2pipe", "-c:v", "png" if clear else "mjpeg"]
        code = ["-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", "-q:v", "9"] if clear else \
            [*COLOR, "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-video_track_timescale", "90000"]

        def work(k):
            # Jeder bekommt seinen eigenen Browser: Seiten im Hintergrund liefern manchmal kein Bild
            try:
                with Browser() as browser:
                    draw(k, browser)
            except Fehler as e:
                bad.append(e)

        def draw(k, browser):
            p = None
            try:
                page = open_page(browser, path, size, data, seconds, clear, scale)
                p = subprocess.Popen([tool("ffmpeg"), "-v", "error", "-y", *kind, "-framerate", str(fps), "-i", "-", *code, str(box / f"{k}{target.suffix}")],
                                     stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, **HIDDEN)
                if cuts[k]:
                    page.run(f"__uhr.vor({cuts[k]},{fps})")
                for i in range(cuts[k], cuts[k + 1]):
                    if bad:
                        break
                    page.run(f"__uhr.auf({i / fps})")
                    p.stdin.write(picture(page, clear))
                    with lock:
                        done[0] += 1
                        if tell and done[0] % 15 == 0:
                            print(f"{done[0]} von {frames}: Szene", file=sys.stderr, flush=True)
                if k == crew - 1:
                    tones.extend(page.run("__uhr.toene") or [])
                    wrong = page.run("__uhr.fehler")
                    if wrong:
                        raise Fehler("Fehler in der Szene: " + " | ".join(wrong)[:900])
                p.stdin.close()
                note = p.stderr.read().decode("utf-8", "replace")
                if p.wait():
                    raise Fehler(f"FFmpeg: {note[-600:]}")
            except (Fehler, OSError, ValueError, KeyError) as e:
                bad.append(e)
                if p and p.poll() is None:
                    p.kill()

        team = [threading.Thread(target=work, args=(k,)) for k in range(crew)]
        for t in team:
            t.start()
        for t in team:
            t.join()
        if bad:
            raise bad[0] if isinstance(bad[0], Fehler) else Fehler(f"Szene fehlgeschlagen: {type(bad[0]).__name__}: {bad[0]}")
        (box / "liste.txt").write_text("".join(f"file '{k}{target.suffix}'\n" for k in range(crew)), encoding="utf-8")
        tones = [] if silent else [t for t in tones if 0 <= t["t"] < seconds]
        inputs, graph = [], ""
        for i, t in enumerate(tones):
            inputs += ["-i", effect_file(t["name"])]
            graph += f"[{i + 1}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={t['db']}dB,adelay={round(t['t'] * 1000)}:all=1[a{i}];"
        sound = ["-an"]
        if tones:
            graph += "".join(f"[a{i}]" for i in range(len(tones))) + f"amix={len(tones)}:normalize=0,alimiter=limit=0.9,apad,atrim=0:{frames / fps}[a]"
            sound = ["-filter_complex", graph, "-map", "0:v", "-map", "[a]", "-c:a", "pcm_s16le" if clear else "aac", *([] if clear else ["-b:a", "192k"])]
        part = target.with_name(target.stem + ".teil" + target.suffix)
        ffmpeg("-y", "-f", "concat", "-safe", "0", "-i", box / "liste.txt", *inputs, *sound, "-c:v", "copy", *([] if clear else ["-movflags", "+faststart"]), part)
        os.replace(part, target)
    return {"file": str(target), "seconds": round(frames / fps, 3), "size": list(size), "transparent": clear, "sound": bool(tones)}


def sheet(what, target, times, size=(1920, 1080), seconds=None, data=None, clear=None):
    """Einzelne Bilder nebeneinander, dazu Hinweise auf Text am Rand oder zu kleine Schrift."""
    path, about = find(what)
    data = {**{k: v.get("wert") for k, v in (about.get("felder") or {}).items()}, **(data or {})}
    seconds = float(seconds or about.get("dauer") or 5)
    clear = bool(about.get("durchsichtig")) if clear is None else clear
    times = times or [round(seconds * k, 2) for k in (0.04, 0.12, 0.25, 0.4, 0.55, 0.7, 0.85, 0.97)]
    notes = []
    with tempfile.TemporaryDirectory(prefix="cutpilot-") as box, Browser() as browser:
        page = open_page(browser, path, size, data, seconds, False, 0.5)
        if clear:
            page.run("document.documentElement.style.background='repeating-conic-gradient(#667 0 25%,#889 0 50%) 0 0/60px 60px'")
        last = 0
        for i, t in enumerate(sorted(times)):
            if t > last + 1 / 30:
                page.run(f"__uhr.strecke({last},{t},30)")
            page.run(f"__uhr.auf({t})")
            last = t
            Path(box, f"{i:02d}.jpg").write_bytes(picture(page, False, 88))
            notes += [f"{t:.2f} s: {n}" for n in page.run("__uhr.pruefen()")]
        wide = 4 if size[0] >= size[1] else 6
        wide = min(wide, len(times))
        ffmpeg("-y", "-framerate", "1", "-i", Path(box, "%02d.jpg"), "-vf", f"scale={480 if size[0] >= size[1] else 300}:-2,tile={wide}x{math.ceil(len(times) / wide)}:padding=6:color=0x888888",
               "-frames:v", "1", "-q:v", "3", target)
    return {"picture": str(target), "times": sorted(times), "notes": list(dict.fromkeys(notes))[:20]}


def cmd_szene(a):
    if a.was == "liste":
        return show([{"vorlage": t["id"], "name": t["name"], "fuer": t["fuer"], "dauer": t["dauer"], "durchsichtig": bool(t.get("durchsichtig")),
                      "daten": {k: v.get("wert") for k, v in (t.get("felder") or {}).items()}} for t in templates()])
    data = None
    if a.daten:
        data = json.loads(a.daten) if a.daten.lstrip().startswith("{") else load(a.daten)
        if not isinstance(data, dict):
            raise Fehler("--daten ist ein JSON-Objekt.")
    size = SHAPES[a.format]
    if a.groesse:
        m = re.fullmatch(r"(\d{2,4})x(\d{2,4})", a.groesse)
        if not m or int(m[1]) % 2 or int(m[2]) % 2:
            raise Fehler("--groesse sieht so aus: 1920x1080, beide Zahlen gerade.")
        size = int(m[1]), int(m[2])
    clear = True if a.durchsichtig else None
    name = a.was[8:] if a.was.startswith("vorlage:") else Path(a.was).stem
    if a.bilder is not None:
        times = [float(x) for x in a.bilder.split(",") if x.strip()] if a.bilder else None
        target = Path(a.ziel).resolve() if a.ziel else Path.cwd() / f"{name}-bilder.jpg"
        return show(sheet(a.was, target, times, size, a.dauer, data, clear))
    see = clear or bool(find(a.was)[1].get("durchsichtig"))
    target = Path(a.ziel).resolve() if a.ziel else Path.cwd() / f"{name}{'.mov' if see else '.mp4'}"
    if target.exists() and not a.ersetzen:
        raise Fehler(f"{target.name} gibt es schon. Anderes --ziel oder --ersetzen angeben.")
    return show(film(a.was, target, size, a.dauer, data, a.fps, see, silent=a.ohne_ton))


