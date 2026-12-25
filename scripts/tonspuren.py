"""Mehrere Tonspuren: Mikrofon finden, Spiel und Stimme mischen, Spiel unter der Stimme leiser."""
import array
import hashlib
import math
import operator
import os
import re
import subprocess
import sys
import time

from basis import RATE, Fehler, ffmpeg, load, probe, save, tool, workdir

MIC = re.compile(r"\bmi(c|k)|mikro|micro|voice|stimme|sprach|headset", re.I)
GAIN = 6  # so weit liegt das Spiel ausserhalb der Sprache unter der Stimme


def read_pcm(source, track, rate=8000, start=None, length=None):
    cut = [] if start is None else ["-ss", f"{start:.2f}", "-t", f"{length:.2f}"]
    return [tool("ffmpeg"), "-v", "error", "-nostdin", *cut, "-i", str(source), "-map", f"0:a:{track}", "-ac", "1",
            "-ar", str(rate), "-f", "s16le", "-"]


def levels(source, track, step=0.1):
    """Lautstaerke in dB pro 0,1 Sekunde."""
    rate = 8000
    size = int(rate * step)
    out = []
    with subprocess.Popen(read_pcm(source, track, rate), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as p:
        while True:
            raw = p.stdout.read(size * 2)
            if len(raw) < size * 2:
                break
            a = array.array("h", raw)
            if sys.byteorder == "big":
                a.byteswap()
            power = sum(map(operator.mul, a, a)) / size
            out.append(max(-70.0, 10 * math.log10(max(power, 1e-3) / 32768 ** 2)))
    if p.returncode:
        raise Fehler("Die Tonspur konnte nicht gelesen werden.")
    return out


def at(db, share):
    ordered = sorted(db)
    return ordered[min(len(ordered) - 1, int(len(ordered) * share))] if ordered else -70.0


def alike(source, one, two, spots):
    """Steckt Spur one in Spur two? 1 = dieselben Schwingungen, 0 = nichts gemeinsam."""
    best = 0.0
    for t in spots:
        a, b = (array.array("h", subprocess.run(read_pcm(source, k, 8000, t, 1), stdout=subprocess.PIPE,
                                                stderr=subprocess.DEVNULL).stdout) for k in (one, two))
        n = min(len(a), len(b))
        if n < 4000:
            continue
        a, b = a[:n], b[:n]
        size = math.sqrt(sum(map(operator.mul, a, a)) * sum(map(operator.mul, b, b)))
        if size:
            best = max(best, abs(sum(map(operator.mul, a, b))) / size)
    return best


def loudest(db, count=5):
    order = sorted(range(0, max(1, len(db) - 10), 10), key=lambda i: -sum(db[i:i + 10]))
    return [i / 10 for i in order[:count]]


def roles(video):
    """Welche Spur ist was? Das Ergebnis wird gemerkt."""
    info = probe(video)
    count = info["audio_tracks"]
    if count < 2:
        return {"mic": None, "others": [], "use": 0, "tracks": count}
    store = workdir(video) / "tonspuren.json"
    if store.is_file():
        old = load(store)
        if old.get("tracks") == count and old.get("duration") == info["duration"]:
            return old
    titles = info["audio_titles"]
    all_db = [levels(video, k) for k in range(count)]
    live = [k for k in range(count) if at(all_db[k], .98) > -55]
    named = [k for k in live if MIC.search(titles[k])]
    # Ein Mikrofon ist oft still und dann deutlich lauter, ein Spiel laeuft durch
    spread = {k: at(all_db[k], .95) - at(all_db[k], .2) for k in live}
    mic = named[0] if named else max(live, key=spread.get, default=None)
    if mic is not None and not named and (spread[mic] < 14 or len(live) < 2):
        mic = None
    result = {"tracks": count, "duration": info["duration"], "titles": titles, "mic": mic, "others": [], "use": 0,
              "silent": [k for k in range(count) if k not in live]}
    if mic is None:
        result["use"] = live[0] if live else 0
    else:
        spots = loudest(all_db[mic])
        whole = [k for k in live if k != mic and alike(video, mic, k, spots) > 0.35]
        for k in live:
            if k == mic or k in whole:
                continue
            if all(alike(video, k, o, loudest(all_db[k])) < 0.6 for o in result["others"]):
                result["others"].append(k)
        result["whole"] = whole
        result["use"] = whole[0] if whole else mic
        voice = at(all_db[mic], .95)
        result["gain"] = {str(k): round(min(6, max(-24, voice - GAIN - at(all_db[k], .9))), 1) for k in result["others"]}
    store.parent.mkdir(parents=True, exist_ok=True)
    save(store, result)
    return result


def words_for(got):
    """Kurze Beschreibung fuer Claude und die Person."""
    if got["tracks"] < 2:
        return None
    if got["mic"] is None:
        return f"{got['tracks']} Tonspuren, kein Mikrofon erkannt. Benutzt wird Spur {got['use']}."
    if got["others"]:
        rest = ", ".join(str(k) for k in got["others"])
        return (f"Mikrofon ist Spur {got['mic']}, Spiel ist Spur {rest}. Beide werden gemischt, das Spiel wird unter der "
                "Stimme leiser. Anders gewuenscht: mix im Plan.")
    return f"Mikrofon ist Spur {got['mic']}. Fuers Video wird Spur {got['use']} benutzt, dort ist die Stimme schon drin."


def mixdown(video, wish=None):
    """Mischt Stimme und Spiel fuer die ganze Aufnahme in eine Datei auf derselben Zeitachse."""
    got = roles(video)
    wish = wish if isinstance(wish, dict) else {}
    count = got["tracks"]
    mic = wish.get("voice", got["mic"])
    others = wish.get("game", got["others"])
    others = [others] if isinstance(others, int) else list(others)
    if mic is None or not others:
        return None
    for k in [mic, *others]:
        if not isinstance(k, int) or isinstance(k, bool) or not 0 <= k < count:
            raise Fehler(f"mix: Tonspur {k} gibt es nicht (vorhanden: 0 bis {count - 1}).")
    extra, duck = float(wish.get("game_db", 0)), wish.get("duck", True)
    gains = [got.get("gain", {}).get(str(k), 0) + extra for k in others]
    source = probe(video)["file"]
    key = hashlib.sha1(repr((source, got["duration"], mic, others, gains, duck, 2)).encode()).hexdigest()[:10]
    target = workdir(video) / f"mischung-{key}.flac"
    if target.is_file():
        return target
    line = "aresample=async=1:first_pts=0,aformat=sample_fmts=fltp:channel_layouts=stereo"
    parts = [f"[0:a:{k}]aresample={RATE},{line},volume={g:.1f}dB[g{i}]" for i, (k, g) in enumerate(zip(others, gains))]
    parts.append(f"[0:a:{mic}]aresample={RATE},{line},asplit=2[m][key]")
    bed = "[g0]" if len(others) == 1 else "".join(f"[g{i}]" for i in range(len(others))) + \
        f"amix=inputs={len(others)}:normalize=0:duration=longest,"
    if len(others) == 1:
        bed += "anull,"
    parts.append(bed + "apad[bed]" if not duck else bed + "apad[raw]")
    if duck:
        parts.append("[key]apad[k];[raw][k]sidechaincompress=threshold=0.02:ratio=5:attack=15:release=350[bed]")
    else:
        parts.append("[key]anullsink")
    parts.append("[m]apad[mm];[mm][bed]amix=inputs=2:normalize=0,alimiter=limit=0.95:level=0[out]")
    ffmpeg("-i", source, "-filter_complex", ";".join(parts), "-map", "[out]", "-t", f"{got['duration']:.3f}",
           "-c:a", "flac", "-f", "flac", "-y", target.with_suffix(".neu"))
    os.replace(target.with_suffix(".neu"), target)  # erst ganz fertig, dann benutzen
    for old in target.parent.glob("mischung-*"):
        if old != target and time.time() - old.stat().st_mtime > 2 * 86400:
            old.unlink()
    return target


def mixed_tracks(video, wish=None):
    """Die Spuren, die mixdown mischt, zuerst die Stimme."""
    got, wish = roles(video), wish if isinstance(wish, dict) else {}
    others = wish.get("game", got["others"])
    return [wish.get("voice", got["mic"]), *([others] if isinstance(others, int) else others)]
