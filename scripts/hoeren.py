"""Gibt Claude ein Gehoer: Geraeusche erkennen, fertigen Ton pruefen, Regiebuch schreiben."""
import difflib
import hashlib
import json
import math
import re
import subprocess
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

from basis import HOME, Fehler, clock, ffmpeg, load, probe, run, save, workdir

MODEL = "https://huggingface.co/k2-fsa/sherpa-onnx-ced-mini-audio-tagging-2024-04-19/resolve/main/"
FILES = {"model.int8.onnx": "ff29f39f9fbe637f72535160e9d006d61d872fdab0fce838672265b9b38cf946",
         "class_labels_indices.csv": "cdd1049833c4b86127c2773ac0d14a2754b6a6d0d1798002ed5c66e699708429"}
STORE = HOME / "modelle" / "geraeusche"

# deutsche Gruppe: (Schwelle, Namen im Modell)
KINDS = {
    "Lachen": (0.25, ["Laughter", "Giggle", "Snicker", "Belly laugh", "Chuckle, chortle", "Baby laughter"]),
    "Schrei": (0.25, ["Screaming", "Shout", "Yell", "Children shouting", "Battle cry", "Whoop", "Bellow"]),
    "Jubel": (0.3, ["Cheering", "Applause", "Clapping", "Crowd"]),
    "Schuss oder Explosion": (0.3, ["Gunshot, gunfire", "Machine gun", "Explosion", "Boom", "Fusillade",
                                    "Artillery fire", "Cap gun", "Fireworks", "Firecracker"]),
    "Krachen": (0.3, ["Smash, crash", "Shatter", "Breaking", "Bang", "Thump, thud", "Slam"]),
    "Motor": (0.35, ["Race car, auto racing", "Accelerating, revving, vroom", "Skidding", "Tire squeal"]),
    "Schreck": (0.25, ["Gasp"]),
    "Husten": (0.3, ["Cough", "Sneeze", "Throat clearing"]),
    "Tippen": (0.4, ["Typing", "Computer keyboard"]),
    "Tier": (0.4, ["Dog", "Bark", "Cat", "Meow"]),
    "Telefon": (0.4, ["Telephone", "Ringtone", "Alarm", "Doorbell"]),
    "Rauschen": (0.35, ["Mains hum", "Static", "White noise", "Hum", "Buzz"]),
    "Gesang": (0.4, ["Singing", "Vocal music", "A capella"]),
    "Musik": (0.4, ["Music"]),
    "Sprache": (0.4, ["Speech", "Male speech, man speaking", "Female speech, woman speaking", "Conversation",
                      "Narration, monologue"]),
}
LONG = ("Musik", "Sprache", "Rauschen", "Gesang", "Tippen", "Motor")

CORE = r"""
import json, sys, wave
import numpy as np, sherpa_onnx as s
job = json.load(open(sys.argv[1], encoding="utf-8"))
tagger = s.AudioTagging(s.AudioTaggingConfig(
    model=s.AudioTaggingModelConfig(ced=job["model"], num_threads=2), labels=job["labels"], top_k=40))
out = []
with wave.open(job["wav"]) as f:
    rate, hop, size = f.getframerate(), f.getframerate(), 2 * f.getframerate()
    total, i = f.getnframes(), 0
    old = np.zeros(0, np.float32)
    while i * hop < total:
        data = np.frombuffer(f.readframes(hop), np.int16).astype(np.float32) / 32768
        window = np.concatenate([old, data])
        old = data
        if len(window) > rate // 2 and np.abs(window).max() > 0.004:
            st = tagger.create_stream()
            st.accept_waveform(rate, window)
            out.append([i, {e.name: round(float(e.prob), 2) for e in tagger.compute(st) if e.prob > 0.1}])
        i += 1
json.dump(out, open(sys.argv[2], "w", encoding="utf-8"))
"""


def get_model():
    STORE.mkdir(parents=True, exist_ok=True)
    for name, digest in FILES.items():
        target = STORE / name
        if target.is_file() and hashlib.sha256(target.read_bytes()).hexdigest() == digest:
            continue
        try:
            with urllib.request.urlopen(MODEL + name, timeout=300) as answer:
                data = answer.read()
        except urllib.error.URLError as e:
            raise Fehler(f"Das Geraeusch-Modell liess sich nicht laden: {e}") from None
        if hashlib.sha256(data).hexdigest() != digest:
            raise Fehler("Das geladene Geraeusch-Modell stimmt nicht mit dem erwarteten ueberein.")
        target.write_bytes(data)


def ready(python):
    return all((STORE / n).is_file() for n in FILES) and subprocess.run(
        [str(python), "-c", "import sherpa_onnx"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


def listen(video, python, track=0):
    """Geraeusche je Sekunde, zusammengefasst zu Ereignissen."""
    info = probe(video)
    if track >= info["audio_tracks"]:
        raise Fehler("Dieses Video hat keine passende Tonspur.")
    if not ready(python):
        raise Fehler("Die Geraeusch-Erkennung ist nicht installiert (einrichten --ton).")
    with tempfile.TemporaryDirectory() as tmp:
        wav, ask, answer = (Path(tmp) / n for n in ("ton.wav", "auftrag.json", "ergebnis.json"))
        ffmpeg("-i", Path(video).resolve(), "-map", f"0:a:{track}", "-af", "aresample=async=1:first_pts=0",
               "-ac", "1", "-ar", "16000", wav)
        ask.write_text(json.dumps({"model": "model.int8.onnx", "labels": "class_labels_indices.csv",
                                   "wav": str(wav)}), encoding="utf-8")
        run([python, "-c", CORE, ask, answer], cwd=STORE)
        seconds = load(answer)
    events, heard = [], {}
    for i, tags in seconds:
        for kind, (need, names) in KINDS.items():
            sure = max((tags.get(n, 0) for n in names), default=0)
            if sure < need:
                continue
            heard[kind] = heard.get(kind, 0) + 1
            # Fenster i umfasst die Sekunden i-1 bis i+1
            last = next((e for e in reversed(events) if e["type"] == kind), None)
            if last and i - 1 <= last["end"] + (3 if kind in LONG else 1):
                last["end"], last["sure"] = i + 1, max(last["sure"], sure)
            else:
                events.append({"type": kind, "start": max(0, i - 1), "end": i + 1, "sure": sure})
    total = max(1, info["duration"])
    result = {"duration": round(info["duration"], 1),
              "share": {k: f"{min(100, round(100 * n / total))} %" for k, n in sorted(heard.items(), key=lambda x: -x[1])},
              "events": sorted(events, key=lambda e: e["start"])}
    save(workdir(video) / "geraeusche.json", result)
    return result


def listen_brief(result):
    """Kurzfassung: seltene Ereignisse einzeln, Dauergeraeusche als Anteil."""
    rare = [e for e in result["events"] if e["type"] not in LONG]
    best = sorted(sorted(rare, key=lambda e: -e["sure"])[:60], key=lambda e: e["start"])
    out = {"share": result["share"],
           "events": [f"{clock(e['start'])}-{clock(e['end'])} {e['type']} ({e['sure']:.0%})" for e in best]}
    music = [e for e in result["events"] if e["type"] == "Musik" and e["end"] - e["start"] > 20]
    if music:
        out["music"] = [f"{clock(e['start'])}-{clock(e['end'])}" for e in music[:20]]
        out["hint"] = "Laengere Musik im Original. Ist sie fremd, kann YouTube das Video sperren."
    return out


# ------------------------------------------------------------ Hoertest

NUMBERS = {w: str(i) for names in ("null eins zwei drei vier fuenf sechs sieben acht neun zehn elf zwoelf",
                                   "zero one two three four five six seven eight nine ten eleven twelve")
           for i, w in enumerate(names.split())}
NUMBERS.update({"fünf": "5", "zwölf": "12"})


def bare(word):
    word = re.sub(r"\W+", "", word.lower())
    return NUMBERS.get(word, word)


def hearing_test(plan, words, transcribe):
    """Vergleicht, was gesagt werden soll, mit dem, was im fertigen Video zu verstehen ist."""
    want = [w for w in words if bare(w["w"])]
    if not want:
        raise Fehler("In diesem Plan wird nichts Erkanntes gesprochen. Zuerst text ausfuehren.")
    got = [bare(w["w"]) for w in transcribe(plan["output"])]
    a = [bare(w["w"]) for w in want]
    match = difflib.SequenceMatcher(None, a, got, autojunk=False)
    lost, close = [], 0
    for op, i1, i2, j1, j2 in match.get_opcodes():
        if op == "equal":
            continue
        there = " ".join(got[j1:j2])
        gone = []
        for w in want[i1:i2]:
            if any(difflib.SequenceMatcher(None, bare(w["w"]), g).ratio() > 0.6 for g in got[max(0, j1 - 1):j2 + 1]):
                close += 1
            else:
                gone.append(w)
        if gone:
            lost.append({"time": clock(gone[0]["s"]), "missing": " ".join(w["w"] for w in gone), "heard": there or "nichts"})
    missing = sum(len(x["missing"].split()) for x in lost)
    share = 1 - missing / len(want)
    verdict = "gut verstaendlich" if share >= 0.95 else "stellenweise schwer" if share >= 0.85 else "schlecht verstaendlich"
    return {"understood": f"{share:.0%}", "verdict": verdict, "lost": lost[:30],
            "hint": "Musik oder Sounds an diesen Stellen leiser machen oder den Schnitt pruefen." if lost else
            "Alle Worte sind auch im fertigen Video zu erkennen."}


# ------------------------------------------------------------ Regiebuch

def script_book(video, cuts):
    """Alles Bekannte auf einer Zeitachse, damit einmal Lesen reicht."""
    work, info = workdir(video), probe(video)
    size = 10 if info["duration"] < 1800 else 20 if info["duration"] < 5400 else 30
    rows = {}

    def put(t, what):
        rows.setdefault(int(t // size), []).append((t, what))

    used = []
    if (work / "text.json").is_file():
        used.append("Text")
        line = []
        for w in load(work / "text.json")["words"]:
            if line and (w["s"] - line[-1]["e"] > 0.8 or len(line) >= 16 or int(w["s"] // size) != int(line[0]["s"] // size)):
                put(line[0]["s"], f'"{" ".join(x["w"] for x in line)}"')
                line = []
            line.append(w)
        if line:
            put(line[0]["s"], f'"{" ".join(x["w"] for x in line)}"')
    if (work / "geraeusche.json").is_file():
        used.append("Geraeusche")
        for e in load(work / "geraeusche.json")["events"]:
            if e["type"] not in ("Sprache",):
                put(e["start"], f"[{e['type']}{'' if e['end'] - e['start'] <= 4 else ' bis ' + clock(e['end'])}]")
    if (work / "analyse.json").is_file():
        used.append("Lautstaerke")
        for m in load(work / "analyse.json")["loud_moments"]:
            put(m["t"], f"[LAUT +{m['louder_db']:.0f} dB]")
    if (work / "momente.json").is_file():
        used.append("Spielmomente")
        for e in load(work / "momente.json")["events"]:
            put(e["t"], f"[{e['type'].upper()}: {e['read']}]")
    for t in cuts:
        put(t, "[Bildwechsel]")
    lines = []
    last = max(0, math.ceil(info["duration"] / size) - 1)
    for i in range(last + 1):
        if i in rows:
            parts = [f"{clock(t)} {what}" if n and t - items[0][0] > 1 else what
                     for items in [sorted(rows[i])] for n, (t, what) in enumerate(items)]
            lines.append(f"{clock(sorted(rows[i])[0][0])}  " + " | ".join(parts))
        elif lines and lines[-1].endswith("nichts Auffaelliges"):
            lines[-1] = re.sub(r"^(\S+?)(?:-\S+)?  .*", rf"\1-{clock(min(info['duration'], (i + 1) * size))}  nichts Auffaelliges", lines[-1])
        else:
            lines.append(f"{clock(i * size)}-{clock(min(info['duration'], (i + 1) * size))}  nichts Auffaelliges")
    target = work / "regiebuch.txt"
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    missing = [n for n, f in (("text", "text.json"), ("geraeusche", "geraeusche.json"), ("analyse", "analyse.json"))
               if not (work / f).is_file()]
    return {"read_this": str(target), "lines": len(lines), "contains": used,
            **({"not_yet_done": missing} if missing else {})}
