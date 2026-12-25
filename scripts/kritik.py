"""Prueft einen Schnittplan mit den Augen eines Cutters, bevor gebaut wird."""
from basis import clock, load, workdir


def critique(plan, words):
    short = plan["format"] in ("short", "portrait")
    w, h = plan["resolution"]
    notes, cache, soft = [], {}, []

    def note(kind, where, text):
        notes.append({"what": kind, "where": where, "tip": text})

    segs = plan["segments"]
    for i, seg in enumerate(segs, 1):
        where = f"Abschnitt {i} bei {clock(seg['at'])}"
        if seg["length"] < 0.35:
            note("sehr kurz", where, f"{seg['length']:.2f} s, das Auge kommt kaum mit.")
        if seg["kind"] == "video" and seg["audio_file"] and seg["volume_db"] > -25 and not seg.get("reverse"):
            path = workdir(seg["file"]) / "text.json"
            if path not in cache:
                cache[path] = load(path)["words"] if path.is_file() else []
            before, after = segs[i - 2] if i > 1 else None, segs[i] if i < len(segs) else None
            joins_start = before and before["file"] == seg["file"] and abs(before["end"] - seg["start"]) < 0.05
            joins_end = after and after["file"] == seg["file"] and abs(after["start"] - seg["end"]) < 0.05
            for word in cache[path]:
                if not joins_start and word["s"] + 0.05 < seg["start"] < word["e"] - 0.05:
                    note("Schnitt im Wort", where, f"start {seg['start']:.2f} liegt in \"{word['w']}\". "
                                                   f"Besser {max(0, word['s'] - 0.1):.2f} oder {word['e'] + 0.05:.2f}.")
                if not joins_end and word["s"] + 0.05 < seg["end"] < word["e"] - 0.05:
                    note("Schnitt im Wort", where, f"end {seg['end']:.2f} liegt in \"{word['w']}\". "
                                                   f"Besser {word['e'] + 0.2:.2f} oder {max(0, word['s'] - 0.05):.2f}.")
        if seg["kind"] == "video":
            info = plan.info(seg["file"])
            zoom = seg["zoom"] * max([k["zoom"] for k in seg.get("camera") or [{"zoom": 1}]])
            if seg.get("smooth_slowmo") and info["fps"] * seg["speed"] >= 20:
                note("weiche Zeitlupe unnoetig", where, "Die Aufnahme hat genug Bilder. Ohne smooth_slowmo gibt es keine "
                                                        "verschmierten Stellen und es geht viel schneller.")
            fit = min(w / info["width"], h / info["height"]) if seg["layout"] in ("fit", "blur") else \
                max(w / info["width"], h / info["height"])
            if fit * zoom > 3.2:
                soft.append((fit * zoom, fit, i))
        # Lange ohne sichtbare Veraenderung
        if seg["kind"] == "video" and seg["speed"] <= 1.5:
            marks = [seg["at"]] + [k["t"] + seg["at"] for k in seg.get("camera") or []] + \
                [k["t"] + seg["at"] for k in seg.get("follow") or []] + [e["from"] + seg["at"] for e in seg["effects"]]
            for item in [*plan["texts"], *plan["overlays"]]:
                marks += [t for t in (item["at"], item["end"]) if seg["at"] < t < seg["at"] + seg["length"]]
            marks = sorted(m for m in marks if m <= seg["at"] + seg["length"]) + [seg["at"] + seg["length"]]
            gap, begin = max((b - a, a) for a, b in zip(marks, marks[1:]))
            if gap > (6 if short else 20):
                note("lange nichts Neues", f"ab {clock(begin)}",
                     f"{gap:.0f} s ohne Schnitt, Zoom oder Text. Nur ok, wenn im Bild genug passiert.")
    for a in range(len(segs)):
        for b in range(a + 1, len(segs)):
            x, y = segs[a], segs[b]
            if x["kind"] == y["kind"] == "video" and x["file"] == y["file"] and "freeze" not in x and "freeze" not in y:
                same = min(x["end"], y["end"]) - max(x["start"], y["start"])
                if same > 0.5 and not (x.get("mute") or y.get("mute")):
                    note("doppelt", f"Abschnitt {a + 1} und {b + 1}",
                         f"{same:.1f} s kommen zweimal vor. Ok bei Vorgriff oder Wiederholung.")
    if soft:
        worst, fit, i = max(soft)
        many = f"Abschnitt {i}" if len(soft) == 1 else f"{len(soft)} Abschnitte, am staerksten {i}"
        note("unscharf", many, f"Das Bild wird bis {worst:.1f}-fach vergroessert. " +
             ("Die Aufnahme ist dafuer klein: layout blur/split nutzen oder kuenftig hoeher aufnehmen." if fit > 3.2
              else "Weniger Zoom waere schaerfer."))
    captions = plan.get("captions")
    for i, t in enumerate(plan["texts"], 1):
        if "shape" in t:
            continue
        where, size = f"Text {i} bei {clock(t['at'])}", t.get("size", 0.07) * h
        lines = str(t.get("text", "#")).split("\n")
        wide = max(len(x) for x in lines) * size * 0.56
        x = t.get("x", 0.5) * w
        word = max((len(p) for p in " ".join(lines).split()), default=0) * size * 0.56
        if wide > w * 0.9 and word < w * 0.9 and "track" not in t:
            wide = w * 0.9  # bricht von selbst um
            lines = lines + [""]
        if wide > w * 0.96 or x - wide / 2 < -w * 0.01 or x + wide / 2 > w * 1.01:
            note("Text zu breit", where, "Ragt vermutlich aus dem Bild. Kleiner machen oder umbrechen.")
        need = 0.4 + 0.28 * sum(len(x.split()) for x in lines)
        if t["end"] - t["at"] < need and "count" not in t:
            note("Text zu kurz", where, f"{t['end'] - t['at']:.1f} s, zum Lesen eher {need:.1f} s.")
        bottom = (plan.get("caption_style") or {}).get("bottom", 0.27 if h > w else 0.07)
        if captions and abs(t.get("y", 0.5) - (1 - bottom - 0.03)) < 0.07:
            note("Text auf Untertitel", where, "Liegt auf Hoehe der Untertitel. y aendern.")
        tall = len(lines) * size * 1.15
        for seg in segs:
            if min(t["end"], seg["at"] + seg["length"]) - max(t["at"], seg["at"]) < 0.1 or t.get("track"):
                continue
            for item in seg.get("hud") or []:
                info = plan.info(seg["file"])
                iw, ih = item["area"][2] * info["width"], item["area"][3] * info["height"]
                hw = item["width"] * w
                hh = hw if item["shape"] == "circle" else hw * ih / iw
                if abs(x - item["x"] * w) < (wide + hw) / 2 * 0.95 and abs(t.get("y", .5) - item["y"]) * h < (tall + hh) / 2 * 0.95:
                    note("Text auf Anzeige", where, "Liegt auf einem hud-Ausschnitt. y aendern.")
                    break
            else:
                continue
            break
        if short and t.get("y", 0.5) > 0.82:
            note("verdeckt", where, "Im unteren Fuenftel liegen die Knoepfe der Apps.")
    lines = [t for t in plan["texts"] if "shape" not in t and not t.get("keys")]
    for i, a in enumerate(lines):
        for b in lines[i + 1:]:
            both = min(a["end"], b["end"]) - max(a["at"], b["at"])
            tall = (a.get("size", 0.07) + b.get("size", 0.07)) / 2
            if both > 0.05 and abs(a.get("y", .5) - b.get("y", .5)) < tall and abs(a.get("x", .5) - b.get("x", .5)) < 0.25:
                note("Texte uebereinander", f"bei {clock(max(a['at'], b['at']))}",
                     f"\"{str(a.get('text', '#'))[:20]}\" und \"{str(b.get('text', '#'))[:20]}\" stehen gleichzeitig an derselben Stelle.")
    if short and words and words[0]["s"] > 1.5:
        note("langsamer Anfang", "Beginn", f"Das erste Wort kommt erst nach {words[0]['s']:.1f} s.")
    if captions:
        fast = [words[i]["s"] for i in range(len(words) - 7) if words[i + 7]["e"] > words[i]["s"]
                and sum(len(q["w"]) + 1 for q in words[i:i + 8]) / (words[i + 7]["e"] - words[i]["s"]) > 27]
        if fast:
            note("Untertitel sehr schnell", f"ab {clock(fast[0])}", "Tempo dort senken oder Woerter kuerzen.")
    flashes = sorted(e["from"] + s["at"] for s in segs for e in s["effects"] if e["type"] in ("flash", "glitch"))
    if any(b - a < 1 for a, b in zip(flashes, flashes[2:])):
        note("Blitze zu dicht", "Effekte", "Mehr als zwei pro Sekunde koennen bei Epilepsie gefaehrlich sein. Bitte aendern.")
    zooms = sum(1 for s in segs for a, b in zip(s.get("camera") or [], (s.get("camera") or [])[1:]) if b["zoom"] > a["zoom"] + 0.3)
    if zooms > 10 * max(1, plan["duration"] / 60):
        note("viele Zooms", "gesamt", f"{zooms} Zooms in {clock(plan['duration'])}. Weniger wirkt staerker.")
    return notes
