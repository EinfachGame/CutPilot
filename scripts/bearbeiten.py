"""Handgriffe an einem Schnittplan, wie sie das Programm braucht: kuerzen, teilen, verschieben, einfuegen, loeschen."""
import copy

from basis import Fehler, seconds
from timing import shift_inside

LAYERS = ("texts", "overlays", "sounds")
SHORTEST = 0.1


def long_of(seg):
    """Laenge eines Abschnitts im fertigen Video in Sekunden."""
    if "freeze" in seg:
        return float(seg["freeze"])
    if "source" in seg:
        return (seconds(seg["end"]) - seconds(seg["start"])) / float(seg.get("speed", 1))
    return seconds(seg.get("duration", 3))


def number_of(raw, n):
    if isinstance(n, bool) or not isinstance(n, int) or not 0 <= n < len(raw["segments"]):
        raise Fehler("Diesen Abschnitt gibt es nicht mehr.")
    return raw["segments"][n]


def layer_of(raw, kind, n):
    if kind not in LAYERS or isinstance(n, bool) or not isinstance(n, int) or not 0 <= n < len(raw.get(kind) or []):
        raise Fehler("Dieses Element gibt es nicht mehr.")
    return raw[kind][n]


def renumber(raw, change):
    """change: alte Nummer (ab 1) -> neue Nummer oder None (Abschnitt weg, was daran hing, geht mit)."""
    for kind in LAYERS:
        kept = []
        for o in raw.get(kind) or []:
            if isinstance(o, dict) and "segment" in o:
                new = change(o["segment"])
                if new is None:
                    continue
                o["segment"] = new
            kept.append(o)
        if kind in raw:
            raw[kind] = kept


def starts(plan):
    return [(s["at"], s["length"]) for s in plan["segments"]]


def attach(o, t, raw, plan):
    """Legt ein Element auf die Zeit t und haengt es an den Abschnitt, der dort laeuft."""
    t = max(0.0, min(float(t), max(0.0, plan["duration"] - 0.05)))
    for key in ("at", "segment", "offset", "on", "shift"):
        o.pop(key, None)
    spot = 0
    for i, (at, _) in enumerate(starts(plan)[:len(raw["segments"])]):
        if t >= at - 1e-6:
            spot = i
    at, long = starts(plan)[spot]
    if t <= at + long + 1e-6:
        o["segment"], o["offset"] = spot + 1, round(max(0.0, t - at), 3)
    else:
        o["at"] = round(t, 3)


def freeze_ends(raw, plan):
    """end durch duration ersetzen, damit Elemente beim Verschieben gleich lang bleiben."""
    for kind in LAYERS:
        for o, got in zip(raw.get(kind) or [], plan.get(kind) or []):
            if isinstance(o, dict) and "end" in o:
                o.pop("end")
                o["duration"] = round(got["end"] - got["at"], 3)


# ---------------------------------------------------------------- Handgriffe

def trim(raw, plan, n, start=None, end=None):
    seg = number_of(raw, n)
    if "source" not in seg or "freeze" in seg:
        if end is not None:
            key = "freeze" if "freeze" in seg else "duration"
            seg[key] = round(max(SHORTEST, min(600, float(end))), 3)
        return
    a, b, speed = seconds(seg["start"]), seconds(seg["end"]), float(seg.get("speed", 1))
    most = plan.info(plan["segments"][n]["file"])["duration"]
    was = (b - a) / speed
    a2 = a if start is None else max(0.0, min(float(start), b - SHORTEST))
    b2 = b if end is None else min(most, max(float(end), a2 + SHORTEST))
    seg["start"], seg["end"] = round(a2, 3), round(b2, 3)
    long = (b2 - a2) / speed
    shift_inside(seg, (a - a2) / speed, long, was)
    for kind in LAYERS:
        for o in raw.get(kind) or []:
            if isinstance(o, dict) and o.get("segment") == n + 1 and "offset" in o:
                o["offset"] = round(min(max(0.0, float(o["offset"]) + (a - a2) / speed), max(0.0, long - 0.05)), 3)


def split(raw, plan, n, t):
    """Teilt Abschnitt n an der Stelle t (Sekunden ab seinem Anfang im fertigen Video)."""
    seg, t = number_of(raw, n), float(t)
    long = long_of(seg)
    if not SHORTEST <= t <= long - SHORTEST:
        raise Fehler("Zu nah am Rand zum Teilen. Den Abspielkopf mitten in den Clip setzen.")
    if seg.get("reverse"):
        raise Fehler("Rückwärts laufende Clips lassen sich nicht teilen.")
    left, right = seg, copy.deepcopy(seg)
    if "source" in seg and "freeze" not in seg:
        cut = round(seconds(seg["start"]) + t * float(seg.get("speed", 1)), 3)
        left["end"] = right["start"] = cut
    elif "freeze" in seg:
        left["freeze"], right["freeze"] = round(t, 3), round(long - t, 3)
    else:
        left["duration"], right["duration"] = round(t, 3), round(long - t, 3)
    for key in ("transition", "fade_in", "chapter", "text"):
        right.pop(key, None)
    left.pop("fade_out", None)
    for name in ("moments",):
        if isinstance(seg.get(name), list):
            left[name] = [m for m in left[name] if float(m.get("t", 0)) < t]
            right[name] = [{**m, "t": round(float(m["t"]) - t, 3)} for m in right[name] if "t" in m and float(m["t"]) >= t]
    for name in ("camera", "follow"):
        keys = seg.get(name)
        if isinstance(keys, list) and keys:
            left[name], right[name] = halves(plan["segments"][n].get(name) or keys, t)
    if isinstance(seg.get("effects"), list):
        a, b = [], []
        for e in seg["effects"]:
            lo, hi = float(e.get("from", 0)), float(e["to"]) if "to" in e else None
            if lo < t:
                a.append({**e, **({"to": round(min(hi, t), 3)} if hi is not None else {})})
            if hi is None or hi > t:
                b.append({**e, **({"from": round(max(0, lo - t), 3)} if "from" in e else {}),
                          **({"to": round(hi - t, 3)} if hi is not None else {}),
                          **({"path": [{**k, "t": round(max(0, float(k.get("t", 0)) - t), 3)} for k in e["path"]
                                       if float(k.get("t", 0)) >= t] or [{**e["path"][-1], "t": 0}]} if "path" in e else {})})
        left["effects"], right["effects"] = a, b
    for x in (left, right):
        for name in ("moments", "camera", "follow", "effects"):
            if x.get(name) == []:
                x.pop(name)
    at = plan["segments"][n]["at"]
    renumber(raw, lambda k: k + 1 if k > n + 1 else k)
    for kind in LAYERS:
        for o, got in zip(raw.get(kind) or [], plan.get(kind) or []):
            if isinstance(o, dict) and o.get("segment") == n + 1 and got["at"] - at >= t:
                if "on" in o:  # das Wort liegt jetzt im rechten Teil
                    o["segment"] = n + 2
                else:
                    o["segment"], o["offset"] = n + 2, round(got["at"] - at - t, 3)
    raw["segments"].insert(n + 1, right)


def freeze(raw, plan, n, t, long=1.5):
    """Standbild an der Stelle t in den Abschnitt setzen."""
    seg, t = number_of(raw, n), float(t)
    if "source" not in seg or "freeze" in seg or seg.get("reverse"):
        raise Fehler("Ein Standbild geht nur in einem normal laufenden Videoclip.")
    spot = round(min(seconds(seg["start"]) + t * float(seg.get("speed", 1)), seconds(seg["end"]) - 0.05), 3)
    still = {k: copy.deepcopy(seg[k]) for k in ("source", "layout", "x", "y", "zoom", "cam", "cam_height", "hud") if k in seg}
    still.update(start=spot, freeze=round(max(SHORTEST, min(600, float(long))), 3))
    if isinstance(seg.get("effects"), list):
        whole = [e for e in seg["effects"] if "from" not in e and "to" not in e]
        if whole:
            still["effects"] = copy.deepcopy(whole)
    size = long_of(seg)
    to = n if t < SHORTEST else n + 1
    if SHORTEST <= t <= size - SHORTEST:
        split(raw, plan, n, t)
    if to == n and "transition" in seg:
        still["transition"] = seg.pop("transition")
    return insert(raw, plan, "segments", still, after=to - 1)


def pace(raw, n, parts):
    """Tempo-Kurve: Abschnitt in Teile mit eigenem Tempo zerlegen. parts: [[Anteil, Tempo], ...]"""
    seg = number_of(raw, n)
    if "source" not in seg or "freeze" in seg or seg.get("reverse"):
        raise Fehler("Tempo-Kurven gehen nur bei normal laufenden Videoclips.")
    if any(k in seg for k in ("camera", "moments", "follow")) or any("from" in e or "to" in e for e in seg.get("effects") or [] if isinstance(e, dict)):
        raise Fehler("Dieser Clip hat schon Fahrten oder Effekte an festen Stellen. Zuerst das Tempo wählen, dann die Effekte.")
    if not isinstance(parts, list) or not 1 <= len(parts) <= 12 or not all(isinstance(p, list) and len(p) == 2 and p[0] > 0 and 0.1 <= p[1] <= 20 for p in parts):
        raise Fehler("Diese Tempo-Kurve stimmt nicht.")
    a, b, whole = seconds(seg["start"]), seconds(seg["end"]), sum(p[0] for p in parts)
    if any((b - a) * p[0] / whole / p[1] < SHORTEST + 0.02 for p in parts):
        raise Fehler("Der Clip ist für diese Tempo-Kurve zu kurz.")
    old, new, at = float(seg.get("speed", 1)), [], a
    for i, (share, speed) in enumerate(parts):
        one = copy.deepcopy(seg)
        one["start"], at = round(at, 3), at + (b - a) * share / whole
        one["end"], one["speed"] = round(b if i == len(parts) - 1 else at, 3), speed
        for key in ("transition", "fade_in", "chapter") if i else ():
            one.pop(key, None)
        if i < len(parts) - 1:
            one.pop("fade_out", None)
        new.append(one)
    more = len(new) - 1
    renumber(raw, lambda k: k + more if k > n + 1 else k)
    for kind in LAYERS:
        for o in raw.get(kind) or []:
            if isinstance(o, dict) and o.get("segment") == n + 1 and "offset" in o:
                spot = a + float(o["offset"]) * old
                k = next((i for i, x in enumerate(new) if spot < x["end"]), more)
                o["segment"], o["offset"] = n + 1 + k, round(max(0, spot - new[k]["start"]) / new[k]["speed"], 3)
    raw["segments"][n:n + 1] = new


def everywhere(raw, plan, values):
    """Dieselben Angaben fuer alle Clips. Uebergaenge richten sich nach der Laenge der Clips."""
    allowed = {"effects", "transition", "layout", "volume_db", "mute", "zoom"}
    if set(values) - allowed:
        raise Fehler("Das lässt sich nicht auf alle Clips übertragen.")
    got = plan["segments"]
    for i, seg in enumerate(raw["segments"]):
        for key, value in values.items():
            if key == "transition":
                if i == 0 or value is None:
                    seg.pop(key, None)
                    continue
                short = min(got[i]["length"], got[i - 1]["length"])
                if short >= 0.4:
                    seg[key] = {"type": value["type"], "duration": round(min(float(value.get("duration", 0.4)), short / 2.5), 3)}
            elif value is None:
                seg.pop(key, None)
            elif key in ("volume_db", "mute") and "source" not in seg or key in ("layout", "zoom") and "background" in seg:
                continue
            else:
                seg[key] = copy.deepcopy(value)


def halves(keys, t):
    """Teilt eine Fahrt, ohne dass das Bild springt."""
    from spuren import at as value
    names = [k for k in keys[0] if k not in ("t", "ease")]
    now = {k: round(value(keys, k, t), 4) for k in names}
    left = [k for k in keys if k["t"] < t - 0.02]
    after = [k for k in keys if k["t"] > t + 0.02]
    left = (left or [{**now, "t": 0, "ease": "smooth"}]) + ([{**now, "t": round(t, 3), "ease": after[0]["ease"]}] if after and left else [])
    return left, [{**now, "t": 0, "ease": "smooth"}] + [{**k, "t": round(k["t"] - t, 3)} for k in after]


def move(raw, n, to):
    seg = number_of(raw, n)
    to = max(0, min(len(raw["segments"]) - 1, int(to)))
    order = list(range(len(raw["segments"])))
    order.insert(to, order.pop(n))
    where = {old + 1: new + 1 for new, old in enumerate(order)}
    raw["segments"] = [raw["segments"][i] for i in order]
    renumber(raw, lambda k: where.get(k, k))
    raw["segments"][0].pop("transition", None)
    return raw["segments"].index(seg)


def delete(raw, items):
    """items: [["segments", 2], ["texts", 0], ...]"""
    gone = sorted({n for kind, n in items if kind == "segments"}, reverse=True)
    if len(gone) >= len(raw["segments"]):
        raise Fehler("Ein Clip muss im Video bleiben.")
    for kind in LAYERS:
        for n in sorted({n for k, n in items if k == kind}, reverse=True):
            layer_of(raw, kind, n)
            raw[kind].pop(n)
    if any(kind == "music" for kind, _ in items):
        raw.pop("music", None)
    for n in gone:
        number_of(raw, n)
        raw["segments"].pop(n)
        renumber(raw, lambda k, n=n: None if k == n + 1 else k - 1 if k > n + 1 else k)
    raw["segments"][0].pop("transition", None)


def duplicate(raw, plan, kind, n):
    if kind == "segments":
        seg = copy.deepcopy(number_of(raw, n))
        seg.pop("transition", None)
        seg.pop("chapter", None)
        renumber(raw, lambda k: k + 1 if k > n + 1 else k)
        raw["segments"].insert(n + 1, seg)
        return n + 1
    o = copy.deepcopy(layer_of(raw, kind, n))
    got = plan[kind][n]
    attach(o, min(got["end"], plan["duration"] - 0.3), raw, plan)
    raw[kind].append(o)
    return len(raw[kind]) - 1


def place(raw, plan, kind, n, at=None, duration=None, start=None):
    """Element zeitlich verschieben oder verlaengern."""
    o = layer_of(raw, kind, n)
    if at is not None:
        attach(o, at, raw, plan)
    if duration is not None:
        o.pop("end", None)
        o["duration"] = round(max(SHORTEST, float(duration)), 3)
    if start is not None:
        o["start"] = round(max(0.0, float(start)), 3)


def change(raw, kind, n, values):
    """Angaben setzen. None entfernt eine Angabe."""
    goal = raw if kind == "plan" else raw.setdefault("music", {}) if kind == "music" else \
        number_of(raw, n) if kind == "segments" else layer_of(raw, kind, n)
    if kind == "plan" and set(values) & {"segments", "output", *LAYERS}:
        raise Fehler("Das lässt sich hier nicht ändern.")
    for key, value in values.items():
        if value is None:
            goal.pop(key, None)
        else:
            goal[key] = value
    if kind == "segments" and "camera" in values and values["camera"] is not None:
        goal.pop("moments", None)
    if kind == "segments" and "moments" in values and values["moments"]:
        goal.pop("camera", None)


def insert(raw, plan, kind, value, at=None, after=None):
    if kind == "segments":
        n = len(raw["segments"]) if after is None else max(0, min(len(raw["segments"]), int(after) + 1))
        renumber(raw, lambda k: k + 1 if k > n else k)
        raw["segments"].insert(n, value)
        return n
    if kind == "music":
        raw["music"] = value
        return 0
    if kind not in LAYERS:
        raise Fehler("Das lässt sich nicht einfügen.")
    attach(value, at or 0, raw, plan)
    raw.setdefault(kind, []).append(value)
    return len(raw[kind]) - 1


def apply(raw, plan, op):
    """Fuehrt einen Handgriff aus und gibt zurueck, was danach ausgewaehlt sein soll."""
    what = op.get("op")
    freeze_ends(raw, plan)
    if what == "trim":
        trim(raw, plan, op["n"], op.get("start"), op.get("end"))
        return ["segments", op["n"]]
    if what == "split":
        split(raw, plan, op["n"], op["t"])
        return ["segments", op["n"] + 1]
    if what == "move":
        return ["segments", move(raw, op["n"], op["to"])]
    if what == "delete":
        delete(raw, [tuple(x) for x in op["items"]])
        return None
    if what == "duplicate":
        return [op["kind"], duplicate(raw, plan, op["kind"], op["n"])]
    if what == "place":
        place(raw, plan, op["kind"], op["n"], op.get("at"), op.get("duration"), op.get("start"))
        return [op["kind"], op["n"]]
    if what == "set":
        change(raw, op["kind"], op.get("n"), op["values"])
        return [op["kind"], op.get("n", 0)]
    if what == "freeze":
        return ["segments", freeze(raw, plan, op["n"], op["t"], op.get("long", 1.5))]
    if what == "pace":
        pace(raw, op["n"], op["parts"])
        return ["segments", op["n"]]
    if what == "everywhere":
        everywhere(raw, plan, op["values"])
        return None
    if what == "insert":
        return [op["kind"], insert(raw, plan, op["kind"], op["value"], op.get("at"), op.get("after"))]
    raise Fehler("Diesen Handgriff gibt es nicht.")
