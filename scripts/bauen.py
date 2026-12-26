"""Liest einen Schnittplan, prueft ihn und baut daraus das fertige Video."""
import array
import hashlib
import json
import math
import os
import re
import shutil
import sys
import tempfile
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import effekte as fx
from basis import (HOME, OWN, RATE, Fehler, clock, ffmpeg, ffmpeg_version, graph_option, load, nice_fps, probe, save,
                   seconds, workdir)
from effekte import f, number, only
from klang import effect_file
from looks import expand
from timing import set_on_words
from tonspuren import mixdown, mixed_tracks, roles
from spuren import as_keys, clamp, spur, thin, through_camera, to_picture

FORMATS = {"long": (1920, 1080), "short": (1080, 1920), "square": (1080, 1080), "portrait": (1080, 1350)}
PLAN_KEYS = {"format", "output", "segments", "captions", "caption_style", "fps", "resolution", "replace",
             "music", "sounds", "overlays", "texts", "effects", "progress_bar", "loudness", "quality", "codec",
             "look", "outro", "jump_zoom", "hud", "mix"}
SEGMENT_KEYS = {"source", "image", "background", "start", "end", "duration", "speed", "zoom", "x", "y", "follow",
                "layout", "cam", "cam_height", "camera", "effects", "stabilize", "smooth_slowmo", "reverse",
                "freeze", "transition", "fade_in", "fade_out", "track", "audio", "mute", "volume_db",
                "audio_effects", "text", "chapter", "captions", "moments", "hud", "mix"}
TRANSITIONS = {"fade", "fadeblack", "fadewhite", "dissolve", "wipeleft", "wiperight", "wipeup", "wipedown",
               "slideleft", "slideright", "slideup", "slidedown", "smoothleft", "smoothright", "smoothup",
               "smoothdown", "circleopen", "circleclose", "circlecrop", "rectcrop", "zoomin", "pixelize",
               "radial", "hblur", "squeezeh", "squeezev", "coverleft", "coverright", "revealleft",
               "revealright", "diagtl", "diagbr", "hlwind", "hrwind", "vertopen", "horzopen"}


# ---------------------------------------------------------------- Plan lesen

class Plan(dict):
    def info(self, path):
        cache = self.setdefault("_infos", {})
        if path not in cache:
            cache[path] = probe(path)
        return cache[path]


def read_plan(path, preview=False):
    raw = load(path)
    base = Path(path).resolve().parent
    if not isinstance(raw, dict) or not isinstance(raw.get("segments"), list) or not raw["segments"]:
        raise Fehler("Der Plan hat keine Abschnitte (segments).")
    only(raw, PLAN_KEYS, "Plan")
    plan = Plan(expand(set_on_words(raw, base)))
    if plan.get("format") not in FORMATS:
        raise Fehler(f"format ist {', '.join(FORMATS)}.")
    if not plan.get("output") or Path(plan["output"]).suffix.lower() != ".mp4":
        raise Fehler("output fehlt oder endet nicht auf .mp4.")
    plan["output"] = (base / plan["output"]).resolve()
    size = plan.get("resolution", FORMATS[plan["format"]])
    if not isinstance(size, (list, tuple)) or len(size) != 2:
        raise Fehler("resolution braucht [breite, hoehe].")
    size = [int(number(s, "resolution", 128, 4096)) // 2 * 2 for s in size]
    if preview:
        scale = min(1, 640 / max(size))
        size = [round(s * scale) // 2 * 2 for s in size]
    plan["resolution"] = size
    caption_look(plan, size[1] > size[0])  # falsche Angaben sofort melden
    number(plan.setdefault("loudness", -14), "loudness", -30, -8)
    number(plan.setdefault("quality", 18), "quality", 10, 32)
    if plan.setdefault("codec", "h264") not in ("h264", "h265"):
        raise Fehler("codec ist h264 oder h265.")

    first_video, jump, near = None, number(plan.get("jump_zoom", 1), "jump_zoom", 1, 1.5), False
    for i, seg in enumerate(plan["segments"], 1):
        read_segment(plan, seg, i, base)
        # Spruenge in derselben Aufnahme wirken gewollt, wenn sich die Groesse aendert
        before = plan["segments"][i - 2] if i > 1 else None
        near = not near if before and before["file"] == seg["file"] and seg["kind"] == "video" else False
        if near and jump > 1 and seg["zoom"] == 1 and not seg.get("camera") and not seg.get("follow"):
            seg["zoom"] = jump
        if first_video is None and seg["kind"] == "video":
            first_video = plan.info(seg["file"])
    rate = plan.get("fps", min(first_video["fps"], 60) if first_video else 30)
    plan["fps"] = nice_fps(number(rate, "fps", 1, 240))
    if preview:
        plan["fps"] = nice_fps(min(plan["fps"], 30))
    fps = float(plan["fps"])

    at = 0
    for i, seg in enumerate(plan["segments"], 1):
        seg["frames"] = max(1, round((seg["end"] - seg["start"]) / seg["speed"] * fps))
        seg["length"] = seg["frames"] / fps
        seg["overlap"] = 0
        where = f"Abschnitt {i}"
        t = seg.get("transition")
        if t:
            if i == 1:
                raise Fehler("Abschnitt 1 hat nichts davor, also keinen Uebergang. fade_in geht.")
            t = {"type": t} if isinstance(t, str) else t
            only(t, {"type", "duration"}, f"{where}: transition")
            if t.get("type") not in TRANSITIONS:
                raise Fehler(f"{where}: Uebergang {t.get('type')!r} gibt es nicht. Moeglich: "
                             + ", ".join(sorted(TRANSITIONS)))
            before = plan["segments"][i - 2]
            seg["overlap"] = max(2, round(number(t.get("duration", 0.5), f"{where}: transition", 0.05, 5) * fps))
            if seg["overlap"] + before["overlap"] > before["frames"] or seg["overlap"] > seg["frames"]:
                raise Fehler(f"{where}: der Uebergang ist laenger als einer der beiden Abschnitte.")
            seg["transition"] = t
        at -= seg["overlap"]
        seg["first"], seg["at"] = at, at / fps
        at += seg["frames"]
        for side in ("fade_in", "fade_out"):
            number(seg.setdefault(side, 0), f"{where}: {side}", 0, seg["length"])
        attach_tracks(plan, seg, where)
        for e in seg.get("effects", []) if isinstance(seg.get("effects"), list) else []:
            if isinstance(e, dict) and "track" in e:
                hide_track(plan, seg, e, existing(base, e["track"], where), where)
        seg["effects"] = fx.check_effects(seg.get("effects", []), seg["length"], where)
        for e in seg["effects"]:
            if e["type"] == "lut":
                e["file"] = existing(base, e["file"], where)
    for a, b in zip(plan["segments"], plan["segments"][1:]):
        if a["overlap"] + b["overlap"] > a["frames"]:
            raise Fehler("Zwei Uebergaenge ueberschneiden sich in einem zu kurzen Abschnitt.")
    plan["frames"] = at
    plan["duration"] = at / fps
    read_layers(plan, base)
    files = {s["file"] for s in plan["segments"] if s.get("file")} | {s["file"] for s in plan["sounds"]} | \
        {o["file"] for o in plan["overlays"]}
    if plan["output"] in files:
        raise Fehler("output darf keine der verwendeten Dateien sein.")
    plan["hdr"] = any(plan.info(s["file"]).get("hdr") for s in plan["segments"] if s["kind"] == "video")
    plan["chapters"] = [(s["at"], str(s["chapter"])) for s in plan["segments"] if s.get("chapter")]
    return plan


def existing(base, name, where):
    if str(name).startswith("sfx:"):
        return effect_file(str(name)[4:])
    path = (base / str(name)).resolve()
    if not path.is_file():
        raise Fehler(f"{where}: Datei nicht gefunden: {path}")
    return path


def read_hud(plan, seg, where):
    """Anzeigen aus dem Spiel, die als kleiner Ausschnitt mitlaufen."""
    own = "hud" in seg
    seg["hud"] = [dict(x) for x in (seg.get("hud", plan.get("hud")) or [])] if seg["kind"] == "video" else []
    for n, item in enumerate(seg["hud"], 1):
        at = f"{where}: hud {n}"
        only(item, {"area", "x", "y", "width", "shape", "opacity"}, at)
        fx.rect(item.get("area"), f"{at}: area")
        for name, default, low in (("x", .5, 0), ("y", .5, 0), ("width", .3, .03), ("opacity", 1, 0)):
            item[name] = number(item.get(name, default), f"{at}: {name}", low, 1)
        if item.setdefault("shape", "rect") not in ("rect", "rounded", "circle"):
            raise Fehler(f"{at}: shape ist rect, rounded oder circle.")
    if seg["hud"] and any(isinstance(e, dict) and e.get("type") == "hide" for e in seg.get("effects") or []):
        if own:
            raise Fehler(f"{where}: hud und hide gehen nicht zusammen, der Ausschnitt koennte Verdecktes wieder zeigen.")
        seg["hud"] = []


def read_segment(plan, seg, i, base):
    where = f"Abschnitt {i}"
    only(seg, SEGMENT_KEYS, where)
    kinds = [k for k in ("source", "image", "background") if k in seg]
    if len(kinds) != 1:
        raise Fehler(f"{where}: genau eins von source, image oder background angeben.")
    for name, default, low, high in (("speed", 1, 0.1, 20), ("zoom", 1, 1, 8), ("x", 0.5, 0, 1),
                                     ("y", 0.5, 0, 1), ("volume_db", 0, -60, 20)):
        seg[name] = number(seg.get(name, default), f"{where}: {name}", low, high)
    own_track = "track" in seg
    seg["file"], seg["track"], seg["kind"] = None, seg.get("track", 0), kinds[0]
    if kinds[0] == "source":
        seg["kind"], seg["file"] = "video", existing(base, seg["source"], where)
        info = plan.info(seg["file"])
        if not info["has_video"] or info["still"]:
            raise Fehler(f"{where}: {seg['file'].name} ist kein Video. Fuer Fotos image nehmen.")
        if "start" not in seg:
            raise Fehler(f"{where}: start fehlt.")
        seg["start"] = seconds(seg["start"])
        if "freeze" in seg:
            seg["end"] = seg["start"] + number(seg["freeze"], f"{where}: freeze", 0.05, 600)
            if seg["start"] >= info["duration"]:
                raise Fehler(f"{where}: das Standbild liegt hinter dem Videoende.")
            seg["speed"] = 1
        else:
            if "end" not in seg:
                raise Fehler(f"{where}: end fehlt.")
            seg["end"] = seconds(seg["end"])
            if seg["end"] > info["duration"] + 0.1:
                raise Fehler(f"{where}: endet bei {clock(seg['end'])}, das Video ist aber nur "
                             f"{clock(info['duration'])} lang.")
        if seg["end"] - seg["start"] < 0.05:
            raise Fehler(f"{where}: ist zu kurz oder endet vor dem Anfang.")
        if seg.get("reverse") and seg["end"] - seg["start"] > 30:
            raise Fehler(f"{where}: rueckwaerts geht nur bis 30 Sekunden, das braucht sehr viel Speicher.")
        if not isinstance(seg["track"], int) or seg["track"] < 0 or \
                (seg["track"] and seg["track"] >= info["audio_tracks"]):
            raise Fehler(f"{where}: Tonspur {seg['track']} gibt es nicht.")
        silent = seg.get("mute") or "freeze" in seg
        seg["audio_file"] = seg["file"] if info["audio_tracks"] and not silent else None
        if seg.get("audio") and not silent:
            clean = existing(base, seg["audio"], where)
            got = plan.info(clean)
            if not got["audio_tracks"] or abs(got["duration"] - info["duration"]) > 1:
                raise Fehler(f"{where}: {clean.name} muss Ton haben und so lang sein wie das ganze Video, "
                             "sonst laeuft er versetzt.")
            seg["audio_file"], seg["track"] = clean, 0
        elif seg["audio_file"] and info["audio_tracks"] > 1 and not own_track:
            wish = seg.get("mix", plan.get("mix", True))
            if isinstance(wish, dict):
                only(wish, {"voice", "game", "game_db", "duck"}, f"{where}: mix")
                number(wish.get("game_db", 0), f"{where}: mix.game_db", -40, 20)
            mixed = mixdown(seg["file"], wish) if wish else None
            if mixed:
                seg["audio_file"], seg["mixed"] = mixed, mixed_tracks(seg["file"], wish)
            else:
                seg["track"] = roles(seg["file"])["use"]
    else:
        seg["start"], seg["speed"], seg["audio_file"] = 0.0, 1, None
        seg["end"] = seconds(seg.get("duration", 3))
        if not 0.05 <= seg["end"] <= 600:
            raise Fehler(f"{where}: duration liegt zwischen 0,05 und 600 Sekunden.")
        if kinds[0] == "image":
            seg["file"] = existing(base, seg["image"], where)
            if not plan.info(seg["file"])["has_video"]:
                raise Fehler(f"{where}: {seg['file'].name} ist kein Bild.")
        else:
            fx.color(seg["background"], where)
    tall = plan["resolution"][1] >= plan["resolution"][0]
    seg["layout"] = seg.get("layout", "crop" if tall else "fit")
    if seg["layout"] not in ("fit", "crop", "blur", "split"):
        raise Fehler(f"{where}: layout ist fit, crop, blur oder split.")
    if seg["layout"] == "split":
        fx.rect(seg.get("cam"), f"{where}: cam")
        number(seg.setdefault("cam_height", 0.35), f"{where}: cam_height", 0.1, 0.9)
    read_hud(plan, seg, where)
    if isinstance(seg.get("follow"), str):
        seg["follow_track"] = existing(base, seg.pop("follow"), where)
        if seg["layout"] not in ("crop", "split"):
            raise Fehler(f"{where}: follow geht nur mit layout crop oder split.")
    if isinstance(seg.get("camera"), dict):
        only(seg["camera"], {"track", "zoom", "ease_in"}, f"{where}: camera")
        cam = seg.pop("camera")
        seg["camera_track"] = (existing(base, cam.get("track"), where),
                               number(cam.get("zoom", 1.8), f"{where}: camera.zoom", 1, 8),
                               number(cam.get("ease_in", 0.5), f"{where}: camera.ease_in", 0, 10))
    if "follow" in seg:
        if seg["layout"] not in ("crop", "split"):
            raise Fehler(f"{where}: follow geht nur mit layout crop oder split.")
        seg["follow"] = fx.keyframes(seg["follow"], {"x": (seg["x"], 0, 1), "y": (seg["y"], 0, 1)}, where)
    if "camera" in seg:
        seg["camera"] = fx.keyframes(seg["camera"], fx.CAMERA, f"{where}: camera", focus=True)
    seg["sound_chain"] = fx.sound_chain(seg.get("audio_effects", []), where)


def attach_tracks(plan, seg, where):
    if "follow_track" in seg:
        pts = thin(spur(seg["follow_track"], seg, where))
        seg["follow"] = as_keys(pts, ("x", "y"))
    if "camera_track" in seg:
        path, zoom, ease = seg["camera_track"]
        pts = [(p[0], *to_picture(plan, seg, max(0, p[0]), p[1], p[2], where)[:2]) for p in spur(path, seg, where)]
        keys = as_keys(thin(pts), ("x", "y"))
        for k in keys:
            k.update(x=clamp(k["x"]), y=clamp(k["y"]), rotate=0, zoom=zoom)
        if ease and keys[-1]["t"] > ease:
            first = {"t": 0.0, "x": 0.5, "y": 0.5, "zoom": 1, "rotate": 0, "ease": "smooth"}
            keys = [first] + [k for k in keys if k["t"] >= ease]
            keys[1]["ease"] = "smooth"
        seg["camera"] = keys


def hide_track(plan, seg, e, path, where):
    """Macht aus einer Spur einen mitwandernden verdeckten Bereich."""
    if e.get("type") != "hide":
        raise Fehler(f"{where}: track geht nur bei hide.")
    e.pop("track")
    grow = number(e.pop("grow", 1.35), f"{where}: grow", 1, 4)
    span = (seconds(e.get("from", 0)), seconds(e.get("to", seg["length"])))
    pts = spur(path, seg, where, cover=(span[0], min(span[1], seg["length"])))
    pts = [p for p in pts if span[0] - 0.2 <= p[0] <= span[1] + 0.2]
    w, h = plan["resolution"]
    info = plan.info(seg["file"])
    out, bw, bh = [], 0.0, 0.0
    for p in pts:
        x, y, s = to_picture(plan, seg, max(0, p[0]), p[1], p[2], where)
        bw, bh = max(bw, p[3] * info["width"] * s / w * grow), max(bh, p[4] * info["height"] * s / h * grow)
        out.append((p[0], x, y))
    bw, bh = min(1, max(bw, 0.02)), min(1, max(bh, 0.02))
    e["area"] = [0, 0, round(bw, 4), round(bh, 4)]
    e["path"] = [{**k, "x": clamp(k["x"] - bw / 2, 0, 1 - bw), "y": clamp(k["y"] - bh / 2, 0, 1 - bh)}
                 for k in as_keys(thin(out), ("x", "y"))]


def pinned(plan, item, path, where):
    """Punkte im fertigen Bild fuer Ebenen und Texte, Zeit ab Beginn des Eintrags."""
    if "segment" not in item:
        raise Fehler(f"{where}: track braucht segment, damit klar ist, wozu die Spur gehoert.")
    seg = plan["segments"][item["segment"] - 1]
    dx = number(item.pop("dx", 0), f"{where}: dx", -1, 1)
    dy = number(item.pop("dy", 0), f"{where}: dy", -1, 1)
    pts = []
    for p in spur(path, seg, where):
        t = max(0, p[0])
        x, y = through_camera(seg, t, *to_picture(plan, seg, t, p[1], p[2], where)[:2])
        pts.append((seg["at"] + p[0] - item["at"], clamp(x + dx, -1, 2), clamp(y + dy, -1, 2)))
    inside = [p for p in pts if -0.3 <= p[0] <= item["end"] - item["at"] + 0.3]
    if len(inside) < 2:
        raise Fehler(f"{where}: zu dieser Zeit gibt es keine Spur.")
    # nur so lange zeigen, wie das Objekt bekannt ist
    item["end"] = min(item["end"], item["at"] + inside[-1][0] + 0.1)
    return as_keys(thin(inside), ("x", "y"))


def place(plan, item, where, length=None):
    if ("at" in item) == ("segment" in item):
        raise Fehler(f"{where}: entweder at (Zeit im fertigen Video) oder segment angeben.")
    if "segment" in item:
        n = item["segment"]
        if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= len(plan["segments"]):
            raise Fehler(f"{where}: Abschnitt {n!r} gibt es nicht.")
        seg = plan["segments"][n - 1]
        fps = float(plan["fps"])
        # Ohne eigene Zeiten bleibt der Eintrag aus den Uebergaengen heraus
        item["at"] = seg["at"] + number(item.get("offset", seg["overlap"] / fps if length is None else 0),
                                        f"{where}: offset", 0, 86400)
        if length is None and "end" not in item and "duration" not in item:
            after = plan["segments"][n]["overlap"] if n < len(plan["segments"]) else 0
            item["end"] = seg["at"] + seg["length"] - after / fps
    item["at"] = seconds(item["at"])
    if "end" in item:
        item["end"] = seconds(item["end"])
    else:
        item["end"] = item["at"] + seconds(item.get("duration", length if length is not None else 3))
    if item["at"] >= plan["duration"]:
        raise Fehler(f"{where}: beginnt erst nach dem Videoende ({clock(plan['duration'])}).")
    item["cut_off"] = item["end"] > plan["duration"] + 0.2
    item["end"] = min(item["end"], plan["duration"])
    if item["end"] - item["at"] < 0.01:
        raise Fehler(f"{where}: ist zu kurz oder endet vor dem Anfang.")


def read_layers(plan, base):
    for name in ("sounds", "overlays", "texts"):
        if not isinstance(plan.setdefault(name, []), list):
            raise Fehler(f"{name} ist eine Liste.")
    for i, o in enumerate(plan["overlays"], 1):
        where = f"Ebene {i}"
        spot = existing(base, o.pop("track"), where) if "track" in o else None
        pins = {k: o.pop(k) for k in ("dx", "dy") if spot and k in o}
        fx.check_overlay(o, where)
        o["file"] = existing(base, o["file"], where)
        info = plan.info(o["file"])
        if not info["has_video"]:
            raise Fehler(f"{where}: {o['file'].name} enthaelt kein Bild.")
        o["start"] = seconds(o.get("start", 0))
        moving = not info["still"]
        if moving and o["start"] >= info["duration"]:
            raise Fehler(f"{where}: start liegt hinter dem Ende der Datei.")
        place(plan, o, where, info["duration"] - o["start"] if moving and not o.get("loop") else None)
        if moving and not o.get("loop"):
            o["end"] = min(o["end"], o["at"] + info["duration"] - o["start"])
        if spot:
            o["path"] = pinned(plan, {**o, **pins}, spot, where)
        if "volume_db" in o:
            if not info["audio_tracks"]:
                raise Fehler(f"{where}: {o['file'].name} hat keinen Ton, volume_db weglassen.")
            plan["sounds"].append({"file": str(o["file"]), "at": o["at"], "start": o["start"],
                                   "duration": o["end"] - o["at"], "volume_db": o["volume_db"]})
    for i, snd in enumerate(plan["sounds"], 1):
        where = f"Sound {i}"
        only(snd, {"file", "at", "segment", "offset", "start", "duration", "end", "volume_db", "duck", "captions",
                   "fade_in", "fade_out", "speed", "audio_effects", "track"}, where)
        if "file" not in snd:
            raise Fehler(f"{where}: file fehlt.")
        snd["file"] = existing(base, snd["file"], where)
        info = plan.info(snd["file"])
        snd["track"] = snd.get("track", 0)
        if snd["track"] not in range(info["audio_tracks"]):
            raise Fehler(f"{where}: {snd['file'].name} hat diese Tonspur nicht.")
        snd["start"] = seconds(snd.get("start", 0))
        snd["speed"] = number(snd.get("speed", 1), f"{where}: speed", 0.5, 4)
        rest = (info["duration"] - snd["start"]) / snd["speed"]
        if rest <= 0:
            raise Fehler(f"{where}: start liegt hinter dem Ende der Datei.")
        place(plan, snd, where, rest)
        number(snd.setdefault("volume_db", 0), f"{where}: volume_db", -60, 20)
        for side in ("fade_in", "fade_out"):
            number(snd.setdefault(side, 0), f"{where}: {side}", 0, 60)
        snd["sound_chain"] = fx.sound_chain(snd.get("audio_effects", []), where)
        if snd.get("captions") and not (workdir(snd["file"]) / "text.json").is_file():
            raise Fehler(f"{where}: fuer captions zuerst den Text dieser Datei erkennen.")
    for i, t in enumerate(plan["texts"], 1):
        spot = existing(base, t.pop("track"), f"Text {i}") if "track" in t else None
        pins = {k: t.pop(k) for k in ("dx", "dy") if spot and k in t}
        fx.check_text(t, f"Text {i}")
        place(plan, t, f"Text {i}")
        if spot:
            if "count" in t or t.get("animation", "fade") not in ("none", "fade"):
                raise Fehler(f"Text {i}: mit track gehen nur animation none und fade.")
            mark = {**t, **pins}
            t["keys"] = pinned(plan, mark, spot, f"Text {i}")
            if "text" in t:  # Schrift soll am Rand lesbar bleiben
                for k in t["keys"]:
                    k.update(x=clamp(k["x"], 0.06, 0.94), y=clamp(k["y"], 0.05, 0.95))
            t["end"] = mark["end"]
    plan["effects"] = fx.check_effects(plan.get("effects", []), plan["duration"], "Gesamtes Video")
    for e in plan["effects"]:
        if e["type"] == "lut":
            e["file"] = existing(base, e["file"], "Gesamtes Video")
    if plan.get("music"):
        m = plan["music"]
        only(m, {"file", "volume_db", "start", "fade_in", "fade_out", "duck"}, "music")
        if "file" not in m:
            raise Fehler("music braucht file.")
        m["file"] = existing(base, m["file"], "music")
        if not plan.info(m["file"])["audio_tracks"]:
            raise Fehler("Die Musikdatei hat keinen Ton.")
        number(m.setdefault("volume_db", -22), "music.volume_db", -60, 6)
        m["start"] = seconds(m.get("start", 0))
        number(m.setdefault("fade_in", 0), "music.fade_in", 0, 60)
        number(m.setdefault("fade_out", 1.5), "music.fade_out", 0, 60)
    if plan.get("progress_bar"):
        bar = plan["progress_bar"] = {} if plan["progress_bar"] is True else plan["progress_bar"]
        only(bar, {"color", "height", "position"}, "progress_bar")
        fx.color(bar.setdefault("color", "#FFD400"), "progress_bar")
        number(bar.setdefault("height", 0.008), "progress_bar.height", 0.002, 0.1)
        if bar.setdefault("position", "bottom") not in ("top", "bottom"):
            raise Fehler("progress_bar.position ist top oder bottom.")


# ---------------------------------------------------------------- Untertitel

def words_between(file, start, end, speed, replace, cache):
    path = workdir(file) / "text.json"
    if path not in cache:
        cache[path] = load(path)["words"] if path.is_file() else []
    out = []
    for w in cache[path]:
        if not start <= (w["s"] + w["e"]) / 2 < end:
            continue
        s, e = max(0, (w["s"] - start) / speed), min(end - start, w["e"] - start) / speed
        text = w["w"]
        for old, new in replace.items():
            text = re.sub(rf"(?<!\w){re.escape(old)}(?!\w)", lambda _: str(new), text, flags=re.I)
        if text.strip():
            out.append({"w": text.strip(), "s": s, "e": max(e, s + 0.05)})
    return out


def plan_words(plan):
    """Woerter mit Zeiten im fertigen Video. Sprecherstimmen gehen vor."""
    cache, replace = {}, plan.get("replace") or {}
    voices = [{"w": w["w"], "s": w["s"] + s["at"], "e": w["e"] + s["at"]}
              for s in plan["sounds"] if s.get("captions")
              for w in words_between(s["file"], s["start"], s["start"] + (s["end"] - s["at"]) * s["speed"],
                                     s["speed"], replace, cache)]
    own, before = [], None
    for seg in plan["segments"]:
        if not seg["audio_file"] or seg.get("reverse") or seg.get("captions") is False:
            continue
        # Nach einem echten Sprung in der Aufnahme beginnt ein neuer Untertitel, nach entfernten Pausen nicht
        jumped = before is None or seg["file"] != before[0] or not -0.05 < seg["start"] - before[1] < 1.5
        before = (seg["file"], seg["end"])
        for w in words_between(seg["file"], seg["start"], seg["end"], seg["speed"], replace, cache):
            s, e = w["s"] + seg["at"], w["e"] + seg["at"]
            if not any(s < v["e"] + 0.3 and e > v["s"] - 0.3 for v in voices):
                own.append({"w": w["w"], "s": s, "e": e, "cut": jumped})
                jumped = False
    return sorted(voices + own, key=lambda w: w["s"])


SMALL = {"der", "die", "das", "den", "dem", "des", "ein", "eine", "einen", "einem", "einer", "und", "oder", "auf", "in", "im",
         "an", "am", "zu", "zum", "zur", "von", "vom", "mit", "bei", "für", "ist", "ich", "wir", "du", "mein", "dein", "nicht",
         "the", "a", "an", "of", "to", "and", "or", "my", "is", "i"}


def groups(words, most):
    """Teilt Woerter in lesbare Haeppchen: am Schnitt und Satzende immer, sonst dort, wo es am natuerlichsten klingt."""
    phrase = []
    for w in [*words, None]:
        if phrase and (w is None or w.get("cut") or w["s"] - phrase[-1]["e"] > 0.6 or phrase[-1]["w"][-1] in ".!?"):
            yield from split_phrase(phrase, most)
            phrase = []
        if w:
            phrase.append(w)


def split_phrase(words, most):
    def cost(i, j):
        last, value = words[j - 1]["w"], 1.0
        if j - i == 1 and len(words) > 1:
            value += 1.2
        if j < len(words):
            follower = re.sub(r"\W+", "", words[j]["w"])
            if last[-1] in ",;:":
                value -= 0.6
            elif follower.isdigit():
                value += 4  # Platz | 3 gehoert zusammen
            elif re.sub(r"\W+", "", last).lower() in SMALL:
                value += 0.7
        return value
    best = [(0.0, 0)]
    for j in range(1, len(words) + 1):
        best.append(min((best[i][0] + cost(i, j), i) for i in range(max(0, j - most), j)))
    cuts, j = [], len(words)
    while j:
        cuts.append((best[j][1], j))
        j = best[j][1]
    for i, j in reversed(cuts):
        yield words[i:j]


def caption_events(plan, words, st, size):
    def grow(percent):
        # libass verzieht Kaesten beim Skalieren, ueber die Schriftgroesse nicht
        return f"\\fs{size * percent / 100:g}" if st["box"] else f"\\fscx{percent}\\fscy{percent}"

    out, all_groups = [], list(groups(words, int(number(st["words"], "caption_style.words", 1, 20))))
    main = fx.ass_color(st["color"], "caption_style.color")
    strong = fx.ass_color(st["emphasis_color"], "caption_style.emphasis_color")
    lit = fx.ass_color(st["highlight"], "caption_style.highlight") if st["highlight"] else None
    big = round(100 * number(st["emphasis_scale"], "caption_style.emphasis_scale", 1, 2.5))
    wanted = {re.sub(r"\W+", "", str(w).lower()) for w in st["emphasis"]}
    gap = r"\N" if st["stack"] else " "

    def show(word, active, hidden):
        text = fx.ass_text(word["w"].upper() if st["uppercase"] else word["w"])
        bare = re.sub(r"\W+", "", word["w"].lower())
        heavy = bare in wanted or (st["emphasis_numbers"] and any(c.isdigit() for c in bare))
        tags = ("\\alpha&HFF&" if hidden else "") + (f"{grow(big)}\\1c{strong}&" if heavy else "")
        if active and lit and not heavy:
            tags += f"\\1c{lit}&"
        if not tags:
            return text
        back = ("\\alpha&H00&" if hidden else "") + (grow(100) if heavy else "") + f"\\1c{main}&"
        return f"{{{tags}}}{text}{{{back}}}"

    pop = f"{{{grow(80)}\\t(0,90,{grow(106)})\\t(90,150,{grow(100)})}}"
    for i, g in enumerate(all_groups):
        following = all_groups[i + 1][0]["s"] if i + 1 < len(all_groups) else plan["duration"]
        end = min(g[-1]["e"] + 0.25, max(following, g[0]["s"] + 0.05), plan["duration"])
        steps = range(len(g)) if lit or st["animation"] == "build" else [None]
        for k in steps:
            start = g[0]["s"] if k is None else g[k]["s"]
            stop = end if k is None or k + 1 == len(g) else g[k + 1]["s"]
            if stop - start < 0.01:
                continue
            line = gap.join(show(x, j == k, st["animation"] == "build" and j > k) for j, x in enumerate(g))
            out.append(fx.event(start, stop, "Sub", (pop if st["animation"] == "pop" and not k else "") + line, 90))
    return out


def caption_look(plan, tall):
    st = {"font": "Arial", "color": "#FFFFFF", "outline": "#000000", "box": None, "highlight": None,
          "uppercase": False, "words": 3 if tall else 7, "size": 0.048 if tall else 0.055,
          "bottom": 0.27 if tall else 0.07, "animation": "none", "emphasis": [], "emphasis_color": "#FFD400",
          "emphasis_scale": 1.35, "emphasis_numbers": False, "stack": False}
    only(plan.get("caption_style") or {}, st, "caption_style")
    st.update(plan.get("caption_style") or {})
    if re.search(r"[,\\{}]", str(st["font"])) or st["animation"] not in ("none", "pop", "build"):
        raise Fehler("caption_style: font oder animation (none, pop, build) stimmt nicht.")
    if not isinstance(st["emphasis"], list):
        raise Fehler("caption_style.emphasis ist eine Liste von Woertern.")
    return st


def make_ass(plan, words, target):
    w, h = plan["resolution"]
    tall = h > w
    st = caption_look(plan, tall)
    size = round(h * number(st["size"], "caption_style.size", 0.01, 0.2))
    size = min(size, round(w * 0.12))
    events = []
    for seg in plan["segments"]:
        if seg.get("text"):
            events.append(fx.event(seg["at"], seg["at"] + seg["length"], "Titel", fx.ass_text(seg["text"]), 80))
    if plan.get("captions"):
        events += caption_events(plan, words, st, size)
    for i, t in enumerate(plan["texts"], 1):
        events += fx.text_events(t, w, h, f"Text {i}")
    if not events:
        return False
    side = round(w * 0.08)
    sub = {"n": "Sub", "font": st["font"], "size": size, "c": fx.ass_color(st["color"]),
           "o": fx.ass_color(st["box"] or st["outline"], "caption_style"), "b": 3 if st["box"] else 1,
           "line": max(1, round(size * (0.18 if st["box"] else 0.09))), "sh": 0 if st["box"] else 1, "al": 2,
           "m": side, "v": round(h * number(st["bottom"], "caption_style.bottom", 0, 0.9))}
    title = {**sub, "n": "Titel", "size": round(size * 1.05), "al": 8, "v": round(h * (0.13 if tall else 0.07))}
    Path(target).write_text("\n".join(fx.ass_head(w, h, [sub, title, *fx.text_styles(h, st["font"])]) + events)
                            + "\n", encoding="utf-8")
    return True


def write_srt(plan, words, target):
    def stamp(t):
        ms = round(t * 1000)
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    lines = [(g[0]["s"], g[-1]["e"] + 0.1, " ".join(x["w"] for x in g)) for g in groups(words, 9)]
    blocks = []
    for i, (s, e, text) in enumerate(lines):
        e = min(e, plan["duration"], lines[i + 1][0] if i + 1 < len(lines) else e)
        if e > s:
            blocks.append(f"{len(blocks) + 1}\n{stamp(s)} --> {stamp(e)}\n{text}\n")
    if blocks:
        Path(target).write_text("\n".join(blocks), encoding="utf-8")
    return bool(blocks)


# ---------------------------------------------------------------- Bild je Abschnitt

def picture_filter(plan, seg, tag, lut_name, stable):
    w, h = plan["resolution"]
    fps = plan["fps"]
    rate = f"{fps.numerator}/{fps.denominator}"
    info = plan.info(seg["file"]) if seg["file"] else {}
    head = []
    if info.get("interlaced"):
        head.append("bwdif")
    if stable:
        head.append(f"vidstabtransform=input={stable}:smoothing=20:crop=black:optzoom=1,unsharp=5:5:0.4")
    if seg.get("reverse"):
        head += [f"trim=duration={f(seg['end'] - seg['start'])}", "reverse", "setpts=PTS-STARTPTS"]
    if "freeze" in seg:
        head += ["trim=end_frame=1", "setpts=PTS-STARTPTS", f"fps={rate}", "loop=loop=-1:size=1:start=0",
                 f"setpts=N/({rate})/TB"]
    elif seg["kind"] == "video":
        if seg["speed"] != 1:
            head.append(f"setpts=PTS/{seg['speed']}")
        if seg.get("smooth_slowmo") and seg["speed"] < 1:
            head.append(f"minterpolate=fps={rate}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir")
        head += [f"fps={rate}:start_time=0", "tpad=stop_mode=clone:stop_duration=2"]
    head.append("scale=trunc(iw*sar/2)*2:ih,setsar=1")
    if info.get("hdr"):
        head.append("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,"
                    "zscale=t=bt709:m=bt709:r=tv,format=yuv420p")
    z, x, y = seg["zoom"], seg["x"], seg["y"]

    def fill(ww, hh, cx, cy):
        return (f"scale={ww}:{hh}:force_original_aspect_ratio=increase,"
                f"crop={ww}:{hh}:'clip(iw*({cx})-ow/2,0,iw-ow)':'clip(ih*({cy})-oh/2,0,ih-oh)'")

    zoom = (f"crop=iw/{z}:ih/{z}:'clip(iw*{x}-ow/2,0,iw-ow)':'clip(ih*{y}-oh/2,0,ih-oh)'," if z > 1 else "")
    cx, cy = (0.5, 0.5) if z > 1 else (x, y)
    if seg.get("follow"):
        cx = fx.curve([(k["t"], k["x"], k["ease"]) for k in seg["follow"]], "t")
        cy = fx.curve([(k["t"], k["y"], k["ease"]) for k in seg["follow"]], "t")
    start = f"[0:v:0]{','.join(head)}"
    if seg["hud"]:
        start += f",split={len(seg['hud']) + 1}[hm]{''.join(f'[hs{n}]' for n in range(len(seg['hud'])))};[hm]null"
    if seg["layout"] == "fit":
        body = (f"{start},{zoom}scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,"
                f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2")
    elif seg["layout"] == "crop":
        body = f"{start},{zoom}{fill(w, h, cx, cy)}"
    elif seg["layout"] == "blur":
        bw, bh = w // 8 * 2, h // 8 * 2
        body = (f"{start},{zoom}split[a][b];[a]{fill(bw, bh, 0.5, 0.5)},boxblur=8:2,scale={w}:{h},"
                f"eq=brightness=-0.12[bg];[b]scale={w}:{h}:force_original_aspect_ratio=decrease"
                f":force_divisible_by=2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2")
    else:
        c, top = seg["cam"], round(h * seg["cam_height"]) // 2 * 2
        body = (f"{start},split[a][b];[a]crop=iw*{c[2]}:ih*{c[3]}:iw*{c[0]}:ih*{c[1]},{fill(w, top, 0.5, 0.5)}[cam];"
                f"[b]{zoom}{fill(w, h - top, cx, cy)}[game];[cam][game]vstack")
    body += ",setsar=1,format=yuv420p"
    direct = plan.get("_direct")
    # hide zuerst, damit Verdecktes auch beim Zoomen verdeckt bleibt
    first = [e for e in seg["effects"] if e["type"] == "hide"]
    later = [e for e in seg["effects"] if e["type"] not in ("hide", "shake")]
    shakes = [e for e in seg["effects"] if e["type"] == "shake"]
    if first:
        body += "," + fx.effect_chain(first, w, h, f"{tag}h", lut_name)
    if seg.get("camera") or shakes:
        keys = seg.get("camera") or [{"t": 0, "zoom": 1, "x": .5, "y": .5, "rotate": 0, "ease": "snap"}]
        body += ",format=yuv444p," + fx.camera_filter(keys, shakes, fps, w, h) + ",format=yuv420p"
    for n, item in enumerate(seg["hud"]):
        ax, ay, aw, ah = item["area"]
        pw, ph = info["width"] * aw, info["height"] * ah
        square = item["shape"] == "circle"
        if square:
            pw = ph = min(pw, ph)
        ow = max(2, round(item["width"] * w) // 2 * 2)
        oh = max(2, round(ow * ph / pw) // 2 * 2)
        part = f"[hs{n}]crop=iw*{aw}:ih*{ah}:iw*{ax}:ih*{ay},"
        part += "crop='min(iw,ih)':'min(iw,ih)'," * square + f"scale={ow}:{oh}:flags=lanczos,setsar=1,format=rgba"
        if item["shape"] != "rect":
            part += f"[hp{n}];{fx.mask(item['shape'], ow, oh, f'hk{n}')};[hp{n}][hk{n}]alphamerge"
        if item["opacity"] < 1:
            part += f",colorchannelmixer=aa={item['opacity']}"
        body += (f"[hb{n}];{part}[hc{n}];[hb{n}][hc{n}]"
                 f"overlay={round(item['x'] * w - ow / 2)}:{round(item['y'] * h - oh / 2)},format=yuv420p")
    if later:
        body += "," + fx.effect_chain(later, w, h, f"{tag}e", lut_name)
    if seg["fade_in"]:
        body += f",fade=t=in:st=0:d={f(seg['fade_in'])}"
    if seg["fade_out"]:
        body += f",fade=t=out:st={f(seg['length'] - seg['fade_out'])}:d={f(seg['fade_out'])}"
    if direct:
        if plan["effects"]:
            body += "," + fx.effect_chain(plan["effects"], w, h, f"{tag}z", lut_name)
        if direct["lines"]:
            body += f",setpts=PTS+{f(seg['at'])}/TB,ass=alles.ass,setpts=PTS-{f(seg['at'])}/TB"
    return body + ",setsar=1,format=yuv420p[v]"


def gpu_encoder():
    """Probiert aus, ob die Grafikkarte Videos rechnen kann. Ergebnis gilt je FFmpeg-Fassung."""
    memory = HOME / "grafikkarte.json"
    version = ffmpeg_version()
    if memory.is_file() and (known := load(memory)).get("version") == version:
        return known["encoder"]
    found = None
    for name in ("h264_nvenc", "h264_qsv", "h264_amf", "h264_videotoolbox"):
        try:
            ffmpeg("-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=1", "-c:v", name, "-pix_fmt", "yuv420p", "-f", "null", "-")
            found = name
            break
        except Fehler:
            continue
    save(memory, {"version": version, "encoder": found})
    return found


def encoder(plan, preset, crf, joinable=True):
    fps = plan["fps"]
    if plan.get("_gpu"):
        q = str(crf + 2)
        how = {"h264_nvenc": ["-preset", "p5", "-rc", "vbr", "-cq", q, "-b:v", "0"],
               "h264_qsv": ["-preset", "medium", "-global_quality", q],
               "h264_amf": ["-quality", "quality", "-rc", "cqp", "-qp_i", q, "-qp_p", q],
               "h264_videotoolbox": ["-q:v", str(max(30, 100 - 2 * crf))]}[plan["_gpu"]]
        return ["-r", f"{fps.numerator}/{fps.denominator}", "-c:v", plan["_gpu"], *how, "-pix_fmt", "yuv420p",
                "-g", str(round(float(fps) * 2)), "-video_track_timescale", "90000", "-an", "-y"]
    # stitchable: Teile mit gleicher Qualitaet lassen sich ohne Neuberechnung verbinden
    extra = ["-x264-params", "stitchable=1"] if joinable else []
    return ["-r", f"{fps.numerator}/{fps.denominator}", "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
            "-profile:v", "high", "-pix_fmt", "yuv420p", *extra, "-g", str(round(float(fps) * 2)),
            "-video_track_timescale", "90000", "-an", "-y"]


def atempo(speed):
    out = []
    while speed < 0.5:
        out.append("atempo=0.5")
        speed /= 0.5
    if abs(speed - 1) > 1e-6:
        out.append(f"atempo={f(speed)}")
    return out


def render_segment(plan, seg, i, tmp, code):
    name, tag = f"s{i:04d}", f"g{i}"
    length = seg["end"] - seg["start"]
    luts = {}

    def lut_name(path):
        if path not in luts:
            luts[path] = f"{tag}-{len(luts)}.cube"
            shutil.copyfile(path, Path(tmp) / luts[path])
        return luts[path]

    rate = f"{plan['fps'].numerator}/{plan['fps'].denominator}"
    if seg["kind"] == "video":
        margin = 0 if seg.get("reverse") else 1
        source = ["-ss", f"{seg['start']:.3f}", "-t", f"{length + margin:.3f}", "-i", seg["file"]]
    elif seg["kind"] == "image":
        source = ["-loop", "1", "-framerate", rate, "-t", f"{length + 1:.3f}", "-i", seg["file"]]
    else:
        w, h = plan["resolution"]
        source = ["-f", "lavfi", "-i", f"color=0x{seg['background'][1:]}:s={w}x{h}:r={rate}:d={length + 1:.3f}"]
    stable = None
    if seg.get("stabilize") and seg["kind"] == "video" and "freeze" not in seg:
        stable = f"{name}.trf"
        ffmpeg(*source, "-map", "0:v:0", "-vf", f"vidstabdetect=shakiness=6:accuracy=12:result={stable}",
               "-f", "null", "-", cwd=tmp)
    ffmpeg(*source, "-filter_complex", picture_filter(plan, seg, tag, lut_name, stable), "-map", "[v]",
           "-frames:v", seg["frames"], *code, f"{name}.mp4", cwd=tmp)
    samples = sample(plan, seg["first"] + seg["frames"]) - sample(plan, seg["first"])
    dur = samples / RATE
    if seg["audio_file"]:
        chain = ["aresample=async=1:first_pts=0"]
        if seg.get("reverse"):
            chain.append("areverse")
        chain += atempo(seg["speed"]) + ([seg["sound_chain"]] if seg["sound_chain"] else [])
        chain.append(f"volume={seg['volume_db']}dB")
        source = ["-ss", f"{seg['start']:.3f}", "-t", f"{length:.3f}", "-i", seg["audio_file"]]
        pick = f"0:a:{seg['track']}"
    else:
        chain, source, pick = [], ["-f", "lavfi", "-i", f"anullsrc=r={RATE}:cl=stereo"], "0:a:0"
    soft = min(0.008, dur / 4)
    a, b = max(seg["fade_in"], soft), max(seg["fade_out"], soft)
    chain += [f"aresample={RATE}", "aformat=sample_fmts=s16:channel_layouts=stereo", "apad",
              f"atrim=end_sample={samples}", f"afade=t=in:d={a}", f"afade=t=out:st={dur - b}:d={b}"]
    ffmpeg(*source, "-map", pick, "-af", ",".join(chain), "-c:a", "pcm_s16le", "-ar", RATE, "-ac", "2",
           "-y", f"{name}.wav", cwd=tmp)


def sample(plan, frame):
    return round(frame * RATE / plan["fps"])


def pieces(plan, tmp, code):
    """Schneidet Uebergaenge heraus und gibt die Teile in Reihenfolge zurueck."""
    out, segs = [], plan["segments"]
    rate = f"{plan['fps'].numerator}/{plan['fps'].denominator}"
    for i, seg in enumerate(segs):
        head, tail = seg["overlap"], segs[i + 1]["overlap"] if i + 1 < len(segs) else 0
        name = f"s{i:04d}.mp4"
        if head:
            n = segs[i - 1]["frames"]
            cut = "setpts=PTS-STARTPTS,settb=1/90000"
            ffmpeg("-i", f"s{i - 1:04d}.mp4", "-i", name, "-filter_complex",
                   f"[0:v]trim=start_frame={n - head},{cut},tpad=stop_mode=clone:stop=2,fps={rate}[a];"
                   f"[1:v]trim=end_frame={head},{cut},tpad=stop_mode=clone:stop=2,fps={rate}[b];"
                   f"[a][b]xfade=transition={seg['transition']['type']}:duration={f(head / float(plan['fps']))}"
                   ":offset=0,setsar=1,format=yuv420p[v]", "-map", "[v]", "-frames:v", head, *code,
                   f"t{i:04d}.mp4", cwd=tmp)
            out.append(f"t{i:04d}.mp4")
        middle = seg["frames"] - head - tail
        if (head or tail) and middle > 0:
            ffmpeg("-i", name, "-vf", f"trim=start_frame={head}:end_frame={seg['frames'] - tail},setpts=PTS-STARTPTS",
                   "-frames:v", middle, *code, f"m{i:04d}.mp4", cwd=tmp)
            out.append(f"m{i:04d}.mp4")
        elif middle > 0:
            out.append(name)
    return out


# ---------------------------------------------------------------- Ton

def join_sound(plan, tmp):
    """Haengt die Tonteile an, bei Uebergaengen weich ineinander."""
    total = sample(plan, plan["frames"])
    with wave.open(str(Path(tmp) / "ton.wav"), "wb") as out:
        out.setparams((2, 2, RATE, 0, "NONE", ""))
        rest = array.array("h")
        segs, done = plan["segments"], 0
        for i, seg in enumerate(segs):
            with wave.open(str(Path(tmp) / f"s{i:04d}.wav"), "rb") as part:
                data = array.array("h", part.readframes(part.getnframes()))
            need = 2 * (sample(plan, seg["first"] + seg["frames"]) - sample(plan, seg["first"]))
            data = data[:need] + array.array("h", bytes(2 * max(0, need - len(data))))
            n = min(len(rest), len(data)) // 2
            for k in range(n):
                p = (k + 0.5) / n
                a, b = math.cos(p * math.pi / 2), math.sin(p * math.pi / 2)
                for c in (2 * k, 2 * k + 1):
                    data[c] = max(-32768, min(32767, round(rest[c] * a + data[c] * b)))
            keep = 0
            if i + 1 < len(segs) and segs[i + 1]["overlap"]:
                keep = sample(plan, seg["first"] + seg["frames"]) - sample(plan, segs[i + 1]["first"])
            cut = len(data) - 2 * keep
            out.writeframes(data[:cut].tobytes())
            done += cut // 2
            rest = data[cut:]
        if done != total:
            raise Fehler(f"Interner Fehler: Tonlaenge {done} statt {total}.")


def mix_sound(plan, tmp):
    sound, length = "ton.wav", plan["duration"]
    save_as = ["-map", "[o]", "-c:a", "pcm_s16le", "-ar", RATE, "-y"]

    def track(s, n, label):
        long = s["end"] - s["at"]
        chain = [f"aresample={RATE}", *atempo(s["speed"]), *([s["sound_chain"]] if s["sound_chain"] else []),
                 "aformat=sample_fmts=fltp:channel_layouts=stereo", f"atrim=duration={f(long)}",
                 f"volume={s['volume_db']}dB"]
        if s["fade_in"]:
            chain.append(f"afade=t=in:d={s['fade_in']}")
        out = max(s["fade_out"], min(0.02, long / 4) if s["cut_off"] or "duration" in s else 0)
        if out:
            chain.append(f"afade=t=out:st={f(max(0, long - out))}:d={f(out)}")
        chain.append(f"adelay={round(s['at'] * 1000)}:all=1")
        return f"[{n}:a:{s['track']}]{','.join(chain)}[{label}]"

    # Sounds, die alles andere leiser machen, brauchen je einen Durchgang. Der Rest geht gesammelt.
    loud = [s for s in plan["sounds"] if s.get("duck")]
    rest = [s for s in plan["sounds"] if not s.get("duck")]
    for i, group in enumerate([[s] for s in loud] + [rest[k:k + 24] for k in range(0, len(rest), 24)]):
        inputs = [x for s in group for x in ("-ss", f"{s['start']:.3f}", "-i", s["file"])]
        graph = [track(s, n, f"s{n}") for n, s in enumerate(group, 1)]
        base = "[0:a]"
        if group[0].get("duck"):
            graph += [f"[s1]apad,atrim=duration={f(length)},asplit[s1b][key]",
                      "[0:a][key]sidechaincompress=threshold=0.02:ratio=8:attack=30:release=500[a]"]
            base, names = "[a]", "[s1b]"
        else:
            names = "".join(f"[s{n}]" for n in range(1, len(group) + 1))
        graph.append(f"{base}{names}amix=inputs={len(group) + 1}:duration=first:normalize=0,alimiter=limit=0.95:level=0[o]")
        ffmpeg("-i", sound, *inputs, "-filter_complex", ";".join(graph), *save_as, f"mix{i}.wav", cwd=tmp)
        sound = f"mix{i}.wav"
    if plan.get("music"):
        m = plan["music"]
        chain = [f"aresample={RATE}", "aformat=channel_layouts=stereo", f"volume={m['volume_db']}dB",
                 f"atrim=duration={f(length)}"]
        if m["fade_in"]:
            chain.append(f"afade=t=in:d={m['fade_in']}")
        if m["fade_out"]:
            chain.append(f"afade=t=out:st={f(max(0, length - m['fade_out']))}:d={m['fade_out']}")
        music = f"[1:a:0]{','.join(chain)}"
        if m.get("duck", True):
            mix = (f"[0:a]asplit[a][key];{music}[m];[m][key]sidechaincompress=threshold=0.03:ratio=6"
                   ":attack=20:release=400[e];[a][e]")
        else:
            mix = f"{music}[e];[0:a][e]"
        ffmpeg("-i", sound, "-stream_loop", "-1", "-ss", f"{m['start']:.3f}", "-i", m["file"], "-filter_complex",
               f"{mix}amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95:level=0[o]",
               *save_as, "musik.wav", cwd=tmp)
        sound = "musik.wav"
    return sound


def measure(path, target, cwd=None, before="anull"):
    _, err = ffmpeg("-i", path, "-vn", "-af", f"{before},loudnorm=I={target}:TP=-1.5:LRA=11:print_format=json",
                    "-f", "null", "-", cwd=cwd, log="info")
    return json.loads(err[err.rindex("{"):err.rindex("}") + 1])


def loudness_chain(sound, target, tmp):
    """Gleichmaessig auf Ziellautheit bringen. Nur einzelne harte Spitzen werden begrenzt, sonst bliebe alles leise."""
    got = measure(sound, target, tmp)
    if got["input_i"] == "-inf" or float(got["input_i"]) <= -69:
        return "anull"
    gain, most = target - float(got["input_i"]), 12 - 1.5 - float(got["input_tp"])
    chain = ""
    for _ in range(4):
        gain = min(gain, most)
        chain = (f"volume={gain:.2f}dB,aresample=192000,alimiter=limit=0.82:attack=3:release=60:level=0,"
                 f"aresample={RATE}")
        miss = target - float(measure(sound, target, tmp, chain)["input_i"])
        if abs(miss) < 0.3 or gain >= most:
            break
        gain += miss
    return chain


# ---------------------------------------------------------------- Ebenen drauf

def final_pass(plan, tmp, preset, crf, has_text):
    w, h = plan["resolution"]
    fps = plan["fps"]
    rate = f"{fps.numerator}/{fps.denominator}"
    luts = {}

    def lut_name(path):
        if path not in luts:
            luts[path] = f"final-{len(luts)}.cube"
            shutil.copyfile(path, Path(tmp) / luts[path])
        return luts[path]

    inputs, prepare, chain = [], [], "[0:v]setsar=1"
    if plan["effects"]:
        looks = [e for e in plan["effects"] if e["type"] != "shake"]
        shakes = [e for e in plan["effects"] if e["type"] == "shake"]
        if looks:
            chain += "," + fx.effect_chain(looks, w, h, "z", lut_name)
        if shakes:
            keys = [{"t": 0, "zoom": 1, "x": .5, "y": .5, "rotate": 0, "ease": "snap"}]
            chain += ",format=yuv444p," + fx.camera_filter(keys, shakes, fps, w, h) + ",format=yuv420p"
    # Ebenen mit above_text kommen erst nach der Schrift, etwa fuer Text hinter einer Person
    order = sorted(enumerate(plan["overlays"]), key=lambda x: bool(x[1].get("above_text")))
    puts = {}
    for n, o in enumerate(plan["overlays"]):
        info, long = plan.info(o["file"]), o["end"] - o["at"]
        if info["still"]:
            inputs += ["-loop", "1", "-framerate", rate, "-t", f(long + 0.5), "-i", o["file"]]
        else:
            loop = ["-stream_loop", "-1"] if o.get("loop") else []
            inputs += [*loop, "-ss", f(o["start"]), "-t", f(long + 0.5), "-i", o["file"]]
        prep, put = fx.overlay_parts(o, n, info, (w, h), fps)
        prepare.append(prep)
        puts[n] = f"[c{n}];[c{n}]{put}" if put.startswith("[") else "," + put
    chain += "".join(puts[n] for n, o in order if not o.get("above_text"))
    if plan.get("progress_bar"):
        bar = plan["progress_bar"]
        bh = max(2, round(bar["height"] * h) // 2 * 2)
        prepare.append(f"color=0x{bar['color'][1:]}:s={w}x{bh}:r={rate}[bar]")
        chain += (f"[cb];[cb][bar]overlay=x='-W+W*t/{f(plan['duration'])}'"
                  f":y={0 if bar['position'] == 'top' else h - bh}:shortest=1")
    if has_text:
        chain += ",ass=alles.ass"
    chain += "".join(puts[n] for n, o in order if o.get("above_text"))
    graph = ";".join([*prepare, chain + ",setsar=1,format=yuv420p[v]"])
    (Path(tmp) / "filter.txt").write_text(graph, encoding="utf-8")
    if plan["codec"] == "h265":
        code = ["-r", rate, "-c:v", "libx265", "-preset", preset, "-crf", str(crf + 4), "-tag:v", "hvc1",
                "-x265-params", "log-level=error", "-an", "-y"]
    else:
        code = encoder(plan, preset, crf, joinable=False)
    ffmpeg("-i", "bild.mp4", *inputs, graph_option(), "filter.txt", "-map", "[v]",
           "-frames:v", plan["frames"], *code, "bild2.mp4", cwd=tmp)
    return "bild2.mp4"


def fingerprint(plan, seg, code):
    """Gleicher Abschnitt, gleiche Dateien, gleiches Programm: dann muss nichts neu berechnet werden."""
    skip = {"first", "at", "overlap", "transition", "chapter", "text", "captions", "note",
            "follow_track", "camera_track"}
    files = [seg["file"], seg["audio_file"], *(e["file"] for e in seg["effects"] if e["type"] == "lut")]
    state = [(str(p), p.stat().st_size, p.stat().st_mtime_ns) for p in files if p]
    engine = [Path(__file__).with_name(n).read_bytes() for n in ("bauen.py", "effekte.py", "basis.py")]
    extra = []
    if plan.get("_direct"):
        # nur die Schrift, die in diesem Abschnitt zu sehen ist, mit Zeiten ab dessen Anfang
        def clock_s(text):
            a, b, c = text.split(":")
            return int(a) * 3600 + int(b) * 60 + float(c)
        for line in plan["_direct"]["lines"]:
            if line.startswith("Dialogue:"):
                part = line.split(",", 3)
                a, b = clock_s(part[1]) - seg["at"], clock_s(part[2]) - seg["at"]
                if b > 0 and a < seg["length"]:
                    extra.append([part[0], round(a * 20), round(b * 20), part[3]])
            elif line.startswith("Style:"):
                extra.append(line)
        extra.append(str(plan["effects"]))
    data = json.dumps([extra, {k: str(v) for k, v in sorted(seg.items()) if k not in skip}, state, plan["resolution"],
                       str(plan["fps"]), [str(c) for c in code]], sort_keys=True).encode()
    return hashlib.sha256(b"".join([*engine, data])).hexdigest()[:24]


def tidy(store, most=8e9):
    """Haelt den Zwischenspeicher unter 8 GB, das Aelteste geht zuerst."""
    files = sorted((p for p in store.iterdir() if p.suffix in (".mp4", ".wav", ".neu")),
                   key=lambda p: -p.stat().st_mtime)
    total = 0
    for p in files:
        total += p.stat().st_size
        if total > most:
            p.unlink()


def build(path, preview=False, replace=False, gpu=False):
    card = gpu_encoder() if gpu else None
    if gpu and not card:
        print("Keine passende Grafikkarte gefunden, es rechnet der Prozessor.", file=sys.stderr, flush=True)
    if card:
        try:
            return build_with(path, preview, replace, card)
        except Fehler as e:
            if "ffmpeg" not in str(e):
                raise
            print("Die Grafikkarte hat abgebrochen, der Prozessor uebernimmt.", file=sys.stderr, flush=True)
    return build_with(path, preview, replace, None)


def build_with(path, preview, replace, card):
    plan = read_plan(path, preview)
    plan["_gpu"] = card
    out = plan["output"]
    if preview:
        out = out.with_name(out.stem + "-vorschau.mp4")
    elif out.exists() and not replace:
        raise Fehler(f"{out} gibt es schon. Mit --ersetzen ueberschreiben.")
    words = plan_words(plan)
    if plan.get("captions") and not words:
        raise Fehler("captions ist an, aber es gibt keinen erkannten Text fuer diese Stellen.")
    preset, crf = ("ultrafast", 27) if preview else ("veryfast", plan["quality"])
    out.parent.mkdir(parents=True, exist_ok=True)
    w, h = plan["resolution"]
    need = 1e9 + plan["duration"] * w * h * float(plan["fps"]) * (0.02 if preview else 0.1)
    free = shutil.disk_usage(out.parent).free
    if free < need:
        raise Fehler(f"Zu wenig Speicherplatz: etwa {need / 1e9:.0f} GB noetig, {free / 1e9:.0f} GB frei. "
                     "Der Ordner zwischenspeicher neben alten Plaenen darf geloescht werden.")
    total = len(plan["segments"])
    with tempfile.TemporaryDirectory(prefix="schnitt-", dir=out.parent) as tmp:
        has_text = make_ass(plan, words, Path(tmp) / "alles.ass")
        layered = bool(has_text or plan["overlays"] or plan["effects"] or plan.get("progress_bar")
                       or plan["codec"] == "h265")
        # Schrift und durchgehende Looks gehen direkt in die Abschnitte, dann wird nur einmal gerechnet
        plan["_direct"] = None
        if layered and not (plan["overlays"] or plan.get("progress_bar") or plan["codec"] == "h265"
                            or any(s["overlap"] for s in plan["segments"])
                            or any(not e["always"] or e["type"] == "shake" for e in plan["effects"])):
            lines = (Path(tmp) / "alles.ass").read_text(encoding="utf-8").splitlines() if has_text else []
            plan["_direct"], layered = {"lines": lines}, False
        code = encoder(plan, "veryfast" if layered and not preview else preset,
                       max(10, crf - 5) if layered and not preview else crf)
        store = Path(path).resolve().parent / "zwischenspeicher"
        store.mkdir(exist_ok=True)
        done = [0]

        def make(i):
            seg = plan["segments"][i]
            key = fingerprint(plan, seg, code)
            kept = [store / f"{key}{end}" for end in (".mp4", ".wav")]
            made = [Path(tmp) / f"s{i:04d}{end}" for end in (".mp4", ".wav")]
            old = all(k.is_file() for k in kept)
            if old:
                for k, m in zip(kept, made):
                    shutil.copyfile(k, m)
                    os.utime(k)
            else:
                render_segment(plan, seg, i, tmp, code)
                for k, m in zip(kept, made):
                    fresh = k.with_name(f"{k.stem}-{i}{k.suffix}.neu")
                    shutil.copyfile(m, fresh)
                    os.replace(fresh, k)
            done[0] += 1
            print(f"{done[0]} von {total}: Abschnitt {i + 1} {'unveraendert' if old else 'fertig'}",
                  file=sys.stderr, flush=True)

        # Mehrere Abschnitte gleichzeitig, sonst langweilen sich grosse Prozessoren
        with ThreadPoolExecutor(max(1, min(4, (os.cpu_count() or 2) // 4))) as pool:
            for _ in pool.map(make, range(total)):
                pass
        tidy(store)
        (Path(tmp) / "liste.txt").write_text(
            "".join(f"file '{p}'\n" for p in pieces(plan, tmp, code)), encoding="utf-8")
        ffmpeg("-f", "concat", "-safe", "0", "-i", "liste.txt", "-map", "0:v", "-c", "copy",
               "-video_track_timescale", "90000", "-y", "bild.mp4", cwd=tmp)
        join_sound(plan, tmp)
        sound = mix_sound(plan, tmp)
        picture = "bild.mp4"
        if layered:
            print("Ebenen, Texte und Effekte werden aufgelegt", file=sys.stderr, flush=True)
            picture = final_pass(plan, tmp, preset, crf, has_text)
        chain = loudness_chain(sound, plan["loudness"], tmp)
        ffmpeg("-i", picture, "-i", sound, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", chain,
               "-c:a", "aac", "-b:a", "192k", "-ar", RATE, "-movflags", "+faststart", "-metadata", f"comment={OWN}", "-y", "fertig.mp4", cwd=tmp)
        try:
            os.replace(Path(tmp) / "fertig.mp4", out)
        except PermissionError:
            spare = out.with_name(f"{out.stem}-neu{out.suffix}")
            os.replace(Path(tmp) / "fertig.mp4", spare)
            raise Fehler(f"{out.name} ist gerade in einem anderen Programm offen. Das neue Video liegt daneben als "
                         f"{spare.name}.") from None
    return report(plan, out, words, preview)


def report(plan, out, words, preview):
    length = plan["duration"]
    result = {"video": str(out), "length": clock(length), "segments": len(plan["segments"])}
    if not preview and write_srt(plan, words, out.with_suffix(".srt")):
        result["subtitles"] = str(out.with_suffix(".srt"))
    if plan["format"] == "short" and length > 180:
        result["warning"] = "Laenger als 3 Minuten, das ist fuer YouTube Shorts zu lang."
    late = [Path(s["file"]).name for s in plan["sounds"] if s["cut_off"]]
    if late:
        result["cut_off"] = "Am Videoende abgeschnitten: " + ", ".join(late)
    if plan["chapters"] and not preview:
        ch = plan["chapters"]
        result["chapters"] = [(f"{int(t) // 3600}:{int(t) // 60 % 60:02d}:{int(t) % 60:02d} {n}" if length >= 3600
                               else f"{int(t) // 60}:{int(t) % 60:02d} {n}") for t, n in ch]
        ends = [c[0] for c in ch[1:]] + [length]
        if ch[0][0] > 0 or len(ch) < 3 or min(b - a[0] for a, b in zip(ch, ends)) < 10:
            result["chapters_warning"] = ("YouTube braucht mindestens 3 Kapitel, das erste bei 0:00, "
                                          "jedes mindestens 10 Sekunden lang.")
    if plan["hdr"]:
        result["hdr"] = "Das Original ist HDR und wurde umgerechnet. Farben bitte ansehen."
    return result
