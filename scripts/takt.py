"""Tempo und Schlaege eines Musikstuecks finden und Montagen darauf schneiden."""
from basis import Fehler


def grid(rise, step):
    """Schaetzt Tempo und Lage der Schlaege aus den Einsaetzen."""
    n = len(rise)
    if n * step < 6:
        raise Fehler("Das Stueck ist zu kurz, um einen Takt zu finden.")
    mean = sum(rise) / n
    x = [max(0.0, v - mean) for v in rise[:int(120 / step)]]
    power = sum(v * v for v in x) or 1

    def alike(lag):
        """Aehnlichkeit mit sich selbst, um lag Schritte verschoben (lag darf krumm sein)."""
        low, part = int(lag), lag - int(lag)
        a = sum(p * q for p, q in zip(x, x[low:]))
        b = sum(p * q for p, q in zip(x, x[low + 1:]))
        return (a * (1 - part) + b * part) / power

    best, beat = -1.0, None
    lag = 60 / 190 / step
    while lag <= 60 / 65 / step:
        bpm = 60 / (lag * step)
        # auch die doppelte und vierfache Laenge muss passen; mittlere Tempi sind wahrscheinlicher
        score = (alike(lag) + 0.7 * alike(2 * lag) + 0.4 * alike(4 * lag)) * (1 - abs(bpm - 118) / 260)
        if score > best:
            best, beat = score, lag
        lag += 0.25
    # Tempo ueber viele Schlaege genauer bestimmen
    fine = max((alike(8 * (beat + d / 40)), beat + d / 40) for d in range(-10, 11))
    beat = fine[1] if 8 * beat < len(x) * 0.7 else beat
    count = int((n - 1) / beat)
    shift = max((sum(rise[min(n - 1, round(p / 2 + k * beat))] for k in range(count)), p / 2)
                for p in range(int(2 * beat)))[1]
    # Gerade durch die wirklichen Einsaetze legen, sonst laeuft der Takt ueber Minuten weg
    for reach in (3, 2):
        pairs = []
        for k in range(count + 1):
            near = range(max(0, round(shift + k * beat) - reach), min(n, round(shift + k * beat) + reach + 1))
            top = max(near, key=lambda i: rise[i], default=None)
            if top is not None and rise[top] > 2 * mean:
                pairs.append((k, top, rise[top]))
        if len(pairs) < 8:
            break
        w = sum(v for _, _, v in pairs)
        mk, mi = sum(k * v for k, _, v in pairs) / w, sum(i * v for _, i, v in pairs) / w
        spread = sum(v * (k - mk) ** 2 for k, _, v in pairs)
        slope = sum(v * (k - mk) * (i - mi) for k, i, v in pairs) / spread
        if abs(slope / beat - 1) > 0.03:
            break
        beat, shift = slope, mi - slope * mk
        count = int((n - 1 - shift) / beat)
    length = beat * step
    # der Pegel steigt erst nach dem Einsatz, darum einen Schritt zurueck addieren
    beats = [round((shift + k * beat + 1) * step, 3) for k in range(count + 1) if (shift + k * beat + 1) < n]
    # Die Eins im Takt: jeder vierte Schlag mit den staerksten Einsaetzen
    first = max(range(4), key=lambda o: sum(rise[min(n - 1, round(shift + k * beat))] for k in range(o, count, 4)))
    return {"bpm": round(60 / length, 1), "beats": beats, "bars": beats[first::4], "sure": round(best / 2.1, 2)}


def montage(found, moments, length, per_cut, music_start, lead):
    """Legt jeden Moment so, dass er genau auf einen Schlag faellt."""
    beats = [b - music_start for b in found["beats"] if b >= music_start - 0.02]
    if len(beats) < per_cut + 1:
        raise Fehler("Zu wenig Schlaege fuer eine Montage.")
    edges = [0.0] + [b for b in beats[per_cut::per_cut] if b <= length + 0.6 * per_cut * (beats[1] - beats[0])]
    if len(edges) < 2:
        raise Fehler("Die Montage ist kuerzer als ein Schnitt. Laenge oder Schlaege pro Schnitt aendern.")
    slots = list(zip(edges, edges[1:]))
    out = []
    for (a, b), m in zip(slots, moments):
        # der Hoehepunkt liegt auf einem Schlag innerhalb des Stuecks, meist im ersten Drittel
        inside = [x for x in beats if a + 0.05 < x < b - 0.1] or [a + (b - a) * lead]
        hit = min(inside, key=lambda x: abs(x - (a + (b - a) * lead)))
        out.append({"start": m - (hit - a), "length": b - a, "hit": hit - a})
    return out
