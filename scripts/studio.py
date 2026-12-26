"""Das Programm Cut Pilot: ein kleiner Dienst nur auf diesem Rechner, dazu ein eigenes Fenster.

Der Plan (plan.json) ist die einzige Wahrheit. Handgriffe im Fenster und Claude aendern dieselbe Datei.
"""
import copy
import hashlib
import json
import os
import re
import secrets
import shutil
import signal
import socketserver
import struct
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import bauen
import bearbeiten
import effekte as fx
import elevenlabs as eleven
from basis import HOME, Fehler, clock, ffmpeg, load, probe, run, save, tool
from klang import NAMES, effect_file
from musik import STYLES
from schluessel import change_settings, get_key, has_key, set_key, settings
from szene import browsers, templates
from tonspuren import levels, roles

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "programm"
STORE = HOME / "projekte"
MEDIA = HOME / "vorschau"
VIDEO = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v", ".ts", ".flv", ".wmv", ".mts"}
PICTURE = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}
SOUND = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac", ".opus"}
MODEL = {".stl", ".obj", ".glb", ".gltf", ".3mf", ".blend", ".fbx"}
QUIET = {"creationflags": 0x08000000} if os.name == "nt" else {}  # kein schwarzes Fenster unter Windows


def kind_of(path):
    end = Path(path).suffix.lower()
    return "video" if end in VIDEO else "bild" if end in PICTURE else "ton" if end in SOUND else "modell" if end in MODEL else None


# ---------------------------------------------------------------- Dateiangaben merken

SEEN = {}


def quick_probe(path):
    path = Path(path)
    if not path.is_file():
        raise Fehler(f"Datei nicht gefunden: {path}")
    info = path.stat()
    key = (str(path.resolve()), info.st_mtime_ns, info.st_size)
    if key not in SEEN:
        SEEN[key] = probe(path)
    return dict(SEEN[key])


bauen.probe = quick_probe

if os.name == "nt":
    class QuietPopen(subprocess.Popen):
        """Ohne Konsole gestartet wuerde sonst jeder FFmpeg-Aufruf kurz ein schwarzes Fenster zeigen."""

        def __init__(self, *args, **more):
            more["creationflags"] = more.get("creationflags", 0) | 0x08000000
            super().__init__(*args, **more)

    subprocess.Popen = QuietPopen


# ---------------------------------------------------------------- Vorschaudateien

class Media:
    """Macht im Hintergrund kleine Fassungen, die das Fenster fluessig abspielen kann."""

    def __init__(self):
        self.items, self.lock, self.gate = {}, threading.Lock(), threading.Semaphore(2)

    def add(self, path):
        path = Path(path).resolve()
        info = path.stat()
        name = hashlib.sha256(f"3|{path}|{info.st_mtime_ns}|{info.st_size}".encode()).hexdigest()[:20]
        with self.lock:
            if name in self.items:
                return self.items[name]
            item = self.items[name] = {"id": name, "path": str(path), "name": path.name, "kind": kind_of(path), "ready": False,
                                       "part": 0.0, "error": None}
        threading.Thread(target=self.work, args=(item,), daemon=True).start()
        return item

    def folder(self, item):
        return MEDIA / item["id"]

    def work(self, item):
        with self.gate:
            try:
                self.prepare(item)
                item["ready"] = True
            except Exception as e:
                item["error"] = str(e)[-300:] if isinstance(e, Fehler) else f"{type(e).__name__}: {e}"

    def prepare(self, item):
        box, path = self.folder(item), Path(item["path"])
        info = quick_probe(path)
        item.update(duration=info["duration"], width=info.get("width"), height=info.get("height"), sound=bool(info["audio_tracks"]))
        if (box / "fertig.json").is_file():
            item.update(load(box / "fertig.json"))
            return
        box.mkdir(parents=True, exist_ok=True)
        extra = {}
        if item["kind"] == "bild":
            ffmpeg("-y", "-i", path, "-frames:v", "1", "-update", "1", "-vf", "scale='min(1280,iw)':-2,format=rgba", box / "bild.png")
            extra["file"] = "bild.png"
        elif item["kind"] == "ton":
            ffmpeg("-y", "-i", path, "-vn", "-ac", "2", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", box / "ton.m4a")
            extra.update(file="ton.m4a", waves=self.waves(path, 0))
        elif item["kind"] == "video":
            clear = info["codec"] in ("prores", "qtrle", "png", "vp9", "vp8") and path.suffix.lower() in (".mov", ".webm") and self.see_through(path)
            if clear:
                self.film(item, info, ["-an", "-vf", "scale='min(720,iw)':-2,format=yuva420p", "-c:v", "libvpx-vp9", "-crf", "34",
                                       "-b:v", "0", "-deadline", "realtime", "-cpu-used", "7", "-auto-alt-ref", "0", "-g", "15"], box / "bild.webm")
                extra.update(file="bild.webm", clear=True)
            else:
                track = roles(path)["use"] if info["audio_tracks"] > 1 else 0
                mixed = bauen.mixdown(path, None) if info["audio_tracks"] > 1 else None
                sound = ["-i", str(mixed), "-map", "0:v:0", "-map", "1:a:0"] if mixed else \
                    ["-map", "0:v:0", *(["-map", f"0:a:{track}"] if info["audio_tracks"] else [])]
                # viele Schluesselbilder, damit Springen in der Timeline sofort geht
                self.film(item, info, [*sound, "-vf", "scale=-2:'min(540,ih)',fps='min(30,source_fps)',format=yuv420p", "-c:v", "libx264",
                                       "-preset", "ultrafast", "-crf", "27", "-g", "12", "-c:a", "aac", "-b:a", "128k", "-ac", "2",
                                       "-movflags", "+faststart"], box / "film.mp4")
                extra["file"] = "film.mp4"
                every = max(1.0, info["duration"] / 120)
                count = max(1, int(info["duration"] / every))
                ffmpeg("-y", "-i", box / "film.mp4", "-an", "-vf", f"fps=1/{every:.4f}:round=up,scale=-2:54,tile={count}x1", "-frames:v", "1",
                       "-update", "1", "-q:v", "5", box / "streifen.jpg")
                extra.update(strip=True, every=every, count=count)
                if info["audio_tracks"]:
                    extra["waves"] = self.waves(box / "film.mp4", 0)
        save(box / "fertig.json", extra)
        item.update(extra)

    @staticmethod
    def see_through(path):
        out, _ = run([tool("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=pix_fmt:stream_tags=alpha_mode",
                      "-of", "json", path])
        s = json.loads(out)["streams"][0]
        return "a" in re.sub(r"p\d+.*|gray", "", s.get("pix_fmt", "")) or (s.get("tags") or {}).get("alpha_mode") == "1"

    @staticmethod
    def waves(path, track):
        db = levels(path, track, 0.1)
        return [max(0, min(9, round((x + 52) / 5))) for x in db]

    @staticmethod
    def film(item, info, args, target):
        part = target.with_name("halb-" + target.name)
        cmd = [tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-nostats", "-progress", "pipe:1", "-y", "-i", item["path"],
               *map(str, args), str(part)]
        with subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                              encoding="utf-8", errors="replace", **QUIET) as p:
            tail = []
            reader = threading.Thread(target=lambda: tail.extend(p.stderr.readlines()[-20:]), daemon=True)
            reader.start()
            for line in p.stdout:
                if line.startswith("out_time_us=") and line[12:].strip().isdigit():
                    item["part"] = min(0.99, int(line[12:]) / 1e6 / max(0.1, info["duration"]))
            p.wait()
            reader.join(2)
        if p.returncode:
            raise Fehler("Vorschau fehlgeschlagen: " + "".join(tail)[-250:])
        os.replace(part, target)


# ---------------------------------------------------------------- Projekte

FORMATS = ("long", "short", "square", "portrait")


def films_folder():
    for name in ("Videos", "Movies"):
        if (Path.home() / name).is_dir():
            return Path.home() / name / "Cut Pilot"
    return Path.home() / "Cut Pilot"


class Project:
    def __init__(self, box):
        self.box = Path(box)
        self.lock = threading.RLock()
        self.meta = load(self.box / "projekt.json")
        self.chat = load(self.box / "chat.json") if (self.box / "chat.json").is_file() else []
        self.steps = [f for f in sorted((self.box / "verlauf").glob("*.json"))]
        self.spot = len(self.steps) - 1
        self.problem, self.view, self.seen = None, None, None
        self.claude, self.job, self.version = None, None, 0
        self.now = ""

    @property
    def file(self):
        return self.box / "plan.json"

    def touch(self):
        self.version += 1

    def raw(self):
        return load(self.file)

    def read(self, raw=None):
        """Plan pruefen und die Zeiten berechnen."""
        if raw is None:
            return bauen.read_plan(self.file)
        handle, name = tempfile.mkstemp(prefix="pruefen-", suffix=".json", dir=self.box)
        os.close(handle)
        try:
            save(name, raw)
            return bauen.read_plan(name)
        finally:
            os.unlink(name)

    def remember(self):
        """Stand fuer Rueckgaengig ablegen."""
        text = self.file.read_text(encoding="utf-8")
        if self.steps and self.spot >= 0 and self.steps[self.spot].read_text(encoding="utf-8") == text:
            return
        for old in self.steps[self.spot + 1:]:
            old.unlink(missing_ok=True)
        self.steps = self.steps[:self.spot + 1]
        number = int(self.steps[-1].stem) + 1 if self.steps else 1
        target = self.box / "verlauf" / f"{number:06d}.json"
        target.parent.mkdir(exist_ok=True)
        target.write_text(text, encoding="utf-8")
        self.steps.append(target)
        for old in self.steps[:-200]:
            old.unlink(missing_ok=True)
        self.steps = self.steps[-200:]
        self.spot = len(self.steps) - 1

    def check(self):
        """Hat jemand (Claude) den Plan geaendert? Dann neu lesen."""
        with self.lock:
            try:
                mark = self.file.stat().st_mtime_ns
            except FileNotFoundError:
                self.problem = "plan.json fehlt."
                return
            if mark == self.seen:
                return
            self.seen = mark
            try:
                plan = self.read()
                self.view, self.problem = describe(plan, self.raw()), None
                self.remember()
            except Fehler as e:
                self.problem = str(e)
            except Exception as e:  # ein kaputter Plan darf das Programm nicht beenden
                self.problem = f"Der Plan laesst sich nicht lesen ({type(e).__name__}: {e})."
            self.touch()

    def edit(self, op):
        with self.lock:
            if self.claude:
                raise Fehler("Claude arbeitet gerade am Schnitt. Kurz warten oder auf Stopp klicken.")
            raw = self.raw()
            plan = self.read(copy.deepcopy(raw))
            picked = bearbeiten.apply(raw, plan, op)
            self.read(copy.deepcopy(raw))  # erst speichern, wenn der neue Plan gueltig ist
            save(self.file, raw)
            self.check()
            return picked

    def step(self, way):
        with self.lock:
            if self.claude:
                raise Fehler("Claude arbeitet gerade am Schnitt.")
            if not 0 <= self.spot + way < len(self.steps):
                return
            self.spot += way
            self.file.write_text(self.steps[self.spot].read_text(encoding="utf-8"), encoding="utf-8")
            self.check()

    def say(self, who, text, **more):
        self.chat.append({"who": who, "text": text, "time": int(time.time()), **more})
        self.chat = self.chat[-400:]
        save(self.box / "chat.json", self.chat)
        self.touch()


SHOWN = {}


def scene_of(path):
    """Mit welchen Angaben diese Szene gebaut wurde, damit man sie aendern kann."""
    note = Path(str(path) + ".szene.json")
    try:
        mark = note.stat().st_mtime_ns
        if SHOWN.get(str(note), (0,))[0] != mark:
            SHOWN[str(note)] = (mark, load(note))
        return SHOWN[str(note)][1]
    except (OSError, Fehler):
        return None


def describe(plan, raw):
    """Alles, was das Fenster zum Zeichnen braucht."""
    def media(path):
        return APP.media.add(path)["id"] if path and kind_of(path) in ("video", "bild", "ton") else None

    segs = []
    for i, s in enumerate(plan["segments"]):
        keep = {k: s.get(k) for k in ("kind", "start", "end", "speed", "at", "length", "layout", "x", "y", "zoom", "camera", "follow", "cam",
                                      "cam_height", "effects", "fade_in", "fade_out", "text", "background", "chapter", "overlap")}
        own = raw["segments"][i] if i < len(raw["segments"]) else None
        segs.append({**keep, "media": media(s["file"]) if s["kind"] != "background" else None, "raw": own, "freeze": "freeze" in s,
                     "reverse": bool(s.get("reverse")), "volume": s.get("volume_db", 0) if s["audio_file"] else None,
                     "transition": s.get("transition"), "scene": scene_of(s["file"]) if s["kind"] == "video" else None, "hud": s.get("hud") or [],
                     "limit": plan.info(s["file"])["duration"] if s["kind"] == "video" else None})
    layers = {}
    for kind in bearbeiten.LAYERS:
        mine = raw.get(kind) or []
        layers[kind] = []
        for i, o in enumerate(plan[kind]):
            item = {k: v for k, v in o.items() if k not in ("sound_chain", "keys")}
            if "file" in item:
                item["media"] = media(item["file"])
                item["name"], item["scene"] = Path(str(item["file"])).name, scene_of(item["file"])
                item["sfx"] = str(mine[i].get("file", "")) if i < len(mine) and str(mine[i].get("file", "")).startswith("sfx:") else None
                item["limit"] = quick_probe(item["file"])["duration"]
            item["keys"] = o.get("keys")
            item["raw"] = mine[i] if i < len(mine) else None
            layers[kind].append(item)
    music = plan.get("music")
    words = []
    if plan.get("captions"):
        most = (plan.get("caption_style") or {}).get("words") or (3 if plan["resolution"][1] > plan["resolution"][0] else 6)
        words = [{"at": g[0]["s"], "end": g[-1]["e"], "text": " ".join(w["w"] for w in g)} for g in bauen.groups(bauen.plan_words(plan), most) if g]
    return json.loads(json.dumps({
        "duration": plan["duration"], "fps": float(plan["fps"]), "size": plan["resolution"], "format": plan["format"], "segments": segs, **layers,
        "music": {**music, "media": media(music["file"]), "name": Path(str(music["file"])).name} if music else None,
        "captions": words, "caption_style": plan.get("caption_style") or {}, "effects": plan["effects"],
        "plan": {k: v for k, v in raw.items() if k not in ("segments", *bearbeiten.LAYERS)}}, default=str))


def new_project(paths, form, name, wish, idea=False):
    files = [Path(p).resolve() for p in paths]
    if idea and not wish.strip():
        raise Fehler("Schreib zuerst, worum es in dem Video gehen soll.")
    if not files and not idea:
        raise Fehler("Bitte zuerst ein Video hineinziehen.")
    for f in files:
        if not f.is_file():
            raise Fehler(f"Datei nicht gefunden: {f}")
        if kind_of(f) not in ("video", "bild"):
            raise Fehler(f"{f.name} ist kein Video. Musik und 3D-Modelle kannst du gleich im Projekt dazulegen.")
    if form not in FORMATS:
        raise Fehler("Dieses Format gibt es nicht.")
    name = (name or (files[0].stem if files else " ".join(wish.split()[:5]))).strip()[:60] or "Projekt"
    slug = re.sub(r"[^\w-]+", "-", name).strip("-")[:40] or "projekt"
    box = STORE / f"{time.strftime('%Y%m%d-%H%M%S')}-{slug}"
    box.mkdir(parents=True)
    segments = []
    for f in files:
        info = quick_probe(f)
        if kind_of(f) == "bild" or info["still"]:
            segments.append({"image": str(f), "duration": 3})
        elif not info["has_video"]:
            raise Fehler(f"{f.name} hat kein Bild.")
        else:
            segments.append({"source": str(f), "start": 0, "end": round(info["video_duration"] - 0.02, 3)})
    if not segments:
        segments.append({"background": "#130a2e", "duration": 3, "note": "Platzhalter, wird durch die Szenen ersetzt"})
    safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "-", name)
    out = films_folder() / f"{safe}.mp4"
    n = 2
    while out.exists() or any(load(p).get("output") == str(out) for p in STORE.glob("*/plan.json") if p.is_file()):
        out = films_folder() / f"{safe} {n}.mp4"
        n += 1
    save(box / "plan.json", {"format": form, "output": str(out), "segments": segments})
    save(box / "projekt.json", {"name": name, "files": [str(f) for f in files], "wish": wish, "made": int(time.time()), "session": None})
    return box.name


# ---------------------------------------------------------------- Claude

ORDERS = """Du bist der Cutter im Programm Cut Pilot. Links sieht die Person Vorschau und Timeline, rechts chattet sie mit dir.

- Der Schnittplan ist `plan.json` in deinem Arbeitsordner und gilt sofort: Jede gespeicherte Aenderung erscheint im Fenster. Aendere genau diese Datei, lege keine zweite an, lass `output` wie es ist.
- Das Werkzeug heisst hier `cutpilot`. Rufe es allein auf, ohne `cd`, Pipes oder Verkettung.
- Sparsam arbeiten, jeder Schritt kostet die Person Nutzungslimit: Die Vorarbeit (Text, Geraeusche, Spielmomente, Facecam, Regiebuch, Uebersichtsbild) steht schon im ersten Auftrag, wiederhole sie nicht. Hol dir erst Bilder, wenn eine Entscheidung davon abhaengt, dann alle Stellen in einem Aufruf: `cutpilot bilder VIDEO --at 12 15.5 18`, hoechstens drei Aufrufe fuer einen ersten Schnitt. Schreib den Plan in einem Zug mit Write. Danach einmal `cutpilot feinschliff plan.json --tempo schnell` (`normal` bei Langvideos), Gemeldetes beheben, fertig. Kein fertiges Video und keine Vorschau bauen, die Person sieht alles im Fenster.
- Bei kleinen Wuenschen nur die eine Stelle mit Edit aendern, ohne Analyse, Bilder und Feinschliff. Mehrere Lese- oder Suchschritte in einer Antwort zusammen aufrufen.
- Unten steht das Wichtigste zum Plan. Nur wenn es fuer den Wunsch nicht reicht, die passende Stelle nachlesen (Read mit offset oder Grep): `{root}/referenz/plan.md`, `{root}/referenz/effekte.md`, fuer 3D `{root}/skills/modelle-3d/SKILL.md`, fuer Schnitt auf Musik `{root}/skills/montage/SKILL.md`, fuer Thumbnails `{root}/skills/thumbnail/SKILL.md`, fuer selbst erzeugte Videos und animierte Szenen `{root}/skills/videos-erzeugen/SKILL.md`. Wo dort `python3 .../schnitt.py` steht, nimm `cutpilot`. `${{CLAUDE_PLUGIN_ROOT}}` ist `{root}`.
- Neue Dateien (3D, Szenen, Musik) in den Unterordner `material`.
- ElevenLabs kostet Guthaben der Person: erst fragen, was genau erzeugt werden soll, und nur nach einem Ja `cutpilot elevenlabs ... --ja`.
- Klickt die Person etwas an, meint "das" genau dieses Element. Aendere dann nur das.
- Fehlt ein Baustein (Spracherkennung, Bild, Ton, 3D), sag, dass er im Programm unter Einstellungen installiert werden kann. Installiere nichts selbst.
- Antworte in hoechstens fuenf kurzen Zeilen, auf Deutsch, ohne Fachbegriffe, Dateinamen oder JSON: was jetzt anders ist und was du nicht pruefen konntest. Unklarer Auftrag: eine kurze Rueckfrage.

"""

DOING = {"analyse": "schaut sich die Aufnahme an", "text": "versteht das Gesprochene", "sichten": "schaut sich die Aufnahme an", "feinschliff": "stellt das Timing ein und prüft", "geraeusche": "hört auf Lacher und Knalle", "bilder": "sieht sich Bilder an",
         "standbild": "sieht sich ein Bild genau an", "regie": "sammelt alles auf einer Zeitachse", "facecam": "sucht die Facecam", "momente": "sucht Spielmomente",
         "anzeige": "liest Zahlen im Spiel", "rohschnitt": "schneidet Pausen heraus", "timing": "stellt das Timing ein", "modell": "baut etwas in 3D",
         "kritik": "prüft den Schnitt", "schneiden": "baut eine Vorschau", "szenen": "sucht Szenenwechsel", "montage": "schneidet auf den Takt",
         "takt": "sucht den Takt", "verfolgen": "verfolgt ein Objekt", "doppelt": "sucht Versprecher", "hoertest": "hört das Ergebnis ab",
         "szene": "baut eine Szene", "musik": "macht Musik", "vorlagen": "sucht Effekte aus", "elevenlabs": "macht Ton mit ElevenLabs"}


def find_claude():
    path = os.environ.get("CUTPILOT_CLAUDE") or shutil.which("claude")
    if path:
        return path
    for spot in (Path.home() / ".local/bin/claude.exe", Path.home() / ".local/bin/claude", Path.home() / "AppData/Roaming/npm/claude.cmd",
                 Path("/opt/homebrew/bin/claude"), Path("/usr/local/bin/claude")):
        if spot.is_file():
            return str(spot)
    return None


def claude_state():
    path = find_claude()
    if not path:
        return {"found": False, "login": False}
    try:
        p = subprocess.run([path, "auth", "status"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=25, **QUIET)
        got = json.loads(p.stdout.decode("utf-8", "replace") or "{}")
        return {"found": True, "login": bool(got.get("loggedIn")), "plan": got.get("subscriptionType")}
    except (subprocess.TimeoutExpired, OSError, ValueError):
        return {"found": True, "login": None}


def describe_pick(project, picked, head):
    """Erklaert Claude, was gerade angeklickt ist."""
    view, lines = project.view or {}, []
    for kind, n in picked or []:
        try:
            if kind == "segments":
                s = view["segments"][n]
                name = Path(str((s["raw"] or {}).get("source") or (s["raw"] or {}).get("image") or "Farbtafel")).name
                lines.append(f"Abschnitt {n + 1} (segments[{n}]), im Video {clock(s['at'])} bis {clock(s['at'] + s['length'])}, {name}"
                             + (f" ab {clock(s['start'])}" if s["kind"] == "video" else ""))
            elif kind == "music":
                lines.append(f"die Musik ({view['music']['name']})")
            else:
                o = view[kind][n]
                label = o.get("text") or o.get("shape") or o.get("name") or ""
                word = {"texts": "Text", "overlays": "Ebene", "sounds": "Ton"}[kind]
                lines.append(f"{word} {n + 1} ({kind}[{n}]) \"{str(label)[:60]}\", im Video {clock(o['at'])} bis {clock(o['end'])}"
                             + ("" if o.get("raw") else ", kommt aus einem moment oder look"))
        except (KeyError, IndexError, TypeError):
            continue
    out = f"[Angeklickt: {'; '.join(lines)}]\n" if lines else ""
    if isinstance(head, (int, float)):
        out += f"[Der Abspielkopf steht bei {clock(max(0, head))}]\n"
    return out


GAMES = {"minecraft": "minecraft", "bedwars": "minecraft", "skyblock": "minecraft", "fortnite": "fortnite", "f1": "f1", "formel": "f1", "fc 2": "fussball", "fifa": "fussball", "fußball": "fussball"}
FULL, OLD = 60000, 25000  # so viel Verlauf wird mitgeschleppt, bevor ein neues Gespraech billiger ist


def prepare(project, files, text):
    """Vorarbeit auf dem Rechner der Person, bevor Claude anfaengt. Kostet kein Limit."""
    state, notes, low = project.claude, [], f"{text} {' '.join(files)}".lower()
    game = next((v for k, v in GAMES.items() if k in low), "allgemein")
    films = [f for f in files if Path(f).suffix.lower() not in PICTURE and Path(f).is_file()][:4]
    for f in films:
        if state["stop"]:
            return ""
        p = subprocess.Popen([sys.executable.replace("pythonw", "python"), str(ROOT / "scripts" / "schnitt.py"), "sichten", f, "--spiel", game, "--zeichen", str(7000 // len(films))],
                             cwd=project.box, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                             **({"creationflags": 0x08000000 | 0x00000200} if os.name == "nt" else {"start_new_session": True}))
        state["p"] = p

        def follow(pipe=p.stderr):
            for raw in pipe:
                line = raw.decode("utf-8", "replace").strip()
                if line.startswith("Vorarbeit: "):
                    project.now = f"dein PC bereitet vor: {line[11:]}"
        reader = threading.Thread(target=follow, daemon=True)
        reader.start()
        out = p.stdout.read().decode("utf-8", "replace").strip()
        p.wait()
        reader.join(5)
        notes.append(out if out and not p.returncode else f"{Path(f).name}: Vorarbeit ging nicht, bei Bedarf selbst `cutpilot sichten` aufrufen.")
    state["p"], project.now = None, "denkt nach"
    got = "\n\n".join(notes)
    if got:
        (project.box / "vorarbeit.txt").write_text(got, encoding="utf-8")
    return f"[Vorarbeit, schon erledigt]\n{got}\n\n" if got else ""


def start_claude(project, path, prompt, model, files, text):
    try:
        ready = prepare(project, files, text) if files else ""
    except OSError:
        ready = ""
    if project.claude["stop"]:
        with project.lock:
            project.claude, project.now = None, ""
        return project.say("info", "Gestoppt.")
    run_claude(project, path, ready + prompt, model)


def ask_claude(project, text, picked, head, model):
    path = find_claude()
    if not path:
        raise Fehler("Claude Code ist nicht installiert.")
    with project.lock:
        if project.claude:
            raise Fehler("Claude arbeitet noch.")
        project.claude = {"stop": False, "p": None, "text": "", "since": time.time()}
    project.now = "denkt nach"
    names = [["segments", "texts", "overlays", "sounds", "music"].index(k) for k, _ in picked or [] if k in ("segments", "texts", "overlays", "sounds", "music")]
    project.say("du", text, picked=len(names))
    first = not project.meta.get("session") and not project.meta.get("fresh")
    prompt = describe_pick(project, picked, head) + text
    via = "lokal" if settings()["claude"] == "lokal" else "claude"
    if settings()["claude"] == "lokal" and not settings()["local_model"]:
        with project.lock:
            project.claude, project.now = None, ""
        raise Fehler("Such zuerst unter Einstellungen ein lokales Modell aus.")
    size, idle = project.meta.get("context", 0), time.time() - project.meta.get("last", time.time())
    if project.meta.get("session") and (via != project.meta.get("via", "claude") or size > FULL or size > OLD and idle > 3300):
        # Der alte Verlauf wuerde jedes Mal mitgelesen. Der Plan ist die Wahrheit, dazu reichen die letzten Nachrichten
        project.meta.update(session=None, context=0, fresh=True)
        save(project.box / "projekt.json", project.meta)
    if not project.meta.get("session") and not first:
        said = "\n".join(f"{'Person' if m['who'] == 'du' else 'Du'}: {m['text'][:400]}" for m in project.chat[:-1] if m["who"] in ("du", "claude"))[-2400:]
        prompt = f"[Neues Gespraech im selben Projekt, plan.json ist der aktuelle Stand. Die Vorarbeit steht in vorarbeit.txt, nur bei Bedarf lesen. Bisher:]\n{said}\n\n[Jetzt:]\n{prompt}"
    if first:
        files = "\n".join(project.meta["files"])
        prompt = f"[Neues Video ohne Aufnahme, Format {project.raw()['format']}. Du erzeugst es komplett selbst. Der Plan enthaelt nur einen Platzhalter, den du ersetzt.]\n{prompt}" if not files else \
            f"[Neues Projekt, Format {project.raw()['format']}. Aufnahmen:\n{files}\nDer Plan enthaelt sie bisher ungeschnitten.]\n{prompt}"
    threading.Thread(target=start_claude, args=(project, path, prompt, model, project.meta["files"] if first else [], text), daemon=True).start()


def claude_command(path, project, model):
    root = str(ROOT).replace("\\", "/")
    orders = project.box / "claude-anleitung.md"  # als Datei, weil Windows Zeilenumbrueche in Befehlen abschneidet
    orders.write_text(ORDERS.format(root=root) + ("- Kannst du keine Bilder sehen, entscheide nach dem Regiebuch und sag das dazu.\n\n" if settings()["claude"] == "lokal" else "") + (ROOT / "referenz" / "kurz.md").read_text("utf-8"), encoding="utf-8")
    cmd = [path, "-p", "--output-format", "stream-json", "--verbose", "--include-partial-messages", "--permission-mode", "acceptEdits",
           "--permission-prompts", "none", "--strict-mcp-config", "--disable-slash-commands", "--setting-sources", "user",
           "--allowedTools", "Read,Edit,Write,Glob,Grep,Bash(cutpilot *),PowerShell(cutpilot *)",
           "--tools", "Read,Edit,Write,Glob,Grep,Bash" + (",PowerShell" if os.name == "nt" else ""),  # mehr braucht er hier nicht
           "--append-system-prompt-file", str(orders)]
    if settings()["claude"] == "api":
        cmd += ["--max-budget-usd", str(settings()["limit"])]
    if settings()["claude"] == "lokal":
        cmd += ["--model", settings()["local_model"]]
    elif model in ("opus", "sonnet"):
        cmd += ["--model", model, "--effort", "high" if model == "opus" else "medium"]
    if project.meta.get("session"):
        cmd += ["--resume", project.meta["session"]]
    return cmd


def run_claude(project, path, prompt, model, again=False):
    state = project.claude
    env = {**os.environ, "PATH": str(WEB / "bin") + os.pathsep + os.environ.get("PATH", ""), "CUTPILOT_PYTHON": sys.executable.replace("pythonw", "python"),
           "CUTPILOT_ROOT": str(ROOT), "BASH_DEFAULT_TIMEOUT_MS": "1800000", "BASH_MAX_TIMEOUT_MS": "7200000", "PYTHONIOENCODING": "utf-8"}
    # Genau die gewaehlte Verbindung: Ein Schluessel in der Umgebung wuerde sonst statt des Claude-Kontos bezahlt
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ELEVENLABS_API_KEY"):
        env.pop(name, None)
    env.pop("ANTHROPIC_BASE_URL", None)
    env["CUTPILOT_IM_PROGRAMM"] = "1"
    local = settings()["claude"] == "lokal"
    if local:  # Ollama und LM Studio verstehen dieselbe Sprache wie die Claude-API
        name = settings()["local_model"]
        env.update(ANTHROPIC_BASE_URL=settings()["local_url"], ANTHROPIC_AUTH_TOKEN="ollama", ANTHROPIC_API_KEY="", ANTHROPIC_DEFAULT_HAIKU_MODEL=name,
                   ANTHROPIC_DEFAULT_SONNET_MODEL=name, ANTHROPIC_DEFAULT_OPUS_MODEL=name, CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1", CLAUDE_CODE_MAX_CONTEXT_TOKENS="64000")
        host = settings()["local_url"].split("//")[1].split(":")[0]
        env["NO_PROXY"] = env["no_proxy"] = ",".join(x for x in (env.get("NO_PROXY"), host) if x)
    paid, cost = settings()["claude"] == "api", None
    if paid:
        env["ANTHROPIC_API_KEY"] = get_key("claude") or ""
        env.pop("CLAUDE_CODE_OAUTH_TOKEN", None)
    answer, failed, session, context = None, None, None, 0
    group = {"creationflags": 0x08000000 | 0x00000200} if os.name == "nt" else {"start_new_session": True}
    try:
        with open(project.box / "claude-fehler.txt", "wb") as errors, subprocess.Popen(
                claude_command(path, project, model), cwd=project.box, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=errors, **group) as p:
            state["p"] = p
            p.stdin.write(prompt.encode("utf-8"))
            p.stdin.close()
            for line in p.stdout:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                session = e.get("session_id") or session
                kind = e.get("type")
                if kind == "stream_event":
                    ev = e.get("event") or {}
                    if ev.get("type") == "message_start":
                        state["text"] = ""
                    if ev.get("type") == "content_block_delta" and (ev.get("delta") or {}).get("type") == "text_delta":
                        state["text"] += ev["delta"].get("text", "")
                        project.now = "schreibt"
                elif kind == "assistant":
                    used = (e.get("message") or {}).get("usage") or {}
                    if used and not e.get("parent_tool_use_id"):
                        context = sum(used.get(k) or 0 for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
                    for block in (e.get("message") or {}).get("content") or []:
                        if block.get("type") == "tool_use":
                            project.now = friendly(block.get("name"), block.get("input") or {})
                elif kind == "system" and e.get("subtype") == "api_retry":
                    project.now = "wartet kurz auf die Verbindung"
                elif kind == "result":
                    answer = (e.get("result") or "").strip() or answer
                    failed = (answer or e.get("subtype") or "Fehler") if e.get("is_error") or str(e.get("subtype", "")).startswith("error") else None
                    cost = e.get("total_cost_usd")
            p.wait()
        code = p.returncode
    except OSError as e:
        code, failed = 1, f"Claude Code laesst sich nicht starten: {e}"
    if session and not failed:
        project.meta.update(session=session, via="lokal" if local else "claude", context=context, last=time.time())
        save(project.box / "projekt.json", project.meta)
    note = (project.box / "claude-fehler.txt").read_text("utf-8", "replace").strip() if (project.box / "claude-fehler.txt").is_file() else ""
    if not state["stop"] and code and project.meta.get("session") and not again and "No conversation found" in f"{note} {failed}":
        project.meta.update(session=None, fresh=True)  # alter Verlauf ist weg, dann eben neu anfangen
        return run_claude(project, path, prompt, model, True)
    project.check()
    with project.lock:
        project.claude, project.now = None, ""
    if state["stop"]:
        project.say("info", "Gestoppt. Was Claude schon geändert hat, siehst du in der Timeline. Mit Rückgängig kommst du zurück.")
    elif failed or code and not answer:
        project.say("fehler", explain(failed or note or "Claude hat ohne Antwort aufgehört."))
    else:
        more = {}
        if isinstance(cost, (int, float)) and not local:
            # Bei fortgesetzten Gespraechen zaehlt Claude Code die Summe weiter
            before = project.meta.get("cost", 0) if session == project.meta.get("cost_session") else 0
            more.update(cost=round(cost - before if cost >= before else cost, 4), paid=paid)
            project.meta.update(cost=cost, cost_session=session)
            save(project.box / "projekt.json", project.meta)
        project.say("claude", answer or "Fertig.", **more)
        if project.problem:
            project.say("fehler", f"Im Schnittplan stimmt etwas nicht: {project.problem}", fix=True)


def explain(text):
    low = text.lower()
    if settings()["claude"] == "lokal":
        if "connect" in low or "econnrefused" in low or "fetch failed" in low:
            return "Die lokale KI antwortet nicht. Läuft Ollama? Die Adresse steht in den Einstellungen."
        if "context" in low or "too long" in low:
            return "Der lokalen KI geht der Platz aus. Stell in Ollama die Kontextlänge auf 64k oder mehr."
        if "tool" in low and "support" in low:
            return "Dieses Modell kann keine Werkzeuge benutzen. Nimm eins, bei dem auf ollama.com „tools“ steht."
        return text[-500:]
    if "max_budget" in low or "maximum budget" in low:
        return "Der Auftrag hat dein Kostenlimit erreicht und wurde angehalten. Das Limit steht in den Einstellungen."
    if settings()["claude"] == "api" and ("api key" in low or "authentic" in low or "/login" in low):
        return "Der API-Schlüssel wird nicht angenommen. Trag ihn in den Einstellungen neu ein."
    if "credit balance" in low:
        return "Auf deinem API-Konto ist kein Guthaben mehr. Aufladen kannst du auf platform.claude.com, oder du stellst in den Einstellungen auf dein Claude-Abo um."
    if "/login" in low or "not logged in" in low or "authenticat" in low or "invalid api key" in low:
        return "Claude Code ist nicht angemeldet. Klick oben auf Einstellungen und dort auf Anmelden."
    if "unknown option" in low or "unknown argument" in low:
        return "Dein Claude Code ist zu alt für das Programm. Gib in der Eingabeaufforderung ein: claude update"
    if "hit your" in low and "limit" in low or "usage limit" in low:
        return f"Dein Claude-Limit ist gerade aufgebraucht. Von Hand schneiden geht weiter. Meldung: {text[-200:]}"
    return text[-500:]


def friendly(name, data):
    if name in ("Bash", "PowerShell"):
        m = re.search(r"cutpilot\s+([\w-]+)", str(data.get("command", "")))
        return DOING.get(m[1] if m else "", "arbeitet")
    if name == "Read":
        return "sieht sich ein Bild an" if Path(str(data.get("file_path", ""))).suffix.lower() in PICTURE else "liest nach"
    return "ändert den Schnitt" if name in ("Edit", "Write") else "arbeitet"


def stop_claude(project):
    state = project.claude
    if not state:
        return
    state["stop"] = True
    p = state["p"]
    if p and p.poll() is None:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **QUIET)
        else:
            os.killpg(p.pid, signal.SIGTERM)


# ---------------------------------------------------------------- Bauen, 3D, Einrichten

def start_job(owner, title, args, done):
    """Startet das Schnittwerkzeug im Hintergrund und merkt sich den Fortschritt."""
    if owner.job and owner.job["running"]:
        raise Fehler(f"{owner.job['title']} läuft noch.")
    job = owner.job = {"title": title, "running": True, "part": 0.0, "note": "", "error": None, "result": None, "p": None, "stop": False}

    def work():
        try:
            cmd = [sys.executable.replace("pythonw", "python"), "-B", str(ROOT / "scripts" / "schnitt.py"), *map(str, args)]
            group = {"creationflags": 0x08000000} if os.name == "nt" else {"start_new_session": True}
            with subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  env={**os.environ, "PYTHONIOENCODING": "utf-8"}, **group) as p:
                job["p"], tail = p, []

                def watch():
                    for line in p.stderr:
                        line = line.decode("utf-8", "replace").strip()
                        tail.append(line)
                        m = re.match(r"(\d+) von (\d+): ", line)
                        if m:
                            job["part"] = int(m[1]) / int(m[2]) * 0.85
                            job["note"] = f"{round(100 * int(m[1]) / int(m[2]))} %" if line.endswith("Szene") else f"Clip {m[1]} von {m[2]}"
                        elif "aufgelegt" in line:
                            job["part"], job["note"] = 0.88, "Texte und Ebenen"
                side = threading.Thread(target=watch, daemon=True)
                side.start()
                out = p.stdout.read().decode("utf-8", "replace")
                p.wait()
                side.join(2)
            if job["stop"]:
                job["error"] = "Abgebrochen."
            elif p.returncode:
                bad = "\n".join(tail)
                job["error"] = bad.split("FEHLER: ", 1)[-1][-500:]
            else:
                job["result"] = done(json.loads(out) if out.strip().startswith("{") else {})
                job["part"] = 1.0
        except Exception as e:
            job["error"] = str(e) if isinstance(e, Fehler) else f"{type(e).__name__}: {e}"
        job["running"] = False
        if isinstance(owner, Project):
            owner.touch()

    threading.Thread(target=work, daemon=True).start()


def stop_job(owner):
    job = owner.job
    if job and job["running"] and job["p"]:
        job["stop"] = True
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(job["p"].pid), "/T", "/F"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **QUIET)
        else:
            os.killpg(job["p"].pid, signal.SIGTERM)


def render(project, final):
    project.check()
    if project.problem:
        raise Fehler(f"Erst muss der Plan stimmen: {project.problem}")
    args = ["schneiden", project.file, "--ersetzen"] + ([] if final else ["--vorschau"])
    out = Path(project.raw()["output"])
    video = out if final else out.with_name(out.stem + "-vorschau.mp4")
    start_job(project, "Exportieren" if final else "Genaue Vorschau", args, lambda _: {"video": str(video), "final": final})


def make_model(project, what, options, at):
    allowed = {"farbe", "rand", "bild", "bewegung", "rein", "raus", "dauer", "material", "schrift", "tiefe", "winkel", "kamera", "schatten"}
    what = str(what)
    label = what[5:] if what.startswith("text:") else Path(what).stem
    slug = re.sub(r"[^\w]+", "-", label)[:30].strip("-") or "3d"
    folder, n = project.box / "material", 1
    while (folder / f"3d-{slug}-{n}.mov").exists():
        n += 1
    target = folder / f"3d-{slug}-{n}.mov"
    folder.mkdir(exist_ok=True)
    args = ["modell", what, "--ziel", target, "--groesse", 720]
    for key, value in options.items():
        if key not in allowed or value in (None, "", False):
            continue
        args += [f"--{key}"] if value is True else [f"--{key}={value}"]

    def done(got):
        long = got.get("seconds", 3)
        project.edit({"op": "insert", "kind": "overlays", "at": at, "value": {
            "file": str(target), "duration": long, "x": 0.5, "y": 0.4, "width": 0.6 if what.startswith("text:") else 0.4}})
        return {"added": str(target)}

    start_job(project, "3D wird gebaut", args, done)


def make_scene(project, name, data, long, at, after, replace=None):
    """Fertige Szene mit den Angaben der Person bauen und in die Timeline legen."""
    about = next((t for t in templates() if t["id"] == name), None)
    if not about:
        raise Fehler("Diese Szene gibt es nicht.")
    clean = {}
    for key, field in about["felder"].items():
        value = (data or {}).get(key, field["wert"])
        if field["art"] == "liste":
            value = [str(x)[:120] for x in value if str(x).strip()][:10] if isinstance(value, list) else field["wert"]
            if not value:
                raise Fehler(f"{field['name']}: Bitte mindestens eine Zeile eintragen.")
        elif field["art"] == "zahl":
            value = max(field["min"], min(field["max"], float(value)))
        elif field["art"] == "farbe":
            value = value if re.fullmatch(r"#[0-9a-fA-F]{6}", str(value)) else field["wert"]
        elif field["art"] == "wahl":
            value = value if value in [w[0] for w in field["wahl"]] else field["wert"]
        else:
            value = str(value)[:300]
        clean[key] = value
    long = max(1.0, min(60.0, float(long or about["dauer"])))
    clear, folder, n = bool(about.get("durchsichtig")), project.box / "material", 1
    folder.mkdir(exist_ok=True)
    while (folder / f"szene-{name}-{n}{'.mov' if clear else '.mp4'}").exists():
        n += 1
    target = folder / f"szene-{name}-{n}{'.mov' if clear else '.mp4'}"
    save(folder / f"szene-{name}-{n}.json", clean)
    w, h = project.view["size"]
    if name == "teilchen":  # weiche Teilchen brauchen nicht die volle Groesse
        w, h = w // 4 * 2, h // 4 * 2
    rate = 30 if clear else min((24, 25, 30, 50, 60), key=lambda f: abs(f - project.view["fps"]))
    args = ["szene", f"vorlage:{name}", "--daten", folder / f"szene-{name}-{n}.json", "--dauer", long, "--groesse", f"{w // 2 * 2}x{h // 2 * 2}", "--fps", rate, "--ziel", target]

    def done(got):
        long = got["seconds"]
        save(str(target) + ".szene.json", {"vorlage": name, "daten": clean, "dauer": long})
        if replace:
            kind, i = replace
            values = {"file": str(target), "duration": long} if kind == "overlays" else {"source": str(target), "start": 0, "end": round(long - 0.02, 3)}
            project.edit({"op": "set", "kind": kind, "n": i, "values": values})
        elif clear:
            project.edit({"op": "insert", "kind": "overlays", "at": at, "value": {"file": str(target), "duration": long, "fill": True, **({"volume_db": 0} if got["sound"] else {})}})
        else:
            blank = project.raw()["segments"]
            project.edit({"op": "insert", "kind": "segments", "after": after, "value": {"source": str(target), "start": 0, "end": round(long - 0.02, 3)}})
            if len(blank) == 1 and str(blank[0].get("note", "")).startswith("Platzhalter"):
                project.edit({"op": "delete", "items": [["segments", 0 if after is not None else 1]]})
        return {"added": str(target)}

    start_job(project, "Szene wird gebaut", args, done)


def make_tune(project, name):
    folder, n = project.box / "material", 1
    folder.mkdir(exist_ok=True)
    while (folder / f"musik-{name}-{n}.m4a").exists():
        n += 1
    target = folder / f"musik-{name}-{n}.m4a"
    long = max(8, min(600, round(project.view["duration"] + 1)))

    def done(_):
        project.edit({"op": "insert", "kind": "music", "value": {"file": str(target), "volume_db": -20}})
        return {"added": str(target)}
    start_job(project, "Musik wird gebaut", ["musik", name, "--dauer", long, "--ziel", target], done)


TILES = {}


def tiles(project, n, t):
    """Jeden Filter, Effekt und Uebergang am eigenen Bild zeigen, sechs Bilder nebeneinander."""
    seg = project.view["segments"][n]
    item = APP.media.items.get(seg["media"] or "")
    if not item or not item["ready"]:
        raise Fehler("Die Vorschau ist noch nicht fertig.")
    source = APP.media.folder(item) / item["file"]
    spot = 0 if seg["kind"] != "video" else max(0, min(seg["start"] + t * seg["speed"], (item.get("duration") or 1) - 0.7))
    mark = hashlib.sha256(f"{item['id']}|{round(spot * 2)}|{(WEB / 'vorlagen.json').stat().st_mtime_ns}".encode()).hexdigest()[:16]
    box = MEDIA / "kacheln" / mark
    presets = load(WEB / "vorlagen.json")
    looks = [("f", i, x["effects"]) for i, x in enumerate(presets["filter"])]
    looks += [("e", i, x["effects"]) for i, x in enumerate(y for g in presets["effekte"] for y in g["eintraege"])]
    ways = [("u", i, x[0]) for i, x in enumerate(y for g in presets["uebergaenge"] for y in g["eintraege"])]
    if mark not in TILES:
        TILES[mark] = threading.Lock()
    with TILES[mark]:
        if not (box / "fertig").is_file():
            for old in sorted((MEDIA / "kacheln").glob("*"), key=lambda p: p.stat().st_mtime)[:-12]:
                shutil.rmtree(old, ignore_errors=True)
            box.mkdir(parents=True, exist_ok=True)
            w, h = 176, 120
            fit = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps=12,format=yuv420p"
            first = ["-loop", "1", "-t", "1"] if seg["kind"] == "image" else ["-ss", f"{spot:.3f}", "-t", "0.7"]
            ffmpeg("-y", *first, "-i", source, "-an", "-vf", f"{fit},tpad=stop_mode=clone:stop_duration=1", "-frames:v", "6", "-c:v", "ffv1", box / "klein.mkv")

            def one(job):
                kind, i, what = job
                target = box / f"{kind}{i}.jpg"
                try:
                    if kind == "u":
                        ffmpeg("-y", "-threads", "1", "-i", box / "klein.mkv", "-filter_complex",
                               f"[0:v]split[a][b];[b]hue=h=150:s=1.3,eq=brightness=0.08[c];[a][c]xfade=transition={what}:duration=0.5:offset=0,tile=6x1", "-frames:v", "1", "-q:v", "5", target)
                    else:
                        chain = fx.effect_chain(fx.check_effects([dict(e) for e in what], 0.5, "Kachel"), w, h, "k")
                        ffmpeg("-y", "-threads", "1", "-i", box / "klein.mkv", "-filter_complex", f"[0:v]{chain or 'null'},format=yuv420p,tile=6x1", "-frames:v", "1", "-q:v", "5", target)
                except Fehler:
                    pass  # dann bleibt nur diese Kachel leer
            with ThreadPoolExecutor(max(2, min(8, os.cpu_count() or 2))) as team:
                list(team.map(one, looks + ways))
            (box / "fertig").write_text("")
    return {"id": mark}


PAY = threading.Lock()


def cmd_eleven(d):
    """ElevenLabs aus dem Fenster. Nur ein Klick der Person loest hier etwas aus, das Credits kostet."""
    what = d.get("what")

    def ready(item):
        path = str(eleven.SHELF / item["file"])
        return {**item, "path": path, "media": APP.media.add(path)["id"]}
    if what == "shelf":
        return {"items": [ready(x) for x in eleven.shelf()[:200]], "connected": has_key("elevenlabs")}
    if what == "account":
        return eleven.account()
    if what == "voices":
        return {"voices": eleven.voices()}
    if what not in ("sound", "music", "speech"):
        raise Fehler("Das gibt es nicht.")
    if not PAY.acquire(blocking=False):
        raise Fehler("ElevenLabs erzeugt gerade schon etwas. Kurz warten, sonst kostet es doppelt.")
    try:
        got = eleven.sound(d.get("text"), d.get("seconds"), d.get("loop")) if what == "sound" else \
            eleven.music(d.get("text"), d.get("seconds") or 30) if what == "music" else eleven.speech(d.get("text"), d.get("voice"))
        return {"item": ready(got)}
    finally:
        PAY.release()


def cmd_key(d):
    """Schluessel pruefen und nur auf diesem Rechner ablegen."""
    kind, value = d.get("kind"), str(d.get("value") or "").strip()
    if value and kind == "elevenlabs":
        eleven.account(value)
    if value and kind == "claude":
        ask = urllib.request.Request(os.environ.get("CUTPILOT_CLAUDE_URL", "https://api.anthropic.com") + "/v1/models", headers={"x-api-key": value, "anthropic-version": "2023-06-01"})
        try:
            with urllib.request.urlopen(ask, timeout=30) as answer:
                answer.read()
        except urllib.error.HTTPError as e:
            raise Fehler("Claude nimmt diesen Schlüssel nicht an." if e.code in (401, 403) else f"Claude antwortet mit Fehler {e.code}.") from None
        except (urllib.error.URLError, TimeoutError, ValueError):
            raise Fehler("Der Schlüssel ließ sich nicht prüfen. Besteht eine Internetverbindung?") from None
    set_key(kind, value)
    if kind == "claude":
        change_settings(claude="api" if value else "abo")


def local_models(url):
    """Welche Modelle Ollama oder LM Studio auf diesem Rechner anbieten."""
    direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for spot, key, name in (("/api/tags", "models", "name"), ("/v1/models", "data", "id")):
        try:
            with direct.open(url + spot, timeout=4) as answer:
                return sorted((str(m[name]) for m in json.loads(answer.read())[key]), key=lambda n: ("cloud" in n, n))
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return None


def cmd_settings(d):
    if d.get("claude") == "api" and not has_key("claude"):
        raise Fehler("Trag zuerst deinen API-Schlüssel ein.")
    change_settings(**{k: d[k] for k in ("claude", "limit", "claude_elevenlabs", "local_url", "local_model") if k in d})
    if settings()["claude"] == "lokal" and not settings()["local_model"]:
        found = local_models(settings()["local_url"])
        if found:
            change_settings(local_model=found[0])


PARTS = {"sprache": "Sprache verstehen", "bild": "Facecam und Spielmomente erkennen", "ton": "Lacher und Knalle hören", "modelle": "3D zeichnen"}


def pick_files():
    """Oeffnet den normalen Datei-Dialog des Rechners."""
    if os.name == "nt":
        code = ("Add-Type -AssemblyName System.Windows.Forms;[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
                "$f=New-Object System.Windows.Forms.Form;$f.TopMost=$true;$d=New-Object System.Windows.Forms.OpenFileDialog;$d.Multiselect=$true;"
                "$d.Title='Cut Pilot: Dateien auswaehlen';if($d.ShowDialog($f) -eq 'OK'){$d.FileNames}")
        cmd = ["powershell", "-NoProfile", "-STA", "-Command", code]
    elif sys.platform == "darwin":
        cmd = ["osascript", "-e", 'set f to choose file with multiple selections allowed', "-e", 'set o to ""', "-e",
               'repeat with x in f\nset o to o & POSIX path of x & linefeed\nend repeat', "-e", "return o"]
    elif shutil.which("zenity"):
        cmd = ["zenity", "--file-selection", "--multiple", "--separator=\n"]
    else:
        raise Fehler("Hier gibt es keinen Datei-Dialog. Zieh die Datei einfach ins Fenster.")
    p = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, **QUIET)
    return [x.strip() for x in p.stdout.decode("utf-8", "replace").splitlines() if x.strip()]


def find_file(name, size, limit=5.0):
    """Der Browser verraet beim Hineinziehen keinen Pfad. Darum die Datei dort suchen, wo Videos meist liegen."""
    if not name or "/" in name or "\\" in name:
        return None
    home, stop = Path.home(), time.time() + limit
    spots = [home / n for n in ("Videos", "Movies", "Downloads", "Desktop", "Schreibtisch", "OneDrive/Desktop", "OneDrive/Videos", "Documents", "Pictures")]
    if os.name == "nt":
        spots += [Path(f"{d}:/") for d in "DEFGHIJ" if Path(f"{d}:/").is_dir()]
    skip = {"node_modules", "$recycle.bin", "windows", "program files", "program files (x86)", "appdata", "system volume information"}
    for deep in (1, 6):  # erst flach ueberall, dann tiefer
        for spot in spots:
            if not spot.is_dir():
                continue
            base = len(spot.parts)
            for folder, inner, files in os.walk(spot):
                if time.time() > stop:
                    return None
                if name in files:
                    path = Path(folder) / name
                    try:
                        if path.stat().st_size == size:
                            return str(path)
                    except OSError:
                        pass
                inner[:] = [d for d in inner if d.lower() not in skip and not d.startswith(".")] if len(Path(folder).parts) - base < deep else []
    return None


def show_in_folder(path):
    path = Path(path)
    if os.name == "nt":
        subprocess.Popen(["explorer", "/select,", str(path)])
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-R", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path.parent)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def login():
    path = find_claude()
    if not path:
        raise Fehler("Claude Code ist nicht installiert. Anleitung: claude.com/claude-code")
    if os.name == "nt":
        subprocess.Popen(["cmd", "/c", "start", "Claude anmelden", "cmd", "/k", path, "auth", "login"])
    else:
        subprocess.Popen([path, "auth", "login"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# ---------------------------------------------------------------- Dienst

class App:
    def __init__(self):
        self.key = secrets.token_urlsafe(24)
        self.media, self.projects, self.job, self.lock = Media(), {}, None, threading.Lock()
        self.last, self.port, self.shown = time.time(), 0, {}
        self.claude, self.parts = None, None

    def project(self, name):
        if not re.fullmatch(r"[\w-]+", str(name)) or not (STORE / name / "projekt.json").is_file():
            raise Fehler("Dieses Projekt gibt es nicht.")
        with self.lock:
            if name not in self.projects:
                self.projects[name] = Project(STORE / name)
        p = self.projects[name]
        p.check()
        return p

    def list(self):
        out = []
        for f in sorted(STORE.glob("*/projekt.json"), reverse=True)[:60]:
            try:
                meta = load(f)
                first = (meta["files"] or [next((s["source"] for s in load(f.parent / "plan.json").get("segments", []) if "source" in s), "")])[0]
                out.append({"id": f.parent.name, "name": meta["name"], "made": meta["made"], "format": load(f.parent / "plan.json").get("format"),
                            "media": self.media.add(first)["id"] if Path(first).is_file() else None, "missing": bool(first) and not Path(first).is_file()})
            except (Fehler, KeyError, IndexError):
                continue
        return out

    def look_around(self):
        """Was ist installiert? Dauert ein paar Sekunden, darum im Hintergrund."""
        def work():
            from schnitt import has
            self.parts = {"sprache": has("faster_whisper"), "bild": has("cv2, rapidocr"), "ton": has("sherpa_onnx"), "modelle": has("numpy")}
            self.claude = claude_state()
        threading.Thread(target=work, daemon=True).start()


APP = App()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_):
        pass

    def allowed(self, query):
        """Nur das eigene Fenster darf mit dem Dienst reden, keine fremde Webseite."""
        host = self.headers.get("Host", "")
        if host not in (f"127.0.0.1:{APP.port}", f"localhost:{APP.port}"):
            return False
        origin = self.headers.get("Origin")
        if origin and origin not in (f"http://127.0.0.1:{APP.port}", f"http://localhost:{APP.port}"):
            return False
        given = self.headers.get("X-Cut-Pilot") or (query.get("k") or [""])[0]
        return secrets.compare_digest(given.encode(), APP.key.encode())

    def answer(self, data, code=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        query = urllib.parse.parse_qs(url.query)
        APP.last = time.time()
        try:
            if url.path in ("/app.css", "/app.js", "/zeichen.svg", "/schrift/unbounded.woff2", "/schrift/figtree.woff2", "/vorlagen.json") or re.fullmatch(r"/szenen/bild/[a-z]+\.jpg", url.path):
                return self.page(WEB / url.path[1:])
            if not self.allowed(query):
                return self.answer({"error": "Kein Zugriff. Bitte Cut Pilot neu starten."}, 403)
            if url.path == "/":
                return self.page(WEB / "index.html")
            if url.path == "/media":
                item = APP.media.items.get((query.get("id") or [""])[0])
                part = (query.get("part") or ["file"])[0]
                if not item or not item["ready"]:
                    return self.answer({"error": "noch nicht fertig"}, 404)
                name = {"file": item.get("file"), "strip": "streifen.jpg" if item.get("strip") else None}.get(part)
                return self.stream(APP.media.folder(item) / name) if name else self.answer({"error": "nicht da"}, 404)
            if url.path == "/tile":
                m, box = re.fullmatch(r"[feu]\d{1,3}", (query.get("n") or [""])[0]), (query.get("id") or [""])[0]
                path = MEDIA / "kacheln" / box / f"{m[0]}.jpg" if m and re.fullmatch(r"[0-9a-f]{16}", box) else None
                return self.stream(path) if path and path.is_file() else self.answer({"error": "nicht da"}, 404)
            if url.path == "/result":
                path = APP.shown.get((query.get("id") or [""])[0])
                return self.stream(Path(path)) if path else self.answer({"error": "nicht da"}, 404)
            return self.answer({"error": "Seite nicht gefunden"}, 404)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        except Exception as e:
            self.fail(e)

    def page(self, path):
        body = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8",
                                          ".svg": "image/svg+xml", ".json": "application/json; charset=utf-8", ".jpg": "image/jpeg", ".woff2": "font/woff2"}[path.suffix])
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def stream(self, path):
        """Datei mit Sprungstellen ausliefern, damit das Video sofort springen kann."""
        size = path.stat().st_size
        want = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        start, end = 0, size - 1
        if want and (want[1] or want[2]):
            start = int(want[1]) if want[1] else max(0, size - int(want[2]))
            end = min(size - 1, int(want[2])) if want[1] and want[2] else size - 1
            if start > end:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
        self.send_response(206 if want else 200)
        self.send_header("Content-Type", {".mp4": "video/mp4", ".webm": "video/webm", ".m4a": "audio/mp4", ".png": "image/png", ".jpg": "image/jpeg"}.get(path.suffix, "application/octet-stream"))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Cache-Control", "no-store")
        if want:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        with open(path, "rb") as f:
            f.seek(start)
            left = end - start + 1
            while left > 0:
                data = f.read(min(262144, left))
                if not data:
                    break
                self.wfile.write(data)
                left -= len(data)

    def do_POST(self):
        url = urllib.parse.urlsplit(self.path)
        query = urllib.parse.parse_qs(url.query)
        APP.last = time.time()
        size = int(self.headers.get("Content-Length") or 0)
        try:
            if not self.allowed({}):  # Aendern nur mit Kopfzeile, nie ueber einen Link
                self.close_connection = True
                return self.answer({"error": "Kein Zugriff. Bitte Cut Pilot neu starten."}, 403)
            if url.path == "/api/upload":
                return self.answer(self.upload((query.get("name") or [""])[0], size))
            if size > 20_000_000:
                self.close_connection = True
                raise Fehler("Zu viele Daten.")
            data = json.loads(self.rfile.read(size) or b"{}")
            call = CALLS.get(url.path[5:] if url.path.startswith("/api/") else "")
            if not call:
                raise Fehler("Unbekannter Aufruf.")
            self.answer(call(data) or {"ok": True})
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        except Exception as e:
            self.fail(e)

    def fail(self, e):
        if not isinstance(e, Fehler):
            HOME.mkdir(parents=True, exist_ok=True)
            with open(HOME / "programm-fehler.txt", "a", encoding="utf-8") as f:
                f.write(time.strftime("%d.%m.%Y %H:%M:%S ") + traceback.format_exc() + "\n")
        try:
            self.answer({"error": str(e) if isinstance(e, Fehler) else f"Unerwarteter Fehler ({type(e).__name__}: {e})"}, 400)
        except OSError:
            pass

    def upload(self, name, size):
        name = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "-", Path(name.replace("\\", "/")).name).strip(". ")
        if not name or not kind_of(name):
            self.close_connection = True
            raise Fehler("Diese Dateiart kennt Cut Pilot nicht.")
        folder = films_folder() / "Material"
        folder.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(folder).free < size + 1e9:
            self.close_connection = True
            raise Fehler("Auf der Festplatte ist zu wenig Platz.")
        target, n = folder / name, 2
        while target.exists() and target.stat().st_size != size:
            target = folder / f"{Path(name).stem} {n}{Path(name).suffix}"
            n += 1
        part = target.with_name(target.name + ".teil")
        left = size
        with open(part, "wb") as f:
            while left > 0:
                data = self.rfile.read(min(1 << 20, left))
                if not data:
                    raise Fehler("Das Kopieren wurde unterbrochen.")
                f.write(data)
                left -= len(data)
        os.replace(part, target)
        return {"path": str(target)}


def state(d):
    p = APP.project(d["project"])
    ids = d.get("media") or []
    out = {"version": p.version, "chat": len(p.chat), "claude": {"now": p.now, "text": p.claude["text"][-4000:], "since": p.claude["since"]} if p.claude else None,
           "media": {i: {k: v for k, v in APP.media.items[i].items() if k != "path"} for i in ids if i in APP.media.items}, "job": job_view(p)}
    if d.get("version") != p.version:
        out.update(view=p.view, problem=p.problem, messages=p.chat[-200:], undo=p.spot > 0, redo=p.spot < len(p.steps) - 1, name=p.meta["name"],
                   output=p.raw().get("output") if p.file.is_file() and not p.problem else None)
    return out


def job_view(owner):
    if not owner.job:
        return None
    job = {k: v for k, v in owner.job.items() if k not in ("p", "stop")}
    video = (job.get("result") or {}).get("video")
    if video:
        path = Path(video)
        mark = hashlib.sha256(f"{video}|{path.stat().st_mtime_ns if path.is_file() else 0}".encode()).hexdigest()[:16]
        APP.shown[mark] = video
        job["show"] = mark
    return job


def cmd_create(d):
    name = new_project(d.get("files") or [], d.get("format", "long"), d.get("name"), d.get("wish") or "", bool(d.get("idea")))
    p = APP.project(name)
    if (d.get("wish") or "").strip():
        try:
            ask_claude(p, d["wish"].strip(), [], None, d.get("model"))
        except Fehler as e:
            p.say("fehler", str(e))
    return {"project": name}


def cmd_chat(d):
    text = str(d.get("text") or "").strip()
    if not text:
        raise Fehler("Schreib kurz, was Claude machen soll.")
    ask_claude(APP.project(d["project"]), text[:8000], d.get("picked"), d.get("head"), d.get("model"))


def cmd_add(d):
    """Datei ins Projekt legen: Video ans Ende oder als Bild im Bild, Ton, Musik."""
    p, path = APP.project(d["project"]), Path(d["path"]).resolve()
    if not path.is_file():
        raise Fehler(f"Datei nicht gefunden: {path}")
    kind, how, at = kind_of(path), d.get("how"), float(d.get("at") or 0)
    if kind == "modell":
        return make_model(p, str(path), {"dauer": 3, "bewegung": "drehen", "rein": "pop"}, at)
    info = quick_probe(path)
    if how == "music" or kind == "ton" and how != "sound" and info["duration"] > 25:
        return {"picked": p.edit({"op": "insert", "kind": "music", "value": {"file": str(path)}})}
    if kind == "ton":
        return {"picked": p.edit({"op": "insert", "kind": "sounds", "at": at, "value": {"file": str(path)}})}
    if how == "overlay":
        value = {"file": str(path), "duration": 3 if info["still"] else round(min(info["duration"], 600), 3), "x": 0.75, "y": 0.28, "width": 0.35}
        return {"picked": p.edit({"op": "insert", "kind": "overlays", "at": at, "value": value})}
    if kind == "bild":
        return {"picked": p.edit({"op": "insert", "kind": "segments", "value": {"image": str(path), "duration": 3}, "after": d.get("after")})}
    if kind != "video":
        raise Fehler("Diese Dateiart kennt Cut Pilot nicht.")
    return {"picked": p.edit({"op": "insert", "kind": "segments", "after": d.get("after"),
                              "value": {"source": str(path), "start": 0, "end": round(info["video_duration"] - 0.02, 3)}})}


def cmd_setup(d):
    if d.get("part") not in PARTS:
        raise Fehler("Diesen Baustein gibt es nicht.")
    start_job(APP, f"{PARTS[d['part']]} wird installiert", ["einrichten", f"--{d['part']}"], lambda _: APP.look_around())


def cmd_show(d):
    path = APP.shown.get(d.get("id"))
    if not path or not Path(path).is_file():
        raise Fehler("Die Datei ist nicht mehr da.")
    show_in_folder(path)


def cmd_rename(d):
    p = APP.project(d["project"])
    p.meta["name"] = str(d.get("name") or "").strip()[:60] or p.meta["name"]
    save(p.box / "projekt.json", p.meta)
    p.touch()


def cmd_effect(d):
    if d.get("name") not in NAMES:
        raise Fehler("Diesen Ton gibt es nicht.")
    return {"media": APP.media.add(effect_file(d["name"]))["id"]}


CALLS = {
    "home": lambda d: {"projects": APP.list(), "claude": APP.claude and {**APP.claude, "mode": settings()["claude"], "key": has_key("claude"), "limit": settings()["limit"], "local_url": settings()["local_url"], "local_model": settings()["local_model"]},
                       "eleven": {"key": has_key("elevenlabs"), "claude": settings()["claude_elevenlabs"]}, "scenes": templates(), "tunes": {k: v["fuer"] for k, v in STYLES.items()}, "parts": APP.parts, "names": PARTS, "job": job_view(APP), "sounds": NAMES,
                       "media": {i: {k: v for k, v in m.items() if k not in ("path", "waves")} for i, m in APP.media.items.items()}},
    "look": lambda d: APP.look_around(), "login": lambda d: login(), "setup": cmd_setup,
    "pick": lambda d: {"paths": pick_files()}, "find": lambda d: {"path": find_file(str(d.get("name")), d.get("size"))},
    "create": cmd_create, "state": state, "edit": lambda d: {"picked": APP.project(d["project"]).edit(d["op"])},
    "undo": lambda d: APP.project(d["project"]).step(-1), "redo": lambda d: APP.project(d["project"]).step(1),
    "chat": cmd_chat, "stop": lambda d: stop_claude(APP.project(d["project"])), "add": cmd_add, "rename": cmd_rename,
    "model": lambda d: make_model(APP.project(d["project"]), d.get("what"), d.get("options") or {}, float(d.get("at") or 0)),
    "render": lambda d: render(APP.project(d["project"]), bool(d.get("final"))), "cancel": lambda d: stop_job(APP.project(d["project"])),
    "scene": lambda d: make_scene(APP.project(d["project"]), d.get("name"), d.get("data"), d.get("long"), float(d.get("at") or 0), d.get("after"), d.get("replace")),
    "tune": lambda d: make_tune(APP.project(d["project"]), str(d.get("name"))), "tiles": lambda d: tiles(APP.project(d["project"]), int(d.get("n") or 0), float(d.get("t") or 0)),
    "local": lambda d: {"models": local_models(settings()["local_url"])}, "eleven": cmd_eleven, "key": cmd_key, "settings": cmd_settings, "show": cmd_show, "effect": cmd_effect,
}


# ---------------------------------------------------------------- Fenster

def window(link):
    """Edge oder Chrome ohne Adressleiste. Gibt den Prozess zurueck, sonst None."""
    for path in browsers():
        return subprocess.Popen([path, f"--app={link}", f"--user-data-dir={HOME / 'fenster'}", "--window-size=1500,920", "--no-first-run",
                                 "--no-default-browser-check", "--autoplay-policy=no-user-gesture-required"],
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    webbrowser.open(link)
    return None


def busy():
    return bool(APP.job and APP.job["running"]) or any(p.claude or p.job and p.job["running"] for p in APP.projects.values())


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def server_bind(self):
        # ohne die Namenssuche der Standardfassung, die ohne Internet lange haengt
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def handle_error(self, request, client_address):
        pass  # das Fenster bricht Ladevorgaenge staendig ab, das ist kein Fehler


def serve(open_window=True, port=0):
    STORE.mkdir(parents=True, exist_ok=True)
    server = Server(("127.0.0.1", port), Handler)
    APP.port = server.server_address[1]
    link = f"http://127.0.0.1:{APP.port}/?k={APP.key}"
    APP.look_around()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    if not open_window:
        print(json.dumps({"link": link}), flush=True)
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            return
    print("Cut Pilot ist offen. Dieses Fenster kann zu, sobald du Cut Pilot schliesst.", flush=True)
    window(link)
    # Das Fenster meldet sich laufend. Ist es zu und nichts mehr zu tun, beendet sich der Dienst.
    while time.time() - APP.last < 150 or busy():  # im Hintergrund meldet es sich nur einmal je Minute
        time.sleep(2)


def start_apart():
    """Startet das Programm losgeloest, damit der Befehl sofort zurueckkommt."""
    cmd = [sys.executable, "-B", str(ROOT / "scripts" / "schnitt.py"), "programm"]
    apart = {"creationflags": 0x00000008 | 0x00000200} if os.name == "nt" else {"start_new_session": True}
    subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **apart)
    return {"started": True}


STARTER = r'''"""Startet Cut Pilot in der neuesten installierten Fassung."""
import runpy, sys
from pathlib import Path
spots = [Path(%r)]
for p in (Path.home() / ".claude" / "plugins").glob("**/scripts/studio.py"):
    if (p.parent.parent / ".claude-plugin" / "plugin.json").is_file():
        spots.append(p.parent.parent)
def rank(p):
    import json
    try:
        got = json.loads((p / ".claude-plugin" / "plugin.json").read_text("utf-8"))
        return [int(x) for x in got["version"].split(".")] if got["name"] == "cut-pilot" else [-1]
    except Exception:
        return [-1]
root = max(spots, key=rank)
sys.argv = [str(root / "scripts" / "schnitt.py"), "programm"]
sys.path.insert(0, str(root / "scripts"))
runpy.run_path(sys.argv[0], run_name="__main__")
'''


def shortcut():
    """Legt ein Symbol auf den Schreibtisch."""
    HOME.mkdir(parents=True, exist_ok=True)
    starter = HOME / "start.pyw"
    starter.write_text(STARTER % str(ROOT), encoding="utf-8")
    if os.name == "nt":
        icon = HOME / "cut-pilot.ico"
        picture = (WEB / "zeichen.png").read_bytes()  # Ein Symbol darf seit Windows Vista einfach ein PNG enthalten
        icon.write_bytes(struct.pack("<HHHBBBBHHII", 0, 1, 1, 0, 0, 0, 0, 1, 32, len(picture), 22) + picture)
        python = Path(sys.executable).with_name("pythonw.exe")
        python = python if python.is_file() else Path(sys.executable)

        def text(p):
            return "'" + str(p).replace("'", "''") + "'"
        code = ("$s=New-Object -ComObject WScript.Shell;$d=[Environment]::GetFolderPath('Desktop');$l=$s.CreateShortcut((Join-Path $d 'Cut Pilot.lnk'));"
                f"$l.TargetPath={text(python)};$l.Arguments='\"'+{text(starter)}+'\"';$l.IconLocation={text(icon)};$l.WorkingDirectory={text(HOME)};$l.Save();$d")
        out, _ = run(["powershell", "-NoProfile", "-Command", code])
        return {"shortcut": str(Path(out.decode("utf-8", "replace").strip()) / "Cut Pilot.lnk")}
    desk = Path.home() / "Desktop"
    if not desk.is_dir():
        return {"start_with": f'"{sys.executable}" "{starter}"'}
    target = desk / ("Cut Pilot.command" if sys.platform == "darwin" else "cut-pilot.desktop")
    if sys.platform == "darwin":
        target.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{starter}"\n', encoding="utf-8")
    else:
        target.write_text(f'[Desktop Entry]\nType=Application\nName=Cut Pilot\nExec="{sys.executable}" "{starter}"\nIcon={WEB / "zeichen.svg"}\n', encoding="utf-8")
    target.chmod(0o755)
    return {"shortcut": str(target)}
