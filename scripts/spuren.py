"""Haengt Ausschnitt, Kamera, Verdeckung, Ebenen und Texte an ein verfolgtes Objekt."""
import math

from basis import Fehler, load


def at(keys, name, t):
    """Wert einer Punktliste zur Zeit t, genau wie die Formel im Video."""
    if t <= keys[0]["t"]:
        return keys[0][name]
    for a, b in zip(keys, keys[1:]):
        if t < b["t"]:
            p = (t - a["t"]) / (b["t"] - a["t"])
            p = {"smooth": p * p * (3 - 2 * p), "fast_start": 1 - (1 - p) ** 2, "snap": 0}.get(b["ease"], p)
            return a[name] + (b[name] - a[name]) * p
    return keys[-1][name]


def thin(points, most=36):
    """Laesst Punkte weg, die auf der geraden Linie zwischen Nachbarn liegen."""
    def keep(lo, hi, limit, out):
        a, b = points[lo], points[hi]
        far, where = 0.0, None
        for i in range(lo + 1, hi):
            p = (points[i][0] - a[0]) / (b[0] - a[0])
            d = math.hypot(points[i][1] - a[1] - (b[1] - a[1]) * p, points[i][2] - a[2] - (b[2] - a[2]) * p)
            if d > far:
                far, where = d, i
        if far > limit:
            out.add(where)
            keep(lo, where, limit, out)
            keep(where, hi, limit, out)
    limit = 0.004
    while True:
        out = {0, len(points) - 1}
        keep(0, len(points) - 1, limit, out)
        if len(out) <= most:
            return [points[i] for i in sorted(out)]
        limit *= 1.5


def spur(path, seg, where, cover=None):
    """Punkte (Zeit im Abschnitt, x, y, breite, hoehe) im Originalbild."""
    data = load(path)
    if not isinstance(data, dict) or "points" not in data:
        raise Fehler(f"{where}: {path.name} ist keine Spur. Zuerst verfolgen ausfuehren.")
    if seg["kind"] != "video" or seg.get("reverse") or "freeze" in seg:
        raise Fehler(f"{where}: eine Spur geht nur bei normalen Videoabschnitten.")
    if str(seg["file"]) != data.get("video"):
        raise Fehler(f"{where}: die Spur gehoert zu einem anderen Video.")
    pts = [((p[0] - seg["start"]) / seg["speed"], *p[1:5]) for p in data["points"]]
    inside = [p for p in pts if -0.2 <= p[0] <= seg["length"] + 0.2]
    if len(inside) < 2:
        raise Fehler(f"{where}: die Spur liegt nicht in diesem Abschnitt.")
    if cover and (inside[0][0] > cover[0] + 0.15 or inside[-1][0] < cover[1] - 0.15):
        raise Fehler(f"{where}: die Spur reicht nur von {max(0, inside[0][0]):.1f} bis {inside[-1][0]:.1f} s. "
                     "Dahinter waere der Bereich sichtbar. Weiter verfolgen, from/to anpassen oder path benutzen.")
    return inside


def to_picture(plan, seg, t, x, y, where):
    """Rechnet eine Stelle im Original in das fertige Bild um."""
    info, (w, h) = plan.info(seg["file"]), plan["resolution"]
    iw, ih, z = info["width"], info["height"], seg["zoom"]
    if seg["layout"] == "split":
        raise Fehler(f"{where}: Spuren gehen nicht mit layout split.")

    def window(size, part, center):
        return min(max(center * size - part / 2, 0), size - part)

    if z > 1:
        x = (x * iw - window(iw, iw / z, seg["x"])) / (iw / z)
        y = (y * ih - window(ih, ih / z, seg["y"])) / (ih / z)
    if seg["layout"] in ("fit", "blur"):
        s = min(w / iw, h / ih)
        x, y = 0.5 + (x - 0.5) * iw * s / w, 0.5 + (y - 0.5) * ih * s / h
    else:
        s = max(w / iw, h / ih)
        cx, cy = (0.5, 0.5) if z > 1 else (seg["x"], seg["y"])
        if seg.get("follow"):
            cx, cy = at(seg["follow"], "x", t), at(seg["follow"], "y", t)
        x = (x * iw * s - window(iw * s, w, cx)) / w
        y = (y * ih * s - window(ih * s, h, cy)) / h
    return x, y, s * z


def through_camera(seg, t, x, y):
    keys = seg.get("camera")
    if not keys:
        return x, y
    z = at(keys, "zoom", t)
    half = 0.5 / z
    cx = min(max(at(keys, "x", t), half), 1 - half)
    cy = min(max(at(keys, "y", t), half), 1 - half)
    return 0.5 + (x - cx) * z, 0.5 + (y - cy) * z


def as_keys(points, names):
    keys, last = [], -1.0
    for p in points:
        t = max(0.0, p[0])
        if t > last + 1e-3:
            keys.append({"t": round(t, 3), "ease": "linear", **{n: p[i + 1] for i, n in enumerate(names)}})
            last = t
    return keys


def clamp(v, low=0.0, high=1.0):
    return min(max(v, low), high)
