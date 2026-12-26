"""Baut FFmpeg-Filter fuer Kamera, Effekte, Ebenen, Texte und Ton-Effekte."""
import math
import re

from basis import Fehler, seconds


def number(value, name, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
        raise Fehler(f"{name} muss eine Zahl von {low} bis {high} sein, ist aber {value!r}.")
    return value


def only(data, allowed, where):
    if not isinstance(data, dict):
        raise Fehler(f"{where}: hier gehört ein Block mit {{...}} hin.")
    unknown = set(data) - set(allowed) - {"note"}
    if unknown:
        raise Fehler(f"{where}: unbekannt: {', '.join(sorted(unknown))}. "
                     f"Möglich: {', '.join(sorted(allowed))}")


def rect(value, where):
    if not isinstance(value, list) or len(value) != 4:
        raise Fehler(f"{where}: ein Bereich ist [x, y, breite, hoehe] mit Werten von 0 bis 1.")
    for part in value:
        number(part, where, 0, 1)
    if min(value[2:]) < 0.01 or value[0] + value[2] > 1.001 or value[1] + value[3] > 1.001:
        raise Fehler(f"{where}: der Bereich liegt nicht ganz im Bild.")
    return value


def color(value, where):
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", str(value)):
        raise Fehler(f"{where}: Farben sehen so aus: #FFD400, nicht {value!r}.")
    return value[1:]


def f(value):
    return f"{value:.5f}".rstrip("0").rstrip(".") or "0"


# ------------------------------------------------------- Bewegung ueber Zeit

def curve(points, now):
    """Formel, die weich von Punkt zu Punkt laeuft. points: [(t, wert, art)]"""
    points = sorted(points, key=lambda p: p[0])
    out = f(points[-1][1])
    for (t0, v0, _), (t1, v1, how) in reversed(list(zip(points, points[1:]))):
        if how == "snap" or t1 <= t0 or v0 == v1:
            piece = f(v0)
        else:
            p = f"(({now}-{f(t0)})/{f(t1 - t0)})"
            if how == "smooth":
                p = f"({p}*{p}*(3-2*{p}))"
            elif how == "fast_start":
                p = f"(1-(1-{p})*(1-{p}))"
            piece = f"({f(v0)}+{f(v1 - v0)}*{p})"
        out = f"if(lt({now},{f(t1)}),{piece},{out})"
    return f"if(lt({now},{f(points[0][0])}),{f(points[0][1])},{out})"


def keyframes(raw, fields, where, focus=False):
    if not isinstance(raw, list) or not raw:
        raise Fehler(f"{where}: braucht eine Liste von Punkten.")
    keys = []
    for i, k in enumerate(raw, 1):
        spot = f"{where}, Punkt {i}"
        only(k, {"t", "ease", *fields, *(["focus"] if focus else [])}, spot)
        key = {"t": seconds(k.get("t", 0)), "ease": k.get("ease", "smooth")}
        if key["ease"] not in ("smooth", "linear", "snap", "fast_start"):
            raise Fehler(f"{spot}: ease ist smooth, linear, snap oder fast_start.")
        if focus and "focus" in k:
            x, y, w, h = rect(k["focus"], spot)
            k = {**k, "zoom": min(8, max(1, 1 / max(w, h))), "x": x + w / 2, "y": y + h / 2}
        for name, (default, low, high) in fields.items():
            before = keys[-1][name] if keys else default
            key[name] = number(k.get(name, before), f"{spot}: {name}", low, high)
        keys.append(key)
    if any(b["t"] <= a["t"] for a, b in zip(keys, keys[1:])):
        raise Fehler(f"{where}: die Zeiten der Punkte müssen ansteigen.")
    return keys


CAMERA = {"zoom": (1, 1, 8), "x": (0.5, 0, 1), "y": (0.5, 0, 1), "rotate": (0, -180, 180)}


def camera_filter(keys, shakes, fps, w, h):
    now = f"(on/{f(float(fps))})"
    get = {n: curve([(k["t"], k[n], k["ease"]) for k in keys], now) for n in CAMERA}
    zoom, x, y = get["zoom"], get["x"], get["y"]
    for s in shakes:
        on = f"between({now},{f(s['from'])},{f(s['to'])})"
        a = 0.012 * s["strength"]
        zoom = f"({zoom})*(1+{f(2.4 * a)}*{on})"
        x = f"({x})+{on}*{f(a)}*(sin({now}*71)+sin({now}*113))/2"
        y = f"({y})+{on}*{f(a)}*(sin({now}*89+1)+sin({now}*127))/2"
    turn = any(k["rotate"] for k in keys)
    base = f"st(0,0.5/({zoom}));"
    cx = f"st(1,clip({x},ld(0),1-ld(0)));"
    cy = f"st(2,clip({y},ld(0),1-ld(0)));"
    ang = f"st(3,({get['rotate']})*PI/180);" if turn else ""
    out = []
    for i, (sx, sy) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
        if turn:
            px = f"{w}*ld(1)+ld(0)*({sx * w}*cos(ld(3))-({sy * h})*sin(ld(3)))"
            py = f"{h}*ld(2)+ld(0)*({sx * w}*sin(ld(3))+({sy * h})*cos(ld(3)))"
        else:
            px, py = f"{w}*(ld(1)+({sx})*ld(0))", f"{h}*(ld(2)+({sy})*ld(0))"
        out += [f"x{i}='{base}{cx}{ang}{px}'", f"y{i}='{base}{cy}{ang}{py}'"]
    return "perspective=" + ":".join(out) + ":interpolation=cubic:sense=source:eval=frame"


# ------------------------------------------------------------------ Effekte
# Name: ({angabe: (standard, min, max)}, Filter)

SIMPLE = {
    "color": ({"brightness": (0, -1, 1), "contrast": (1, 0, 3), "saturation": (1, 0, 3),
               "gamma": (1, 0.1, 5)},
              lambda p: f"eq=brightness={p['brightness']}:contrast={p['contrast']}"
                        f":saturation={p['saturation']}:gamma={p['gamma']}"),
    "temperature": ({"kelvin": (5500, 2000, 12000)},
                    lambda p: f"colortemperature=temperature={p['kelvin']}"),
    "black_white": ({}, lambda p: "hue=s=0"),
    "sepia": ({}, lambda p: "colorchannelmixer=.393:.769:.189:0:.349:.686:.168:0:.272:.534:.131"),
    "invert": ({}, lambda p: "negate"),
    "vignette": ({"strength": (0.5, 0, 1)}, lambda p: f"vignette=angle={f(p['strength'] * 1.2)}"),
    "grain": ({"strength": (0.3, 0, 1)}, lambda p: f"noise=alls={round(p['strength'] * 40)}:allf=t"),
    "sharpen": ({"strength": (0.5, 0, 1)}, lambda p: f"unsharp=5:5:{f(p['strength'] * 2)}"),
    "denoise": ({"strength": (0.4, 0, 1)}, lambda p: f"hqdn3d={f(p['strength'] * 10)}"),
    "blur": ({"strength": (0.5, 0, 1)}, lambda p: f"gblur=sigma={f(p['strength'] * p['H'] * 0.03)}"),
    "pixelate": ({"strength": (0.5, 0, 1)},
                 lambda p: "pixelize=w={0}:h={0}".format(max(2, round(p["strength"] * p["H"] * 0.05)))),
    "rgb_split": ({"strength": (0.4, 0, 1)},
                  lambda p: "rgbashift=rh={0}:bh=-{0}".format(max(1, round(p["strength"] * p["W"] * 0.015)))),
    "mirror": ({}, lambda p: "hflip"),
    "upside_down": ({}, lambda p: "vflip,hflip"),
    "fisheye": ({"strength": (0.5, -1, 1)},
                lambda p: f"lenscorrection=k1={f(p['strength'] * 0.4)}:k2={f(p['strength'] * 0.1)}:i=bilinear"),
    "cinema_bars": ({"size": (0.11, 0, 0.4)},
                    lambda p: f"drawbox=x=0:y=0:w=iw:h=ih*{p['size']}:c=black:t=fill,"
                              f"drawbox=x=0:y=ih-ih*{p['size']}:w=iw:h=ih*{p['size']}:c=black:t=fill"),
    "posterize": ({"levels": (6, 3, 16)}, lambda p: "lutyuv=y=floor(val/{0})*{0}+{1}".format(round(256 / p["levels"]), round(64 / p["levels"]))),
    "scanlines": ({"strength": (0.4, 0, 1)}, lambda p: "drawgrid=w=iw+4:h={0}:t={1}:c=black@{2}".format(
        max(3, round(p["H"] / 180)), max(1, round(p["H"] / 540)), f(p["strength"]))),
    "rainbow": ({"speed": (0.4, 0.05, 1.5)}, lambda p: f"hue=h=t*{f(p['speed'] * 360)}:s=1.4"),
    "trails": ({"strength": (0.6, 0, 1)}, lambda p: f"lagfun=decay={f(0.8 + p['strength'] * 0.18)}"),
    "heat": ({}, lambda p: "hue=s=0,pseudocolor=preset=turbo"),
}
SPECIAL = {"ghost": {"strength": (0.6, 0, 1)}, "flash": {"strength": (0.8, 0, 1)}, "glitch": {"strength": (0.5, 0, 1)},
           "vhs": {"strength": (0.5, 0, 1)}, "glow": {"strength": (0.5, 0, 1)},
           "shake": {"strength": (0.5, 0, 1)}, "lut": {}, "hide": {"strength": (0.6, 0, 1)},
           "spotlight": {"strength": (0.6, 0, 1)}, "duotone": {"strength": (1, 0, 1)}, "comic": {"strength": (0.6, 0, 1)},
           "neon_edges": {"strength": (0.8, 0, 1)}, "mirror_halves": {}, "mirror_four": {}, "split_screen": {"count": (2, 2, 4)},
           "color_splash": {"similarity": (0.35, 0.05, 0.9)}, "frame": {"size": (0.03, 0.002, 0.2)}, "pulse": {"strength": (0.35, 0, 1), "bpm": (120, 30, 170)},
           "film": {"strength": (0.6, 0, 1)}, "sketch": {}, "emboss": {}, "oil": {"strength": (0.5, 0, 1)}, "handheld": {}, "night_vision": {}, "blueprint": {},
           "swap_colors": {}, "strobe": {"strength": (0.7, 0, 1)}, "light_leak": {"strength": (0.6, 0, 1)}, "disco": {"strength": (0.6, 0, 1)},
           "wobble": {"strength": (0.4, 0, 1)}, "zoom_echo": {"strength": (0.5, 0, 1)}, "pop_art": {}, "drift_colors": {"strength": (0.5, 0, 1)},
           "dream": {"strength": (0.6, 0, 1)}, "tilt_shift": {"strength": (0.6, 0, 1)}}
EXTRA = {"lut": {"file"}, "hide": {"area", "mode", "path"}, "spotlight": {"area"}, "duotone": {"dark", "light"}, "neon_edges": {"color"},
         "color_splash": {"color"}, "frame": {"color"}}
COLORS = {"dark": "#2A0B5E", "light": "#2BE3D2", "color": "#2BE3D2"}


def check_effects(raw, length, where):
    if not isinstance(raw, list):
        raise Fehler(f"{where}: effects ist eine Liste.")
    out = []
    for i, e in enumerate(raw, 1):
        spot = f"{where}, Effekt {i}"
        kind = e.get("type") if isinstance(e, dict) else None
        if kind not in SIMPLE and kind not in SPECIAL:
            raise Fehler(f"{spot}: type {kind!r} gibt es nicht. Möglich: "
                         + ", ".join(sorted({*SIMPLE, *SPECIAL})))
        fields = SIMPLE[kind][0] if kind in SIMPLE else SPECIAL[kind]
        only(e, {"type", "from", "to", *fields, *EXTRA.get(kind, ())}, spot)
        p = {n: number(e.get(n, d), f"{spot}: {n}", lo, hi) for n, (d, lo, hi) in fields.items()}
        start = seconds(e.get("from", 0))
        end = seconds(e["to"]) if "to" in e else (min(length, start + 0.35) if kind == "flash" else length)
        if start >= length or end <= start:
            raise Fehler(f"{spot}: from/to passt nicht, der Abschnitt ist {length:.2f} s lang.")
        p.update({"type": kind, "from": start, "to": end, "always": start <= 0 and end >= length})
        if kind in ("hide", "spotlight"):
            p["area"] = rect(e.get("area"), spot)
        if kind == "hide":
            p["mode"] = e.get("mode", "blur")
            if p["mode"] not in ("blur", "pixelate", "black"):
                raise Fehler(f"{spot}: mode ist blur, pixelate oder black.")
            p["path"] = (keyframes(e["path"], {"x": (p["area"][0], 0, 1), "y": (p["area"][1], 0, 1)}, spot)
                         if "path" in e else None)
        if kind == "lut":
            p["file"] = e.get("file")
            if not p["file"]:
                raise Fehler(f"{spot}: lut braucht file (.cube).")
        for name in EXTRA.get(kind, set()) & set(COLORS):
            p[name] = e.get(name, {"color_splash": "#E02020", "frame": "#FFFFFF"}.get(kind, COLORS[name]))
            color(p[name], spot)
        out.append(p)
    return out


def rgb(text):
    return [int(text[k:k + 2], 16) / 255 for k in (1, 3, 5)]


def over(t, on, make, final=""):
    """Bild verdoppeln, eine Fassung umbauen und deckend auflegen, damit from und to gelten."""
    return f"split[{t}a][{t}b];[{t}b]{make}[{t}z];[{t}a][{t}z]overlay=0:0{on}{final}"


def effect_chain(effects, w, h, tag, lut_name=None):
    """Kette von Filtern. shake steckt in der Kamera und fehlt hier."""
    chain = []
    for n, e in enumerate(effects):
        p = {**e, "W": w, "H": h}
        kind, t = e["type"], f"{tag}{n}"
        when = f"between(t,{f(e['from'])},{f(e['to'])})"
        on = "" if e["always"] else f":enable='{when}'"
        if kind in SIMPLE:
            text = SIMPLE[kind][1](p)
            parts = []
            for one in text.split(","):
                parts.append(one + (on if "=" in one else on.replace(":", "=", 1)))
            chain.append(",".join(parts))
        elif kind == "flash":
            long = f(e["to"] - e["from"])
            chain.append(f"eq=brightness='if({when},{e['strength']}*(1-(t-{f(e['from'])})/{long}),0)':eval=frame")
        elif kind == "glitch":
            k = max(2, round(e["strength"] * w * 0.02))
            burst = f"{when}*lt(mod(t-{f(e['from'])},0.27),0.13)"
            chain.append(f"rgbashift=rh={k}:bh=-{k}:gv={k // 2}:enable='{burst}',"
                         f"noise=alls={round(20 + 50 * e['strength'])}:allf=t:enable='{burst}'")
        elif kind == "vhs":
            k = max(1, round(e["strength"] * w * 0.006))
            chain.append(f"rgbashift=rh={k}:bh=-{k}{on},eq=saturation=0.75:contrast=0.95{on},"
                         f"noise=alls={round(10 + 25 * e['strength'])}:allf=t{on}")
        elif kind == "glow":
            # In RGB rechnen (sonst kippt alles ins Pinke) und nur helle Stellen leuchten lassen
            chain.append(f"format=gbrp,split[{t}a][{t}b];[{t}b]scale={w // 8 * 2}:{h // 8 * 2},curves=all='0/0 0.4/0.05 0.75/0.6 1/1',"
                         f"gblur=sigma={f(h * 0.006)},scale={w}:{h}[{t}c];[{t}a][{t}c]"
                         f"blend=all_mode=screen:all_opacity={f(min(1, e['strength'] * 1.1))}{on},format=yuv420p")
        elif kind == "lut":
            chain.append(f"lut3d={lut_name(e['file'])}{on}")
        elif kind == "hide":
            x, y, rw, rh = e["area"]
            pw, ph = max(16, round(rw * w) // 2 * 2), max(16, round(rh * h) // 2 * 2)
            look = {"blur": f"gblur=sigma={f(6 + e['strength'] * h * 0.04)}",
                    "pixelate": "pixelize=w={0}:h={0}".format(max(4, round(min(pw, ph) / 8))),
                    "black": "drawbox=c=black:t=fill"}[e["mode"]]
            if e["path"]:
                px = curve([(k["t"], k["x"] * w, k["ease"]) for k in e["path"]], "t")
                py = curve([(k["t"], k["y"] * h, k["ease"]) for k in e["path"]], "t")
            else:
                px, py = f(x * w), f(y * h)
            limx, limy = f"clip({px},0,{w - pw})", f"clip({py},0,{h - ph})"
            chain.append(f"split[{t}a][{t}b];[{t}b]crop={pw}:{ph}:'{limx}':'{limy}',{look}[{t}c];"
                         f"[{t}a][{t}c]overlay=x='trunc(({limx})/2)*2':y='trunc(({limy})/2)*2'{on}")
        elif kind == "spotlight":
            x, y, rw, rh = e["area"]
            box = f"{round(rw * w) // 2 * 2}:{round(rh * h) // 2 * 2}:{round(x * w) // 2 * 2}:{round(y * h) // 2 * 2}"
            px, py = box.split(":")[2:]
            chain.append(f"split[{t}a][{t}b];[{t}a]eq=brightness=-{f(e['strength'] * 0.5)}:saturation=0.6{on}[{t}d];"
                         f"[{t}b]crop={box}[{t}c];[{t}d][{t}c]overlay={px}:{py}")
        elif kind == "ghost":
            k = 2 + round(e["strength"] * 8)
            chain.append(over(t, on, f"tmix=frames={k}:weights='{' '.join(['1'] * k)}'"))
        elif kind == "duotone":
            a, b = rgb(e["dark"]), rgb(e["light"])
            lines = ":".join(f"{c}='0/{f(a[i])} 1/{f(b[i])}'" for i, c in enumerate("rgb"))
            make = f"hue=s=0,format=gbrp,curves={lines},format=yuva420p,colorchannelmixer=aa={f(e['strength'])}"
            chain.append(over(t, on, make) + ",format=yuv420p")
        elif kind == "comic":
            low = 0.16 - 0.1 * e["strength"]
            chain.append(over(t, on, f"bilateral=sigmaS=4:sigmaR=0.14,lutyuv=y=floor(val/28)*28+14,eq=saturation=1.6[{t}k];[{t}k]split[{t}m][{t}n];"
                                     f"[{t}n]edgedetect=low={f(low)}:high={f(low * 2.4)}:mode=wires,format=gray,negate,format=yuv420p[{t}o];"
                                     f"[{t}m][{t}o]blend=c0_mode=multiply:c1_mode=normal:c1_opacity=1:c2_mode=normal:c2_opacity=1:c0_opacity=1"))
        elif kind == "neon_edges":
            r, g, b = rgb(e["color"])
            chain.append(over(t, on, f"split[{t}m][{t}n];[{t}m]eq=brightness=-{f(0.05 + 0.2 * e['strength'])}:contrast=0.8:saturation=0.9,format=gbrp[{t}o];"
                                     f"[{t}n]edgedetect=low=0.06:high=0.16:mode=wires,format=gbrp,colorchannelmixer={f(r)}:0:0:0:0:{f(g)}:0:0:0:0:{f(b)},"
                                     f"split[{t}p][{t}q];[{t}q]gblur=sigma={f(h * 0.008)},eq=contrast=1.6:brightness=0.12,format=gbrp[{t}r];[{t}p][{t}r]blend=all_mode=screen[{t}s];"
                                     f"[{t}o][{t}s]blend=all_mode=screen,format=yuv420p"))
        elif kind == "mirror_halves":
            chain.append(over(t, on, f"crop=iw/2:ih:0:0,split[{t}m][{t}n];[{t}n]hflip[{t}o];[{t}m][{t}o]hstack"))
        elif kind == "mirror_four":
            chain.append(over(t, on, f"scale=iw/2:ih/2,split[{t}m][{t}n];[{t}n]hflip[{t}o];[{t}m][{t}o]hstack,split[{t}p][{t}q];[{t}q]vflip[{t}r];[{t}p][{t}r]vstack"))
        elif kind == "split_screen":
            k = round(e["count"])
            row = "".join(f"[{t}r{i}]" for i in range(k))
            col = "".join(f"[{t}c{i}]" for i in range(k))
            chain.append(over(t, on, f"scale={w // k // 2 * 2}:{h // k // 2 * 2},split={k}{row};{row}hstack={k},split={k}{col};{col}vstack={k},scale={w}:{h}"))
        elif kind == "color_splash":
            chain.append(f"format=gbrp,colorhold=color=0x{e['color'][1:]}:similarity={f(e['similarity'])}:blend=0.08{on},format=yuv420p")
        elif kind == "frame":
            chain.append(f"drawbox=x=0:y=0:w=iw:h=ih:t={max(2, round(e['size'] * h))}:c=0x{e['color'][1:]}{on}")
        elif kind == "pulse":
            # sanft an- und abschwellen, nie hart blitzen
            chain.append(f"eq=brightness='if({when},{f(e['strength'] * 0.35)}*pow(0.5+0.5*cos(2*PI*(t-{f(e['from'])})*{f(e['bpm'] / 60)}),4),0)':eval=frame")
        elif kind == "film":
            s = e["strength"]
            chain.append(f"colorchannelmixer=.45:.65:.15:0:.38:.6:.13:0:.3:.48:.11{on},noise=alls={round(12 + 26 * s)}:allf=t{on},vignette=angle={f(0.4 + 0.5 * s)}{on},"
                         f"eq=brightness='if({when},{f(0.05 * s)}*sin(t*41)*sin(t*17),0)':contrast=1.08:eval=frame,"
                         f"drawbox=x='iw*(0.2+0.6*abs(sin(floor(t*7)*12.9)))':y=0:w=2:h=ih:c=white@{f(0.35 * s)}:t=fill:enable='{when}*lt(mod(t,0.9),0.35)'")
        elif kind == "dream":
            chain.append(over(t, on, f"split[{t}m][{t}n];[{t}n]gblur=sigma={f(h * 0.02 * (0.4 + e['strength']))},eq=brightness=0.06:saturation=1.25,format=gbrp[{t}o];"
                                     f"[{t}m]format=gbrp[{t}p];[{t}p][{t}o]blend=all_mode=screen:all_opacity={f(0.3 + 0.45 * e['strength'])},format=yuv420p"))
        elif kind == "sketch":
            chain.append(over(t, on, "edgedetect=low=0.04:high=0.12:mode=wires,format=gray,negate,eq=brightness=-0.03,format=yuv420p"))
        elif kind == "emboss":
            chain.append(over(t, on, "format=gray,convolution='-2 -1 0 -1 1 1 0 1 2':0rdiv=1:0bias=40,format=yuv420p"))
        elif kind == "oil":
            k = 1 + round(e["strength"] * h / 270)
            chain.append(over(t, on, f"scale={w // 4 * 2}:{h // 4 * 2},median=radius={k},eq=saturation=1.35:contrast=1.08,unsharp=5:5:1.2,scale={w}:{h}"))
        elif kind == "handheld":  # alte Handkonsole: grobe Punkte, vier Gruentoene
            small = f"scale={max(2, round(160 * w / h / 1.6) // 2 * 2)}:144:flags=area" if w >= h else f"scale=144:{round(144 * h / w) // 2 * 2}:flags=area"
            green = "format=gray,eq=contrast=1.25,lutyuv=y='floor(val/64)*85',format=gbrp,curves=r='0/0.06 0.33/0.19 0.67/0.55 1/0.61':g='0/0.22 0.33/0.38 0.67/0.67 1/0.74':b='0/0.06 0.33/0.19 0.67/0.06 1/0.06'"
            chain.append(over(t, on, f"{small},{green},scale={w}:{h}:flags=neighbor,format=yuv420p"))
        elif kind == "night_vision":
            chain.append(over(t, on, "hue=s=0,eq=gamma=1.7:contrast=1.2,format=gbrp,curves=r='0/0 1/0.35':g='0/0.05 1/1':b='0/0 1/0.35',format=yuv420p,noise=alls=26:allf=t,vignette=angle=0.8"))
        elif kind == "blueprint":
            chain.append(over(t, on, "edgedetect=low=0.05:high=0.13:mode=wires,format=gray,format=gbrp,curves=r='0/0.05 1/0.95':g='0/0.2 1/1':b='0/0.5 1/1',"
                                     f"drawgrid=w={h // 12}:h={h // 12}:t=1:c=white@0.14,format=yuv420p"))
        elif kind == "swap_colors":
            chain.append(over(t, on, "colorchannelmixer=0:1:0:0:0:0:1:0:1:0:0,format=yuv420p"))
        elif kind == "strobe":  # hoechstens 2,5 Wechsel je Sekunde, schneller ist fuer manche Menschen gefaehrlich
            chain.append(f"eq=brightness='if({when}*lt(mod(t-{f(e['from'])},0.4),0.2),-{f(e['strength'] * 0.55)},0)':eval=frame")
        elif kind in ("light_leak", "disco"):
            cols = "c0=black:c1=0xFF6A1F:c2=black:c3=0xFFB347" if kind == "light_leak" else "c0=0xFF2D95:c1=0x2B5BFF:c2=0x19E3C2:c3=0x9B30FF"
            x0, x1 = (0, w // 8) if kind == "light_leak" else (0, w // 16)
            pace = 0.012 if kind == "light_leak" else 0.03
            chain.append(f"format=gbrp,split[{t}a][{t}b];gradients=s={w // 8}x{h // 8}:{cols}:nb_colors=4:x0={x0}:y0=0:x1={x1}:y1={h // 8}:speed={pace}:seed=7:rate=30,"
                         f"gblur=sigma=6,scale={w}:{h},format=gbrp[{t}g];[{t}b][{t}g]blend=all_mode={'screen' if kind == 'light_leak' else 'overlay'}:"
                         f"all_opacity={f(e['strength'])}:shortest=1[{t}z];[{t}a][{t}z]overlay=0:0:format=gbrp{on},format=yuv420p")
        elif kind == "wobble":
            a = 0.01 + 0.045 * e["strength"]
            z = 1 + 1.9 * a * max(w / h, h / w)
            chain.append(over(t, on, f"rotate=a='{f(a)}*sin(t*2.1)':bilinear=1,scale={round(w * z) // 2 * 2}:{round(h * z) // 2 * 2},crop={w}:{h}"))
        elif kind == "zoom_echo":
            big = [f"[{t}{x}]scale={round(w * z) // 2 * 2}:{round(h * z) // 2 * 2},crop={w}:{h},format=yuva420p,colorchannelmixer=aa={f(o * e['strength'])}[{t}{x}{x}]"
                   for x, z, o in (("n", 1.09, 0.8), ("o", 1.2, 0.55))]
            chain.append(over(t, on, f"split=3[{t}m][{t}n][{t}o];{big[0]};{big[1]};[{t}m][{t}nn]overlay=0:0[{t}p];[{t}p][{t}oo]overlay=0:0"))
        elif kind == "pop_art":
            cell = f"{w // 4 * 2}:{h // 4 * 2}"
            tiles = ";".join(f"[{t}{x}]hue=h={turn}:s=2,eq=contrast=1.3[{t}{x}{x}]" for x, turn in zip("mnop", (0, 80, 170, 260)))
            chain.append(over(t, on, f"scale={cell},lutyuv=y=floor(val/50)*50+22,split=4[{t}m][{t}n][{t}o][{t}p];{tiles};[{t}mm][{t}nn]hstack[{t}q];[{t}oo][{t}pp]hstack[{t}r];"
                                     f"[{t}q][{t}r]vstack,scale={w}:{h}"))
        elif kind == "drift_colors":
            k = max(2, round(e["strength"] * w * 0.012))
            chain.append(over(t, on, f"split[{t}m][{t}n];[{t}m]format=gbrp,lutrgb=g=0:b=0,pad={w + 2 * k}:{h}:{k}:0[{t}o];[{t}o]crop={w}:{h}:x='{k}+{k}*sin(t*3)':y=0[{t}p];"
                                     f"[{t}n]format=gbrp,lutrgb=r=0[{t}q];[{t}q][{t}p]blend=all_mode=addition,format=yuv420p"))
        elif kind == "tilt_shift":
            band = f"{w}:{h // 3 // 2 * 2}:0:{h // 3 // 2 * 2}"
            chain.append(over(t, on, f"split[{t}m][{t}n];[{t}m]gblur=sigma={f(h * 0.012 * (0.4 + e['strength']))},eq=saturation=1.35[{t}o];"
                                     f"[{t}n]eq=saturation=1.35,crop={band},format=yuva420p,geq=lum='lum(X,Y)':cb='cb(X,Y)':cr='cr(X,Y)':"
                                     f"a='255*clip(min(Y,H-Y)/(H*0.3),0,1)'[{t}p];[{t}o][{t}p]overlay=0:{h // 3 // 2 * 2}"))
    return ",".join(chain)


# --------------------------------------------------------------- Ton-Effekte

def tone(p, factor):
    return f"rubberband=pitch={f(factor)}"


SOUND_FX = {
    "denoise": ({"strength": (0.5, 0, 1)}, lambda p: f"afftdn=nr={f(5 + p['strength'] * 30)}:nf=-35"),
    "pitch": ({"factor": (1.2, 0.4, 2.5)}, lambda p: tone(p, p["factor"])),
    "deep_voice": ({}, lambda p: tone(p, 0.75)),
    "high_voice": ({}, lambda p: tone(p, 1.45)),
    "robot": ({}, lambda p: "aecho=0.8:0.9:8|14:0.6|0.4,aphaser=type=t:speed=2:decay=0.6"),
    "echo": ({"strength": (0.4, 0, 0.9)}, lambda p: f"aecho=0.8:0.9:280|560:{p['strength']}|{f(p['strength'] / 2)}"),
    "reverb": ({"strength": (0.4, 0, 0.9)},
               lambda p: "aecho=0.8:0.85:37|61|97|149:" + "|".join(f(p["strength"] * k) for k in (.8, .6, .45, .3))),
    "telephone": ({}, lambda p: "highpass=f=400,lowpass=f=3200,acompressor=threshold=0.1:ratio=6"),
    "muffled": ({"hertz": (700, 100, 8000)}, lambda p: f"lowpass=f={p['hertz']}"),
    "low_cut": ({"hertz": (90, 20, 1000)}, lambda p: f"highpass=f={p['hertz']}"),
    "bass": ({"db": (6, -20, 20)}, lambda p: f"bass=g={p['db']}"),
    "treble": ({"db": (4, -20, 20)}, lambda p: f"treble=g={p['db']}"),
    "compress": ({"ratio": (4, 1, 20)}, lambda p: f"acompressor=threshold=0.08:ratio={p['ratio']}:attack=10:release=200:makeup=2"),
    "soften_s": ({}, lambda p: "deesser=i=0.5"),
}


def sound_chain(raw, where):
    if not isinstance(raw, list):
        raise Fehler(f"{where}: audio_effects ist eine Liste.")
    out = []
    for i, e in enumerate(raw, 1):
        spot = f"{where}, Ton-Effekt {i}"
        kind = e.get("type") if isinstance(e, dict) else None
        if kind not in SOUND_FX:
            raise Fehler(f"{spot}: type {kind!r} gibt es nicht. Möglich: {', '.join(sorted(SOUND_FX))}")
        fields, make = SOUND_FX[kind]
        only(e, {"type", *fields}, spot)
        out.append(make({n: number(e.get(n, d), f"{spot}: {n}", lo, hi) for n, (d, lo, hi) in fields.items()}))
    return ",".join(out)


# --------------------------------------------------------------------- Texte

def ass_color(value, where="Farbe"):
    c = color(value, where).upper()
    return f"&H00{c[4:6]}{c[2:4]}{c[0:2]}"


def ass_time(t):
    cs = max(0, round(t * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def ass_text(text):
    text = str(text).replace("\\", "/").replace("{", "(").replace("}", ")")
    return re.sub(r"\s*\n\s*", r"\\N", text.strip())


def ass_head(w, h, styles):
    style = "Style: {n},{font},{size},{c},{c},{o},&H80000000,-1,0,0,0,100,100,0,0,{b},{line},{sh},{al},{m},{m},{v},1"
    return ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {w}", f"PlayResY: {h}", "WrapStyle: 0",
            "ScaledBorderAndShadow: yes", "", "[V4+ Styles]",
            "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,"
            "Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,"
            "MarginL,MarginR,MarginV,Encoding", *[style.format(**s) for s in styles], "", "[Events]",
            "Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text"]


def event(s, e, name, content, layer=0):
    return f"Dialogue: {layer},{ass_time(s)},{ass_time(e)},{name},,0,0,0,,{content}"


TEXT_KEYS = {"text", "at", "segment", "offset", "end", "duration", "x", "y", "size", "color", "outline",
             "outline_width", "box", "font", "animation", "rotate", "count", "shape", "w", "h", "filled",
             "line", "layer", "glow"}
ANIMATIONS = ("none", "fade", "pop", "slide_left", "slide_right", "slide_up", "slide_down", "typewriter",
              "stamp", "blur_in", "wipe")
SHAPES = ("rect", "circle", "arrow")


def shape_path(kind, w, h):
    if kind == "rect":
        return f"m 0 0 l {w} 0 l {w} {h} l 0 {h}"
    if kind == "circle":
        k = 0.2239
        x1, x2, y1, y2 = round(w * k), round(w * (1 - k)), round(h * k), round(h * (1 - k))
        mx, my = w // 2, h // 2
        return (f"m {mx} 0 b {x2} 0 {w} {y1} {w} {my} b {w} {y2} {x2} {h} {mx} {h} "
                f"b {x1} {h} 0 {y2} 0 {my} b 0 {y1} {x1} 0 {mx} 0")
    a, b, tip = round(h * 0.3), round(h * 0.7), round(w * 0.6)
    return f"m 0 {a} l {tip} {a} l {tip} 0 l {w} {h // 2} l {tip} {h} l {tip} {b} l 0 {b}"


def check_text(t, where):
    only(t, TEXT_KEYS, where)
    if ("text" in t or "count" in t) == ("shape" in t):
        raise Fehler(f"{where}: entweder text/count oder shape angeben.")
    if t.get("shape", "rect") not in SHAPES:
        raise Fehler(f"{where}: shape ist {', '.join(SHAPES)}.")
    if t.get("animation", "fade") not in ANIMATIONS:
        raise Fehler(f"{where}: animation ist {', '.join(ANIMATIONS)}.")
    if "," in str(t.get("font", "")) or re.search(r"[\\{}]", str(t.get("font", ""))):
        raise Fehler(f"{where}: ungueltiger Schriftname.")
    for name, low, high in (("x", -1, 2), ("y", -1, 2), ("size", 0.01, 0.5), ("rotate", -360, 360),
                            ("outline_width", 0, 0.05), ("w", 0.005, 1), ("h", 0.005, 1),
                            ("line", 0.001, 0.05), ("layer", 0, 50), ("glow", 0, 1)):
        if name in t:
            number(t[name], f"{where}: {name}", low, high)
    if "count" in t:
        c = t["count"]
        if not isinstance(c, list) or len(c) != 2 or not all(isinstance(v, int) for v in c) or c[0] == c[1]:
            raise Fehler(f"{where}: count ist [von, bis] mit ganzen Zahlen.")
        if "#" not in str(t.get("text", "#")):
            raise Fehler(f"{where}: im text steht # an der Stelle der Zahl.")


def text_events(t, w, h, where):
    """t enthaelt at und end als Sekunden."""
    s, e = t["at"], t["end"]
    how = t.get("animation", "fade" if "count" not in t else "none")
    x, y = round(t.get("x", 0.5) * w), round(t.get("y", 0.5) * h)
    main = ass_color(t.get("color", "#FFFFFF"), where)
    layer = int(t.get("layer", 1)) + 1
    tags = "\\an5"
    if "shape" in t:
        sw, sh = max(4, round(t.get("w", 0.15) * w)), max(4, round(t.get("h", 0.15) * h))
        line = max(1, round(t.get("line", 0.006) * h))
        if t.get("filled", t["shape"] == "arrow"):
            tags += f"\\1c{main}&\\bord{max(1, line // 2)}\\3c{ass_color(t.get('outline', '#000000'), where)}&\\shad0"
        else:
            tags += f"\\1a&HFF&\\bord{line}\\3c{main}&\\shad0"
        tags += "\\p1"
        content, style = shape_path(t["shape"], sw, sh), "Text"
    else:
        size = round(t.get("size", 0.07) * h)
        content = ass_text(t.get("text", "#"))
        style = "Box" if t.get("box") else "Text"
        edge = t.get("box") or t.get("outline", "#000000")
        width = round(t.get("outline_width", 0.012 if t.get("box") else 0.005) * h)
        tags += f"\\fs{size}\\1c{main}&\\3c{ass_color(edge, where)}&\\bord{width}"
        if t.get("font"):
            tags += f"\\fn{t['font']}"
    boxed = "shape" not in t and bool(t.get("box"))
    if boxed and max(len(x) for x in str(t.get("text", "#")).split("\n")) * size * 0.6 < w * 0.9:
        tags += "\\q2"  # sonst bricht die Zeile um, waehrend sie gross hereinkommt

    def grow(percent):
        # libass verzieht Kaesten beim Skalieren, ueber die Schriftgroesse nicht
        return f"\\fs{f(size * percent / 100)}" if boxed else f"\\fscx{percent}\\fscy{percent}"

    if t.get("glow") and not boxed:
        tags += f"\\blur{f(t['glow'] * h * 0.008)}"
    if t.get("rotate"):
        tags += f"\\frz{f(-t['rotate'])}"
    ms = max(1, int(min(280, (e - s) * 1000 / 3)))
    if t.get("keys"):
        # haengt an einer Spur: ein gerades Stueck je Punktpaar
        keys = [k for k in t["keys"] if k["t"] < e - s] or t["keys"][:1]
        parts = [(0.0, keys[0], keys[0])] if keys[0]["t"] > 0.02 else []
        parts += [(a["t"], a, b) for a, b in zip(keys, t["keys"][1:])] or [(0.0, keys[0], keys[0])]
        out = []
        for n, (begin, a, b) in enumerate(parts):
            stop = min(e - s, parts[n + 1][0] if n + 1 < len(parts) else e - s)
            if stop - begin < 0.005:
                continue
            soft = "" if how == "none" else f"\\fad({ms if not n else 0},{ms if n + 1 == len(parts) else 0})"
            go = (f"\\move({round(a['x'] * w)},{round(a['y'] * h)},{round(b['x'] * w)},{round(b['y'] * h)},0,"
                  f"{max(1, round((b['t'] - a['t']) * 1000)) if b is not a else 1})")
            out.append(event(s + begin, s + stop, style, f"{{{tags}{go}{soft}}}{content}", layer))
        return out
    if how.startswith("slide"):
        dx, dy = {"slide_left": (1, 0), "slide_right": (-1, 0), "slide_up": (0, 1), "slide_down": (0, -1)}[how]
        tags += f"\\move({x + round(dx * w * 0.35)},{y + round(dy * h * 0.35)},{x},{y},0,{ms})\\fad({ms},{ms // 2})"
    else:
        tags += f"\\pos({x},{y})"
    if how == "fade":
        tags += f"\\fad({ms},{ms})"
    elif how == "pop":
        a, b = ms // 2, ms * 3 // 4
        tags += (f"{grow(30)}\\t(0,{a},{grow(115)})\\t({a},{b},{grow(100)})"
                 f"\\fad(40,{ms // 2})")
    elif how == "stamp":
        a = min(160, ms)
        tags += (f"{grow(260)}\\t(0,{a},1.6,{grow(96)})\\t({a},{a + 70},{grow(100)})"
                 f"\\fad(60,{ms // 2})")
    elif how == "blur_in":
        end = f(0 if boxed else t.get("glow", 0) * h * 0.008)
        tags += f"\\blur{f(h * 0.03)}\\t(0,{ms},\\blur{end})\\fad({ms},{ms // 2})"
    elif how == "wipe":
        tags += f"\\clip(0,0,{max(0, x - w // 2)},{h})\\t(0,{ms + 120},0.6,\\clip(0,0,{min(2 * w, x + w // 2)},{h}))\\fad(0,{ms // 2})"
    if "count" in t:
        a, b = t["count"]
        n = abs(b - a) + 1
        steps = min(n, max(2, int((e - s) * 15)))
        out = []
        for i in range(steps):
            value = round(a + (b - a) * i / (steps - 1))
            out.append(event(s + (e - s) * i / steps, s + (e - s) * (i + 1) / steps, style,
                             f"{{{tags}}}{content.replace('#', str(value))}", layer))
        return out
    if how == "typewriter" and "shape" not in t:
        chars = re.findall(r"\\N|.", content)
        step = min(0.05, (e - s) * 0.6 / max(1, len(chars)))
        out = []
        for i in range(1, len(chars) + 1):
            stop = e if i == len(chars) else s + step * i
            out.append(event(s + step * (i - 1), stop, style,
                             f"{{{tags}}}{''.join(chars[:i])}{{\\alpha&HFF&}}{''.join(chars[i:])}", layer))
        return out
    return [event(s, e, style, f"{{{tags}}}{content}", layer)]


def text_styles(h, font):
    common = {"font": font, "size": round(h * 0.07), "c": "&H00FFFFFF", "o": "&H00000000", "al": 5, "m": 0, "v": 0}
    return [{**common, "n": "Text", "b": 1, "line": max(1, round(h * 0.005)), "sh": 1},
            {**common, "n": "Box", "b": 3, "line": round(h * 0.012), "sh": 0}]


# -------------------------------------------------------------------- Ebenen

OVERLAY_KEYS = {"file", "at", "segment", "offset", "end", "duration", "start", "x", "y", "width", "fill",
                "crop", "shape", "border", "border_color", "opacity", "rotate", "remove_color", "similarity",
                "smooth_edge", "blend", "path", "enter", "leave", "volume_db", "loop", "above_text"}
MOVES = ("none", "fade", "slide_left", "slide_right", "slide_up", "slide_down")


def check_overlay(o, where):
    only(o, OVERLAY_KEYS, where)
    if "file" not in o:
        raise Fehler(f"{where}: file fehlt.")
    for name, low, high in (("x", -1, 2), ("y", -1, 2), ("width", 0.01, 3), ("opacity", 0, 1),
                            ("rotate", -360, 360), ("similarity", 0.01, 1), ("smooth_edge", 0, 1),
                            ("volume_db", -60, 20), ("border", 0, 0.05)):
        if name in o:
            number(o[name], f"{where}: {name}", low, high)
    if o.get("shape", "rect") not in ("rect", "circle", "rounded"):
        raise Fehler(f"{where}: shape ist rect, circle oder rounded.")
    if o.get("blend", "normal") not in ("normal", "screen", "add", "multiply"):
        raise Fehler(f"{where}: blend ist normal, screen, add oder multiply.")
    if o.get("blend", "normal") != "normal" and not o.get("fill"):
        raise Fehler(f"{where}: blend geht nur zusammen mit fill.")
    for name in ("enter", "leave"):
        if o.get(name, "none") not in MOVES:
            raise Fehler(f"{where}: {name} ist {', '.join(MOVES)}.")
    if "crop" in o:
        rect(o["crop"], where)
    if "remove_color" in o:
        color(o["remove_color"], where)
    if "path" in o:
        o["path"] = keyframes(o["path"], {"x": (o.get("x", 0.5), -1, 2), "y": (o.get("y", 0.5), -1, 2)}, where)


def mask(shape, w, h, tag, grow=0):
    """Weiche Maske als einzelnes Graubild, danach wiederholt."""
    if shape == "circle":
        test = f"255*clip(0.5+min(W,H)/2-{grow}-hypot(X-W/2+0.5,Y-H/2+0.5),0,1)"
    else:
        r = round(min(w, h) * 0.1)
        dx = f"max(abs(X-W/2+0.5)-W/2+{r + grow},0)"
        dy = f"max(abs(Y-H/2+0.5)-H/2+{r + grow},0)"
        test = f"255*clip({r}+0.5-hypot({dx},{dy}),0,1)"
    return f"color=black:s={w}x{h}:r=1:d=1,format=gray,geq=lum='{test}',loop=-1:1:0[{tag}]"


def overlay_parts(o, n, info, size, fps):
    """Filterzeilen fuer Ebene n (Eingang n+1). Gibt (vorbereitung, auflegen) zurueck."""
    W, H = size
    iw, ih = info["width"], info["height"]
    pre = []
    if "crop" in o:
        x, y, cw, ch = o["crop"]
        pre.append(f"crop=iw*{cw}:ih*{ch}:iw*{x}:ih*{y}")
        iw, ih = iw * cw, ih * ch
    if o.get("shape") == "circle":
        pre.append("crop='min(iw,ih)':'min(iw,ih)'")
        iw = ih = min(iw, ih)
    long, at = o["end"] - o["at"], o["at"]
    rate = f"{fps.numerator}/{fps.denominator}"
    if o.get("fill"):
        w, h = W, H
        pre.append(f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}")
    else:
        w = max(2, round(o.get("width", 0.3) * W) // 2 * 2)
        h = max(2, round(w * ih / iw) // 2 * 2)
        pre.append(f"scale={w}:{h}")
    src, t = f"[{n + 1}:v:0]", f"o{n}"
    pre = f"{src}fps={rate}:start_time=0,{','.join(pre)},setsar=1"
    blend = o.get("blend", "normal")
    if blend != "normal":
        fill = "white" if blend == "multiply" else "black"
        mode = {"screen": "screen", "add": "addition", "multiply": "multiply"}[blend]
        prep = (f"{pre},trim=duration={f(long)},setpts=PTS-STARTPTS,format=gbrp,"
                f"tpad=start_duration={f(at)}:stop=-1:color={fill}[{t}]")
        return prep, (f"format=gbrp[{t}m];[{t}m][{t}]blend=all_mode={mode}:all_opacity={o.get('opacity', 1)}"
                      f":shortest=1,format=yuv420p")
    prep = f"{pre},format=rgba"
    if "remove_color" in o:
        prep += (f",chromakey=0x{o['remove_color'][1:]}:{o.get('similarity', 0.15)}"
                 f":{o.get('smooth_edge', 0.05)},despill=type="
                 f"{'blue' if int(o['remove_color'][5:7], 16) > int(o['remove_color'][3:5], 16) else 'green'},format=rgba")
    shape, border = o.get("shape", "rect"), round(o.get("border", 0) * H)
    if shape != "rect" or border:
        look = shape if shape != "rect" else "rounded"
        if border:
            ring = f"0x{color(o.get('border_color', '#FFFFFF'), 'Rahmen')}"
            if shape == "rect":
                prep += f",drawbox=c={ring}:t={border}"
            else:
                prep += (f"[{t}p];{mask(look, w, h, t + 'i', border)};[{t}p][{t}i]alphamerge[{t}q];"
                         f"color={ring}:s={w}x{h}:r={rate},format=rgba[{t}r];"
                         f"[{t}r][{t}q]overlay=format=auto:shortest=1,format=rgba")
        if shape != "rect":
            prep += f"[{t}s];{mask(look, w, h, t + 'k')};[{t}s][{t}k]alphamerge"
    if o.get("opacity", 1) != 1:
        prep += f",colorchannelmixer=aa={o['opacity']}"
    soft = min(0.35, long / 3)
    if o.get("rotate"):
        a = math.radians(o["rotate"])
        prep += f",rotate={f(a)}:ow='rotw({f(a)})':oh='roth({f(a)})':c=none"
    if o.get("enter") == "fade":
        prep += f",fade=t=in:st=0:d={f(soft)}:alpha=1"
    if o.get("leave") == "fade":
        prep += f",fade=t=out:st={f(long - soft)}:d={f(soft)}:alpha=1"
    prep += f",trim=duration={f(long)},setpts=PTS-STARTPTS+{f(at)}/TB[{t}]"
    now = f"(t-{f(at)})"
    if o.get("path"):
        x = curve([(k["t"], k["x"], k["ease"]) for k in o["path"]], now)
        y = curve([(k["t"], k["y"], k["ease"]) for k in o["path"]], now)
    else:
        x, y = f(o.get("x", 0.5)), f(o.get("y", 0.5))
    px, py = f"W*({x})-w/2", f"H*({y})-h/2"
    for name, sign in (("enter", 1), ("leave", -1)):
        move = o.get(name, "none")
        if not move.startswith("slide"):
            continue
        p = (f"clip(1-{now}/{f(soft)},0,1)" if name == "enter"
             else f"clip(({now}-{f(long - soft)})/{f(soft)},0,1)")
        way = sign * (1 if move in ("slide_left", "slide_up") else -1)
        if move in ("slide_left", "slide_right"):
            px += f"+{way}*W*pow({p},2)"
        else:
            py += f"+{way}*H*pow({p},2)"
    return prep, (f"[{t}]overlay=x='{px}':y='{py}':eof_action=pass"
                  f":enable='between(t,{f(at)},{f(o['end'])})'")
