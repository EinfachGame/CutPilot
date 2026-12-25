---
name: thumbnail
description: Baut ein Vorschaubild (Thumbnail) für YouTube aus einem Videobild, mit Text, Pfeil, Zoom und kräftigen Farben. Verwenden bei "mach ein Thumbnail", "Vorschaubild", "Titelbild fürs Video".
argument-hint: "[video] [thema oder text]"
model: claude-opus-5-6
allowed-tools: Read Write Edit Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *) Bash(python "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *) Bash(py "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *)
---

# Thumbnail bauen

Auftrag: $ARGUMENTS

1. **Bild finden:** Mit `bilder` die stärksten Momente ansehen: klares Gesicht oder Gegner, viel Gefühl, wenig Kleinkram. Drei Kandidaten mit `standbild` in voller Größe prüfen, verwischte Bilder weglassen.
2. **Plan schreiben:** Er funktioniert wie ein Schnittplan (`${CLAUDE_PLUGIN_ROOT}/referenz/effekte.md`), Größe ist automatisch 1280x720.

```json
{ "segments": [{ "source": "C:/Videos/aufnahme.mp4", "start": 25.02, "freeze": 0.3,
    "camera": [{ "t": 0, "zoom": 1.35, "x": 0.55, "y": 0.35 }],
    "effects": [{ "type": "color", "contrast": 1.15, "saturation": 1.35 }] }],
  "texts": [{ "text": "AUTSCH!", "segment": 1, "x": 0.24, "y": 0.22, "size": 0.2, "color": "#FFD400",
              "outline_width": 0.018, "rotate": -6, "animation": "none" }] }
```

3. `thumbnail PLAN ZIEL.jpg`, dann das Bild ansehen. Die Datei bleibt unter 2 MB.
4. **Prüfen:** Verkleinert auf Handygröße noch lesbar? Höchstens 4 Wörter, `size` ab 0.15. Text nicht über Gesichter, die Ecke unten rechts frei lassen, dort steht die Videolänge. Nichts zeigen, was im Video nicht vorkommt.
5. Zwei deutlich verschiedene Fassungen anbieten, nicht zwei fast gleiche.

Immer `"animation": "none"` bei Texten und Formen, sonst sind sie im Standbild noch nicht ganz da. Eigene Logos als Ebene mit `overlays` einsetzen.
