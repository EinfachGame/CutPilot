"""Schreibt eine Seite, auf der man den Schnitt ansehen und Anmerkungen machen kann."""
import json
import urllib.parse
from pathlib import Path

from basis import Fehler, clock


def describe(seg):
    if seg["kind"] == "background":
        return "Farbtafel"
    name = Path(str(seg["file"])).name
    if seg["kind"] == "image":
        return f"Bild {name}"
    parts = [f"{name} ab {clock(seg['start'])}"]
    if "freeze" in seg:
        parts.append("Standbild")
    if seg["speed"] != 1:
        parts.append(f"Tempo {seg['speed']:g}")
    if seg.get("reverse"):
        parts.append("rueckwaerts")
    if seg.get("transition"):
        parts.append(f"Uebergang {seg['transition']['type']}")
    return ", ".join(parts)


def write_page(plan, plan_path, video):
    if not video.is_file():
        raise Fehler("Dieses Video gibt es noch nicht. Erst schneiden.")
    items = []

    def add(kind, a, b, info):
        items.append({"kind": kind, "at": round(a, 2), "end": round(b, 2), "info": str(info)[:80]})

    for seg in plan["segments"]:
        for e in seg["effects"]:
            add("Effekt", seg["at"] + e["from"], seg["at"] + min(e["to"], seg["length"]), e["type"])
        keys = seg.get("camera") or []
        for a, b in zip(keys, [*keys[1:], {"t": seg["length"]}]):
            if a["zoom"] > 1.02:
                add("Zoom", seg["at"] + a["t"], seg["at"] + min(b["t"], seg["length"]), f"{a['zoom']:.1f}-fach")
    for t in plan["texts"]:
        add("Text", t["at"], t["end"], t.get("text", t.get("shape", "")))
    for o in plan["overlays"]:
        add("Ebene", o["at"], o["end"], Path(str(o["file"])).name)
    for s in plan["sounds"]:
        add("Sound", s["at"], s["end"], Path(str(s["file"])).name)
    data = {"title": video.stem, "video": urllib.parse.quote(video.name), "length": plan["duration"], "plan": str(plan_path),
            "segments": [{"at": round(s["at"], 3), "end": round(s["at"] + s["length"], 3), "info": describe(s)}
                         for s in plan["segments"]], "items": items}
    # </script> im Text darf die Seite nicht beenden
    text = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    page = Path(__file__).with_name("ansicht.html").read_text(encoding="utf-8").replace("__DATEN__", text)
    target = video.with_name(video.stem + "-ansicht.html")
    target.write_text(page, encoding="utf-8")
    return target
