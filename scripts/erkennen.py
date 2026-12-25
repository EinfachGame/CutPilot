"""Facecam und Spielmomente finden, beliebte YouTube-Stellen, Ordner ueberwachen."""
import json
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
from pathlib import Path

from basis import HOME, Fehler, clock, fetch, load, probe, run, save, seconds, tool, workdir
from effekte import rect

HERE = Path(__file__).resolve().parent
VIDEOS = {".mp4", ".mkv", ".mov", ".webm", ".flv", ".ts", ".avi", ".m4v"}


def ask_core(python, task, job):
    if subprocess.run([str(python), "-c", "import cv2, rapidocr"], stdout=subprocess.DEVNULL,
                      stderr=subprocess.DEVNULL).returncode:
        raise Fehler("Die Bilderkennung ist nicht installiert (einrichten --bild).")
    with tempfile.TemporaryDirectory() as tmp:
        ask, answer = Path(tmp) / "auftrag.json", Path(tmp) / "ergebnis.json"
        ask.write_text(json.dumps(job), encoding="utf-8")
        # im Modellordner starten: OpenCV kommt auf Windows nicht mit Umlauten in Pfaden klar
        run([python, "-B", HERE / "bildkern.py", task, ask, answer], cwd=HERE.parent / "modelle")
        got = load(answer)
    if got.get("error"):
        raise Fehler(got["error"])
    return got


def basics(video):
    info = probe(video)
    if not info["has_video"] or info["still"]:
        raise Fehler("Das ist kein Video.")
    return info, {"ffmpeg": tool("ffmpeg"), "video": info["file"], "width": info["width"], "height": info["height"]}


def find_cam(video, python, start, end):
    info, job = basics(video)
    a = seconds(start)
    b = min(seconds(end) if end else info["duration"], info["duration"])
    if b <= a:
        raise Fehler("Das Ende muss nach dem Anfang liegen.")
    times = [a + (b - a) * (i + 0.5) / 24 for i in range(24)]
    got = ask_core(python, "gesicht", {**job, "times": times, "model": "gesicht-yunet.onnx"})
    save(workdir(video) / "facecam.json", got)
    return got, times


def parse_area(text):
    if not text:
        return [0, 0, 1, 1]
    try:
        return rect([float(v) for v in text.replace(";", ",").split(",")], "bereich")
    except ValueError:
        raise Fehler("bereich sieht so aus: 0.2,0.1,0.6,0.4") from None


def find_events(video, python, game, words, pattern, area, step, need):
    info, job = basics(video)
    step = step or max(1.0, min(1.8, info["duration"] / 700), info["duration"] / 2000)
    job.update(area=parse_area(area), step=round(max(0.25, step), 3))
    if pattern:
        if not Path(pattern).is_file():
            raise Fehler(f"Vorlage nicht gefunden: {pattern}")
        got = ask_core(python, "vorlage", {**job, "pattern": str(Path(pattern).resolve()), "need": need})
    else:
        lists = load(HERE / "spiele.json")
        if (HOME / "spiele.json").is_file():
            lists.update(load(HOME / "spiele.json"))
        if game not in lists:
            raise Fehler(f"Fuer {game!r} gibt es keine Wortliste. Moeglich: {', '.join(lists)}. Oder --worte nutzen.")
        wanted = {"gesucht": [w.strip() for w in words.split(",") if w.strip()]} if words else lists[game]
        extra = []
        analysis = workdir(video) / "analyse.json"
        if step > 1.2 and analysis.is_file():
            extra = [t for m in load(analysis)["loud_moments"] for t in (m["t"] + 0.5, m["t"] + 1.5)
                     if t < info["duration"]]
        got = ask_core(python, "schrift", {**job, "words": wanted, "extra": extra,
                                             "side": 480 if info["duration"] / step > 900 else 640})
    hits = got["hits"]
    events = []
    for h in hits:
        last = next((e for e in reversed(events) if (e["type"], e["word"]) == (h["type"], h["word"])), None)
        if last and h["t"] - last["until"] <= max(4, 2.5 * step):
            last["until"] = h["t"]
        else:
            events.append({"t": h["t"], "until": h["t"], "type": h["type"], "word": h["word"], "read": h["read"]})
    for e in events:
        e["time"] = clock(e["t"])
    result = {"events": events, "looked_every_s": round(step, 2), "pictures_checked": got["looked"]}
    if got.get("fixed"):
        result["ignored"] = f"Steht dauerhaft in der Anzeige, darum weggelassen: {', '.join(got['fixed'])}"
    if pattern and any(e["until"] - e["t"] > 12 for e in events):
        result["hint"] = ("Der Ausschnitt steht teils lange im Bild, dort koennen mehrere Ereignisse zusammenfallen. "
                          "Mit --bereich eingrenzen oder einen eindeutigeren Ausschnitt nehmen.")
    if step > 2:
        result["hint"] = "Grob abgesucht. Kurze Einblendungen koennen fehlen, --schritt 1 sucht genauer."
    save(workdir(video) / "momente.json", result)
    return result


def follow_number(video, python, area, name, step):
    """Zahl in der Spielanzeige ueber die Zeit. Erst was zweimal hintereinander zu lesen war, zaehlt."""
    info, job = basics(video)
    step = step or (0.5 if info["duration"] < 1200 else 1.0 if info["duration"] < 5400 else 2.0)
    seen = ask_core(python, "zahl", {**job, "area": parse_area(area), "step": max(0.1, step)})["seen"]
    read = [(t, v) for t, v in seen if v is not None]
    now, changes, first = None, [], None
    for (t, v), (t2, v2) in zip(read, read[1:]):
        if v != v2 or v == now or t2 - t > 4 * step + 0.01:
            continue
        if now is None:
            first = v
        else:
            changes.append({"t": t, "time": clock(t), "from": now, "to": v})
        now = v
    result = {"name": name, "start": first, "end": now, "changes": changes,
              "readable": f"{100 * len(read) / max(1, len(seen)):.0f} %", "looked_every_s": step}
    if len(read) < 0.5 * len(seen):
        result["hint"] = "Oft nicht lesbar. Den Bereich enger um die Zahl legen und mit standbild pruefen."
    work = workdir(video)
    store = load(work / "anzeigen.json") if (work / "anzeigen.json").is_file() else {}
    save(work / "anzeigen.json", {**store, name: result})
    return result


def track(video, python, start, end, area, name, rate, need):
    info, job = basics(video)
    a = seconds(start)
    b = min(seconds(end) if end else a + 10, info["duration"])
    if not 0.2 <= b - a <= 300:
        raise Fehler("Verfolgen geht fuer 0,2 bis 300 Sekunden am Stueck.")
    got = ask_core(python, "spur", {**job, "start": a, "end": b, "area": parse_area(area), "rate": rate, "need": need,
                                    "model": "verfolger-vittrack.onnx"})
    work = workdir(video)
    if not name:
        n = 1
        while (work / f"spur-{n}.json").exists():
            n += 1
        name = f"spur-{n}"
    target = work / f"{Path(name).stem}.json"
    save(target, {"video": info["file"], "points": got["points"]})
    points = got["points"]
    result = {"track": str(target), "from": points[0][0], "to": points[-1][0],
              "weakest": min(p[5] for p in points), "lost": got["lost"] or "nein", "found_again": got["repaired"]}
    return result, points


RVM = ("https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_mobilenetv3_fp32.onnx",
       "88d4531297118f595bf2fd60f6f566aec2e559393802d1f436c380f0cbbd2828")


def cut_person(video, python, start, end, area, target, height):
    info, job = basics(video)
    a = seconds(start)
    b = min(seconds(end) if end else info["duration"], info["duration"])
    if not 0.1 <= b - a <= 180:
        raise Fehler("Freistellen geht fuer hoechstens 3 Minuten am Stueck, bitte --von und --bis angeben.")
    model = HOME / "modelle" / "freistellen.onnx"
    fetch(RVM[0], model, RVM[1])
    spot = parse_area(area)
    target = Path(target).resolve() if target else workdir(video) / f"frei-{a:.0f}-{b:.0f}.mov"
    if target.suffix.lower() != ".mov" or target == Path(info["file"]):
        raise Fehler("Das Ziel endet auf .mov, nur so bleibt die Durchsichtigkeit erhalten.")
    target.parent.mkdir(parents=True, exist_ok=True)
    got = ask_core(python, "freistellen", {**job, "start": a, "end": b, "area": spot, "target": str(target),
                                           "model": str(model), "rate": min(60, round(info["fps"], 3)),
                                           "scale": min(1.0, height / (info["height"] * spot[3]))})
    result = {"file": str(target), "seconds": round(b - a, 2), "size": got["size"], "person_share": f"{got['covered']:.0%}",
              "size_mb": round(target.stat().st_size / 1e6, 1)}
    if got["covered"] < 0.02:
        result["hint"] = "Es wurde kaum eine Person gefunden. Das geht nur mit echten Menschen, nicht mit Spielfiguren."
    return result


# ------------------------------------------------------------ Beliebte Stellen

def popular(link, python, file, offset, count):
    if file:
        data = load(file)
    else:
        host = (urllib.parse.urlsplit(link).hostname or "").lower()
        if host not in ("youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"):
            raise Fehler("Bitte einen YouTube-Link angeben.")
        if subprocess.run([str(python), "-c", "import yt_dlp"], stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL).returncode:
            raise Fehler("Dafuer fehlt ein Baustein (einrichten --youtube).")
        # Nur die Angaben zum Video, das Video selbst wird nicht geladen.
        try:
            out, _ = run([python, "-m", "yt_dlp", "--skip-download", "--no-playlist", "--no-warnings", "-J", "--", link])
        except Fehler as e:
            raise Fehler("YouTube hat die Abfrage abgelehnt oder das Video ist nicht oeffentlich. Spaeter noch einmal "
                         f"versuchen oder die Kurve auf der Videoseite ablesen. Meldung: {str(e)[-200:]}") from None
        data = json.loads(out)
    heat = data.get("heatmap") or []
    if not heat:
        return {"title": data.get("title"), "moments": [],
                "hint": "YouTube zeigt fuer dieses Video keine Wiederholungen. Meist fehlen noch Aufrufe."}
    values = [float(h["value"]) for h in heat]
    middle = sorted(values)[len(values) // 2]
    found = []
    for i in sorted(range(len(heat)), key=lambda k: -values[k]):
        # Der Anfang ist immer hoch, weil dort alle einsteigen.
        if heat[i]["start_time"] < 0.02 * heat[-1]["end_time"] or values[i] < middle * 1.15:
            continue
        if all(abs(heat[i]["start_time"] - f["start"]) > 20 for f in found):
            found.append({"start": heat[i]["start_time"], "end": heat[i]["end_time"], "value": round(values[i], 2)})
        if len(found) == count:
            break
    for f in found:
        f.update(time=clock(f["start"]), start_in_file=round(f["start"] + offset, 2), end_in_file=round(f["end"] + offset, 2))
    return {"title": data.get("title"), "moments": sorted(found, key=lambda f: f["start"])}


# ------------------------------------------------------------ Ordner ueberwachen

def watch(folder, script, order, once, everything, pause, lang):
    folder = Path(folder).resolve()
    if not folder.is_dir():
        raise Fehler(f"Ordner nicht gefunden: {folder}")
    claude = shutil.which("claude") if order else None
    if order and not claude:
        raise Fehler("Claude Code wurde nicht gefunden. Ohne --auftrag wird nur vorbereitet.")
    memory = folder / "schnitt" / "gesehen.json"
    seen = load(memory) if memory.is_file() else {}

    def videos():
        return [p for p in sorted(folder.iterdir()) if p.is_file() and p.suffix.lower() in VIDEOS
                and not p.stem.endswith(("-lang", "-vorschau")) and "-short" not in p.stem]

    if not memory.is_file() and not everything:
        seen = {p.name: "schon da" for p in videos()}
        save(memory, seen)
    print(f"Ich achte auf neue Videos in {folder}. Beenden mit Strg+C.", flush=True)
    sizes = {}
    while True:
        waiting = False
        for p in videos():
            if p.name in seen:
                continue
            state = p.stat()
            now = (state.st_size, state.st_mtime)
            waiting = True
            if sizes.get(p.name) != now or not state.st_size:
                sizes[p.name] = now
                continue
            try:
                own = probe(p)["own"]
            except Fehler:
                continue  # Aufnahme laeuft noch
            if own:
                seen[p.name] = "eigenes Ergebnis"
                save(memory, seen)
                continue
            seen[p.name] = work_on(p, script, claude, order, lang)
            save(memory, seen)
        if once and not waiting:
            return {"done": seen}
        time.sleep(pause)


def work_on(video, script, claude, order, lang):
    print(f"Neu: {video.name}", flush=True)
    steps = [["analyse", video], ["text", video, *(["--lang", lang] if lang else [])], ["geraeusche", video],
             ["momente", video], ["regie", video]]
    done = []
    for step in steps:
        p = subprocess.run([sys.executable, str(script), *map(str, step)], stdout=subprocess.DEVNULL,
                           stderr=subprocess.PIPE)
        if p.returncode:
            print("  " + p.stderr.decode("utf-8", "replace").strip()[-300:], flush=True)
        else:
            done.append(step[0])
    if not claude:
        print("  Vorbereitet. In Claude Code weiter mit /videoschnitt:shorts oder /videoschnitt:langvideo.", flush=True)
        return "vorbereitet: " + ", ".join(done)
    kind, _, rest = order.partition(" ")
    if kind not in ("shorts", "langvideo", "schneiden"):
        raise Fehler("Der Auftrag beginnt mit shorts, langvideo oder schneiden.")
    print("  Claude schneidet jetzt.", flush=True)
    log = workdir(video) / "claude.txt"
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "wb") as out:
        code = subprocess.run([claude, "-p", f'/videoschnitt:{kind} "{video}" {rest} '
                               "(Laeuft ohne Aufsicht: nichts fragen, sinnvoll entscheiden, keine ElevenLabs-Credits verbrauchen.)"], cwd=video.parent,
                              stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT).returncode
    print(f"  {'Fertig' if not code else 'Hat nicht geklappt'}, Bericht: {log}", flush=True)
    return "geschnitten" if not code else "Fehler beim Schneiden"
