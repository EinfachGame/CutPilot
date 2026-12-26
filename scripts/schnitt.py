#!/usr/bin/env python3
"""Cut Pilot, das Schnittwerkzeug: analysieren, Text erkennen, schneiden, pruefen.

Braucht nur Python 3.9+ und FFmpeg. Spracherkennung (faster-whisper) ist
optional und liegt in einer eigenen Umgebung unter ~/.cutpilot.
Originalvideos werden nur gelesen, nie veraendert.
"""
import argparse
import difflib
import json
import math
import operator
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from basis import (HOME, Fehler, clock, ffmpeg, load, probe, run, save, seconds,  # noqa: E402
                   show, tool, workdir)
import effekte as fx  # noqa: E402
from tonspuren import levels, roles, words_for  # noqa: E402
from ansicht import write_page  # noqa: E402
from bauen import build, measure, plan_words, read_plan  # noqa: E402
from erkennen import cut_person, find_cam, find_events, follow_number, parse_area, popular, track, watch  # noqa: E402
from hoeren import get_model, hearing_test, listen, listen_brief, script_book  # noqa: E402
from klang import NAMES, effect_file  # noqa: E402
from kritik import critique  # noqa: E402
from looks import SIZES, convert, get_look, look_files  # noqa: E402
from musik import cmd_musik  # noqa: E402
from szene import cmd_szene  # noqa: E402
from elevenlabs import cmd_elevenlabs  # noqa: E402
from schluessel import get_key  # noqa: E402
from modell import IN, MOVES, OUT, make  # noqa: E402
from takt import grid, montage  # noqa: E402
from timing import SPEED, rhythm, slack, tune  # noqa: E402
from uebergabe import write_xml  # noqa: E402


# ---------------------------------------------------------------- Analyse

def quiet_parts(db, step=0.1, shortest=0.7):
    if not db:
        return []
    ordered = sorted(db)
    loud = ordered[int(len(ordered) * 0.9)]
    limit = max(-60.0, loud - 28)
    floor = ordered[int(len(ordered) * 0.1)]
    top = ordered[int(len(ordered) * 0.95)]
    if top - floor >= 12:
        # Spielgeraeusche und Rauschen liegen oft ueber der festen Grenze, dann ueber dem Grundpegel messen
        limit = max(limit, floor + 0.35 * (top - floor))
    parts, start = [], None
    for i, value in enumerate(db + [0.0]):
        if value < limit:
            start = i if start is None else start
        elif start is not None:
            if (i - start) * step >= shortest:
                parts.append([round(start * step, 2), round(i * step, 2)])
            start = None
    return parts


def loud_moments(db, step=0.1, count=25, distance=15):
    """Sekunden, die deutlich lauter sind als die Minute davor und danach."""
    n = int(1 / step)
    sec = [max(db[i:i + n]) for i in range(0, len(db), n)]
    scored = []
    for i, value in enumerate(sec):
        around = sorted(sec[max(0, i - 45):i + 46])
        scored.append((value - around[len(around) // 2], i))
    chosen = []
    for score, i in sorted(scored, reverse=True):
        if score < 4 or len(chosen) == count:
            break
        if all(abs(i - c["t"]) >= distance for c in chosen):
            chosen.append({"t": i, "time": clock(i), "louder_db": round(score, 1)})
    return sorted(chosen, key=lambda c: c["t"])


def pick_track(a):
    """Ohne Angabe: die Mikrofonspur, sonst die erste brauchbare."""
    if a.track is None:
        got = roles(a.video)
        a.track = got["use"] if got["mic"] is None else got["mic"]


def cmd_analyse(a):
    pick_track(a)
    info = probe(a.video)
    if a.track and a.track >= info["audio_tracks"]:
        raise Fehler(f"Tonspur {a.track} gibt es nicht (vorhanden: {info['audio_tracks']}).")
    work = workdir(a.video)
    if info["audio_tracks"]:
        db = levels(a.video, a.track)
        info["pauses"] = quiet_parts(db)
        info["loud_moments"] = loud_moments(db)
    else:
        info["pauses"], info["loud_moments"] = [], []
    info["track"] = a.track
    if info["audio_tracks"] > 1:
        info["sound"] = words_for(roles(a.video))
    if info["has_video"] and not info["still"] and info["duration"] > 1:
        # Abgebrochene Aufnahmen nennen oft eine Laenge, haben hinten aber keine Bilder
        last = max(0, info["video_duration"] - 0.8)
        out, _ = subprocess.Popen([tool("ffmpeg"), "-v", "quiet", "-nostdin", "-ss", f"{last:.2f}", "-i", str(a.video),
                                   "-an", "-frames:v", "1", "-vf", "scale=16:16", "-f", "rawvideo", "-"],
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).communicate()
        if not out:
            info["warning"] = "Am Ende fehlen Bilder. Die Datei ist beschaedigt oder die Aufnahme wurde abgebrochen."
    save(work / "analyse.json", info)
    brief = dict(info)
    brief["pauses"] = f"{len(info['pauses'])} Pausen, zusammen " \
                      f"{sum(e - s for s, e in info['pauses']):.0f} s"
    brief["work_folder"] = str(work)
    show(brief)


def make_sheet(source, times, target, columns=4, width=320):
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        kept = []
        for t in times:
            name = f"{len(kept):03d}.jpg"
            ffmpeg("-ss", f"{t:.3f}", "-i", Path(source).resolve(), "-frames:v", "1", "-vf",
                   f"scale={width}:{width}:force_original_aspect_ratio=decrease:force_divisible_by=2",
                   "-pix_fmt", "yuvj420p", "-q:v", "4", "-y", name, cwd=tmp)
            if (Path(tmp) / name).is_file():
                kept.append(t)
        if not kept:
            raise Fehler("An diesen Stellen gibt es kein Bild.")
        rows = math.ceil(len(kept) / columns)
        ffmpeg("-i", "%03d.jpg", "-vf", f"tile={columns}x{rows}:padding=6:color=white",
               "-frames:v", "1", "-update", "1", "-q:v", "4", "-y", target.resolve(), cwd=tmp)
    return [f"Reihe {i // columns + 1}, Bild {i % columns + 1}: {clock(t)}"
            for i, t in enumerate(kept)]


def cmd_schneiden(a):
    show(build(a.plan, a.vorschau, a.ersetzen, a.schnell))


def cmd_bilder(a):
    info = probe(a.video)
    if a.at:
        times = [seconds(t) for t in a.at]
    else:
        start = seconds(a.von)
        end = min(seconds(a.bis) if a.bis else info["duration"], info["duration"])
        if end <= start:
            raise Fehler("Das Ende muss nach dem Anfang liegen.")
        times = [start + (end - start) * (i + 0.5) / a.anzahl for i in range(a.anzahl)]
    bad = [clock(t) for t in times if t >= info["duration"]]
    if bad:
        raise Fehler(f"Diese Stellen liegen hinter dem Videoende: {', '.join(bad)}")
    folder = workdir(a.video)
    number = 1
    while (folder / f"bilder-{number:02d}.jpg").exists():
        number += 1
    target = folder / f"bilder-{number:02d}.jpg"
    show({"image": str(target), "frames": make_sheet(a.video, times, target)})


def ruler(info, area):
    """Messraster: Linien alle 0.1, beschriftet mit den Werten fuers ganze Bild."""
    x, y, w, h = area
    fine = 0.1 if min(w, h) > 0.45 else 0.05 if min(w, h) > 0.2 else 0.02
    wide = 1400
    high = round(wide * h * info["height"] / (w * info["width"]) / 2) * 2
    if high > 1500:
        wide, high = round(wide * 1500 / high / 2) * 2, 1500
    lines, size = [], 24
    for vertical, begin, span, full in ((True, x, w, wide), (False, y, h, high)):
        for k in range(math.ceil(begin / fine - 1e-6), math.floor((begin + span) / fine + 1e-6) + 1):
            at = min(full - 1, round((k * fine - begin) / span * full))
            spot = f"{at + 4}:4" if vertical else f"4:{at + 4}"
            lines.append(f"drawbox={at}:0:1:ih:white@0.6:fill" if vertical else f"drawbox=0:{at}:iw:1:white@0.6:fill")
            lines.append(("x" if vertical else "y", f"{k * fine:.2f}".rstrip("0").rstrip("."), spot))
    style = {"n": "R", "font": "Arial", "size": size, "c": "&H0000FFFF", "o": "&H00000000", "b": 1, "line": 2, "sh": 0,
             "al": 7, "m": 0, "v": 0}
    text = [fx.event(0, 9, "R", f"{{\\pos({t[2].replace(':', ',')})}}{t[0]} {t[1] or 0}") for t in lines if isinstance(t, tuple)]
    folder = Path(tempfile.mkdtemp(prefix="raster-"))
    (folder / "r.ass").write_text("\n".join([*fx.ass_head(wide, high, [style]), *text]) + "\n", encoding="utf-8")
    return folder, f",scale={wide}:{high}," + ",".join(t for t in lines if isinstance(t, str)) + ",ass=r.ass"


def cmd_standbild(a):
    info, t = probe(a.video), seconds(a.at)
    if t >= info["duration"]:
        raise Fehler("Diese Stelle liegt hinter dem Videoende.")
    target = Path(a.ziel).resolve() if a.ziel else workdir(a.video) / f"standbild-{t:.1f}s{'-raster' * a.raster}.png"
    target.parent.mkdir(parents=True, exist_ok=True)
    x, y, w, h = parse_area(a.bereich)
    folder, extra = ruler(info, [x, y, w, h]) if a.raster else (None, "")
    ffmpeg("-ss", f"{t:.3f}", "-i", Path(a.video).resolve(), "-frames:v", "1", "-update", "1",
           "-vf", f"crop=iw*{w}:ih*{h}:iw*{x}:ih*{y}{extra}", "-y", target, cwd=folder)
    if folder:
        shutil.rmtree(folder, ignore_errors=True)
    show({"image": str(target)})


# ---------------------------------------------------------------- Sprache

def venv_python():
    sub = ("Scripts", "python.exe") if os.name == "nt" else ("bin", "python")
    return HOME / "venv" / sub[0] / sub[1]


def has(module):
    if not venv_python().is_file():
        return False
    return subprocess.run([str(venv_python()), "-c", f"import {module}"],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


def speech_ready():
    return has("faster_whisper")


NEEDED = ("ass", "loudnorm", "boxblur", "tile", "perspective", "xfade", "overlay", "chromakey",
          "sidechaincompress", "gblur", "pixelize", "alphamerge", "rubberband", "vidstabtransform",
          "minterpolate", "zscale")


def cmd_einrichten(a):
    state = {"python": sys.version.split()[0]}
    for name in ("ffmpeg", "ffprobe"):
        state[name] = os.environ.get(name.upper()) or shutil.which(name) or "FEHLT"
    if state["ffmpeg"] != "FEHLT":
        out, _ = run([state["ffmpeg"], "-hide_banner", "-filters"])
        filters = set(re.findall(r"^\s*\S+\s+(\w+)\s", out.decode("utf-8", "replace"), re.M))
        out, _ = run([state["ffmpeg"], "-hide_banner", "-encoders"])
        missing = [f for f in NEEDED if f not in filters]
        if b"libx264" not in out:
            missing.append("libx264")
        state["ffmpeg_missing"] = missing
    parts = {"sprache": ("faster_whisper", ["faster-whisper"]),
             "bild": ("cv2, rapidocr", ["opencv-python-headless", "rapidocr", "onnxruntime"]),
             "youtube": ("yt_dlp", ["yt-dlp"]),
             "ton": ("sherpa_onnx", ["sherpa-onnx", "numpy"]),
             "modelle": ("numpy", ["numpy"])}
    for name, (module, packages) in parts.items():
        if getattr(a, name) and not has(module):
            if not venv_python().is_file():
                HOME.mkdir(parents=True, exist_ok=True)
                run([sys.executable, "-m", "venv", HOME / "venv"])
            run([venv_python(), "-m", "pip", "install", "--quiet", *packages])
        if name == "ton" and a.ton:
            get_model()
        state[name] = "bereit" if has(module) else "nicht installiert"
    state["elevenlabs_api_key"] = "gesetzt" if os.environ.get("ELEVENLABS_API_KEY") else "nicht gesetzt"
    state["style_file"] = str(HOME / "stil.md") + ("" if (HOME / "stil.md").is_file() else " (noch leer)")
    state["ready"] = "FEHLT" not in state.values() and not state.get("ffmpeg_missing")
    show(state)


WHISPER = r"""
import json, sys, wave
import numpy
from faster_whisper import WhisperModel
wav, out, model, lang, gpu = sys.argv[1:6]
names = sys.argv[6] if len(sys.argv) > 6 else ""
m = WhisperModel(model, device="cuda" if gpu == "1" else "cpu",
                 compute_type="float16" if gpu == "1" else "int8")
with wave.open(wav) as f:
    sound = numpy.frombuffer(f.readframes(f.getnframes()), numpy.int16).astype(numpy.float32) / 32768
segs, info = m.transcribe(sound, language=lang or None, word_timestamps=True, vad_filter=True,
                           hotwords=names or None)
words = []
for s in segs:
    for w in s.words or []:
        if w.word.strip():
            words.append({"w": w.word.strip(), "s": round(w.start, 3), "e": round(w.end, 3)})
json.dump({"language": info.language, "words": words},
          open(out, "w", encoding="utf-8"), ensure_ascii=False)
"""


def api_transcribe(audio, lang):
    """ElevenLabs Speech to Text mit Wortzeiten. Schluessel nur aus der Umgebung."""
    key = get_key("elevenlabs")
    if not key:
        raise Fehler("ElevenLabs ist nicht verbunden. Schlüssel im Programm unter Einstellungen eintragen oder ELEVENLABS_API_KEY setzen, nie in den Chat schreiben.")
    fields = {"model_id": "scribe_v2", "timestamps_granularity": "word"}
    if lang:
        fields["language_code"] = lang
    mark = uuid.uuid4().hex
    body = b"".join(f'--{mark}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
                    for k, v in fields.items())
    body += (f'--{mark}\r\nContent-Disposition: form-data; name="file"; filename="ton.mp3"\r\n'
             "Content-Type: audio/mpeg\r\n\r\n").encode() + Path(audio).read_bytes()
    body += f"\r\n--{mark}--\r\n".encode()
    request = urllib.request.Request("https://api.elevenlabs.io/v1/speech-to-text", data=body, headers={
        "xi-api-key": key, "Content-Type": f"multipart/form-data; boundary={mark}"})
    try:
        with urllib.request.urlopen(request, timeout=1800) as answer:
            return json.loads(answer.read())
    except urllib.error.HTTPError as e:
        raise Fehler(f"ElevenLabs meldet {e.code}: {e.read().decode('utf-8', 'replace')[:400]}") from None
    except urllib.error.URLError as e:
        raise Fehler(f"ElevenLabs ist nicht erreichbar: {e.reason}") from None


def words_from_json(data):
    if isinstance(data, dict) and isinstance(data.get("words"), list):
        out = []
        for w in data["words"]:
            text, s, e = w.get("text", w.get("w")), w.get("start", w.get("s")), w.get("end", w.get("e"))
            if w.get("type", "word") == "word" and text and text.strip() and s is not None and e is not None:
                out.append({"w": text.strip(), "s": round(float(s), 3), "e": round(float(e), 3)})
        if out:
            return {"language": data.get("language_code", data.get("language", "?")), "words": out}
    raise Fehler("In dieser Datei sind keine Wörter mit Zeiten.")


def words_from_subtitles(text):
    """SRT oder VTT: die Zeit einer Zeile wird nach Wortlaenge verteilt."""
    out = []
    stamp = r"((?:\d+:)?\d+:\d+[.,]\d+)"
    for block in re.split(r"\n\s*\n", text.replace("\r", "").lstrip("\ufeff")):
        m = re.search(stamp + r"\s*-->\s*" + stamp + r"[^\n]*\n(.+)", block, re.S)
        if not m:
            continue
        s, e = (seconds(m.group(i).replace(",", ".")) for i in (1, 2))
        parts = re.sub(r"<[^>]+>", "", m.group(3)).split()
        whole = sum(len(x) + 1 for x in parts)
        for x in parts:
            long = (e - s) * (len(x) + 1) / whole
            out.append({"w": x, "s": round(s, 3), "e": round(s + long, 3)})
            s += long
    if not out:
        raise Fehler("In dieser Datei sind keine Untertitel mit Zeiten.")
    return {"language": "?", "words": out}


def sentences(words, gap=0.8, longest=14):
    group = []
    for w in words:
        if group and (w["s"] - group[-1]["e"] > gap or len(group) >= longest
                      or group[-1]["w"][-1] in ".!?"):
            yield group
            group = []
        group.append(w)
    if group:
        yield group


def export_audio(video, track, target, start=0.0, end=None):
    """Ton auf genau derselben Zeitachse wie das Video."""
    cut = ["-ss", f"{start:.3f}"] if start else []
    if end is not None:
        cut += ["-t", f"{end - start:.3f}"]
    codec = ["-c:a", "pcm_s16le"] if Path(target).suffix.lower() == ".wav" else ["-b:a", "128k"]
    ffmpeg(*cut, "-i", Path(video).resolve(), "-map", f"0:a:{track}", "-af",
           "aresample=async=1:first_pts=0", "-ar", "44100", *codec, "-y", target)


def cmd_ton(a):
    pick_track(a)
    info = probe(a.video)
    if a.track >= info["audio_tracks"]:
        raise Fehler("Dieses Video hat keine passende Tonspur.")
    start = seconds(a.von)
    end = min(seconds(a.bis), info["duration"]) if a.bis else None
    if start >= (end or info["duration"]):
        raise Fehler("Das Ende muss nach dem Anfang liegen.")
    work = workdir(a.video)
    work.mkdir(parents=True, exist_ok=True)
    part = f"-{start:.0f}-{end or info['duration']:.0f}" if start or end else ""
    target = work / f"ton{part}.{'wav' if a.wav else 'mp3'}"
    export_audio(a.video, a.track, target, start, end)
    show({"audio": str(target), "from": start, "size_mb": round(target.stat().st_size / 1e6, 1)})


def cmd_laden(a):
    host = urllib.parse.urlsplit(a.link)
    name = host.hostname or ""
    if host.scheme != "https" or not (name + ".").endswith(
            (".elevenlabsusercontent.com.", ".elevenlabs.io.")) and name not in (
            "elevenlabsusercontent.com", "elevenlabs.io"):
        raise Fehler("Hier werden nur https-Links von ElevenLabs geladen.")
    target = Path(a.ziel).resolve()
    if target.exists():
        raise Fehler(f"{target} gibt es schon. Bitte einen neuen Namen nehmen.")
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with urllib.request.urlopen(a.link, timeout=120) as answer:
            target.write_bytes(answer.read())
        info = probe(target)
    except urllib.error.URLError as e:
        raise Fehler(f"Laden ging nicht ({e}). Die Links gelten nur etwa zwei Stunden; "
                     "die Erzeugung erneut abrufen, nicht neu erzeugen.") from None
    except Fehler:
        target.unlink(missing_ok=True)
        raise Fehler("Unter dem Link lag keine Ton- oder Videodatei.") from None
    show({"file": str(target), "seconds": round(info["duration"], 2),
          "size_mb": round(target.stat().st_size / 1e6, 2)})


def cmd_text(a):
    pick_track(a)
    info = probe(a.video)
    if a.track >= info["audio_tracks"]:
        raise Fehler("Dieses Video hat keine passende Tonspur.")
    work = workdir(a.video)
    target = work / "text.json"
    if a.importieren:
        path = Path(a.importieren)
        if not path.is_file():
            raise Fehler(f"Datei nicht gefunden: {path}")
        data = (words_from_json(load(path)) if path.suffix.lower() == ".json" else
                words_from_subtitles(path.read_text(encoding="utf-8-sig")))
        if data["words"][-1]["e"] > info["duration"] + 2:
            raise Fehler("Dieser Text ist länger als das Video und gehört wohl nicht dazu.")
        save(target, data)
    elif a.elevenlabs and (a.neu or not target.is_file()):
        with tempfile.TemporaryDirectory() as tmp:
            mp3 = Path(tmp) / "ton.mp3"
            export_audio(a.video, a.track, mp3)
            save(target, words_from_json(api_transcribe(mp3, a.lang)))
    elif a.neu or not target.is_file():
        if not speech_ready():
            raise Fehler("Die Spracherkennung ist nicht installiert (einrichten --sprache).")
        work.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            wav, out = Path(tmp) / "ton.wav", Path(tmp) / "text.json"
            ffmpeg("-i", Path(a.video).resolve(), "-map", f"0:a:{a.track}", "-af",
                   "aresample=async=1:first_pts=0", "-ac", "1", "-ar", "16000", wav)
            run([venv_python(), "-c", WHISPER, wav, out, a.modell, a.lang or "",
                 "1" if a.gpu else "0", a.namen or ""])
            save(target, load(out))
    data = load(target)
    lines = [f"[{g[0]['s']:.2f}-{g[-1]['e']:.2f}] " + " ".join(w["w"] for w in g)
             for g in sentences(data["words"])]
    (work / "text.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    show({"language": data["language"], "words": len(data["words"]),
          "read_this": str(work / "text.txt"), "word_times": str(target)})


def need_text(video):
    path = workdir(video) / "text.json"
    if not path.is_file():
        raise Fehler("Dafuer muss zuerst der Text erkannt werden.")
    return load(path)["words"]


def plain(word):
    return re.sub(r"\W+", "", word["w"].lower())


def cmd_suche(a):
    words = [(plain(w), w) for w in need_text(a.video)]
    wanted = [x for x in (plain({"w": w}) for w in a.worte.split()) if x]
    if not wanted:
        raise Fehler("Bitte ein Wort oder einen Satzteil angeben.")
    hits = []
    for i in range(len(words) - len(wanted) + 1):
        if all(difflib.SequenceMatcher(None, words[i + k][0], x).ratio() >= 0.8 for k, x in enumerate(wanted)):
            part = words[max(0, i - 5):i + len(wanted) + 5]
            hits.append({"start": words[i][1]["s"], "end": words[i + len(wanted) - 1][1]["e"],
                         "context": " ".join(w["w"] for _, w in part)})
    show({"found": len(hits), "hits": hits[:60]})


def cmd_doppelt(a):
    """Findet Saetze, die kurz danach noch einmal neu angesetzt wurden."""
    lines = [g for g in sentences(need_text(a.video)) if len(g) >= 3]
    out = []
    for i, g in enumerate(lines):
        one = [plain(w) for w in g]
        for later in lines[i + 1:i + 4]:
            two = [plain(w) for w in later]
            if later[0]["s"] - g[-1]["e"] > 30:
                break
            same = difflib.SequenceMatcher(None, one, two[:len(one) + 2]).ratio()
            if same >= 0.72:
                out.append({"earlier": [g[0]["s"], g[-1]["e"]], "text": " ".join(w["w"] for w in g),
                            "again_at": later[0]["s"], "again": " ".join(w["w"] for w in later)})
                break
    words, starts, i = need_text(a.video), [], 0
    while i < len(words):
        for n in (5, 4, 3, 2):
            one, two = words[i:i + n], words[i + n:i + 2 * n]
            if len(two) == n and [plain(w) for w in one] == [plain(w) for w in two] and two[0]["s"] - one[-1]["e"] < 1.5:
                starts.append({"cut": [one[0]["s"], two[0]["s"]], "text": " ".join(w["w"].strip() for w in one + two)})
                i += n - 1
                break
        i += 1
    show({"repeated": len(out), "takes": out, "false_starts": starts,
          "false_starts_hint": "Direkt doppelt gesagt. Versprecher: den Bereich cut herausschneiden. Ausruf zur Betonung: lassen.",
          "hint": "Meist ist der spaetere Anlauf der gute. Vor dem Entfernen pruefen, ob es Absicht war."})


def scene_cuts(video, limit):
    _, err = ffmpeg("-i", Path(video).resolve(), "-an", "-vf",
                    f"scale=320:-2,blackdetect=d=0.05:pix_th=0.12:pic_th=0.97,select='gt(scene,{limit})',showinfo", "-f", "null", "-",
                    log="info")
    dark = [(round(float(a), 2), round(float(b), 2)) for a, b in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", err)]
    cuts = [round(float(t), 2) for t in re.findall(r"pts_time:([\d.]+)", err)]
    return [t for t in cuts if not any(a - 0.1 <= t <= b + 0.1 for a, b in dark)], dark


def cmd_szenen(a):
    times, dark = scene_cuts(a.video, a.schwelle)
    show({"cuts": len(times), "times": times[:500], "black": dark[:200],
          "hint": "Schwarze Stellen sind in Spielen oft Tod, Neustart oder Laden. Das Spannende liegt kurz davor."})


def cmd_geraeusche(a):
    pick_track(a)
    show(listen_brief(listen(a.video, venv_python(), a.track)))


def cmd_regie(a):
    cuts, dark = scene_cuts(a.video, 0.35) if a.szenen else ([], [])
    show(script_book(a.video, cuts, dark))


def transcribe_result(video, lang, model):
    with tempfile.TemporaryDirectory() as tmp:
        wav, out = Path(tmp) / "ton.wav", Path(tmp) / "text.json"
        ffmpeg("-i", video, "-map", "0:a:0", "-ac", "1", "-ar", "16000", wav)
        run([venv_python(), "-c", WHISPER, wav, out, model, lang or "", "0"])
        return load(out)["words"]


def part(*args):
    """Einen eigenen Befehl still ausfuehren. Antwort und Fehlermeldung."""
    p = subprocess.run([sys.executable, Path(__file__).resolve(), *map(str, args)], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       **({"creationflags": 0x08000000} if os.name == "nt" else {}))
    try:
        return json.loads(p.stdout.decode("utf-8", "replace")) if not p.returncode else None, p.stderr.decode("utf-8", "replace").strip()[-300:]
    except ValueError:
        return None, "keine lesbare Antwort"


def cmd_sichten(a):
    """Die ganze Vorarbeit in einem Aufruf: Text, Geraeusche, Spielmomente, Facecam, Regiebuch und ein Uebersichtsbild."""
    work = workdir(a.video)
    info = probe(a.video)
    out, missing = [], []

    def go(name, title, *args):
        print(f"Vorarbeit: {title}", file=sys.stderr, flush=True)
        got, note = part(name, a.video, *args)
        if got is None:
            missing.append(f"{title}: {note.splitlines()[-1][:160] if note else 'ging nicht'}")
        return got

    first = go("analyse", "Lautstärke")
    if info["audio_tracks"]:
        go("text", "Sprache", *(["--lang", a.lang] if a.lang else []))
        go("geraeusche", "Geräusche")
    if info["has_video"] and not info.get("still"):
        go("momente", "Spielmomente", "--spiel", a.spiel)
        cam = go("facecam", "Facecam")
    else:
        cam = None
    go("regie", "Regiebuch")
    out.append(f"{Path(a.video).name}: {clock(info['duration'])}, {info.get('width')}x{info.get('height')}"
               + (f", Ton: {first['sound']}" if first and first.get("sound") else "" if info["audio_tracks"] else ", ohne Ton"))
    if first and first.get("warning"):
        out.append(first["warning"])
    if cam and cam.get("cam"):
        unsure = ", Ränder unsicher: " + ", ".join(map(str, cam["guessed_edges"])) if cam.get("guessed_edges") else ""
        out.append(f"Facecam: cam {json.dumps(cam['cam'])}{unsure}, Kontrollbild {Path(cam['check_image']).resolve().as_posix()}")
    elif cam is not None:
        out.append("Facecam: keine gefunden")
    if missing:
        out.append("Ging nicht: " + "; ".join(missing))
    # Wichtigste Stellen zuerst: Spielmomente, dann Lachen und Schreie, dann laute Stellen
    marks = []
    for file, key, value in (("momente.json", "events", lambda e: (0, e["t"])), ("geraeusche.json", "events", lambda e: (1 - e["sure"] / 2, e["start"])),
                             ("analyse.json", "loud_moments", lambda e: (2 - e["louder_db"] / 100, e["t"]))):
        if (work / file).is_file():
            marks += [value(e) for e in load(work / file).get(key, []) if e.get("type") not in ("Sprache", "Musik")]
    if info["has_video"] and not info.get("still"):
        times = []
        spread = max(1.5, min(20, info["duration"] / 30))
        for _, t in sorted(marks) + [(9, info["duration"] * (i + 0.5) / 12) for i in range(12)]:
            t = max(0, min(t, info["duration"] - 0.3))
            if len(times) < 12 and all(abs(t - x) >= spread for x in times):
                times.append(t)
        sheet = work / "sichten.jpg"
        try:
            make_sheet(a.video, sorted(times), sheet)
            out.append(f"Übersichtsbild {sheet.resolve().as_posix()}, von links nach rechts: " + ", ".join(clock(t) for t in sorted(times)))
        except Fehler as e:
            missing.append(str(e))
    book = work / "regiebuch.txt"
    if book.is_file():
        text = re.sub(r"(?m)^(\S+)  ", r"\1 ", book.read_text("utf-8")).strip()
        most = max(1500, a.zeichen)
        if len(text) > most:
            # Bei langen Aufnahmen nur Zeilen mit einem Ereignis, der Rest steht in der Datei
            rows = [r for r in text.splitlines() if "[" in r]
            text = "\n".join(rows)
            while len(text) > most and rows:
                rows = rows[::2] if len(text) > most * 1.6 else rows[:-1]
                text = "\n".join(rows)
            text += f"\n(gekürzt, alles steht in {book.resolve().as_posix()})"
        out.append("Regiebuch:\n" + text)
    print("\n".join(out))


def cmd_feinschliff(a):
    """timing und kritik in einem Aufruf, direkt in derselben Datei."""
    got, note = part("timing", a.plan, "--tempo", a.tempo, "--ersetzen", *(["--pointe", a.pointe] if a.pointe else []))
    check, more = part("kritik", a.plan)
    show({"timing": {k: v for k, v in got.items() if k not in ("plan", "hint")} if got else f"nicht geaendert: {note}", "kritik": check or more})


def cmd_hoertest(a):
    if not speech_ready():
        raise Fehler("Die Spracherkennung ist nicht installiert (einrichten --sprache).")
    plan = read_plan(a.plan)
    if not plan["output"].is_file():
        raise Fehler("Das fertige Video gibt es noch nicht. Erst schneiden.")
    show(hearing_test(plan, plan_words(plan), lambda video: transcribe_result(video, a.lang, a.modell)))


def cmd_verfolgen(a):
    result, points = track(a.video, venv_python(), a.von, a.bis, a.bereich, a.name, a.bilder, a.sicher)
    # Kontrollbild: gefundene Stelle rot eingerahmt
    chosen = [points[round(i * (len(points) - 1) / 7)] for i in range(8)]
    with tempfile.TemporaryDirectory() as tmp:
        for i, p in enumerate(chosen):
            box = f"x=iw*{p[1] - p[3] / 2:.4f}:y=ih*{p[2] - p[4] / 2:.4f}:w=iw*{p[3]:.4f}:h=ih*{p[4]:.4f}"
            ffmpeg("-ss", f"{p[0]:.3f}", "-i", Path(a.video).resolve(), "-frames:v", "1", "-vf",
                   f"scale=480:-2,drawbox={box}:c=red:t=3", "-y", Path(tmp) / f"{i}.jpg")
        target = Path(result["track"]).with_suffix(".jpg")
        ffmpeg("-i", Path(tmp) / "%d.jpg", "-vf", "tile=4x2:padding=4", "-frames:v", "1", "-update", "1", "-y", target)
    result["check_image"] = str(target)
    result["times"] = [clock(p[0]) for p in chosen]
    show(result)


def cmd_ansicht(a):
    plan = read_plan(a.plan, a.vorschau)
    video = plan["output"]
    if a.vorschau:
        video = video.with_name(video.stem + "-vorschau.mp4")
    show({"page": str(write_page(plan, Path(a.plan).resolve(), video)),
          "hint": "Im Browser oeffnen, Stellen anklicken, Anmerkungen kopieren und hier einfuegen."})


def cmd_freistellen(a):
    show(cut_person(a.video, venv_python(), a.von, a.bis, a.bereich, a.ziel, a.hoehe))


def cmd_programm(a):
    import studio
    if a.verknuepfung:
        return show(studio.shortcut())
    if a.start:
        return show(studio.start_apart())
    studio.serve(not a.ohne_fenster, a.port)


def cmd_modell(a):
    show(make(a, venv_python()))


def cmd_xml(a):
    plan = read_plan(a.plan)
    target = plan["output"].with_suffix(".xml")
    if target.exists() and not a.ersetzen:
        raise Fehler(f"{target} gibt es schon. Mit --ersetzen ueberschreiben.")
    show({"xml": str(target), "not_included": write_xml(plan, target) or "nichts, reine Schnitte"})


# ---------------------------------------------------------------- Rohschnitt

FILLERS = {"äh", "ähm", "öh", "öhm", "ehm", "ähh", "ähhm", "hm", "hmm", "hmhm", "mh", "mhm", "em", "uh", "uhm", "erm"}
MISHEARD = {"in", "im", "an", "am", "um", "ihm", "eh", "ä"}  # so versteht die Erkennung ein Aehm oft


def fillers(words):
    """Aehs und Aehms, auch falsch verstandene: ein kurzes Wort, das allein oder vor einem Komma keinen Sinn ergibt."""
    found = set()
    for i, w in enumerate(words):
        bare = re.sub(r"[^\w]", "", w["w"]).lower()
        before = w["s"] - words[i - 1]["e"] if i else 9
        after = words[i + 1]["s"] - w["e"] if i + 1 < len(words) else 9
        alone = before > 0.8 and after > 0.8 and bare in MISHEARD and w["e"] - w["s"] < 0.7
        cut_off = bare in MISHEARD and w["w"].rstrip()[-1:] in ",.…-" and (before > 0.3 or bare in ("eh", "ä"))
        after_comma = bare in ("eh", "ä") and i and words[i - 1]["w"].rstrip().endswith(",")
        if bare in FILLERS or alone or cut_off or after_comma:
            found.add(i)
    return found


def cmd_rohschnitt(a):
    info = probe(a.video)
    work, end = workdir(a.video), info["duration"]
    text, gone = work / "text.json", []
    a.nach = a.nach or ("sprache" if text.is_file() and load(text)["words"] else "ton")
    if a.nach == "sprache":
        if not text.is_file():
            raise Fehler("Dafuer muss zuerst der Text erkannt werden.")
        words = load(text)["words"]
        drop = set() if a.aehs_lassen else fillers(words)
        gone = [words[i] for i in sorted(drop)]
        keep = [[w["s"], w["e"]] for i, w in enumerate(words) if i not in drop]
    else:
        if not (work / "analyse.json").is_file():
            raise Fehler("Dafuer muss das Video zuerst analysiert werden.")
        if not info["audio_tracks"]:
            raise Fehler("Diese Aufnahme hat keinen Ton. Die Abschnitte nach bilder, momente und anzeige festlegen.")
        keep, last = [], 0.0
        for s, e in load(work / "analyse.json")["pauses"]:
            if s > last:
                keep.append([last, s])
            last = e
        if last < end:
            keep.append([last, end])
    merged = []
    for s, e in keep:
        # Der Rand darf nicht in ein entferntes Aehm ragen
        s, e = max([0.0, s - a.rand] + [g["e"] for g in gone if g["e"] <= s + 0.02]), \
            min([end, e + a.rand] + [g["s"] for g in gone if g["s"] >= e - 0.02])
        if merged and any(merged[-1][1] <= g["s"] + 0.02 and g["e"] <= s + 0.02 for g in gone):
            merged.append([s, e])
        elif merged and s - merged[-1][1] < a.pause - 2 * a.rand:
            merged[-1][1] = max(merged[-1][1], e)
        elif e > s:
            merged.append([s, e])
    if not merged:
        raise Fehler("Es bleibt nichts uebrig. Bitte von Hand schneiden.")
    target = Path(a.plan) if a.plan else work / "plan-lang.json"
    if target.exists() and not a.ersetzen:
        raise Fehler(f"{target} gibt es schon. Mit --ersetzen ueberschreiben.")
    source = Path(a.video).resolve()
    save(target, {"format": "long", "output": str(source.with_name(source.stem + "-lang.mp4")),
                  "captions": False,
                  "segments": [{"source": str(source), "start": round(s, 2), "end": round(e, 2)}
                               for s, e in merged]})
    show({"plan": str(target), "cut_by": a.nach, "segments": len(merged), "before": clock(end),
          "after": clock(sum(e - s for s, e in merged)),
          "removed_fillers": [f"{clock(g['s'])} {g['w'].strip()}" for g in gone[:60]]})


# ---------------------------------------------------------------- Pruefen

def cmd_pruefen(a):
    plan = read_plan(a.plan)
    video = plan["output"]
    if not video.is_file():
        raise Fehler("Das fertige Video gibt es noch nicht. Erst schneiden.")
    info = probe(video)
    problems = []
    if [info["width"], info["height"]] != plan["resolution"]:
        problems.append(f"Bildgroesse ist {info['width']}x{info['height']}")
    if abs(info["video_duration"] - plan["duration"]) > 0.1:
        problems.append(f"Laenge ist {info['video_duration']:.2f} s statt {plan['duration']:.2f} s")
    out, _ = run([tool("ffprobe"), "-v", "error", "-select_streams", "a:0", "-show_entries",
                  "stream=duration", "-of", "csv=p=0", video])
    drift = float(out.decode().strip()) - info["video_duration"]
    if abs(drift) > 0.1:
        problems.append(f"Bild und Ton sind {abs(drift):.2f} s unterschiedlich lang")
    _, err = ffmpeg("-i", video, "-vf", "blackdetect=d=0.4:pix_th=0.08", "-an", "-f", "null", "-",
                    log="info")
    black = [[float(s), float(e)] for s, e in
             re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", err)]
    # Farbtafeln und gewollte Blenden duerfen dunkel sein
    dark = [(s["at"], s["at"] + s["length"]) for s in plan["segments"] if s["kind"] == "background"] + \
        [(s["at"] - 0.5, s["at"] + s["fade_in"] + 0.2) for s in plan["segments"] if s["fade_in"]] + \
        [(s["at"] + s["length"] - s["fade_out"] - 0.2, s["at"] + s["length"] + 0.5) for s in plan["segments"] if s["fade_out"]]
    black = [b for b in black if not any(a - 0.1 <= b[0] and b[1] <= e + 0.1 for a, e in dark)]
    if black:
        problems.append(f"{len(black)} schwarze Stellen: " + ", ".join(clock(b[0]) for b in black[:8]))
    loud = measure(video, plan["loudness"])["input_i"]
    if loud == "-inf" or float(loud) < -69:
        problems.append("Der Ton ist stumm")
    elif abs(float(loud) - plan["loudness"]) > 2:
        problems.append(f"Lautheit ist {loud} statt {plan['loudness']} LUFS")
    times = []
    for seg in plan["segments"]:
        times.append(seg["at"] + seg["length"] / 2)
    if len(times) > a.anzahl:
        times = [times[round(i * (len(times) - 1) / (a.anzahl - 1))] for i in range(a.anzahl)]
    first = next((s["source"] for s in plan["segments"] if s.get("source")), video)
    sheet = workdir(first) / f"pruefung-{video.stem}.jpg"
    show({"problems": problems or "keine gefunden", "length": clock(info["video_duration"]),
          "loudness_lufs": loud, "size_mb": round(video.stat().st_size / 1e6, 1),
          "image": str(sheet), "frames": make_sheet(video, times, sheet)})


def cmd_facecam(a):
    got, times = find_cam(a.video, venv_python(), a.von, a.bis)
    if got.get("cam"):
        x, y, w, h = got["cam"]
        target = workdir(a.video) / "facecam.jpg"
        ffmpeg("-ss", f"{times[len(times) // 2]:.3f}", "-i", Path(a.video).resolve(), "-frames:v", "1", "-update",
               "1", "-vf", f"scale=960:-2,drawbox=x=iw*{x}:y=ih*{y}:w=iw*{w}:h=ih*{h}:c=red:t=3", "-y", target)
        got["check_image"] = str(target)
        got["hint"] = "Roter Rahmen ist die gefundene Facecam. Ansehen und Werte bei Bedarf anpassen."
    show(got)


def cmd_momente(a):
    result = find_events(a.video, venv_python(), a.spiel, a.worte, a.vorlage, a.bereich, a.schritt, a.treffer)
    if result["events"]:
        target = workdir(a.video) / "momente.jpg"
        end = probe(a.video)["duration"] - 0.05
        make_sheet(a.video, [min(e["t"], end) for e in result["events"][:24]], target)
        result["image"] = str(target)
    lines = [f"{e['time']} {e['type']}: {e['read']}" for e in result["events"]]
    show(result if len(lines) <= 20 else {**result, "events": lines[:60], "found": len(lines),
                                          "more": "Alle stehen nach regie im Regiebuch."})


def cmd_anzeige(a):
    result = follow_number(a.video, venv_python(), a.bereich, a.name, a.schritt)
    if result["changes"]:
        target = workdir(a.video) / "anzeige.jpg"
        end = probe(a.video)["duration"] - 0.05
        make_sheet(a.video, [min(c["t"] + 0.2, end) for c in result["changes"][:24]], target)
        result["image"] = str(target)
    lines = [f"{c['time']}: {c['from']} -> {c['to']}" for c in result["changes"]]
    show({**result, "changes": lines[:60], **({"more": f"{len(lines)} insgesamt, alle stehen nach regie im Regiebuch"}
                                              if len(lines) > 60 else {})})


def cmd_beliebt(a):
    if not a.link and not a.datei:
        raise Fehler("Bitte einen YouTube-Link angeben.")
    show(popular(a.link, venv_python(), a.datei, a.versatz, a.anzahl))


def cmd_wache(a):
    try:
        show(watch(a.ordner, Path(__file__).resolve(), a.auftrag, a.einmal, a.alle, a.pause, a.lang))
    except KeyboardInterrupt:
        print("Beendet.")


def cmd_kritik(a):
    plan = read_plan(a.plan)
    notes = critique(plan, plan_words(plan))
    show({"length": clock(plan["duration"]), "segments": len(plan["segments"]), "notes": notes or "nichts gefunden"})


def cmd_sfx(_):
    for name in NAMES:
        effect_file(name)
    show({"use": "Im Plan unter sounds: {\"file\": \"sfx:whoosh\", ...}", "effects": NAMES})


def cmd_looks(_):
    show({name: get_look(name).get("beschreibung", "") for name in look_files()})


def cmd_fassungen(a):
    source = Path(a.plan).resolve()
    first = read_plan(source)
    result = []
    for kind in a.formate:
        raw = load(source)
        if raw["format"] == kind:
            continue
        raw, look_at = convert(raw, kind)
        raw["output"] = str(first["output"].with_name(f"{first['output'].stem}-{kind}.mp4"))
        target = source.with_name(f"{source.stem}-{kind}.json")
        if target.exists() and not a.ersetzen:
            raise Fehler(f"{target} gibt es schon. Mit --ersetzen ueberschreiben.")
        save(target, raw)
        try:
            length = read_plan(target)["duration"]
        except Fehler:
            target.unlink()
            raise
        entry = {"format": kind, "plan": str(target), "length": clock(length), "check_segments": look_at}
        if kind == "short" and length > 180:
            entry["warning"] = "Laenger als 3 Minuten, fuer Shorts erst kuerzen."
        result.append(entry)
    show(result)


def onsets(source, track=0, step=0.02):
    """Staerke der Einsaetze: wie ploetzlich es lauter wird."""
    db = levels(source, track, step)
    return [max(0.0, b - a) for a, b in zip(db, db[2:])], step


def cmd_takt(a):
    rise, step = onsets(a.datei)
    hits = []
    for i in range(1, len(rise) - 1):
        around = rise[max(0, i - 25):i + 26]
        if rise[i] >= max(3.0, 2.0 * sum(around) / len(around)) and rise[i] == max(
                rise[max(0, i - 5):i + 6]) and (not hits or i - hits[-1] > 6):
            hits.append(i)
    found = grid(rise, step)
    show({"bpm": found["bpm"], "sure": found["sure"], "bars": found["bars"][:300], "beats": found["beats"][:600],
          "strong_hits": [round((i + 1) * step, 2) for i in hits][:200],
          "hint": "bars ist jeweils die Eins im Takt. Unter 0.3 bei sure ist das Tempo unsicher."})


def cmd_timing(a):
    path = Path(a.plan).resolve()
    raw, plan = load(path), read_plan(path)
    count, beat, tempo = len(raw["segments"]), None, None
    try:
        punch = {int(n) for n in a.pointe.split(",")} if a.pointe else set()
    except ValueError:
        raise Fehler("--pointe braucht Nummern von Abschnitten, z. B. 4,9.") from None
    if any(not 2 <= n <= count for n in punch):
        raise Fehler(f"--pointe nennt den Abschnitt mit der Pointe, von 2 bis {count}.")
    music = plan.get("music")
    if music and not a.ohne_takt:
        found, long = grid(*onsets(music["file"])), probe(music["file"])["duration"]
        tempo = {"bpm": found["bpm"], "sure": found["sure"]}
        if found["sure"] >= 0.3:
            start, beats, strong = seconds(music.get("start", 0)), [], set()
            loop = max(1.0, long - start)
            for turn in range(int(plan["duration"] * 1.3 / loop) + 1):
                for b in found["beats"]:
                    if b >= start:
                        beats.append(b - start + turn * loop)
                        if b in found["bars"]:
                            strong.add(beats[-1])
            beat = {"beats": beats, "strong": strong}
    new, result = tune(raw, plan, a.tempo, punch, beat)
    target = path if a.ersetzen else path.with_name(path.stem + "-timing.json")
    if a.ersetzen:
        shutil.copyfile(path, path.with_name(path.stem + "-vorher.json"))
    else:
        out = Path(new["output"])
        new["output"] = str(out.with_name(out.stem + "-timing.mp4"))
    save(target, new)
    done = read_plan(target)  # meldet sofort, falls etwas nicht mehr passt
    result["before"], result["after"] = clock(result["before"]), clock(done["duration"])
    rest = slack(done)
    show({"plan": str(target), **result, "changed": len(result["moved"]), "moved": result["moved"][:80],
          **({"music": tempo} if tempo else {}), **({"rhythm": rhythm(done)} if rhythm(done) else {}),
          "pauses_inside": rest[:25],
          "hint": "pauses_inside sind Sprechpausen mitten in Abschnitten. Einzeln ansehen: Passiert nichts, dort teilen."})


def cmd_montage(a):
    source, music = Path(a.video).resolve(), Path(a.musik).resolve()
    info = probe(source)
    if a.zeiten:
        moments = [seconds(t) for t in a.zeiten.split(",")]
    else:
        path = workdir(source) / "momente.json"
        if not path.is_file():
            raise Fehler("Bitte --zeiten angeben oder vorher momente ausführen.")
        # die Einblendung kommt kurz nach dem Geschehen
        moments = [max(0, e["t"] - 1) for e in load(path)["events"]]
    if not moments:
        raise Fehler("Es gibt keine Momente für die Montage.")
    found = grid(*onsets(music))
    start = seconds(a.start)
    parts = montage(found, moments, seconds(a.laenge), a.schlaege, start, 0.4)
    segments, skipped = [], []
    for part, m in zip(parts, moments):
        begin = round(max(0, part["start"]), 3)
        if begin + part["length"] > info["duration"]:
            skipped.append(clock(m))
            continue
        segments.append({"source": str(source), "start": begin, "end": round(begin + part["length"], 3), "volume_db": -8,
                         "moments": [{"type": "punch", "t": round(max(0, part["hit"] - 0.12), 3), "hold": 0.25, "sound": False,
                                      **({} if a.format == "long" else {"zoom": 1.4})}]})
    if not segments:
        raise Fehler("Kein Moment passt in das Video.")
    target = Path(a.plan) if a.plan else workdir(source) / "plan-montage.json"
    if target.exists() and not a.ersetzen:
        raise Fehler(f"{target} gibt es schon. Mit --ersetzen ueberschreiben.")
    save(target, {"format": a.format, "look": "gaming", "output": str(source.with_name(source.stem + "-montage.mp4")),
                  "segments": segments, "music": {"file": str(music), "start": start, "volume_db": -8, "duck": False}})
    result = {"plan": str(target), "bpm": found["bpm"], "sure": found["sure"], "segments": len(segments),
              "length": clock(sum(s["end"] - s["start"] for s in segments))}
    if len(moments) > len(parts):
        result["not_used"] = [clock(m) for m in moments[len(parts):]]
    if skipped:
        result["too_close_to_end"] = skipped
    show(result)


def cmd_thumbnail(a):
    """Baut aus einem kurzen Plan ein Bild. Alles aus dem Schnittplan funktioniert auch hier."""
    raw, source = load(a.plan), Path(a.plan).resolve()
    target = Path(a.ziel).resolve()
    if target.suffix.lower() not in (".jpg", ".png"):
        raise Fehler("Das Ziel endet auf .jpg oder .png.")
    if target.exists() and not a.ersetzen:
        raise Fehler(f"{target} gibt es schon. Mit --ersetzen ueberschreiben.")
    with tempfile.TemporaryDirectory(dir=source.parent) as tmp:
        video = Path(tmp) / "bild.mp4"
        raw.update(output=str(video), quality=10)
        raw.setdefault("format", "long")
        raw.setdefault("resolution", [1280, 720])
        copy = source.with_name(f".{source.stem}-bild.json")
        try:
            save(copy, raw)
            plan = read_plan(copy)
            build(copy)
        finally:
            copy.unlink(missing_ok=True)
        t = seconds(a.at) if a.at else plan["duration"] / 2
        if t >= plan["duration"]:
            raise Fehler("--at liegt hinter dem Ende.")
        target.parent.mkdir(parents=True, exist_ok=True)
        for q in (2, 3, 5, 8, 12):
            ffmpeg("-ss", f"{t:.3f}", "-i", video, "-frames:v", "1", "-update", "1", "-pix_fmt",
                   "yuvj420p" if target.suffix.lower() == ".jpg" else "rgb24", "-q:v", q, "-y", target)
            if target.stat().st_size < 1.95e6 or target.suffix.lower() == ".png":
                break
    size = target.stat().st_size / 1e6
    show({"image": str(target), "size_mb": round(size, 2),
          **({"warning": "Ueber 2 MB, fuer YouTube lieber .jpg nehmen."} if size > 2 else {})})


def cmd_sync(a):
    """Versatz zweier Aufnahmen vom selben Moment ueber den Ton."""
    one, step = onsets(a.video)
    two, _ = onsets(a.zweites)
    one, two = one[:int(600 / step)], two[:int(600 / step)]
    most = int(a.max / step)

    def score(lag):
        x, y = (one[lag:], two) if lag >= 0 else (one, two[-lag:])
        n = min(len(x), len(y))
        if n < 5 / step:
            return 0.0
        x, y = x[:n], y[:n]
        size = math.sqrt(sum(map(operator.mul, x, x)) * sum(map(operator.mul, y, y)))
        return sum(map(operator.mul, x, y)) / size if size else 0.0

    ranked = sorted(((score(lag), lag) for lag in range(-most, most + 1)), reverse=True)
    best, lag = ranked[0]
    other = next((s for s, other_lag in ranked if abs(other_lag - lag) > 10), 0.0)
    show({"offset_s": round(lag * step, 2), "match": round(best, 2), "next_best": round(other, 2),
          "sure": best > 0.3 and best > 1.3 * other,
          "meaning": "Zeit im zweiten Video = Zeit im ersten minus offset_s"})


# ---------------------------------------------------------------- Start

def cmd_vorlagen(a):
    """Ohne Angabe die Namen, mit Gruppe und Name das fertige Stueck fuer den Plan."""
    every = load(Path(__file__).resolve().parent.parent / "programm" / "vorlagen.json")
    flat = {}
    for group, items in every.items():
        rows = [x for i in items for x in (i["eintraege"] if isinstance(i, dict) and "eintraege" in i else [i])]
        flat[group] = {(x if isinstance(x, str) else x[1] if isinstance(x, list) else x["name"]): (x[0] if isinstance(x, list) else x) for x in rows}
    flat.pop("klangideen")
    if not a.gruppe:
        return show({k: list(v) for k, v in flat.items()})
    if a.gruppe not in flat:
        raise Fehler(f"Diese Gruppe gibt es nicht. Möglich: {', '.join(flat)}")
    if not a.name:
        return show(flat[a.gruppe])
    if a.name not in flat[a.gruppe]:
        raise Fehler(f"{a.name!r} gibt es nicht. Möglich: {', '.join(flat[a.gruppe])}")
    show(flat[a.gruppe][a.name])


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, func, text, video=True):
        s = sub.add_parser(name, help=text)
        s.set_defaults(func=func)
        if video:
            s.add_argument("video")
        return s

    s = add("einrichten", cmd_einrichten, "Prueft die Werkzeuge", False)
    s.add_argument("--sprache", action="store_true", help="installiert die Spracherkennung")
    s.add_argument("--bild", action="store_true", help="installiert Gesichts- und Schrifterkennung")
    s.add_argument("--ton", action="store_true", help="installiert die Geraeusch-Erkennung")
    s.add_argument("--youtube", action="store_true", help="installiert die Abfrage beliebter Stellen")
    s.add_argument("--modelle", action="store_true", help="installiert das Zeichnen von 3D-Modellen")
    s = add("facecam", cmd_facecam, "Facecam im Bild finden")
    s.add_argument("--von", default="0")
    s.add_argument("--bis")
    s = add("momente", cmd_momente, "Siege, Kills, Tode an der Einblendung erkennen")
    s.add_argument("--spiel", default="allgemein")
    s.add_argument("--worte", help="eigene Woerter, mit Komma getrennt")
    s.add_argument("--vorlage", help="Bildausschnitt, der gesucht wird")
    s.add_argument("--bereich", help="x,y,breite,hoehe von 0 bis 1")
    s.add_argument("--schritt", type=float, help="Sekunden zwischen zwei Bildern")
    s.add_argument("--treffer", type=float, default=0.72, help="Aehnlichkeit zur Vorlage")
    s = add("anzeige", cmd_anzeige, "Zahl in der Spielanzeige verfolgen, z. B. Platz oder Leben")
    s.add_argument("--bereich", required=True, help="x,y,breite,hoehe von 0 bis 1, eng um die Zahl")
    s.add_argument("--name", default="Zahl", help="z. B. Platz")
    s.add_argument("--schritt", type=float, help="Sekunden zwischen zwei Bildern")
    s = add("beliebt", cmd_beliebt, "Oft wiederholte Stellen eines YouTube-Videos", False)
    s.add_argument("link", nargs="?")
    s.add_argument("--datei", help="gespeicherte Angaben statt Link")
    s.add_argument("--versatz", type=float, default=0, help="Sekunden, um die die eigene Datei spaeter beginnt")
    s.add_argument("--anzahl", type=int, default=8)
    s = add("wache", cmd_wache, "Neue Aufnahmen in einem Ordner bearbeiten", False)
    s.add_argument("ordner")
    s.add_argument("--auftrag", help='z. B. "shorts 3", startet Claude Code selbst')
    s.add_argument("--lang")
    s.add_argument("--einmal", action="store_true")
    s.add_argument("--alle", action="store_true", help="auch vorhandene Videos")
    s.add_argument("--pause", type=float, default=20)
    s = add("kritik", cmd_kritik, "Plan vor dem Bauen pruefen", False)
    s.add_argument("plan")
    add("sfx", cmd_sfx, "Eingebaute Soundeffekte", False)
    add("looks", cmd_looks, "Verfuegbare Looks", False)
    s = add("fassungen", cmd_fassungen, "Plan fuer andere Formate umrechnen", False)
    s.add_argument("plan")
    s.add_argument("formate", nargs="+", choices=sorted(SIZES))
    s.add_argument("--ersetzen", action="store_true")
    s = add("analyse", cmd_analyse, "Laenge, Pausen und laute Momente")
    s.add_argument("--track", type=int, help="Tonspur ab 0, ohne Angabe das Mikrofon")
    s = add("bilder", cmd_bilder, "Uebersicht aus Einzelbildern")
    s.add_argument("--von", default="0")
    s.add_argument("--bis")
    s.add_argument("--anzahl", type=int, default=12, choices=range(1, 25), metavar="1-24")
    s.add_argument("--at", nargs="+", help="genaue Zeiten")
    s = add("text", cmd_text, "Gesprochenes erkennen")
    s.add_argument("--track", type=int, help="Tonspur ab 0, ohne Angabe das Mikrofon")
    s.add_argument("--modell", default="small")
    s.add_argument("--lang", help="z. B. de")
    s.add_argument("--namen", help="Namen und Fachwoerter, damit sie richtig erkannt werden")
    s.add_argument("--gpu", action="store_true")
    s.add_argument("--neu", action="store_true")
    s.add_argument("--elevenlabs", action="store_true", help="ueber ELEVENLABS_API_KEY, kostet Credits")
    s.add_argument("--importieren", metavar="DATEI", help="JSON, SRT oder VTT uebernehmen")
    s = add("ton", cmd_ton, "Ton als Datei speichern")
    s.add_argument("--track", type=int, help="Tonspur ab 0, ohne Angabe das Mikrofon")
    s.add_argument("--von", default="0")
    s.add_argument("--bis")
    s.add_argument("--wav", action="store_true")
    s = add("suche", cmd_suche, "Wo wird etwas gesagt?")
    s.add_argument("worte")
    add("doppelt", cmd_doppelt, "Neu angesetzte Saetze finden")
    s = add("szenen", cmd_szenen, "Szenenwechsel finden")
    s.add_argument("--schwelle", type=float, default=0.35)
    s = add("geraeusche", cmd_geraeusche, "Lachen, Schreie, Knalle, Musik erkennen")
    s.add_argument("--track", type=int, help="Tonspur ab 0, ohne Angabe das Mikrofon")
    s = add("regie", cmd_regie, "Alles Bekannte auf einer Zeitachse")
    s.add_argument("--szenen", action="store_true", help="Bildwechsel dazu, dauert laenger")
    s = add("sichten", cmd_sichten, "Ganze Vorarbeit in einem Aufruf, spart Claude viel Lesen")
    s.add_argument("--spiel", default="allgemein")
    s.add_argument("--lang")
    s.add_argument("--zeichen", type=int, default=6000, help="so lang darf das Regiebuch hoechstens sein")
    s = add("feinschliff", cmd_feinschliff, "timing und kritik in einem Aufruf", False)
    s.add_argument("plan")
    s.add_argument("--tempo", default="normal", choices=("ruhig", "normal", "schnell"))
    s.add_argument("--pointe")
    s = add("hoertest", cmd_hoertest, "Ist im fertigen Video alles zu verstehen?", False)
    s.add_argument("plan")
    s.add_argument("--lang")
    s.add_argument("--modell", default="small")
    s = add("verfolgen", cmd_verfolgen, "Ein Objekt im Bild verfolgen")
    s.add_argument("--von", required=True)
    s.add_argument("--bis")
    s.add_argument("--bereich", required=True, help="x,y,breite,hoehe des Objekts bei --von")
    s.add_argument("--name")
    s.add_argument("--bilder", type=int, default=15, choices=range(5, 61), metavar="5-60", help="Bilder pro Sekunde")
    s.add_argument("--sicher", type=float, default=0.35)
    s = add("ansicht", cmd_ansicht, "Seite zum Ansehen und Anmerken", False)
    s.add_argument("plan")
    s.add_argument("--vorschau", action="store_true")
    s = add("freistellen", cmd_freistellen, "Person ohne Greenscreen ausschneiden")
    s.add_argument("--von", default="0")
    s.add_argument("--bis")
    s.add_argument("--bereich", help="nur dieser Teil, etwa die Facecam: x,y,breite,hoehe")
    s.add_argument("--ziel")
    s.add_argument("--hoehe", type=int, default=720, choices=range(120, 2161), metavar="120-2160")
    s = add("programm", cmd_programm, "Cut Pilot als eigenes Fenster mit Timeline", False)
    s.add_argument("--verknuepfung", action="store_true", help="Symbol auf den Schreibtisch legen")
    s.add_argument("--start", action="store_true", help="oeffnen und sofort zurueckkommen")
    s.add_argument("--ohne-fenster", action="store_true", help="nur den Dienst starten")
    s.add_argument("--port", type=int, default=0)
    s = add("modell", cmd_modell, "3D-Modell, 3D-Schrift oder Form als bewegte Ebene", False)
    s.add_argument("was", help="Datei (.stl .3mf .obj .glb .blend .fbx), text:WORT, wuerfel, muenze oder karte")
    s.add_argument("--dauer", type=float, default=3)
    s.add_argument("--bewegung", choices=MOVES, default="drehen")
    s.add_argument("--grad", type=float, default=360, help="so weit drehen, 360 laeuft rund in Schleife")
    s.add_argument("--winkel", type=float, default=0, help="Ausgangslage in Grad")
    s.add_argument("--takt", type=float, default=3, help="Sekunden je Schwung bei pendeln und schweben")
    s.add_argument("--rein", choices=IN, default="nichts")
    s.add_argument("--rein-dauer", type=float, default=0.5)
    s.add_argument("--raus", choices=OUT, default="nichts")
    s.add_argument("--punkte", help="eigene Bewegung als JSON-Datei")
    s.add_argument("--farbe", help="#RRGGBB, ohne Angabe die Farben der Datei")
    s.add_argument("--rand", help="Farbe der Seiten bei Schrift, Muenze und Karte")
    s.add_argument("--bild", help="Bild auf wuerfel, muenze oder karte")
    s.add_argument("--material", choices=("matt", "glanz", "metall"), default="glanz")
    s.add_argument("--schrift", default="Arial Black")
    s.add_argument("--tiefe", type=float, default=0.12, help="Dicke der Schrift")
    s.add_argument("--kamera", type=float, default=14, help="Blick von oben in Grad")
    s.add_argument("--schatten", action="store_true", help="weicher Schatten auf dem Boden")
    s.add_argument("--leuchten", type=float, default=0)
    s.add_argument("--oben", choices=("y", "z"), help="welche Richtung im Modell oben ist")
    s.add_argument("--groesse", type=int, default=900, choices=range(64, 2161), metavar="64-2160", help="laengste Seite in Pixeln")
    s.add_argument("--fps", type=float, default=30, choices=(24, 25, 30, 50, 60))
    s.add_argument("--bild-nur", action="store_true", help="ein Bild (.png) statt Film")
    s.add_argument("--ziel")
    s.add_argument("--ersetzen", action="store_true")
    s = add("szene", cmd_szene, "Animierte Szene als Video, aus einer Vorlage oder eigener .html", False)
    s.add_argument("was", help="liste, vorlage:NAME oder eine .html-Datei")
    s.add_argument("--daten", help="Inhalt der Vorlage als JSON oder JSON-Datei")
    s.add_argument("--dauer", type=float)
    s.add_argument("--format", default="long", choices=sorted(SIZES))
    s.add_argument("--groesse", help="eigene Groesse, z. B. 1280x720")
    s.add_argument("--fps", type=int, default=30, choices=(24, 25, 30, 50, 60))
    s.add_argument("--durchsichtig", action="store_true", help="durchsichtiger Hintergrund (.mov) zum Drueberlegen")
    s.add_argument("--bilder", nargs="?", const="", help="nur Einzelbilder zum Pruefen, z. B. 0.5,2,4")
    s.add_argument("--ohne-ton", action="store_true")
    s.add_argument("--ziel")
    s.add_argument("--ersetzen", action="store_true")
    s = add("musik", cmd_musik, "Eigene Hintergrundmusik ohne Kosten", False)
    s.add_argument("art", help="liste oder eine Art daraus")
    s.add_argument("--dauer", type=float, default=30)
    s.add_argument("--bpm", type=float)
    s.add_argument("--ziel")
    s.add_argument("--ersetzen", action="store_true")
    s = add("vorlagen", cmd_vorlagen, "Fertige Filter, Effekte, Fahrten, Tempo-Kurven, Texte und Untertitel", False)
    s.add_argument("gruppe", nargs="?", help="filter, effekte, bewegung, tempo, uebergaenge, texte, untertitel")
    s.add_argument("name", nargs="?")
    s = add("elevenlabs", cmd_elevenlabs, "Sounds, Musik und Stimmen mit dem eigenen ElevenLabs-Schluessel, kostet Credits", False)
    s.add_argument("was", choices=("stand", "stimmen", "sound", "musik", "stimme"))
    s.add_argument("text", nargs="?")
    s.add_argument("--dauer", type=float)
    s.add_argument("--schleife", action="store_true")
    s.add_argument("--stimme", help="Kennung aus stimmen")
    s.add_argument("--ja", action="store_true", help="die Person hat den Kosten zugestimmt")
    s = add("xml", cmd_xml, "Schnitt fuer Premiere oder DaVinci Resolve", False)
    s.add_argument("plan")
    s.add_argument("--ersetzen", action="store_true")
    s = add("takt", cmd_takt, "Schlaege in Musik finden", False)
    s.add_argument("datei")
    s = add("timing", cmd_timing, "Schnitte im Plan fein einstellen", False)
    s.add_argument("plan")
    s.add_argument("--tempo", choices=sorted(SPEED), default="normal")
    s.add_argument("--pointe", help="Abschnitte mit einer Pointe, z. B. 4,9: davor bleibt etwas Luft")
    s.add_argument("--ohne-takt", action="store_true", help="nicht auf die Musik schneiden")
    s.add_argument("--ersetzen", action="store_true", help="den Plan selbst aendern, vorher wird er gesichert")
    s = add("montage", cmd_montage, "Momente im Takt der Musik schneiden")
    s.add_argument("musik")
    s.add_argument("--zeiten", help="Hoehepunkte, z. B. 12.5,48,1:32")
    s.add_argument("--laenge", default="45")
    s.add_argument("--schlaege", type=int, default=4, choices=(1, 2, 4, 8, 16), help="Schlaege je Schnitt")
    s.add_argument("--start", default="0", help="Einstieg in die Musik")
    s.add_argument("--format", default="long", choices=sorted(SIZES))
    s.add_argument("--plan")
    s.add_argument("--ersetzen", action="store_true")
    s = add("thumbnail", cmd_thumbnail, "Vorschaubild aus einem Plan", False)
    s.add_argument("plan")
    s.add_argument("ziel")
    s.add_argument("--at")
    s.add_argument("--ersetzen", action="store_true")
    s = add("sync", cmd_sync, "Zwei Aufnahmen zueinander ausrichten")
    s.add_argument("zweites")
    s.add_argument("--max", type=float, default=30, help="groesster Versatz in Sekunden")
    s = add("standbild", cmd_standbild, "Ein Bild in voller Groesse")
    s.add_argument("--at", required=True)
    s.add_argument("--bereich", help="nur dieser Ausschnitt: x,y,breite,hoehe")
    s.add_argument("--raster", action="store_true", help="Messraster zum Ablesen von Koordinaten")
    s.add_argument("--ziel")
    s = add("laden", cmd_laden, "Datei von ElevenLabs speichern", False)
    s.add_argument("link")
    s.add_argument("ziel")
    s = add("rohschnitt", cmd_rohschnitt, "Plan ohne lange Pausen")
    s.add_argument("--nach", choices=("ton", "sprache"), help="ohne Angabe nach Sprache, sobald der Text erkannt ist")
    s.add_argument("--aehs-lassen", action="store_true", help="Aehs und Aehms nicht herausschneiden")
    s.add_argument("--pause", type=float, default=1.2)
    s.add_argument("--rand", type=float, default=0.2)
    s.add_argument("--plan")
    s.add_argument("--ersetzen", action="store_true")
    s = add("schneiden", cmd_schneiden, "Video nach Plan bauen", False)
    s.add_argument("plan")
    s.add_argument("--vorschau", action="store_true")
    s.add_argument("--schnell", action="store_true", help="mit der Grafikkarte rechnen, wenn es geht")
    s.add_argument("--ersetzen", action="store_true")
    s = add("pruefen", cmd_pruefen, "Fertiges Video pruefen", False)
    s.add_argument("plan")
    s.add_argument("--anzahl", type=int, default=12, choices=range(2, 25), metavar="2-24")
    a = p.parse_args()
    try:
        a.func(a)
    except Fehler as e:
        print(f"FEHLER: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Abgebrochen.", file=sys.stderr)
        return 130
    except PermissionError as e:
        print(f"FEHLER: Kein Zugriff auf {e.filename}. Ist die Datei noch in einem anderen Programm offen?", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
