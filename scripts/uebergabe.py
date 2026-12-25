"""Schreibt den Schnitt als XML (Final Cut Pro 7) fuer Premiere und DaVinci Resolve."""
from pathlib import Path
from xml.sax.saxutils import escape

from basis import RATE


def write_xml(plan, target):
    fps = plan["fps"]
    base = round(float(fps))
    ntsc = "TRUE" if fps.denominator == 1001 else "FALSE"
    rate = f"<rate><timebase>{base}</timebase><ntsc>{ntsc}</ntsc></rate>"
    w, h = plan["resolution"]
    ids, lost, video, audio = {}, [], [], {}

    def file_tag(path):
        if path in ids:
            return f'<file id="{ids[path]}"/>'
        ids[path] = f"datei-{len(ids) + 1}"
        info = plan.info(path)
        sound = (f"<audio><samplecharacteristics><depth>16</depth><samplerate>{RATE}</samplerate>"
                 "</samplecharacteristics><channelcount>2</channelcount></audio>" if info["audio_tracks"] else "")
        return (f'<file id="{ids[path]}"><name>{escape(path.name)}</name><pathurl>{escape(path.as_uri())}</pathurl>'
                f"{rate}<duration>{round(info['duration'] * float(fps))}</duration><media><video>"
                f"<samplecharacteristics><width>{info['width']}</width><height>{info['height']}</height>"
                f"</samplecharacteristics></video>{sound}</media></file>")

    for i, seg in enumerate(plan["segments"], 1):
        if seg["kind"] != "video":
            lost.append(f"Abschnitt {i} (Bild oder Farbflaeche)")
            continue
        if seg["speed"] != 1 or seg.get("reverse") or "freeze" in seg:
            lost.append(f"Abschnitt {i}: Tempo, Rueckwaerts oder Standbild")
        extras = [k for k in ("camera", "effects", "transition", "audio_effects", "text") if seg.get(k)]
        if extras:
            lost.append(f"Abschnitt {i}: {', '.join(extras)}")
        # Uebergaenge fallen weg: die Ueberlappung wird hinten vom Vorgaenger abgezogen
        after = plan["segments"][i]["overlap"] if i < len(plan["segments"]) else 0
        start, end = seg["first"], seg["first"] + seg["frames"] - after
        first = round(seg["start"] * float(fps))
        # Getrennt aufgenommene Spuren bleiben getrennt, dann laesst sich drueben neu mischen
        heard = (seg.get("mixed") or [seg["track"]]) if seg["audio_file"] else []
        for n, k in enumerate([None, *heard]):
            kind = "video" if k is None else "audio" if n == 1 else f"audio{n}"
            out = video if k is None else audio.setdefault(n, [])
            track = "" if k is None else (f"<sourcetrack><mediatype>audio</mediatype><trackindex>{k + 1}</trackindex>"
                                          "</sourcetrack>")
            out.append(f'<clipitem id="{kind}-{i}"><name>{escape(seg["file"].name)}</name>'
                       f"<duration>{round(plan.info(seg['file'])['duration'] * float(fps))}</duration>{rate}"
                       f"<start>{start}</start><end>{end}</end><in>{first}</in><out>{first + end - start}</out>"
                       f"{file_tag(seg['file'])}{track}</clipitem>")
    for name in ("overlays", "texts", "sounds", "effects"):
        if plan.get(name):
            lost.append({"overlays": "Ebenen", "texts": "Texte", "sounds": "Sounds", "effects": "Effekte"}[name])
    if plan.get("music"):
        lost.append("Musik")
    Path(target).write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n<xmeml version="5"><sequence id="schnitt">'
        f"<name>{escape(plan['output'].stem)}</name><duration>{plan['frames']}</duration>{rate}<media><video><format>"
        f"<samplecharacteristics>{rate}<width>{w}</width><height>{h}</height><pixelaspectratio>square</pixelaspectratio>"
        f"</samplecharacteristics></format><track>{''.join(video)}</track></video>"
        f"<audio>{''.join('<track>' + ''.join(audio[n]) + '</track>' for n in sorted(audio))}</audio></media></sequence></xmeml>\n", encoding="utf-8")
    return lost
