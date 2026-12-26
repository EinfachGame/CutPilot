#!/usr/bin/env python3
"""Baut kleine Testvideos und probiert jede Funktion einmal aus.

Aufruf: python3 tests/test_alles.py
"""
import array
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "scripts"))
import bauen  # noqa: E402
import effekte as fx  # noqa: E402
import klang  # noqa: E402
import looks  # noqa: E402
from basis import HOME, Fehler, probe, tool  # noqa: E402

bad = []


def ff(*args):
    return subprocess.run([tool("ffmpeg"), "-v", "error", "-y", *map(str, args)], check=True, stdout=subprocess.PIPE).stdout


def cli(*args, fail=False):
    p = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "schnitt.py"), *map(str, args)],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    err = p.stderr.decode("utf-8", "replace")
    if fail:
        return p.returncode == 1 and "FEHLER" in err and "Traceback" not in err
    if p.returncode:
        raise RuntimeError(err[-900:])
    return json.loads(p.stdout)


def check(name, run):
    try:
        ok = run()
        note = "" if ok in (True, None) else f" ({ok})"
        ok = ok in (True, None)
    except Exception as e:  # der Bericht soll alle Fehler zeigen
        ok, note = False, f" ({e})"
    print(("ok    " if ok else "FEHLT ") + name + note, flush=True)
    if not ok:
        bad.append(name)


def main(box):
    video, words = box / "Größe & Test's Video.mp4", box / "ton.srt"
    ff("-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=20", "-f", "lavfi", "-i", "sine=440:d=20",
       "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", video)
    ff("-f", "lavfi", "-i", "color=0x00FF00:s=320x180:r=30:d=4,drawbox=x=100:y=40:w=100:h=100:c=red:t=fill",
       "-f", "lavfi", "-i", "sine=700:d=4", "-c:v", "libx264", "-pix_fmt", "yuv420p", box / "green.mp4")
    ff("-f", "lavfi", "-i", "testsrc=s=300x200", "-frames:v", "1", box / "foto.png")
    ff("-f", "lavfi", "-i", "sine=220:d=5", box / "musik.wav")
    (box / "look.cube").write_text("LUT_3D_SIZE 2\n" + "".join(
        f"{r} {g * 0.9} {b * 0.7}\n" for b in (0, 1) for g in (0, 1) for r in (0, 1)))
    words.write_text("1\n00:00:01,000 --> 00:00:04,000\nHeute bauen wir eine Burg mit 100 Türmen\n\n"
                     "2\n00:00:06,000 --> 00:00:09,000\nHeute bauen wir eine Burg mit 100 Türmen aus Stein\n", encoding="utf-8")
    small = {"resolution": [320, 180], "fps": 30}

    def render(name, segments, **more):
        plan = {"format": "long", **small, "output": f"{name}.mp4", "segments": segments, **more}
        if plan["format"] != "long":
            plan["resolution"] = [180, 320]
        path = box / f"{name}.json"
        path.write_text(json.dumps(plan), encoding="utf-8")
        cli("schneiden", path, "--ersetzen")
        found = cli("pruefen", path)["problems"]
        if found != "keine gefunden":
            return "; ".join(found)
        noise = subprocess.run([tool("ffmpeg"), "-v", "error", "-i", str(box / f"{name}.mp4"), "-f", "null", "-"],
                               stderr=subprocess.PIPE).stderr
        return noise.decode()[:200] or True

    def clip(start, end, **more):
        return {"source": str(video), "start": start, "end": end, **more}

    extra = {"lut": {"file": "look.cube"}, "hide": {"area": [.2, .2, .3, .3]}, "spotlight": {"area": [.3, .3, .4, .4]}}
    check("analyse", lambda: cli("analyse", video)["duration"] == 20)
    check("text uebernehmen", lambda: cli("text", video, "--importieren", words)["words"] == 18)
    check("suche", lambda: cli("suche", video, "burg")["found"] == 2)
    check("doppelt", lambda: cli("doppelt", video)["repeated"] == 1)
    check("bilder", lambda: len(cli("bilder", video, "--anzahl", 3)["frames"]) == 3)
    check("rohschnitt", lambda: cli("rohschnitt", video, "--nach", "sprache")["segments"] == 2)
    check(f"{len(fx.SIMPLE) + len(fx.SPECIAL)} Bildeffekte", lambda: render("effekte", [
        clip(3, 3.8, effects=[{"type": k, "from": .1, "to": .6, **extra.get(k, {})}]) for k in [*fx.SIMPLE, *fx.SPECIAL]]))
    check(f"{len(bauen.TRANSITIONS)} Uebergaenge", lambda: render("uebergaenge", [clip(1, 2)] + [
        clip(2 + i % 15, 3 + i % 15, transition={"type": t, "duration": .3}) for i, t in enumerate(sorted(bauen.TRANSITIONS))]))
    check(f"{len(fx.SOUND_FX)} Ton-Effekte", lambda: render("ton", [
        clip(2, 3, audio_effects=[{"type": k}]) for k in fx.SOUND_FX]))
    check(f"{len(klang.NAMES)} eingebaute Sounds", lambda: render("sounds", [clip(0, 15)], sounds=[
        {"file": f"sfx:{n}", "at": i * .45, "volume_db": -6} for i, n in enumerate(klang.NAMES)]))
    check("Tempo, Standbild, rueckwaerts, Foto, Farbe", lambda: render("tempo", [
        clip(0, 4, speed=4), clip(4, 5, speed=.5), clip(5, 6, speed=.5, smooth_slowmo=True),
        {"source": str(video), "start": 6, "freeze": 1}, clip(7, 8, reverse=True), clip(8, 9, stabilize=True),
        {"image": "foto.png", "duration": 1}, {"background": "#204060", "duration": 1, "text": "Text"}]))
    check("Ebenen, Texte, Musik, Balken, h265", lambda: render("ebenen", [
        clip(0, 5, camera=[{"t": 0}, {"t": 1, "focus": [.6, .6, .3, .3]}, {"t": 2, "zoom": 1.5, "rotate": 10}])],
        codec="h265", captions=True, progress_bar=True, music={"file": "musik.wav"}, overlays=[
            {"file": "green.mp4", "at": 1, "remove_color": "#00FF00", "enter": "slide_left", "leave": "fade", "volume_db": -10},
            {"file": str(video), "start": 3, "at": 1, "duration": 2, "shape": "circle", "border": .01, "crop": [.5, .5, .3, .5]},
            {"file": "foto.png", "at": 2, "duration": 2, "shape": "rounded", "rotate": 9, "opacity": .8,
             "path": [{"t": 0, "x": .2}, {"t": 1, "x": .7}]},
            {"file": "foto.png", "at": 3, "duration": 1, "fill": True, "blend": "screen"}],
        texts=[{"text": "Test {ä}", "at": i * .35, "duration": 1, "animation": a} for i, a in enumerate(fx.ANIMATIONS)]
        + [{"shape": s, "at": 1, "rotate": 20} for s in fx.SHAPES] + [{"text": "Noch #", "count": [5, 0], "at": 1, "box": "#000000"}]))
    for name in looks.look_files():
        check(f"Look {name} mit allen Momenten", lambda name=name: render(f"look-{name}", [
            clip(i * 3, i * 3 + 2.9, moments=[{"type": m, "t": .2, "text": "Ja"}]) for i, m in enumerate(looks.MOMENTS)],
            look=name, captions=True, outro={"text": "Ende", "duration": 1}, jump_zoom=1.1))
    check("Short mit allen Layouts", lambda: render("short", [
        clip(1, 3, follow=[{"t": 0, "x": .2}, {"t": 1, "x": .8}]), clip(3, 5, layout="split", cam=[.6, .6, .3, .3]),
        clip(5, 7, layout="blur"), clip(7, 9, layout="fit")], format="short", captions=True,
        caption_style={"stack": True, "animation": "build", "emphasis": ["Burg"], "emphasis_numbers": True}))
    check("Anzeigen im Hochformat", lambda: render("hud", [clip(1, 3), clip(3, 4, speed=.5), {"source": str(video), "start": 4, "freeze": 1}],
        format="short", hud=[{"area": [.6, .6, .3, .3], "x": .75, "y": .15, "shape": "circle"},
                             {"area": [0, 0, .3, .3], "x": .2, "y": .15, "shape": "rounded", "opacity": .7}],
        texts=[{"text": "x", "at": .5, "duration": 1, "y": .15, "x": .75}]))
    check("Kritik sieht Text auf Anzeige", lambda: any(n["what"] == "Text auf Anzeige" for n in cli("kritik", box / "hud.json")["notes"]))
    check("Fassungen", lambda: len(cli("fassungen", box / "short.json", "long", "square", "portrait")) == 3)
    check("Kritik", lambda: "notes" in cli("kritik", box / "short.json"))
    check("Ansicht", lambda: Path(cli("ansicht", box / "tempo.json")["page"]).is_file())
    check("60 Sounds und Ebene vor Text", lambda: render("viele", [clip(0, 10)], sounds=[
        {"file": "sfx:pop", "at": i * .15, "duck": i % 20 == 0} for i in range(60)],
        texts=[{"text": "dahinter", "at": 1}], overlays=[{"file": "foto.png", "at": 1, "duration": 2, "above_text": True}]))
    check("Untertitel mit Kasten", lambda: render("kasten", [clip(1, 4)], captions=True, caption_style={
        "box": "#C8102E", "animation": "pop", "emphasis": ["Burg"]}))
    check("Leuchten behaelt die Farben", lambda: true_colors(box, render))
    check("Kasten waechst mittig mit", lambda: centered(box, render))
    check("Sehr lange Kamerafahrt (Windows-Grenze)", lambda: long_camera(render, clip))
    check("Ueberwachung ueberspringt eigene Videos", lambda: watched(box, video))
    check("Stempel bricht nicht um", lambda: one_line(box, render))
    check("Aehms erkennen", spoken_noise)
    check("Untertitel brechen sinnvoll um", caption_breaks)
    check("Mikrofon und Spiel getrennt", lambda: two_tracks(box))
    check("Schwarze Stellen", lambda: black_spots(box))
    check("Messraster", lambda: Path(cli("standbild", video, "--at", 2, "--raster", "--bereich", ".5,.5,.3,.3")["image"]).is_file())
    check("Lautheit trotz grosser Unterschiede", lambda: loud_enough(box, render))
    if (HOME / "venv").is_dir():
        check("Zahl in der Anzeige", lambda: number_read(box))
        check("Verfolgen", lambda: followed(box))
    check("XML", lambda: Path(cli("xml", box / "tempo.json")["xml"]).is_file())
    check("Takt", lambda: beat(box))
    check("Timing, Effekte auf Worte", lambda: fine_timing(box))
    if subprocess.run([str(HOME / "venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")), "-c", "import numpy"],
                      stderr=subprocess.DEVNULL).returncode == 0 if (HOME / "venv").is_dir() else False:
        check("3D-Modelle", lambda: models(box))
    else:
        print("---   3D-Modelle (nicht installiert)")
    check("Montage", lambda: cli("montage", video, box / "takt.wav", "--zeiten", "3,6,9,12", "--laenge", 8,
                                "--plan", box / "montage.json")["segments"] == 4 and bool(cli("schneiden", box / "montage.json", "--vorschau")))
    check("Programm mit Timeline und Chat", lambda: program(box, video))
    check("vorlagen: filter, effekte, fahrten, tempo", lambda: presets(box, video))
    check("szenen und musik", lambda: scenes(box))
    check("schluessel", lambda: keys(box))
    check("vorarbeit und lokale KI", lambda: groundwork(box, video))
    check("Thumbnail", lambda: (box / "bild.json").write_text(json.dumps({"segments": [
        {"source": str(video), "start": 3, "freeze": .3}], "texts": [{"text": "HA", "segment": 1, "animation": "none"}]}))
        and cli("thumbnail", box / "bild.json", box / "bild.jpg")["size_mb"] < 2)
    check("Spur an Ausschnitt, Kamera, Text, Ebene, Verdeckung", lambda: tracks(box, video, render, clip))
    check("Fehler werden verstaendlich gemeldet", lambda: all([
        cli("analyse", box / "fehlt.mp4", fail=True), cli("bilder", video, "--at", 99, fail=True),
        cli("laden", "https://example.com/a.mp3", box / "a.mp3", fail=True)]))
    check("Original bleibt geschuetzt", lambda: (box / "o.json").write_text(json.dumps(
        {"format": "long", "output": str(video), "segments": [clip(0, 1)]})) and cli("schneiden", box / "o.json", "--ersetzen", fail=True))
    check("Bild und Ton bleiben gleich", lambda: in_sync(box))


def long_camera(render, clip):
    """Kein Befehl darf laenger werden, als Windows erlaubt."""
    longest, real = [0], subprocess.run
    plan = clip(0, 9.5, camera=[{"t": i * .15, "zoom": 1.2 + .3 * (i % 2), "x": .4 + .003 * i} for i in range(60)])

    def spy(cmd, *a, **k):
        longest[0] = max(longest[0], len(" ".join(map(str, cmd))) if isinstance(cmd, list) else 0)
        return real(cmd, *a, **k)
    good = render("fahrten", [plan])
    if good is not True:
        return good
    subprocess.run = spy
    try:
        (Path(plan["source"]).parent / "fahrten2.json").write_text(json.dumps({
            "format": "long", "resolution": [320, 180], "output": "fahrten2.mp4", "segments": [{**plan, "end": 9.4}]}), encoding="utf-8")
        bauen.build(Path(plan["source"]).parent / "fahrten2.json")
    finally:
        subprocess.run = real
    return 0 < longest[0] < 30000 or f"laengster Befehl: {longest[0]} Zeichen"


def watched(box, video):
    folder = box / "Neue Aufnahmen"
    folder.mkdir()
    shutil.copyfile(box / "kasten.mp4", folder / "Bester Clip.mp4")
    ff("-i", video, "-t", "3", "-c", "copy", folder / "Aufnahme.mp4")
    subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "schnitt.py"), "wache", str(folder), "--alle", "--einmal",
                    "--pause", "0.2"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=200)
    got = json.loads((folder / "schnitt" / "gesehen.json").read_text(encoding="utf-8"))
    return got["Bester Clip.mp4"] == "eigenes Ergebnis" and got["Aufnahme.mp4"].startswith("vorbereitet") or str(got)


def one_line(box, render):
    """Waehrend der Stempel gross hereinkommt, darf der Text nicht auf zwei Zeilen springen."""
    good = render("zeile", [{"background": "#000000", "duration": 2}], music={"file": "musik.wav"}, format="short", texts=[
        {"text": "VERSUCH 5", "at": .5, "duration": 1.4, "size": .055, "box": "#FF0000", "animation": "stamp"}])
    if good is not True:
        return good
    info = probe(box / "zeile.mp4")
    w, h = info["width"], info["height"]
    raw = pixels(box / "zeile.mp4", .54)
    centre = sum(raw[(y * w + w // 2) * 3] > 60 for y in range(h))
    return centre < h * .2 or f"{centre} von {h} Zeilen belegt"


def spoken_noise():
    import schnitt

    def said(text, **pause):
        now, out = 0, []
        for n, w in enumerate(text.split()):
            now += pause.get(f"p{n}", .08)
            out.append({"w": w, "s": now, "e": now + .3})
            now += .3
        return [out[n]["w"] for n in sorted(schnitt.fillers(out))]
    for text, pause in (("Tot. Ich bin tot.", {"p1": 1.2}), ("Hey! Du. Komm her.", {"p1": 1, "p2": 1}), ("Ich hab das eh gewusst.", {}),
                        ("Mach das Licht an, sonst sehe ich nichts.", {}), ("Er, der Creeper, steht da.", {}),
                        ("Warte. Da. Siehst du?", {"p1": 1.2, "p2": 1.2}), ("Das ist eh egal. Neu. Los!", {"p4": 1, "p5": 1})):
        if said(text, **pause):
            return f"Echtes Wort entfernt: {text} {said(text, **pause)}"
    line = "So Leute, ähm, ich starte heute, eh, ganz hinten. In, jetzt geht es um alles. Nein!".split()
    words = [{"w": w, "s": i * .4 + (i > 8) * 2, "e": i * .4 + .3 + (i > 8) * 2} for i, w in enumerate(line)]
    words[9]["s"] -= .3
    got = [words[i]["w"] for i in sorted(schnitt.fillers(words))]
    noise = [-36.0 + i % 3 for i in range(900)] + [-14.0] * 100
    quiet = sum(e - s for s, e in schnitt.quiet_parts(noise))
    return got == ["ähm,", "eh,", "In,"] and 85 < quiet < 95 or f"{got}, {quiet:.0f} s Pause"


def caption_breaks():
    words = [{"w": w, "s": i * .3, "e": i * .3 + .25} for i, w in enumerate("Nein, nein, Platz 3, Platz 3, weiter so.".split())]
    words[2]["cut"] = True
    got = [" ".join(w["w"] for w in g) for g in bauen.groups(words, 3)]
    return got[0] == "Nein, nein," and all("Platz" not in g or "3" in g for g in got) or str(got)


def two_tracks(box):
    """Wie bei OBS: Gesamtspur, Spiel, Mikrofon, leere Spur. Danach dasselbe ohne Gesamtspur."""
    from tonspuren import levels, roles
    ff("-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=20", "-f", "lavfi", "-i", "anoisesrc=c=pink:a=0.3:d=20:seed=3",
       "-f", "lavfi", "-i", "aevalsrc='if(between(mod(t,10),4,7),0.3*(1+0.5*sin(12*t))*sin(2*PI*220*t),0)':d=20",
       "-f", "lavfi", "-t", "20", "-i", "anullsrc=r=48000:cl=mono",
       "-filter_complex", "[1:a]asplit[g1][g2];[2:a]asplit[m1][m2];[g1][m1]amix=normalize=0[all]",
       "-map", "0:v", "-map", "[all]", "-map", "[g2]", "-map", "[m2]", "-map", "3:a", "-c:v", "libx264", "-preset", "ultrafast",
       "-c:a", "aac", box / "obs.mkv")
    got = roles(box / "obs.mkv")
    if (got["mic"], got["others"], got["whole"], got["silent"]) != (2, [1], [0], [3]):
        return str(got)
    (box / "obs.json").write_text(json.dumps({"format": "long", "resolution": [320, 180], "output": "obs-fertig.mp4",
                                              "segments": [{"source": "obs.mkv", "start": 0, "end": 20}]}), encoding="utf-8")
    bauen.build(box / "obs.json")
    cli("xml", box / "obs.json")
    xml = next(box.glob("obs*.xml")).read_text(encoding="utf-8")
    if xml.count("<trackindex>") != 2 or not (0 < xml.index("<trackindex>3") < xml.index("<trackindex>2")):
        return "In der XML-Datei fehlt eine Tonspur."
    # Oberhalb der Stimme gemessen bleibt nur das Spiel: Es muss waehrend der Stimme leiser sein
    ff("-i", box / "obs-fertig.mp4", "-af", "highpass=f=2500,highpass=f=2500", "-ar", "8000", box / "hoch.wav")
    db = levels(box / "hoch.wav", 0)
    free, under = sum(db[10:35]) / 25, sum(db[50:65]) / 15
    return free - under > 5 or f"Spiel allein {free:.1f} dB, unter der Stimme {under:.1f} dB"


def black_spots(box):
    ff("-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=6", "-vf", "drawbox=c=black:t=fill:enable='between(t,3,3.3)'",
       "-c:v", "libx264", "-preset", "ultrafast", box / "tod.mp4")
    got = cli("szenen", box / "tod.mp4")["black"]
    return len(got) == 1 and abs(got[0][0] - 3) < .1 or str(got)


def loud_enough(box, render):
    """Leise Stelle, dann harte Schlaege: genau hier regelt loudnorm sonst falsch."""
    ff("-f", "lavfi", "-i", "aevalsrc='if(lt(t,10),0.05,0.9*exp(-30*mod(t,0.5)))*sin(2*PI*200*t)':d=20", box / "hart.wav")
    good = render("laut", [{"background": "#204060", "duration": 20}], music={"file": "hart.wav", "volume_db": 0})
    loud = float(cli("pruefen", box / "laut.json")["loudness_lufs"])
    return good if good is not True else abs(loud + 14) < .6 or f"{loud} statt -14"


def number_read(box):
    ff("-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=12", "-vf",
       "drawbox=x=30:y=300:w=80:h=40:c=black@0.5:t=fill,drawtext=text='%{eif\\:20-floor(t/4)*3\\:d}':fontsize=32:fontcolor=white:borderw=3:x=40:y=306",
       "-c:v", "libx264", "-preset", "ultrafast", box / "leben.mp4")
    got = cli("anzeige", box / "leben.mp4", "--bereich", ".05,.83,.11,.12", "--name", "Leben")
    return [c.split(": ")[1] for c in got["changes"]] == ["20 -> 17", "17 -> 14"] or str(got["changes"])


def followed(box):
    """Ein Klotz faehrt nach rechts und wird kurz von einem groesseren gestreift."""
    ff("-f", "lavfi", "-i", "testsrc2=s=60x60:r=30:d=4", "-f", "lavfi", "-i", "color=0x406040:s=640x360:r=30:d=4",
       "-f", "lavfi", "-i", "color=0x2040C0:s=140x140:r=30:d=4", "-filter_complex",
       "[1][0]overlay=x=100+80*t:y=150[a];[a][2]overlay=x=640-220*t:y=205", "-c:v", "libx264", "-preset", "ultrafast", box / "fahrt.mp4")
    got = cli("verfolgen", box / "fahrt.mp4", "--von", 0, "--bis", 3.8, "--bereich", ".156,.416,.094,.167", "--name", "klotz")
    last = json.loads(Path(got["track"]).read_text(encoding="utf-8"))["points"][-1]
    middle = (100 + 80 * last[0] + 30) / 640
    return last[0] > 3.5 and abs(last[1] - middle) < .05 and last[3] < .15 or f"{last}, erwartet {middle:.2f}"


def pixels(video, at):
    return ff("-ss", at, "-i", video, "-frames:v", "1", "-vf", "format=rgb24", "-f", "rawvideo", "-")


def true_colors(box, render):
    good = render("leuchten", [{"background": "#C07040", "duration": 1, "effects": [{"type": "glow", "strength": .6}]}],
                  music={"file": "musik.wav"})
    red, green, blue = pixels(box / "leuchten.mp4", .5)[:3]
    return good if good is not True else (red > green > blue) or f"{red}, {green}, {blue}"


def centered(box, render):
    good = render("stempel", [{"background": "#000000", "duration": 2}], music={"file": "musik.wav"}, texts=[
        {"text": "HALLO", "at": .5, "duration": 1.4, "size": .15, "box": "#FF0000", "animation": "stamp"}])
    if good is not True:
        return good
    raw = pixels(box / "stempel.mp4", .6)
    red = [i for i in range(320 * 180) if raw[i * 3] > 120 > raw[i * 3 + 1]]
    xs, ys = [i % 320 for i in red], [i // 320 for i in red]
    middle = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    return abs(middle[0] - 160) < 8 and abs(middle[1] - 90) < 8 or f"Mitte bei {middle}"


def beat(box):
    ff("-f", "lavfi", "-i", "aevalsrc='0.8*sin(2*PI*80*t)*exp(-30*mod(t,0.5))':d=20", box / "takt.wav")
    found = cli("takt", box / "takt.wav")
    off = max(abs(b * 2 - round(b * 2)) / 2 for b in found["beats"])
    return True if abs(found["bpm"] - 120) < 0.5 and off < 0.04 else f"{found['bpm']} bpm, {off * 1000:.0f} ms daneben"


def fine_timing(box):
    """Woerter mit bekannten Zeiten, absichtlich ungenau erkannt: Kein Schnitt darf ein Wort anschneiden."""
    true = [(1, 1.4, "Ich"), (1.5, 2, "komme."), (3.2, 3.6, "Was?"), (5, 5.5, "Ein"), (5.6, 6.2, "Creeper!"), (8, 8.6, "Nein."),
            (12, 12.5, "Tschüss.")]
    on = "+".join(f"between(t,{a},{b})" for a, b, _ in true)
    ff("-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=14", "-f", "lavfi", "-i", f"aevalsrc='0.4*sin(2*PI*300*t)*({on})+0.002*random(0)':d=14",
       "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", box / "rede.mp4")
    ff("-f", "lavfi", "-i", "aevalsrc='0.8*sin(2*PI*90*t)*exp(-18*mod(t,0.5))':d=12", box / "beat.wav")
    work = box / "schnitt" / "rede.mp4"
    work.mkdir(parents=True, exist_ok=True)
    (work / "text.json").write_text(json.dumps({"language": "de", "words": [
        {"w": w, "s": round(a + d, 3), "e": round(b - d, 3)} for (a, b, w), d in zip(true, (.1, -.1, .08, .12, -.08, .1, .05))]}), encoding="utf-8")
    plan = {"format": "long", "resolution": [320, 180], "output": "t.mp4", "music": {"file": "beat.wav"}, "segments": [
        {"source": "rede.mp4", "start": a, "end": b} for a, b in ((.9, 2.2), (3.1, 3.9), (4.8, 6.7), (7.8, 8.8), (11.8, 12.9))],
        "texts": [{"text": "BUMM", "segment": 3, "on": "creeper", "duration": .4}]}
    plan["segments"][2]["moments"] = [{"type": "punch", "on": "Creeper", "sound": False}]
    path = box / "rede.json"
    path.write_text(json.dumps(plan), encoding="utf-8")
    got = cli("timing", path, "--pointe", "4")
    new = json.loads((box / "rede-timing.json").read_text(encoding="utf-8"))["segments"]
    for s in new:
        for a, b, w in true:
            if s["start"] < b and s["end"] > a and (s["start"] > a - .01 or s["end"] < b + .01):
                return f"{w} angeschnitten: {s['start']} bis {s['end']}"
    plain = cli("timing", path, "--pointe", "4", "--ohne-takt", "--ersetzen")
    gap = [s["end"] for s in json.loads(path.read_text(encoding="utf-8"))["segments"]]
    if not gap[0] - 2 < gap[1] - 3.6 or not gap[2] - 6.2 > .4:
        return f"Pausen passen nicht: {gap}"
    done = bauen.read_plan(path)
    text = done["texts"][0]["at"] - done["segments"][2]["at"] + done["segments"][2]["start"]
    if abs(text - 5.72) > .05 and abs(text - 5.52) > .05:
        return f"Text kommt bei {text:.2f}"
    cli("schneiden", path)
    return True if got["cuts_on_beat"][0] in "234" and plain["changed"] == 5 else f"{got['cuts_on_beat']}, {plain['changed']} geaendert"


def models(box):
    """3D: Schrift, Muenze, Wuerfel und die Dateiarten; der Hintergrund muss durchsichtig sein."""
    v = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    tri = [(q[0], q[k], q[k + 1]) for q in f for k in (1, 2)]
    (box / "w.mtl").write_text("newmtl rot\nKd 1 0 0\n")
    (box / "w.obj").write_text("mtllib w.mtl\nusemtl rot\n" + "".join("v %d %d %d\n" % p for p in v) + "".join(
        "f " + " ".join(str(i + 1) for i in q) + "\n" for q in f))
    (box / "w.stl").write_bytes(bytes(80) + struct.pack("<I", 12) + b"".join(
        struct.pack("<12fH", 0, 0, 0, *v[a], *v[b], *v[c], 0) for a, b, c in tri))
    with zipfile.ZipFile(box / "w.3mf", "w") as z:
        z.writestr("3D/3dmodel.model", '<model xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"><resources>'
                   '<basematerials id="1"><base name="a" displaycolor="#FF0000"/></basematerials><object id="2" pid="1" pindex="0"><mesh><vertices>'
                   + "".join('<vertex x="%d" y="%d" z="%d"/>' % p for p in v) + "</vertices><triangles>"
                   + "".join('<triangle v1="%d" v2="%d" v3="%d"/>' % t for t in tri) + '</triangles></mesh></object></resources><build><item objectid="2"/></build></model>')
    pos, idx = b"".join(struct.pack("<3f", *p) for p in v), b"".join(struct.pack("<3H", *t) for t in tri)
    doc = json.dumps({"asset": {"version": "2.0"}, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "scale": [2, 2, 2]}],
                      "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1, "material": 0}]}],
                      "materials": [{"pbrMetallicRoughness": {"baseColorFactor": [1, 0, 0, 1]}}],
                      "accessors": [{"bufferView": 0, "componentType": 5126, "count": 8, "type": "VEC3"},
                                    {"bufferView": 1, "componentType": 5123, "count": 36, "type": "SCALAR"}],
                      "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": 96}, {"buffer": 0, "byteOffset": 96, "byteLength": 72}],
                      "buffers": [{"byteLength": 168}]}).encode()
    doc += b" " * (-len(doc) % 4)
    (box / "w.glb").write_bytes(b"glTF" + struct.pack("<II", 2, 28 + len(doc) + 168) + struct.pack("<I", len(doc)) + b"JSON" + doc
                                + struct.pack("<I", 168) + b"BIN\0" + pos + idx)
    for end in ("obj", "stl", "3mf", "glb"):
        paint = ["--farbe", "#FF0000"] if end == "stl" else []
        got = cli("modell", box / f"w.{end}", "--bild-nur", "--winkel", 30, "--groesse", 96, "--ziel", box / f"w-{end}.png", *paint)
        w, h = got["size"]
        px = ff("-i", box / f"w-{end}.png", "-f", "rawvideo", "-pix_fmt", "rgba", "-")
        mid = px[(h // 2 * w + w // 2) * 4:][:4]
        if px[3] or mid[3] < 250 or mid[0] < 90 or mid[1] > 90:
            return f"{end}: Ecke {px[3]}, Mitte {list(mid)}"
    (box / "kaputt.glb").write_bytes(b"glTF" + bytes(40))
    if not cli("modell", box / "kaputt.glb", "--bild-nur", "--ziel", box / "k.png", fail=True):
        return "kaputte Datei nicht gemeldet"
    cli("modell", "text:SIEG!", "--dauer", .6, "--rein", "fallen", "--raus", "pop", "--schatten", "--groesse", 160, "--ziel", box / "s.mov")
    cli("modell", "muenze", "--bild", box / "foto.png", "--dauer", .4, "--material", "metall", "--groesse", 120, "--ziel", box / "m.mov")
    (box / "drei.json").write_text(json.dumps({"format": "long", "resolution": [320, 180], "output": "drei.mp4", "segments": [
        {"background": "#0000FF", "duration": 1}], "overlays": [{"file": "s.mov", "at": .1, "width": .5}, {"file": "w-obj.png", "at": 0, "duration": 1, "width": .2, "x": .85}]}))
    cli("schneiden", box / "drei.json")
    px = ff("-ss", "0.5", "-i", box / "drei.mp4", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-")
    red, blue = px[(90 * 320 + 272) * 3:][:3], px[:3]
    return True if red[0] > 90 and red[2] < 90 and blue[2] > 200 and blue[0] < 40 else f"rot {list(red)}, blau {list(blue)}"


def program(box, video):
    """Das Programm: Handgriffe an der Timeline, Zugriffsschutz, Projekt, Chat mit einem nachgebauten Claude."""
    import os
    import time
    import urllib.error
    import urllib.request
    fake = box / "claude"
    fake.write_text(f"""#!{sys.executable}
import json, pathlib, sys
if sys.argv[1:3] == ["auth", "status"]:
    print(json.dumps({{"loggedIn": True}})); sys.exit()
text = sys.stdin.buffer.read().decode()
assert "Angeklickt: Abschnitt 1" in text and "ANTHROPIC_API_KEY" not in __import__("os").environ
p = pathlib.Path("plan.json"); d = json.loads(p.read_text("utf-8")); d["segments"][0]["end"] = 9; p.write_text(json.dumps(d), "utf-8")
print(json.dumps({{"type": "result", "result": "Fertig gekürzt.", "session_id": "abc", "is_error": False}}))
""", encoding="utf-8")
    fake.chmod(0o755)
    (box / "Videos").mkdir()
    env = {**os.environ, "HOME": str(box), "USERPROFILE": str(box), "CUTPILOT_HOME": str(box / "heim"), "CUTPILOT_CLAUDE": str(fake), "ANTHROPIC_API_KEY": "geheim"}
    with subprocess.Popen([sys.executable, "-B", str(ROOT / "scripts" / "schnitt.py"), "programm", "--ohne-fenster"], stdout=subprocess.PIPE, env=env) as p:
        try:
            link = json.loads(p.stdout.readline())["link"]
            base, key = link.split("/?k=")

            def call(path, data=None, head=None, raw=False):
                ask = urllib.request.Request(base + path, None if data is None else json.dumps(data).encode(), {"X-Cut-Pilot": key} if head is None else head)
                try:
                    with urllib.request.urlopen(ask, timeout=60) as r:
                        return r.read() if raw else json.loads(r.read())
                except urllib.error.HTTPError as e:
                    return e.code
            shut = [call("/api/home", {}, {}), call("/api/home", {}, {"X-Cut-Pilot": key, "Origin": "https://fremd.example"}),
                    call("/api/home", {}, {"X-Cut-Pilot": key, "Host": "fremd.example"}), call("/", None, {}), call(f"/api/home?k={key}", {}, {})]
            if shut != [403] * 5 or b"Cut Pilot" not in call(f"/?k={key}", None, {}, True):
                return f"Zugriffsschutz: {shut}"
            name = call("/api/create", {"files": [str(video)], "format": "long", "name": "Probe"})["project"]

            def state(**more):
                return call("/api/state", {"project": name, **more})

            def edit(**op):
                got = call("/api/edit", {"project": name, "op": op})
                if isinstance(got, int):
                    raise RuntimeError(f"{op}: {got}")
                return state()["view"]
            v = edit(op="trim", n=0, start=2, end=12)
            v = edit(op="set", kind="segments", n=0, values={"moments": [{"type": "punch", "t": 1}, {"type": "win", "t": 6}], "effects": [{"type": "blur", "from": 3, "to": 7}]})
            v = edit(op="insert", kind="texts", at=6, value={"text": "Hallo", "duration": 1.5})
            v = edit(op="split", n=0, t=4)
            a, b = v["segments"]
            if [a["start"], a["end"], b["start"], b["end"]] != [2, 6, 6, 12] or abs(v["texts"][0]["at"] - 6) > .05 or v["texts"][0]["segment"] != 2:
                return "Teilen verschiebt etwas"
            if b["raw"]["effects"][0]["to"] != 3 or b["raw"]["moments"][0]["t"] != 2 or a["raw"]["effects"][0]["to"] != 4:
                return f"Teilen: Effekte {b['raw']}"
            v = edit(op="move", n=1, to=0)
            if v["segments"][0]["start"] != 6 or v["texts"][0]["segment"] != 1 or abs(v["texts"][0]["at"] - 2) > .05:
                return "Verschieben nimmt den Text nicht mit"
            v = edit(op="place", kind="texts", n=0, at=7, duration=.8)
            if v["texts"][0]["segment"] != 2 or abs(v["texts"][0]["at"] - 7) > .05:
                return "Text laesst sich nicht verschieben"
            v = edit(op="duplicate", kind="segments", n=0)
            v = edit(op="delete", items=[["segments", 2]])
            if len(v["segments"]) != 2 or v["texts"]:
                return "Loeschen laesst etwas uebrig"
            if call("/api/edit", {"project": name, "op": {"op": "trim", "n": 9, "end": 3}}) != 400 or call("/api/edit", {"project": name, "op": {"op": "set", "kind": "segments", "n": 0, "values": {"quatsch": 1}}}) != 400:
                return "falsche Handgriffe nicht abgelehnt"
            call("/api/undo", {"project": name})
            if len(state()["view"]["segments"]) != 3:
                return "Rueckgaengig"
            call("/api/chat", {"project": name, "text": "kürzer", "picked": [["segments", 0]], "head": 1})
            for _ in range(100):
                s = state()
                if not s["claude"] and any(m["who"] in ("claude", "fehler") for m in s["messages"]):
                    break
                time.sleep(.1)
            if s["messages"][-1]["text"] != "Fertig gekürzt.":
                return f"Chat: {s['messages'][-1]}"
            for _ in range(200):
                clip = state(media=[s["view"]["segments"][0]["media"]])["media"]
                if clip and next(iter(clip.values()))["ready"]:
                    break
                time.sleep(.1)
            part = urllib.request.urlopen(urllib.request.Request(f"{base}/media?id={next(iter(clip))}&k={key}", headers={"Range": "bytes=10-19"}))
            return True if part.status == 206 and len(part.read()) == 10 else "Vorschau laesst sich nicht abspielen"
        finally:
            p.kill()


def presets(box, video):
    """Jede Vorlage muss ein gueltiger Plan sein und sich rechnen lassen."""
    import bearbeiten
    import effekte as fx
    from bauen import TRANSITIONS, read_plan
    every = json.loads((ROOT / "programm" / "vorlagen.json").read_text("utf-8"))
    looks = [x for x in every["filter"]] + [x for g in every["effekte"] for x in g["eintraege"]]
    if len({x["name"] for x in looks}) != len(looks):
        return "Namen doppelt"
    for part in ({}, {"from": 0.2, "to": 0.6}):
        for x in looks:
            chain = fx.effect_chain(fx.check_effects([{**e, **part} for e in x["effects"]], 1, x["name"]), 320, 180, "p")
            ff("-f", "lavfi", "-i", "testsrc2=s=320x180:d=1:r=10", "-filter_complex", f"[0:v]format=yuv420p,{chain or 'null'},format=yuv420p[o]", "-map", "[o]", "-f", "null", "-")
    if any(k not in TRANSITIONS for g in every["uebergaenge"] for k, _ in g["eintraege"]):
        return "Uebergang unbekannt"
    plan = {"format": "long", "output": str(box / "vorlage.mp4"), "segments": [{"source": str(video), "start": 0, "end": 4}], "texts": [{"at": 0, "duration": 1, **x["text"]} for x in every["texte"]]}

    def read(p):
        (box / "vorlage.json").write_text(json.dumps(p), "utf-8")
        return read_plan(box / "vorlage.json")
    read(plan)
    for m in every["bewegung"]:
        plan["segments"][0]["camera"] = [{"t": k["p"] * 4, **{a: b for a, b in k.items() if a != "p"}} for k in m["camera"]]
        read(plan)
    plan["segments"][0].pop("camera")
    plan["sounds"] = [{"file": "sfx:coin", "segment": 1, "offset": 2}]
    plan["texts"] = []
    for m in every["tempo"]:
        raw = json.loads(json.dumps(plan))
        bearbeiten.apply(raw, read(json.loads(json.dumps(raw))), {"op": "pace", "n": 0, "parts": m["teile"]})
        s = raw["segments"]
        if [a["end"] for a in s[:-1]] != [b["start"] for b in s[1:]] or s[-1]["end"] != 4:
            return f"Tempo {m['name']}"
        t, o = raw["sounds"][0], s[raw["sounds"][0]["segment"] - 1]
        if abs(o["start"] + t["offset"] * o["speed"] - 2) > .02:
            return f"Tempo {m['name']} verschiebt den Ton"
        read(raw)
    raw = json.loads(json.dumps(plan))
    bearbeiten.apply(raw, read(json.loads(json.dumps(raw))), {"op": "freeze", "n": 0, "t": 1.5, "long": 1})
    if [s.get("freeze") for s in raw["segments"]] != [None, 1, None] or raw["sounds"][0] != {"file": "sfx:coin", "segment": 3, "offset": .5}:
        return f"Standbild {raw}"
    bearbeiten.apply(raw, read(json.loads(json.dumps(raw))), {"op": "everywhere", "values": {"transition": {"type": "fade", "duration": .4}}})
    if "transition" in raw["segments"][0] or not all(s["transition"]["duration"] <= .4 for s in raw["segments"][1:]):
        return "Uebergaenge ueberall"
    read(raw)


def scenes(box):
    """Szenen: jede Vorlage laeuft fehlerfrei, Farbe, Ton, Durchsichtigkeit und Naht stimmen."""
    from musik import make_music
    from szene import browsers, film, sheet, templates
    if not browsers():
        return print("      (kein Browser, Szenen uebersprungen)")
    for t in templates():
        for size in ((640, 360), (360, 640)):
            got = sheet(f"vorlage:{t['id']}", box / "bogen.jpg", [t["dauer"] * .7], size)
            if any("ragt" in n for n in got["notes"]):
                return f"{t['id']} {size}: {got['notes']}"
    page = box / "eigene.html"
    page.write_text("<style>html{--grund:#2be3d2}#a{position:absolute;top:0;height:100%;width:10px;background:#000}</style><div id=a></div><script>S.bild(t=>{a.style.left=t*100+'px'});S.ton('click',.5)</script>", "utf-8")
    got = film(str(page), box / "eigene.mp4", (320, 180), 2, tell=False)
    where = [next((x for x in range(320) if sum(row[x]) < 200), -1) for row in ([(d[i], d[i + 1], d[i + 2]) for i in range(0, 960, 3)] for d in (pixels(box / "eigene.mp4", at)[:960] for at in (.5, .98, 1.05, 1.5)))]
    if not got["sound"] or any(abs(x - y) > 5 for x, y in zip(where, (50, 98, 105, 150))):
        return f"Bewegung {where}"
    if any(abs(a - b) > 6 for a, b in zip(pixels(box / "eigene.mp4", .1)[600:603], (0x2b, 0xe3, 0xd2))):
        return f"Farbe {tuple(pixels(box / 'eigene.mp4', .1)[600:603])}"
    page.write_text("<script>gibtsnicht()</script>", "utf-8")
    try:
        film(str(page), box / "kaputt.mp4", (320, 180), 1, tell=False)
        return "Fehler in der Szene bleibt unbemerkt"
    except Fehler as e:
        if "gibtsnicht" not in str(e):
            return str(e)
    tune = make_music("treibend", 8, box / "musik.wav")
    if abs(tune["bar_s"] - 240 / 126) > .001:
        return "Musik"


def groundwork(box, video):
    """Die Vorarbeit bleibt kurz, der Feinschliff laeuft in einem Aufruf, die lokale Adresse wird geprueft."""
    import schluessel
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "schnitt.py"), "sichten", str(video), "--zeichen", "2000"], cwd=box, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout.decode("utf-8")
    if "Regiebuch:" not in out or "sichten.jpg" not in out or len(out) > 4500:
        return out[-400:]
    if len((ROOT / "referenz" / "kurz.md").read_text("utf-8")) > 6000:
        return "Die Kurzanleitung ist zu lang, sie wird bei jedem Schritt mitgelesen"
    old, schluessel.HOME = schluessel.HOME, box / "einst"
    try:
        schluessel.change_settings(claude="lokal", local_url="http://localhost:1234/v1/")
        if schluessel.settings()["local_url"] != "http://localhost:1234":
            return "Adresse"
        try:
            schluessel.change_settings(local_url="file:///etc/passwd")
            return "falsche Adresse angenommen"
        except Fehler:
            pass
    finally:
        schluessel.HOME = old


def keys(box):
    """Schluessel liegen nur lokal und kommen nie in eine Ausgabe."""
    import schluessel
    schluessel.FILE = box / "geheim" / "schluessel.json"
    schluessel.FILE.parent.mkdir()
    schluessel.set_key("claude", "probe-schluessel-1234567890")
    if schluessel.get_key("claude") != "probe-schluessel-1234567890" or os.name != "nt" and schluessel.FILE.stat().st_mode & 0o77:
        return "Ablage"
    schluessel.set_key("claude", "")
    if schluessel.has_key("claude"):
        return "Entfernen"


def tracks(box, video, render, clip):
    path = box / "spur.json"
    path.write_text(json.dumps({"video": str(video.resolve()), "points": [
        [1 + i / 10, .3 + i * .008, .5 + .1 * (i % 7) / 7, .1, .2, .9] for i in range(41)]}), encoding="utf-8")
    good = render("spurplan", [clip(1, 4, effects=[{"type": "hide", "track": "spur.json"}]), clip(1, 4, camera={"track": "spur.json"}),
                           clip(1, 5, speed=2)],
                  texts=[{"text": "da", "segment": 3, "track": "spur.json", "dy": -.1}],
                  overlays=[{"file": "foto.png", "segment": 3, "track": "spur.json", "width": .1}])
    (box / "kurz.json").write_text(json.dumps({"format": "long", "output": "k.mp4", "segments": [
        clip(1, 9, effects=[{"type": "hide", "track": "spur.json"}])]}))
    # reicht die Spur nicht, darf nichts Verdecktes sichtbar werden
    return good if good is not True else cli("schneiden", box / "kurz.json", fail=True)


def in_sync(box):
    ff("-f", "lavfi", "-i", "color=black:s=160x90:r=60000/1001:d=120,drawbox=c=white:t=fill:enable='lt(mod(t,2),0.05)'",
       "-f", "lavfi", "-i", "aevalsrc='if(lt(mod(t,2),0.05),0.8*sin(2*PI*1000*t),0)':d=120",
       "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", box / "blitz.mp4")
    (box / "sync.json").write_text(json.dumps({"format": "long", "resolution": [160, 128], "output": "sync.mp4", "segments": [
        {"source": "blitz.mp4", "start": i * 2 + 1.513, "end": i * 2 + 2.777} for i in range(55)]}))
    cli("schneiden", box / "sync.json")
    light = ff("-i", box / "sync.mp4", "-vf", "crop=iw:20:0:54,scale=1:1,format=gray", "-f", "rawvideo", "-")
    sound = array.array("h", ff("-i", box / "sync.mp4", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"))
    seen = [i * 1001 / 60000 for i in range(1, len(light)) if light[i] > 120 >= light[i - 1]]
    heard, last = [], -9.0
    for i, x in enumerate(sound):
        if abs(x) > 3000:
            if i / 8000 - last > .3:
                heard.append(i / 8000)
            last = i / 8000
    worst = max(abs(a - b) for a, b in zip(seen, heard))
    return True if len(seen) == len(heard) == 55 and worst < 0.03 else f"{len(seen)}/{len(heard)}, {worst * 1000:.0f} ms"


if __name__ == "__main__":
    version = subprocess.run([tool("ffmpeg"), "-version"], stdout=subprocess.PIPE).stdout.decode()
    print("FFmpeg", re.split(r"\s", version)[2])
    with tempfile.TemporaryDirectory() as folder:
        main(Path(folder))
    print("Alles in Ordnung." if not bad else f"{len(bad)} Probleme: {', '.join(bad)}")
    sys.exit(bool(bad))
