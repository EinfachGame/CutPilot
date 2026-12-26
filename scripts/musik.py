"""Einfache Hintergrundmusik, komplett selbst berechnet und damit frei benutzbar. Der Takt ist bekannt, Schnitte passen genau."""
import array
import math
import random
import tempfile
import wave
from pathlib import Path

from basis import RATE, Fehler, ffmpeg, show

# Akkorde als Halbtoene ueber dem Grundton, je Akkord ein Takt
STYLES = {
    "treibend": {"fuer": "Highlights, schnelle Schnitte", "bpm": 126, "root": 45, "chords": [(0, 3, 7), (-4, 0, 3), (3, 7, 10), (-2, 2, 5)],
                 "kick": (0, 4, 8, 12), "snare": (4, 12), "hat": range(2, 16, 4), "bass": (2, 6, 10, 14), "pluck": (0, 3, 6, 8, 11, 14)},
    "locker": {"fuer": "Erzählen, Tutorials", "bpm": 92, "root": 48, "chords": [(0, 4, 7, 11), (-3, 0, 4, 7), (-7, -3, 0, 4), (-5, -1, 2, 5)],
               "kick": (0, 7, 10), "snare": (4, 12), "hat": range(0, 16, 2), "bass": (0, 7, 10), "pluck": (2, 6, 13)},
    "spannung": {"fuer": "Bosskampf, Countdown", "bpm": 108, "root": 40, "chords": [(0, 3, 7), (0, 3, 8), (1, 5, 8), (0, 3, 6)],
                 "kick": (0, 6, 10), "snare": (12,), "hat": range(0, 16, 1), "bass": range(0, 16, 2), "pluck": (0, 8)},
    "froh": {"fuer": "Lustige Momente, Abspann", "bpm": 116, "root": 50, "chords": [(0, 4, 7), (5, 9, 12), (-3, 0, 4), (7, 11, 14)],
             "kick": (0, 8), "snare": (4, 12), "hat": range(2, 16, 4), "bass": (0, 4, 8, 12), "pluck": (0, 2, 4, 7, 10, 12)},
    "retro": {"fuer": "Alte Spiele, Pixel-Look", "bpm": 140, "root": 45, "chords": [(0, 3, 7), (5, 8, 12), (-2, 2, 5), (3, 7, 10)],
              "kick": (0, 8), "snare": (4, 12), "hat": range(2, 16, 4), "bass": range(0, 16, 2), "pluck": range(0, 16, 1)},
    "ruhig": {"fuer": "Natur, Nachdenkliches", "bpm": 72, "root": 48, "chords": [(0, 7, 11, 16), (-3, 4, 7, 12), (-7, 0, 4, 9), (-5, 2, 7, 9)],
              "kick": (), "snare": (), "hat": (), "bass": (0,), "pluck": (0, 4, 6, 10)},
}


def hertz(note):
    return 440 * 2 ** ((note - 69) / 12)


def shot(seconds, make):
    n = round(seconds * RATE)
    return [make(i / RATE) * min(1, (n - i) / 300) for i in range(n)]


def kick():
    phase, out = 0.0, []
    for i in range(round(0.32 * RATE)):
        t = i / RATE
        phase += 2 * math.pi * (46 + 130 * math.exp(-t * 38)) / RATE
        out.append(math.sin(phase) * math.exp(-t * 9))
    return out


def rush(seconds, fall, seed, bright):
    r, last, out = random.Random(seed), 0.0, []
    for i in range(round(seconds * RATE)):
        x = r.uniform(-1, 1)
        out.append((x - last * bright) * math.exp(-i / RATE * fall))
        last = x
    return out


def snare():
    body = shot(0.2, lambda t: math.sin(2 * math.pi * 185 * t) * math.exp(-t * 26) * 0.7)
    return [a + b * 0.42 for a, b in zip(body, rush(0.2, 19, 3, 0.5))]


def saw(note, seconds, fall, dark, square=False):
    """Saegezahn oder Rechteck durch einen Tiefpass, der zufaellt."""
    step, x, low, low2, out = hertz(note) / RATE, 0.0, 0.0, 0.0, []
    n = round(seconds * RATE)
    for i in range(n):
        x = (x + step) % 1
        t = i / RATE
        g = min(0.9, dark * (0.25 + math.exp(-t * fall)))
        low += g * ((1.0 if x < 0.5 else -1.0) * 0.6 - low if square else 2 * x - 1 - low)
        low2 += g * (low - low2)
        out.append(low2 * math.exp(-t * fall * 0.7) * min(1, i / 60) * min(1, (n - i) / 400))
    return out


def pad(chord, seconds):
    n, out = round(seconds * RATE), None
    for note in chord:
        for wide in (0.997, 1.003):
            w = 2 * math.pi * hertz(note) * wide / RATE
            tone = [math.sin(w * i) + 0.3 * math.sin(2 * w * i) + 0.12 * math.sin(3 * w * i) for i in range(n)]
            out = tone if out is None else [a + b for a, b in zip(out, tone)]
    rise = RATE * 0.25
    return [x / len(chord) / 2 * min(1, i / rise, (n - i) / rise) for i, x in enumerate(out)]


def mix(track, sound, at, loud):
    end = min(len(track), at + len(sound))
    track[at:end] = [a + b * loud for a, b in zip(track[at:end], sound)]


def section(style, name, bar, drums, seed):
    """Vier Takte."""
    out, step, r = [0.0] * round(bar * 4), bar / 16, random.Random(seed)
    hits = (kick(), snare(), rush(0.06, 75, 5, 0.95)) if drums else None
    keep = {}
    for k, chord in enumerate(style["chords"]):
        notes = [style["root"] + 12 + c for c in chord]
        mix(out, pad(notes, bar / RATE), round(k * bar), 0.3 if name != "retro" else 0.1)
        for i, s in enumerate(style["pluck"]):
            note = notes[(i * 2 + k) % len(notes)] + (12 if name in ("retro", "froh", "ruhig") or i % 3 == 2 else 0)
            if note not in keep:
                keep[note] = saw(note, 0.9 if name == "ruhig" else 0.4, 3 if name == "ruhig" else 9, 0.3, name == "retro")
            mix(out, keep[note], round(k * bar + s * step), 0.26 * r.uniform(0.8, 1))
        if drums or name == "ruhig":
            low = saw(style["root"] - 12 + chord[0], min(0.3, step * 2 / RATE) if name != "ruhig" else 1.8, 5, 0.09, name == "retro")
            for s in style["bass"]:
                mix(out, low, round(k * bar + s * step), 0.75)
        if drums:
            for s in style["kick"]:
                mix(out, hits[0], round(k * bar + s * step), 0.85)
            for s in style["snare"]:
                mix(out, hits[1], round(k * bar + s * step), 0.5)
            for s in style["hat"]:
                mix(out, hits[2], round(k * bar + s * step), 0.2 if s % 4 == 2 else 0.12)
            if k == 3:
                for s in (13, 14, 15):
                    mix(out, hits[1], round(k * bar + s * step), 0.22 + 0.08 * (s - 13))
    return out


def make_music(name, seconds, target, bpm=None):
    if name not in STYLES:
        raise Fehler(f"Diese Musik gibt es nicht. Möglich: {', '.join(STYLES)}")
    if not 3 <= seconds <= 1800:
        raise Fehler("Musik dauert 3 bis 1800 Sekunden.")
    style = STYLES[name]
    bpm = float(bpm or style["bpm"])
    if not 60 <= bpm <= 180:
        raise Fehler("Das Tempo liegt zwischen 60 und 180 Schlägen pro Minute.")
    bar = 240 / bpm * RATE
    calm, full = section(style, name, bar, False, 1), section(style, name, bar, True, 2)
    need = round(seconds * RATE)
    # Bei kurzen Stuecken gleich voll los, sonst erst ruhig. Alle 32 Takte einmal Luft holen
    out, k = [], 0
    while len(out) < need:
        out += calm if seconds > 40 and k % 8 == 0 and name != "ruhig" else full
        k += 1
    out = out[:need]
    top = max(abs(x) for x in out) or 1
    target = Path(target)
    if target.suffix.lower() not in (".wav", ".mp3", ".m4a"):
        raise Fehler("Das Ziel endet auf .wav, .mp3 oder .m4a.")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="cutpilot-") as box:
        raw = Path(box) / "roh.wav"
        with wave.open(str(raw), "wb") as f:
            f.setparams((1, 2, RATE, 0, "NONE", ""))
            f.writeframes(array.array("h", [round(x / top * 28000) for x in out]).tobytes())
        ffmpeg("-y", "-i", raw, "-af", f"pan=stereo|c0=c0|c1=c0,stereowiden=delay=14:feedback=0.2:crossfeed=0.2:drymix=0.85,loudnorm=I=-16:TP=-1.5,"
               f"aresample={RATE},afade=t=out:st={max(0, seconds - min(2, seconds / 4))}:d={min(2, seconds / 4)}", "-t", str(seconds), target)
    beat = 60 / bpm
    return {"file": str(target), "seconds": seconds, "bpm": bpm, "beat_s": round(beat, 4), "bar_s": round(beat * 4, 4)}


def cmd_musik(a):
    if a.art == "liste":
        return show([{"art": k, "fuer": v["fuer"], "bpm": v["bpm"]} for k, v in STYLES.items()])
    target = Path(a.ziel).resolve() if a.ziel else Path.cwd() / f"musik-{a.art}.m4a"
    if target.exists() and not a.ersetzen:
        raise Fehler(f"{target.name} gibt es schon. Anderes --ziel oder --ersetzen angeben.")
    show(make_music(a.art, a.dauer, target, a.bpm))
