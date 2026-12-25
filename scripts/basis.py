"""Gemeinsame Helfer: FFmpeg starten, Zeiten, JSON, Videodaten."""
import hashlib
import json
import math
import os
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.request
from fractions import Fraction
from pathlib import Path

HOME = Path(os.environ.get("VIDEOSCHNITT_HOME", Path.home() / ".videoschnitt"))
RATE = 48000


class Fehler(Exception):
    pass


# ---------------------------------------------------------------- Hilfen

def tool(name):
    path = os.environ.get(name.upper()) or shutil.which(name)
    if not path:
        raise Fehler(f"{name} fehlt. Bitte zuerst die Einrichtung ausfuehren.")
    return path


def run(cmd, cwd=None):
    p = subprocess.run([str(c) for c in cmd], cwd=cwd, stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    err = p.stderr.decode("utf-8", "replace")
    if p.returncode:
        raise Fehler(f"{Path(str(cmd[0])).name} ist fehlgeschlagen:\n{err.strip()[-1500:]}")
    return p.stdout, err


def ffmpeg(*args, cwd=None, log="error"):
    args = list(args)
    if "-filter_complex" in args and len(str(args[args.index("-filter_complex") + 1])) > 6000:
        # Windows nimmt nur etwa 32000 Zeichen je Befehl, darum lange Filter ueber eine Datei
        k = args.index("-filter_complex")
        handle, name = tempfile.mkstemp(prefix="filter-", suffix=".txt")
        with open(handle, "w", encoding="utf-8") as out:
            out.write(args[k + 1])
        try:
            return ffmpeg(*args[:k], graph_option(), name, *args[k + 2:], cwd=cwd, log=log)
        finally:
            os.unlink(name)
    return run([tool("ffmpeg"), "-hide_banner", "-nostats", "-loglevel", log, *args], cwd)


def ffmpeg_version():
    out, _ = run([tool("ffmpeg"), "-version"])
    return out.decode("utf-8", "replace").split()[2]


def graph_option():
    """Lange Filter kommen aus einer Datei. Die Option dafuer heisst ab FFmpeg 7 anders."""
    word = ffmpeg_version().lstrip("nv")
    major = word.split(".")[0]
    old = major.isdigit() and int(major) < 7
    return "-filter_complex_script" if old else "-/filter_complex"


def seconds(value):
    """Nimmt 83.5, "83.5", "1:23.5" oder "1:02:03"."""
    if isinstance(value, bool) or value is None:
        raise Fehler(f"Ungueltige Zeit: {value!r}")
    try:
        total = 0.0
        for part in str(value).split(":"):
            total = total * 60 + float(part)
    except ValueError:
        raise Fehler(f"Ungueltige Zeit: {value!r}") from None
    if not math.isfinite(total) or total < 0:
        raise Fehler(f"Ungueltige Zeit: {value!r}")
    return total


def clock(t):
    ms = round(t * 1000)
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    return (f"{h}:" if h else "") + f"{m:02d}:{ms // 1000:02d}.{ms % 1000 // 100}"


def load(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise Fehler(f"Datei nicht gefunden: {path}") from None
    except json.JSONDecodeError as e:
        raise Fehler(f"{path} ist kein gueltiges JSON (Zeile {e.lineno}): {e.msg}") from None


def save(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def show(data):
    print(json.dumps(data, ensure_ascii=False, indent=1))


def fetch(link, target, digest):
    """Laedt ein Modell einmal herunter und prueft, dass es genau die erwartete Datei ist."""
    if target.is_file() and hashlib.sha256(target.read_bytes()).hexdigest() == digest:
        return
    try:
        with urllib.request.urlopen(link, timeout=300) as answer:
            data = answer.read()
    except urllib.error.URLError as e:
        raise Fehler(f"{target.name} liess sich nicht laden: {e}") from None
    if hashlib.sha256(data).hexdigest() != digest:
        raise Fehler(f"{target.name} stimmt nicht mit der erwarteten Datei ueberein.")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)


def workdir(source):
    source = Path(source).resolve()
    return source.parent / "schnitt" / source.name


OWN = "geschnitten mit videoschnitt"


def probe(source):
    source = Path(source)
    if not source.is_file():
        raise Fehler(f"Video nicht gefunden: {source}")
    try:
        out, _ = run([tool("ffprobe"), "-v", "error", "-show_format", "-show_streams",
                      "-of", "json", source])
    except Fehler:
        raise Fehler(f"{source.name} ist keine lesbare Video-, Ton- oder Bilddatei. Vielleicht laeuft die Aufnahme "
                     "noch oder wurde abgebrochen.") from None
    data = json.loads(out)
    video = [s for s in data["streams"] if s["codec_type"] == "video"
             and not s.get("disposition", {}).get("attached_pic")]
    audio = [s for s in data["streams"] if s["codec_type"] == "audio"]
    still = data["format"].get("format_name", "").endswith("_pipe") or \
        data["format"].get("format_name") == "image2"
    tags = {k.lower(): str(v) for k, v in (data["format"].get("tags") or {}).items()}
    info = {"file": str(source.resolve()), "still": still, "own": tags.get("comment") == OWN,
            "duration": 0.0 if still else float(data["format"].get("duration", 0)),
            "audio_tracks": len(audio),
            "audio_titles": [str((s.get("tags") or {}).get("title", "")) for s in audio], "has_video": bool(video)}
    if video:
        v = video[0]
        w, h = v["width"], v["height"]
        turn = next((abs(int(d["rotation"])) for d in v.get("side_data_list", [])
                     if "rotation" in d), 0)
        if turn % 180 == 90:
            w, h = h, w
        fps = v.get("avg_frame_rate", "0/0")
        fps = Fraction(fps) if not fps.endswith("/0") else Fraction(30)
        info.update(width=w, height=h, fps=round(float(fps), 3), codec=v["codec_name"],
                    interlaced=v.get("field_order") in ("tt", "bb", "tb", "bt"),
                    hdr=v.get("color_transfer") in ("smpte2084", "arib-std-b67"))
        info["video_duration"] = float(v.get("duration", info["duration"]))
    return info


def nice_fps(value):
    known = [Fraction(24000, 1001), Fraction(24), Fraction(25), Fraction(30000, 1001),
             Fraction(30), Fraction(50), Fraction(60000, 1001), Fraction(60)]
    return min(known, key=lambda k: abs(float(k) - float(value)))
