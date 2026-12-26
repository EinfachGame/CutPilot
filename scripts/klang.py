"""Eingebaute Soundeffekte, komplett selbst berechnet und damit frei benutzbar."""
import array
import math
import random
import wave

from basis import HOME, RATE, Fehler

NAMES = {
    "whoosh": "Vorbeiziehen, fuer Zooms und Uebergaenge", "whoosh_long": "langsames Vorbeiziehen",
    "pop": "Text ploppt auf", "click": "kurzer Klick", "ding": "helle Glocke, richtige Idee",
    "boom": "tiefer Schlag", "hit": "harter Treffer", "riser": "Spannung steigt, 2 s",
    "success": "Sieg", "fail": "Niederlage", "error": "falsch, Summer", "glitch": "Bildstoerung",
    "shutter": "Kamera, Standbild", "tick": "Uhr, Zaehler",
    "coin": "Muenze eingesammelt", "levelup": "Aufstieg", "laser": "Laser", "jump": "Sprung", "powerdown": "Kraft weg",
    "heartbeat": "Herzschlag, 2 Schlaege", "drumroll": "Trommelwirbel, 1,6 s", "bassdrop": "Bass faellt ab", "sparkle": "Glitzern",
    "swipe": "schnelles Wischen", "typing": "Tippen, 1 s", "alarm": "Alarm", "rewind": "Zurueckspulen", "whistle": "Pfiff nach unten",
    "notification": "Nachricht", "explosion": "Explosion",
}


def noise(n, seed):
    r = random.Random(seed)
    return [r.uniform(-1, 1) for _ in range(n)]


def band(data, freq, q=1.0):
    """Bandpass mit wandernder Frequenz (freq ist eine Funktion von 0 bis 1)."""
    low = mid = 0.0
    out, n = [], len(data)
    for i, x in enumerate(data):
        g = 2 * math.sin(math.pi * min(freq(i / n), RATE / 7) / RATE)
        low += g * mid
        mid += g * (x - low - mid / q)
        out.append(mid)
    return out


def tone(n, freq, shape=math.sin):
    phase, out = 0.0, []
    for i in range(n):
        phase += 2 * math.pi * freq(i / RATE) / RATE
        out.append(shape(phase))
    return out


def fall(n, speed, attack=0.002):
    return [min(1, i / RATE / attack) * math.exp(-i / RATE * speed) for i in range(n)]


def times(a, b):
    return [x * y for x, y in zip(a, b)]


def add(*parts):
    out = [0.0] * max(len(p) for p in parts)
    for p in parts:
        for i, x in enumerate(p):
            out[i] += x
    return out


def later(data, seconds):
    return [0.0] * int(seconds * RATE) + data


def bell(freq, long, speed=5):
    n = int(long * RATE)
    return add(*[[x * v for x in times(tone(n, lambda t, k=k: freq * k), fall(n, speed * (1 + k / 3)))]
                 for k, v in ((1, .6), (2.01, .25), (3.02, .12), (4.2, .06))])


def square(p):
    return 0.5 if math.sin(p) > 0 else -0.5


def make(name):
    s = lambda t: int(t * RATE)  # noqa: E731
    if name in ("whoosh", "whoosh_long"):
        n = s(0.45 if name == "whoosh" else 1.1)
        swell = [math.sin(math.pi * (i / n) ** 0.7) ** 2 for i in range(n)]
        return times(band(noise(n, 1), lambda p: 300 + 3200 * math.sin(math.pi * p) ** 2, 1.4), swell)
    if name == "pop":
        n = s(0.12)
        return times(tone(n, lambda t: 380 + 5200 * t), fall(n, 38, 0.003))
    if name == "click":
        n = s(0.03)
        return times(add(noise(n, 2), tone(n, lambda t: 2400)), fall(n, 220, 0.0004))
    if name == "tick":
        n = s(0.05)
        return times(tone(n, lambda t: 1750), fall(n, 120, 0.0005))
    if name == "ding":
        return bell(1318.5, 1.3, 4)
    if name == "boom":
        n = s(1.4)
        return add(times(tone(n, lambda t: 38 + 75 * math.exp(-t * 14)), fall(n, 3.2)),
                   [x * 0.35 for x in times(band(noise(s(.2), 3), lambda p: 500 - 350 * p), fall(s(.2), 22))])
    if name == "hit":
        n = s(0.35)
        return add(times(tone(n, lambda t: 60 + 160 * math.exp(-t * 40)), fall(n, 12)),
                   [x * 0.8 for x in times(band(noise(s(.12), 4), lambda p: 2200 - 1500 * p), fall(s(.12), 40, 0.0005))])
    if name == "riser":
        n = s(2)
        up = [(i / n) ** 2.2 * min(1, (n - i) / (0.02 * RATE)) for i in range(n)]
        return times(add(band(noise(n, 5), lambda p: 300 + 5000 * p * p, 2),
                         [x * 0.3 for x in tone(n, lambda t: 160 * 2 ** (t * 1.5))]), up)
    if name == "success":
        return add(*[later(bell(f, 0.9, 6), i * 0.1) for i, f in enumerate((523.3, 659.3, 784, 1046.5))])
    if name == "fail":
        return add(*[later(times([x * .8 for x in tone(s(.34), lambda t, f=f: f * (1 + .012 * math.sin(35 * t)), square)],
                                 fall(s(.34), 3.5, 0.01)), i * 0.3) for i, f in enumerate((311, 277, 233))])
    if name == "error":
        one = [x * min(1, i / 200, (s(.16) - i) / 200) for i, x in enumerate(tone(s(.16), lambda t: 145, square))]
        return add(one, later(one, 0.21))
    if name == "glitch":
        r, out = random.Random(6), []
        while len(out) < s(0.45):
            n, freq = r.randint(300, 1900), r.choice((90, 220, 880, 1900, 3300))
            part = tone(n, lambda t, freq=freq: freq, square) if r.random() < 0.6 else noise(n, r.random())
            out += part if r.random() < 0.8 else [0.0] * n
        return out
    if name == "shutter":
        n = s(0.05)
        one = times(band(noise(n, 7), lambda p: 3800, 1.2), fall(n, 90, 0.0005))
        return add(one, later([x * 0.8 for x in one], 0.09))
    if name == "coin":
        return add(times([x * .7 for x in tone(s(.08), lambda t: 988, square)], fall(s(.08), 6)),
                   later(times([x * .7 for x in tone(s(.45), lambda t: 1319, square)], fall(s(.45), 8)), 0.08))
    if name == "levelup":
        return add(*[later(times([x * .7 for x in tone(s(.2), lambda t, f=f: f, square)], fall(s(.2), 9)), i * 0.075)
                     for i, f in enumerate((392, 523, 659, 784, 1047, 1319))])
    if name == "laser":
        n = s(0.3)
        return times(tone(n, lambda t: 180 + 2400 * math.exp(-t * 13), square), fall(n, 9))
    if name == "jump":
        n = s(0.22)
        return times(tone(n, lambda t: 260 + 2600 * t, square), fall(n, 9))
    if name == "powerdown":
        n = s(0.9)
        return times(tone(n, lambda t: 620 * 2 ** (-t * 3) * (1 + .03 * math.sin(50 * t)), square), fall(n, 2.2, 0.01))
    if name == "heartbeat":
        one = times(tone(s(.22), lambda t: 45 + 50 * math.exp(-t * 30)), fall(s(.22), 16, 0.006))
        beat = add(one, later([x * .7 for x in one], .19))
        return add(beat, later(beat, .85))
    if name == "drumroll":
        out, t, k = [0.0] * s(1.75), 0.0, 0
        while t < 1.6:
            one = times(band(noise(s(.05), 20 + k % 5), lambda p: 1500, .9), fall(s(.05), 55, 0.0005))
            loud, at = .35 + .65 * (t / 1.6) ** 2, s(t)
            for i, x in enumerate(one):
                out[at + i] += x * loud
            t, k = t + .045, k + 1
        return out
    if name == "bassdrop":
        n = s(1.8)
        return times(tone(n, lambda t: 30 + 130 * math.exp(-t * 1.9)), fall(n, 1.3, 0.01))
    if name == "sparkle":
        r = random.Random(9)
        return add(*[later([x * .5 for x in bell(r.choice((1568, 1760, 2093, 2349, 2637, 3136)), .5, 9)], i * 0.055) for i in range(12)])
    if name == "swipe":
        n = s(0.18)
        return times(band(noise(n, 11), lambda p: 1200 + 5200 * p, 1.6), [math.sin(math.pi * i / n) ** 1.5 for i in range(n)])
    if name == "typing":
        r = random.Random(12)
        return add(*[later([x * r.uniform(.5, 1) for x in times(band(noise(s(.03), k), lambda p: 2600, 1), fall(s(.03), 150, .0004))],
                           k * .1 + r.uniform(0, .04)) for k in range(10)])
    if name == "alarm":
        n = s(1.2)
        return [x * .6 * min(1, (n - i) / 600) for i, x in enumerate(tone(n, lambda t: 880 if t % .3 < .15 else 660, square))]
    if name == "rewind":
        n = s(0.9)
        return times(add(tone(n, lambda t: 500 + 1500 * t + 380 * math.sin(75 * t)), [x * .3 for x in band(noise(n, 13), lambda p: 3000)]),
                     [min(1, i / 1500, (n - i) / 1500) for i in range(n)])
    if name == "whistle":
        n = s(1.1)
        return times(tone(n, lambda t: 1900 - 1150 * (t / 1.1) ** 1.4 + 14 * math.sin(36 * t)), [min(1, i / 1200, (n - i) / 5000) for i in range(n)])
    if name == "notification":
        return add(bell(784, .5, 8), later(bell(1175, .8, 6), .11))
    if name == "explosion":
        n = s(1.6)
        return add(times(band(noise(n, 14), lambda p: 1400 * (1 - p) ** 3 + 60, .8), fall(n, 3)),
                   times(tone(n, lambda t: 32 + 70 * math.exp(-t * 9)), fall(n, 4)))
    raise Fehler(f"Den Soundeffekt {name!r} gibt es nicht. Möglich: {', '.join(NAMES)}")


def effect_file(name):
    if name not in NAMES:
        raise Fehler(f"Den Soundeffekt {name!r} gibt es nicht. Möglich: {', '.join(NAMES)}")
    target = HOME / "sfx" / f"{name}.wav"
    if not target.is_file():
        data = make(name)
        top = max(abs(x) for x in data) or 1
        end = min(400, len(data) // 4)
        data = [x / top * 0.8 * min(1, (len(data) - i) / end) for i, x in enumerate(data)]
        target.parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(target), "wb") as out:
            out.setparams((2, 2, RATE, 0, "NONE", ""))
            out.writeframes(array.array("h", [round(x * 32767) for x in data for _ in (0, 1)]).tobytes())
    return target
