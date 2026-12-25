"""Fertige Looks, Momente (kurze Effekt-Pakete) und Abspann in einen Plan einsetzen."""
from pathlib import Path

from basis import HOME, Fehler, load, seconds
from effekte import number, only

MOMENTS = ("punch", "push", "shock", "fail", "win")
OWN = HOME / "looks"
SHIPPED = Path(__file__).resolve().parent.parent / "looks"


def look_files():
    found = {p.stem: p for p in sorted(SHIPPED.glob("*.json"))}
    if OWN.is_dir():
        found.update({p.stem: p for p in sorted(OWN.glob("*.json"))})
    return found


def get_look(name):
    files = look_files()
    if name not in files:
        raise Fehler(f"Den Look {name!r} gibt es nicht. Moeglich: {', '.join(files)}")
    look = load(files[name])
    only(look, {"beschreibung", "caption_style", "text_style", "effects", "music_volume_db", "moment", "outro"},
         f"Look {name}")
    return look


def moment(seg, m, n, i, look, texts, sounds):
    where = f"Abschnitt {n}, Moment {i}"
    only(m, {"type", "t", "focus", "zoom", "hold", "text", "sound", "y"}, where)
    kind = m.get("type")
    if kind not in MOMENTS:
        raise Fehler(f"{where}: type ist {', '.join(MOMENTS)}.")
    t = seconds(m.get("t", 0))
    hold = number(m.get("hold", {"push": 1.6, "fail": 1.8, "win": 1.6}.get(kind, 0.9)), f"{where}: hold", 0.2, 30)
    style = {"zoom": 2, "shake": 0, "flash": 0, **look.get("moment", {})}
    target = {"focus": m["focus"]} if "focus" in m else {"zoom": m.get("zoom", style["zoom"]), "x": .5, "y": .5}
    rest = {"zoom": 1, "x": 0.5, "y": 0.5}
    keys, effects = seg.setdefault("_keys", []), seg.setdefault("effects", [])
    into, out, ease = {"punch": (0.12, 0.25, "fast_start"), "push": (0.7, 0.7, "smooth"),
                       "shock": (0.08, 0.35, "fast_start"), "win": (0.3, 0.4, "smooth"),
                       "fail": (hold, 0.05, "linear")}[kind]
    if kind in ("shock", "win", "fail") and "focus" not in m and "zoom" not in m:
        target["zoom"] = {"shock": 1.35, "win": 1.15, "fail": 1.25}[kind]
    stay = max(0.02, hold if kind != "fail" else 0.02)
    keys += [{"t": t, **rest}, {"t": t + into, **target, "ease": ease}, {"t": t + into + stay},
             {"t": t + into + stay + out, **rest}]
    end = t + into + stay
    if style["shake"] and kind in ("punch", "shock"):
        effects.append({"type": "shake", "from": t, "to": t + 0.4, "strength": style["shake"]})
    if kind == "shock":
        effects.append({"type": "rgb_split", "from": t, "to": t + 0.3, "strength": 0.4})
    if style["flash"] and kind in ("shock", "win"):
        effects.append({"type": "flash", "from": t, "strength": style["flash"]})
    if kind == "fail":
        effects.append({"type": "black_white", "from": t, "to": end})
    if kind == "win":
        effects.append({"type": "glow", "from": t, "to": end, "strength": 0.6})
    sound = m.get("sound", style.get("sounds", False))
    if sound:
        name = {"punch": "whoosh", "push": "whoosh_long", "shock": "boom", "fail": "fail", "win": "success"}[kind]
        name = sound if isinstance(sound, str) else f"sfx:{name}"
        sounds.append({"file": name, "segment": n, "offset": t, "volume_db": -14 if kind in ("punch", "push") else -10})
    if m.get("text"):
        texts.append({"text": m["text"], "segment": n, "offset": t, "duration": end - t, "y": number(m.get("y", 0.22), f"{where}: y", 0, 1)})


def expand(raw):
    look = get_look(raw.pop("look")) if raw.get("look") else {}
    texts = raw.setdefault("texts", [])
    if not isinstance(texts, list):
        raise Fehler("texts ist eine Liste.")
    sounds = raw.setdefault("sounds", [])
    for n, seg in enumerate(raw["segments"], 1):
        if not isinstance(seg, dict) or "moments" not in seg:
            continue
        if not isinstance(seg["moments"], list):
            raise Fehler(f"Abschnitt {n}: moments ist eine Liste.")
        if not seg["moments"]:
            seg.pop("moments")
            continue
        if "camera" in seg:
            raise Fehler(f"Abschnitt {n}: entweder camera oder moments benutzen. Fuer einen festen groesseren Ausschnitt zoom, x und y nehmen, das geht mit moments zusammen.")
        for i, m in enumerate(seg.pop("moments"), 1):
            moment(seg, m, n, i, look, texts, sounds)
        keys = seg.pop("_keys", [])
        # der Anfangspunkt eines Moments entfaellt, wenn er auf dem Ende des vorigen liegt
        clean = [k for a, k in zip([None, *keys], keys) if a is None or k["t"] > a["t"] + 1e-6]
        if len(clean) != len(keys) and any(b["t"] < a["t"] - 1e-6 for a, b in zip(keys, keys[1:])):
            raise Fehler(f"Abschnitt {n}: zwei Momente ueberschneiden sich.")
        seg["camera"] = clean
    if raw.get("outro"):
        o = {"text": raw["outro"]} if isinstance(raw["outro"], str) else raw["outro"]
        only(o, {"text", "duration", "background"}, "outro")
        style = {"background": "#101418", "color": "#FFFFFF", **look.get("outro", {})}
        raw["segments"].append({"background": o.get("background", style["background"]),
                                "duration": o.get("duration", 8), "fade_out": 0.5})
        if o.get("text"):
            texts.append({"text": o["text"], "segment": len(raw["segments"]), "color": style["color"], "size": 0.08})
    raw.pop("outro", None)
    if look:
        raw["caption_style"] = {**look.get("caption_style", {}), **(raw.get("caption_style") or {})}
        for t in texts:
            if isinstance(t, dict) and "shape" not in t:
                for key, value in look.get("text_style", {}).items():
                    t.setdefault(key, value)
        raw["effects"] = [*look.get("effects", []), *(raw.get("effects") or [])]
        if isinstance(raw.get("music"), dict):
            raw["music"].setdefault("volume_db", look.get("music_volume_db", -22))
    return raw


# ------------------------------------------------------------ Fassungen

SIZES = {"long": (16, 9), "short": (9, 16), "square": (1, 1), "portrait": (4, 5)}


def convert(raw, target):
    """Rechnet einen Plan auf ein anderes Format um. Ausschnitte danach ansehen."""
    old = SIZES[raw["format"]]
    new = SIZES[target]
    look_at = []
    narrower = new[0] / new[1] < old[0] / old[1]
    raw["format"] = target
    raw.pop("resolution", None)
    if target == "long":
        raw.pop("hud", None)
    for n, seg in enumerate(raw["segments"], 1):
        if seg.get("layout") == "split" and not narrower:
            seg.pop("layout")
            look_at.append(n)
        if target == "long":
            # Im Querformat ist wieder alles zu sehen, Ausschnitte fuers Hochformat stoeren
            for key in ("follow", "x", "y", "cam", "cam_height", "hud"):
                seg.pop(key, None)
        if seg.get("layout") in ("fit", "crop", "blur", None):
            seg.pop("layout", None)
            if target == "long":
                seg["layout"] = "fit"
        if "source" in seg or "image" in seg:
            look_at.append(n)
        # Zoom-Fahrten im Querformat werden zu bewegten Ausschnitten im schmalen Bild
        keys = seg.get("camera")
        if keys and narrower and seg.get("layout", "crop") == "crop" and "follow" not in seg:
            follow, x, y = [], 0.5, 0.5
            for k in keys:
                if "focus" in k:
                    fx, fy, w, h = k["focus"]
                    x, y = fx + w / 2, fy + h / 2
                else:
                    x, y = k.get("x", x), k.get("y", y)
                follow.append({"t": k.get("t", 0), "x": x, "y": y, "ease": k.get("ease", "smooth")})
            seg["follow"] = follow
            seg.pop("camera")
        for m in seg.get("moments", []):
            if "focus" in m and narrower:
                m.pop("focus")
                look_at.append(n)
    wide = (new[0] / new[1]) / (old[0] / old[1])
    for t in raw.get("texts", []):
        # size zaehlt ab der Bildhoehe; das Verhaeltnis zur Breite soll lesbar bleiben
        if "size" in t:
            t["size"] = round(min(0.2, t["size"] * wide * 1.7), 4) if narrower else round(t["size"] * 1.4, 4)
    for o in raw.get("overlays", []):
        if not o.get("fill"):
            o["width"] = round(min(0.95, o.get("width", 0.3) * (1.8 if narrower else 0.5)), 3)
    style = raw.get("caption_style")
    if isinstance(style, dict):
        for key in ("size", "bottom", "words"):
            style.pop(key, None)
    return raw, sorted(set(look_at))
