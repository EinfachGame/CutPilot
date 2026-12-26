"""3D-Modelle, 3D-Schrift und einfache Formen als bewegte Ebene mit durchsichtigem Hintergrund."""
import json
import math
import os
import shutil
import subprocess
import tempfile
from fractions import Fraction
from pathlib import Path

import effekte as fx
from basis import Fehler, ffmpeg, load, probe, run, tool

HERE = Path(__file__).resolve().parent
FILES = {".stl", ".obj", ".glb", ".gltf", ".3mf"}
BLENDER = {".blend", ".fbx"}
SHAPES = {"wuerfel": "Würfel", "muenze": "Münze", "karte": "Karte"}
MOVES = ("drehen", "pendeln", "schweben", "still")
IN, OUT = ("pop", "fallen", "heranfliegen", "nichts"), ("pop", "wegfliegen", "nichts")
KEYS = {"t", "turn", "tilt", "roll", "size", "x", "y", "alpha", "ease"}


def soft(p):
    p = min(1.0, max(0.0, p))
    return p * p * (3 - 2 * p)


def over(p):
    """Schwingt etwas ueber das Ziel hinaus, wirkt lebendig."""
    p = min(1.0, max(0.0, p)) - 1
    return 1 + 2.9 * p ** 3 + 1.9 * p ** 2


def bounce(p):
    """Fallen mit zwei kleinen Huepfern, 0 oben bis 1 unten."""
    p = min(1.0, max(0.0, p))
    for start, end, high in ((0, 0.5, 1), (0.5, 0.8, 0.16), (0.8, 1, 0.04)):
        if p <= end:
            if start == 0:
                return (p / end) ** 2
            q = (p - start) / (end - start)
            return 1 - high * 4 * q * (1 - q)
    return 1.0


def keyed(points, t):
    now = dict(points[0])
    for a, b in zip(points, points[1:]):
        if t >= b["t"]:
            now = dict(b)
        elif t > a["t"]:
            p = (t - a["t"]) / (b["t"] - a["t"])
            p = {"linear": p, "fast_start": 1 - (1 - p) ** 2, "snap": 0, "over": over(p)}.get(b["ease"], soft(p))
            return {k: a[k] + (b[k] - a[k]) * p for k in KEYS - {"t", "ease"}}
    return {k: now[k] for k in KEYS - {"t", "ease"}}


def read_points(path):
    raw = load(path)
    if not isinstance(raw, list) or not raw:
        raise Fehler("--punkte braucht eine Liste wie [{\"t\":0,\"turn\":0},{\"t\":1,\"turn\":180}].")
    out, last = [], {"turn": 0, "tilt": 0, "roll": 0, "size": 1, "x": 0, "y": 0, "alpha": 1}
    for k in raw:
        if not isinstance(k, dict) or "t" not in k or set(k) - KEYS:
            raise Fehler(f"Punkte haben t und dazu {', '.join(sorted(KEYS - {'t'}))}.")
        if k.get("ease", "smooth") not in ("smooth", "linear", "fast_start", "snap", "over"):
            raise Fehler("ease ist smooth, linear, fast_start, over oder snap.")
        try:
            last = {**last, **{n: float(v) for n, v in k.items() if n != "ease"}, "ease": k.get("ease", "smooth")}
        except (TypeError, ValueError):
            raise Fehler("In den Punkten steht etwas, das keine Zahl ist.") from None
        if not all(math.isfinite(v) for n, v in last.items() if n != "ease") or not 0 <= last["size"] <= 5 \
                or max(abs(last["x"]), abs(last["y"])) > 5 or out and last["t"] <= out[-1]["t"]:
            raise Fehler("Punkte: t muss steigen, size liegt zwischen 0 und 5, x und y zwischen -5 und 5.")
        out.append(last)
    return out


def poses(a, count, rate):
    """Lage in jedem Bild."""
    long, out = count / rate, []
    points = read_points(a.punkte) if a.punkte else None
    enter, leave = min(a.rein_dauer, long / 2), min(0.35, long / 3)
    for i in range(count):
        t = i / rate
        p = {"turn": a.winkel, "tilt": 0.0, "roll": 0.0, "size": 1.0, "x": 0.0, "y": 0.0, "alpha": 1.0}
        if points:
            k = keyed(points, t)
            p = {**k, "turn": k["turn"] + a.winkel}
        elif a.bewegung == "drehen":
            p["turn"] += a.grad * t / long
        elif a.bewegung == "pendeln":
            p["turn"] += a.grad / 2 * math.sin(2 * math.pi * t / a.takt) if a.grad != 360 else 28 * math.sin(2 * math.pi * t / a.takt)
        elif a.bewegung == "schweben":
            p["turn"] += 12 * math.sin(2 * math.pi * t / a.takt)
            p["y"] += 0.06 * math.sin(4 * math.pi * t / a.takt)
        if a.rein != "nichts" and t < enter:
            q = (i + 1) / rate / enter
            if a.rein == "pop":
                p["size"] *= max(0.01, over(q))
                p["alpha"] *= min(1, q * 5)
            elif a.rein == "fallen":
                p["y"] += 1.7 * (1 - bounce(q))
                p["alpha"] *= min(1, q * 8)
            else:
                p["size"] *= max(0.01, soft(q))
                p["turn"] -= 270 * (1 - soft(q))
                p["alpha"] *= min(1, q * 4)
        if a.raus != "nichts" and t > long - leave:
            q = (t - long + leave) / leave
            p["size"] *= max(0.01, 1 - soft(q))
            p["alpha"] *= 1 - q ** 3
            if a.raus == "wegfliegen":
                p["turn"] += 200 * soft(q)
        out.append(p)
    return out


def number(value, name, low, high):
    if not math.isfinite(value) or not low <= value <= high:
        raise Fehler(f"--{name} liegt zwischen {low} und {high}.")


def rgb(text, name):
    fx.color(text, name)
    return [int(text[k:k + 2], 16) / 255 for k in (1, 3, 5)]


def text_mask(text, font, folder):
    """Schrift ueber FFmpeg zeichnen, damit alle installierten Schriften gehen."""
    lines = text.replace("\\n", "\n").split("\n")
    size = 260
    w, h = min(4000, max(300, int(max(len(x) for x in lines) * size * 0.95 + 200))), int(len(lines) * size * 1.25 + 160)
    if w == 4000:
        size = int(3700 / max(len(x) for x in lines) / 0.95)
    w, h = w // 2 * 2, h // 2 * 2
    style = f"Style: D,{font},{size},&HFFFFFF,&HFFFFFF,&HFFFFFF,&H000000,-1,0,0,0,100,100,0,0,1,0,0,5,10,10,10,1"
    (folder / "schrift.ass").write_text(
        f"[Script Info]\nScriptType: v4.00+\nPlayResX: {w}\nPlayResY: {h}\nWrapStyle: 2\n\n[V4+ Styles]\nFormat: Name, Fontname, "
        "Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, "
        "Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n" + style +
        "\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        "Dialogue: 0,0:00:00.00,0:00:09.00,D,,0,0,0,," + r"\N".join(fx.ass_text(x) for x in lines) + "\n", encoding="utf-8")
    ffmpeg("-f", "lavfi", "-i", f"color=black:s={w}x{h}:r=1:d=1", "-vf", "ass=schrift.ass,format=gray", "-frames:v", "1",
           "-f", "rawvideo", folder / "maske.raw", cwd=folder)
    return str(folder / "maske.raw"), [w, h]


def find_blender():
    path = os.environ.get("BLENDER") or shutil.which("blender")
    if path:
        return path
    spots = [*Path("C:/Program Files/Blender Foundation").glob("Blender */blender.exe")] if os.name == "nt" else \
        [Path("/Applications/Blender.app/Contents/MacOS/Blender")]
    spots = [p for p in spots if p.is_file()]
    if not spots:
        raise Fehler("Fuer .blend und .fbx muss Blender installiert sein. Oder das Modell in Blender als .glb speichern.")
    return str(max(spots, key=lambda p: [int(x) for x in p.parent.name.split()[-1].split(".") if x.isdigit()]))


BLENDER_JOB = r"""
import json, sys, math
import bpy
from mathutils import Vector
job = json.load(open(sys.argv[sys.argv.index("--") + 1], encoding="utf-8"))
if job["fbx"]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=job["fbx"])
s = bpy.context.scene
seen = [o for o in s.objects if o.type in {"MESH", "CURVE", "FONT", "SURFACE", "META"} and not o.hide_render]
if not seen:
    print("KEINE FLAECHEN"); sys.exit(3)
if s.camera is None:
    dg = bpy.context.evaluated_depsgraph_get()
    pts = [o.evaluated_get(dg).matrix_world @ Vector(c) for o in seen for c in o.bound_box]
    mid = sum(pts, Vector()) / len(pts)
    r = max((p - mid).length for p in pts) or 1
    cam = bpy.data.objects.new("CutPilotKamera", bpy.data.cameras.new("CutPilotKamera"))
    s.collection.objects.link(cam)
    way = Vector((0.45, -1, 0.35)).normalized()
    cam.location = mid + way * r * 3.6
    cam.rotation_euler = (-way).to_track_quat("-Z", "Y").to_euler()
    cam.data.clip_end = max(100, r * 20)
    s.camera = cam
if not any(o.type == "LIGHT" for o in s.objects):
    for turn, power in (((0.8, 0.2, -0.5), 3.5), ((1.0, -0.3, 1.2), 1.2)):
        sun = bpy.data.objects.new("CutPilotLicht", bpy.data.lights.new("CutPilotLicht", "SUN"))
        sun.data.energy = power
        sun.rotation_euler = turn
        s.collection.objects.link(sun)
    if s.world is None:
        s.world = bpy.data.worlds.new("CutPilotWelt")
        s.world.color = (0.35, 0.35, 0.35)
s.render.film_transparent = True
s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = job["size"][0], job["size"][1], 100
s.render.image_settings.file_format = "PNG"
s.render.image_settings.color_mode = "RGBA"
s.render.use_compositing = s.render.use_sequencer = False
if job["engine"]:
    s.render.engine = job["engine"]
if s.render.engine == "CYCLES":
    s.cycles.samples = min(s.cycles.samples, job["samples"])
own = s.render.fps / s.render.fps_base
for i in range(job["count"]):
    at = s.frame_start + (job["start"] + i / job["rate"]) * own
    if job["loop"] and s.frame_end > s.frame_start:
        at = s.frame_start + (at - s.frame_start) % (s.frame_end - s.frame_start + 1)
    s.frame_set(int(math.floor(at)), subframe=at - math.floor(at))
    s.render.filepath = job["out"] % (i + 1)
    bpy.ops.render.render(write_still=True)
"""


def with_blender(a, source, target, count, rate):
    size = [a.groesse // 2 * 2] * 2
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        fbx = source.suffix.lower() == ".fbx"
        job = {"fbx": str(source) if fbx else None, "size": size, "count": count, "rate": float(rate), "start": 0, "loop": True,
               "out": str(tmp / "bild%05d.png").replace("\\", "/"), "samples": 48, "engine": os.environ.get("CUTPILOT_ENGINE", "")}
        (tmp / "auftrag.json").write_text(json.dumps(job), encoding="utf-8")
        (tmp / "arbeit.py").write_text(BLENDER_JOB, encoding="utf-8")
        # -Y: in der .blend-Datei versteckte Programme nicht ausfuehren
        run([find_blender(), "-b", "-Y", *([] if fbx else [source]), "--python-exit-code", "1", "-P", tmp / "arbeit.py", "--", tmp / "auftrag.json"])
        if len(list(tmp.glob("bild*.png"))) < count:
            raise Fehler("Blender hat keine Bilder geliefert. Enthaelt die Datei sichtbare Modelle?")
        pics = tmp / "bild%05d.png"
        if a.bild_nur:
            ffmpeg("-y", "-i", tmp / "bild00001.png", "-frames:v", "1", "-update", "1", target)
        else:
            ffmpeg("-y", "-framerate", f"{rate.numerator}/{rate.denominator}", "-i", pics, "-c:v", "prores_ks", "-profile:v", "4444",
                   "-pix_fmt", "yuva444p10le", "-q:v", "9", target)
    return {"size": size, "frames": count}


def make(a, python):
    what = a.was
    kind = "text" if what.lower().startswith("text:") else what.lower() if what.lower() in SHAPES else "datei"
    source = Path(what).resolve() if kind == "datei" else None
    if source and not source.is_file():
        raise Fehler(f"Modell nicht gefunden: {source}. Moeglich sind eine Datei, text:WORT, {', '.join(SHAPES)}.")
    if source and source.suffix.lower() not in FILES | BLENDER:
        raise Fehler(f"{source.suffix} geht nicht. Moeglich: {', '.join(sorted(FILES | BLENDER))}.")
    if kind == "karte" and not a.bild:
        raise Fehler("Fuer karte bitte --bild angeben.")
    for name, low, high in (("dauer", 0.1, 60), ("kamera", -80, 80), ("rein_dauer", 0.05, 5), ("takt", 0.3, 60), ("tiefe", 0.01, 1),
                            ("leuchten", 0, 1), ("winkel", -3600, 3600), ("grad", -36000, 36000)):
        number(getattr(a, name), name.replace("_", "-"), low, high)
    rate = Fraction(a.fps).limit_denominator(1001)
    count = 1 if a.bild_nur else max(1, round(a.dauer * float(rate)))
    slug = "".join(c if c.isalnum() else "-" for c in (what[5:] if kind == "text" else source.stem if source else kind))[:40].strip("-") or "text"
    target = Path(a.ziel).resolve() if a.ziel else Path.cwd() / "schnitt" / f"3d-{slug}{'.png' if a.bild_nur else '.mov'}"
    if target.suffix.lower() != (".png" if a.bild_nur else ".mov"):
        raise Fehler("Das Ziel endet auf .mov, mit --bild-nur auf .png. Nur so bleibt der Hintergrund durchsichtig.")
    if target.exists() and not a.ersetzen:
        raise Fehler(f"{target} gibt es schon. Mit --ersetzen ueberschreiben.")
    target.parent.mkdir(parents=True, exist_ok=True)
    if source and source.suffix.lower() in BLENDER:
        got = with_blender(a, source, target, count, rate)
        where = "Bewegung, Licht und Kamera kommen aus der Datei, --bewegung und Farben wirken hier nicht."
    else:
        if subprocess.run([str(python), "-c", "import numpy"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode \
                if Path(python).is_file() else True:
            raise Fehler("Der Baustein fuer 3D ist nicht installiert (einrichten --modelle).")
        up = a.oben or ("z" if source and source.suffix.lower() in (".stl", ".3mf") else "y")
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            job = {"ffmpeg": tool("ffmpeg"), "kind": kind, "file": str(source) if source else None, "target": str(target),
                   "still": a.bild_nur, "rate": f"{rate.numerator}/{rate.denominator}", "pixels": a.groesse, "fine": 2, "up": up,
                   "camera": a.kamera, "shadow": a.schatten, "material": a.material, "glow": a.leuchten, "depth": a.tiefe,
                   "image": str(Path(a.bild).resolve()) if a.bild else None, "recolor": bool(a.farbe)}
            if a.bild and not Path(a.bild).is_file():
                raise Fehler(f"Bild nicht gefunden: {a.bild}")
            job["color"] = rgb(a.farbe or "#FFC21F", "--farbe")
            job["side"] = rgb(a.rand, "--rand") if a.rand else [c * 0.55 for c in job["color"]]
            # Fuer ein Einzelbild die ruhige Lage in der Mitte, nicht den Auftritt
            a.rein, a.raus = ("nichts", "nichts") if a.bild_nur else (a.rein, a.raus)
            job["poses"] = poses(a, count, float(rate))
            if kind == "text":
                if not what[5:].strip():
                    raise Fehler("Nach text: fehlt das Wort.")
                job["mask"], job["mask_size"] = text_mask(what[5:], a.schrift, tmp)
            ask, answer = tmp / "auftrag.json", tmp / "ergebnis.json"
            ask.write_text(json.dumps(job), encoding="utf-8")
            run([python, "-B", HERE / "dreid.py", ask, answer])
            got = load(answer)
        if got.get("error"):
            raise Fehler(got["error"])
        where = None
    info = probe(target)
    show = {"file": str(target), "size": got["size"], "seconds": round(count / float(rate), 2), "size_mb": round(target.stat().st_size / 1e6, 1),
            "overlay": {"file": str(target), "segment": 1, "offset": 0, "duration": round(count / float(rate), 2), "x": 0.5, "y": 0.5, "width": 0.4}}
    if got.get("triangles"):
        show["triangles"] = got["triangles"]
    if where:
        show["hint"] = where
    if not info["has_video"]:
        raise Fehler("Es ist kein Bild entstanden.")
    return show
