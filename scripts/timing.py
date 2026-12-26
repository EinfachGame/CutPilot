"""Feinschliff an den Schnitten: Luft nach Satzart, Lacher ausspielen, Pointen setzen, Schnitte auf den Takt."""
import copy
import re
import statistics
from pathlib import Path

from basis import Fehler, clock, load, seconds, workdir
from tonspuren import levels, roles

STEP = 0.02
# Pause bis zum naechsten Satz nach dem letzten Zeichen, in Sekunden bei normalem Tempo
AIR = {"?": 0.42, "!": 0.28, ".": 0.32, "…": 0.55, ":": 0.26, ",": 0.15, ";": 0.2, "": 0.12}
SPEED = {"ruhig": 1.6, "normal": 1.0, "schnell": 0.6}
HEAD = 0.07
REACTIONS = {"Lachen", "Schrei", "Jubel"}


# ---------------------------------------------------------------- Effekte auf Worte legen

def bare(word):
    return re.sub(r"\W+", "", str(word).lower())


def find_word(words, wish, start, end):
    """Zeitpunkt, an dem das Wort (oder die Wortfolge) im Zeitraum beginnt."""
    want = [bare(w) for w in str(wish).split() if bare(w)]
    inside = [w for w in words if w["e"] > start and w["s"] < end and bare(w["w"])]
    for i in range(len(inside) - len(want) + 1):
        if want and all(bare(inside[i + k]["w"]) == q for k, q in enumerate(want)):
            return max(start, inside[i]["s"])
    return None


def set_on_words(raw, base):
    """Ersetzt "on": "wort" in moments, texts, sounds und overlays durch die genaue Zeit."""
    segs = raw.get("segments") or []

    def spot(seg, wish, where):
        if not isinstance(seg, dict) or "source" not in seg or "freeze" in seg or seg.get("reverse"):
            raise Fehler(f"{where}: on geht nur bei normalen Videoabschnitten.")
        path = workdir((base / str(seg["source"])).resolve()) / "text.json"
        if not path.is_file():
            raise Fehler(f"{where}: fuer on muss zuerst der Text erkannt werden.")
        a, b = seconds(seg.get("start")), seconds(seg.get("end"))
        at = find_word(load(path)["words"], wish, a, b)
        if at is None:
            raise Fehler(f"{where}: \"{wish}\" wird in diesem Abschnitt nicht gesagt.")
        return round((at - a) / float(seg.get("speed", 1)), 3)

    for i, seg in enumerate(segs, 1):
        for m in (seg.get("moments") or []) if isinstance(seg, dict) and isinstance(seg.get("moments"), list) else []:
            if isinstance(m, dict) and "on" in m:
                # Der Zoom braucht einen Moment, bis er da ist, darum etwas frueher los
                m["t"] = max(0, round(spot(seg, m.pop("on"), f"Abschnitt {i}") - 0.06 + float(m.pop("shift", 0)), 3))
    for name in ("texts", "sounds", "overlays"):
        for i, o in enumerate(raw.get(name) or [], 1):
            if isinstance(o, dict) and "on" in o:
                where = f"{name} {i}"
                if not isinstance(o.get("segment"), int) or not 1 <= o["segment"] <= len(segs):
                    raise Fehler(f"{where}: on braucht segment.")
                if "offset" in o:
                    raise Fehler(f"{where}: on oder offset, nicht beides. Zum Verschieben shift nehmen.")
                o["offset"] = max(0, round(spot(segs[o["segment"] - 1], o.pop("on"), where) + float(o.pop("shift", 0)), 3))
    return raw


# ---------------------------------------------------------------- Feinschliff

class Voice:
    """Lautstaerke der Stimme einer Aufnahme und was darueber bekannt ist."""

    def __init__(self, video):
        self.video = Path(video)
        work = workdir(video)
        self.words = load(work / "text.json")["words"] if (work / "text.json").is_file() else []
        self.events = [e for e in load(work / "geraeusche.json")["events"] if e["type"] in REACTIONS] \
            if (work / "geraeusche.json").is_file() else []
        self.db = None

    def sound(self):
        if self.db is None:
            got = roles(self.video)
            use = got["mic"] if got.get("mic") is not None else got.get("use", 0)
            self.db = levels(self.video, use, STEP)
        return self.db

    def edge(self, t, first, low, high):
        """Wo die Stimme um t herum wirklich einsetzt (first) oder ausklingt. Die Erkennung liegt oft etwas daneben."""
        db = self.sound()
        a, b = max(0, int((t - 1.2) / STEP)), min(len(db), int((t + 1.2) / STEP))
        near = sorted(db[a:b])
        if len(near) < 40:
            return t
        quiet, loud = near[len(near) // 10], near[int(len(near) * 0.9)]
        if loud - quiet < 9:  # Musik oder Spiel liegt drueber, dann der Erkennung glauben
            return t
        limit = quiet + 0.35 * (loud - quiet)
        lo, hi = max(a, round(max(low, t - 0.25) / STEP)), min(b, round(min(high, t + 0.25) / STEP))
        on = [db[i] > limit for i in range(lo, hi)]
        if not any(on):
            return t
        if first:
            return (lo + on.index(True)) * STEP
        return (hi - on[::-1].index(True)) * STEP


def word_group(voice, seg):
    """Erstes und letztes Wort im Abschnitt und die Nachbarn davor und danach."""
    inside = [i for i, w in enumerate(voice.words) if seg["start"] - 0.05 <= (w["s"] + w["e"]) / 2 <= seg["end"] + 0.05]
    if not inside:
        return None
    a, b = inside[0], inside[-1]
    before = voice.words[a - 1]["e"] if a else 0.0
    after = voice.words[b + 1]["s"] if b + 1 < len(voice.words) else 1e9
    return voice.words[a], voice.words[b], before, after


def tune(raw, plan, tempo="normal", punch=(), beat=None):
    """Gibt den neuen Plan und eine Liste der Aenderungen zurueck. raw und plan gehoeren zusammen."""
    if len(plan["segments"]) < len(raw["segments"]):
        raise Fehler("Der Plan passt nicht zusammen.")
    new, segs = copy.deepcopy(raw), plan["segments"][:len(raw["segments"])]
    voices, notes, factor = {}, [], SPEED[tempo]
    fps, times = float(plan["fps"]), []

    def joined(x, y):
        return x and y and x["kind"] == y["kind"] == "video" and x["file"] == y["file"] and abs(x["end"] - y["start"]) < 0.05

    for i, seg in enumerate(segs):
        before, after = segs[i - 1] if i else None, segs[i + 1] if i + 1 < len(segs) else None
        old = (seg["start"], seg["end"])
        times.append(old)
        room = [0.0, 0.0]  # wie weit das Ende fuer den Takt wandern darf
        plain = seg["kind"] == "video" and "freeze" not in seg and not seg.get("reverse")
        if plain and any(e["type"] == "hide" for e in seg["effects"]):
            plain = False  # Verdecktes nie durch neue Raender zeigen
            notes.append((i, "bleibt, weil hier etwas verdeckt wird"))
        if not plain:
            seg["_room"] = room
            continue
        info = plan.info(seg["file"])
        voice = voices.setdefault(str(seg["file"]), Voice(seg["file"]))
        got = word_group(voice, seg) if seg["audio_file"] and 0.7 <= seg["speed"] <= 1.6 else None
        start, end, why = *old, []
        if got:
            first, last, prev, following = got
            onset = voice.edge(first["s"], True, prev, first["e"])
            fade = voice.edge(last["e"], False, last["s"], following)
            fade = max(fade, last["e"] - 0.1)
            # Mehr als eine Sekunde ohne Worte ist Absicht: Spiel, Spannung, Reaktion
            if not joined(before, seg) and onset - start < 1.0 or start > first["s"]:
                start = max(0.0, prev if prev < onset else 0.0, onset - HEAD)
            sign = last["w"].rstrip()[-1:] if last["w"].rstrip()[-1:] in AIR else ""
            total = AIR[sign] * factor
            if after is None:
                total = max(0.55, total)
            if i + 2 in punch:
                total += 0.3
                why.append("Luft vor der Pointe")
            tail = max(0.08, total - (HEAD if after and after["kind"] == "video" else 0))
            limit = min(following - 0.04 if following > fade else fade + 0.02, info["duration"] - 0.02)
            react = [e for e in voice.events if last["e"] - 0.6 <= e["start"] <= last["e"] + 0.9 and e["end"] > fade + 0.4]
            if not joined(seg, after) and (end - fade < 1.0 or end < last["e"]):
                end = min(limit, fade + tail)
                if react:
                    stay = min(limit, max(e["end"] for e in react), fade + 2.2)
                    if stay > end + 0.2:
                        end = stay
                        why.append(f"{react[0]['type']} ausgespielt")
                room = [max(-0.12, fade + 0.05 - end), min(0.16, limit - end)]
        elif not joined(seg, after):
            room = [-0.2, min(0.2, info["duration"] - 0.02 - end)]
        if joined(seg, after):
            room = [0.0, 0.0]
        # Nie in den Nachbarn aus derselben Aufnahme ragen, sonst kommt etwas doppelt
        if after and after["file"] == seg["file"] and after["kind"] == "video" and seg["end"] <= after["start"] + 0.05:
            room[1] = max(0.0, min(room[1], after["start"] - end - 0.02))
        if end - start < 0.2:
            start, end, room = *old, [0.0, 0.0]
        seg["_room"], seg["_why"] = [min(0, room[0]), max(0, room[1])], why
        times[i] = (start, end)

    # Schnitte auf den naechsten Schlag ziehen, wo Luft dafuer da ist
    hit = near = 0
    if beat:
        at = 0
        for i, seg in enumerate(segs):
            a, b = times[i]
            follows = segs[i + 1] if i + 1 < len(segs) else None
            speed = seg["speed"]
            frames = max(1, round((b - a) / speed * fps))
            clean = follows and not follows.get("transition") and seg["kind"] == "video"
            cut = (at + frames) / fps
            if clean:
                near += 1
                lo, hi = (v / speed for v in seg["_room"])
                options = [(abs(m - cut) - (0.05 if m in beat["strong"] else 0), m) for m in beat["beats"] if lo - 1e-6 <= m - cut <= hi + 1e-6]
                if options:
                    goal = min(options)[1]
                    frames = max(1, round(goal * fps) - at)
                    b = a + frames / fps * speed
                    if (at + frames) / fps - cut and abs(goal - cut) > 0.5 / fps:
                        seg.setdefault("_why", []).append("auf den Schlag")
                    hit += 1
            times[i] = (a, b)
            at += frames - (follows["overlap"] if follows else 0)

    moved, clocks = [], []
    at_new = 0
    for i, (seg, (a, b), mine) in enumerate(zip(segs, times, new["segments"])):
        a, b = round(a, 3), round(b, 3)
        speed, frames = seg["speed"], max(1, round((b - a) / seg["speed"] * fps)) if seg["kind"] == "video" else seg["frames"]
        at_new -= seg["overlap"]
        clocks.append((seg["at"], seg["length"], seg["start"], at_new / fps, frames / fps, a, speed))
        at_new += frames
        if abs(a - seg["start"]) < 0.01 and abs(b - seg["end"]) < 0.01:
            continue
        mine["start"], mine["end"] = a, b
        shift, long = (seg["start"] - a) / speed, frames / fps
        shift_inside(mine, shift, long, seg["length"])
        for name in ("texts", "sounds", "overlays"):
            for o in new.get(name) or []:
                if isinstance(o, dict) and o.get("segment") == i + 1 and "on" not in o and "offset" in o:
                    o["offset"] = round(min(max(0, float(o["offset"]) + shift), max(0, long - 0.05)), 3)
        moved.append({"segment": i + 1, "start": f"{a - seg['start']:+.2f}", "end": f"{b - seg['end']:+.2f}",
                      **({"why": ", ".join(seg["_why"])} if seg.get("_why") else {})})
    # Feste Zeiten im fertigen Video wandern mit
    for name in ("texts", "sounds", "overlays"):
        for o in new.get(name) or []:
            if isinstance(o, dict) and "at" in o:
                t = seconds(o["at"])
                o["at"] = round(carry(clocks, t), 3)
                if "end" in o:
                    o["end"] = round(max(o["at"] + 0.1, carry(clocks, seconds(o["end"]))), 3)
    return new, {"moved": moved, "kept": [f"Abschnitt {i + 1}: {w}" for i, w in notes],
                 "before": round(plan["duration"], 2), "after": round(at_new / fps, 2),
                 **({"cuts_on_beat": f"{hit} von {near}"} if beat else {})}


def carry(clocks, t):
    """Eine Zeit im alten Video auf dieselbe Stelle im neuen legen."""
    last = clocks[0]
    for c in clocks:
        if t < c[0] and c is not clocks[0]:
            break
        last = c
    at, long, start, now, size, a, speed = last
    return max(now, min(now + size + max(0, t - at - long), now + (t - at) + (start - a) / speed))


def shift_inside(seg, shift, long, was):
    """Zeiten im Abschnitt zaehlen ab dessen Anfang, also mitschieben."""
    def go(t, edge=False):
        t = float(t)
        if t <= 0.02:
            return 0
        if edge and t >= was - 0.05:
            return round(long, 3)
        return round(min(max(0, t + shift), long), 3)
    for name in ("camera", "follow", "moments"):
        rows = seg.get(name)
        if not isinstance(rows, list):
            continue
        for k in rows:
            if isinstance(k, dict) and "t" in k:
                k["t"] = go(k["t"], name != "moments")
        if name != "moments":  # gleiche Zeiten nach dem Verschieben sind nicht erlaubt
            kept = []
            for k in rows:
                if kept and k["t"] <= kept[-1]["t"]:
                    if len(kept) > 1 or kept[-1]["t"] > 0:
                        kept[-1] = {**kept[-1], **k, "t": kept[-1]["t"]}
                    continue
                kept.append(k)
            seg[name] = kept
    gone = []
    for e in seg.get("effects") or []:
        if not isinstance(e, dict):
            continue
        for side in ("from", "to"):
            if side in e:
                e[side] = go(e[side], True)
        if "from" in e and "to" in e and e["to"] - e["from"] < 0.02:
            gone.append(e)
        for k in e.get("path") or []:
            if isinstance(k, dict) and "t" in k:
                k["t"] = go(k["t"])
    if gone:
        seg["effects"] = [e for e in seg["effects"] if e not in gone]


def slack(plan):
    """Lange Sprechpausen, die noch mitten in Abschnitten stecken."""
    out, cache = [], {}
    for i, seg in enumerate(plan["segments"], 1):
        if seg["kind"] != "video" or not seg["audio_file"] or seg["speed"] > 1.6 or "freeze" in seg:
            continue
        path = workdir(seg["file"]) / "text.json"
        words = cache.setdefault(path, load(path)["words"] if path.is_file() else [])
        inside = [w for w in words if seg["start"] <= w["s"] and w["e"] <= seg["end"]]
        for a, b in zip(inside, inside[1:]):
            if b["s"] - a["e"] > 0.9:
                out.append({"segment": i, "from": round(a["e"], 2), "to": round(b["s"], 2), "seconds": round(b["s"] - a["e"], 1),
                            "after": a["w"], "in_video": clock(seg["at"] + (a["e"] - seg["start"]) / seg["speed"])})
    return sorted(out, key=lambda x: -x["seconds"])


def rhythm(plan):
    """Wie abwechslungsreich sind die Laengen der Abschnitte?"""
    long = [s["length"] for s in plan["segments"]]
    if len(long) < 8:
        return None
    mean = statistics.fmean(long)
    return {"average_s": round(mean, 1), "shortest_s": round(min(long), 1), "longest_s": round(max(long), 1),
            "variety": round(statistics.pstdev(long) / mean, 2)}
