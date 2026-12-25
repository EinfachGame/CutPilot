# Beispiel: Gaming-Short ohne Sprache

Aufnahme: zwei Runden Kartrennen, 2 Minuten, niemand spricht. Daraus wurde ein Short von 20 Sekunden. Das Beispiel zeigt den Denkweg. Nicht nachbauen, sondern auf die eigene Aufnahme übertragen.

## Vom Material zur Geschichte

1. **Übersicht:** `bilder` über das ganze Rennen, dann dichter an auffälligen Stellen. Die Platzierung unten rechts verriet die Wendepunkte: 6, 5, 3, 4, 3, 4.
2. **Die Geschichte in einem Satz:** "Platz 3 ist sicher, bis genau der Gegner von vorhin auf den letzten Metern vorbeizieht." Erst mit diesem Satz den Plan beginnen. Findet sich keiner, ist die Stelle kein Short.
3. **Was der Satz braucht:** ein Ziel (Platz 3), einen Gegner (blaues Luftkissenboot), eine Wende (Überholen im Ziel). Alles andere fliegt raus, auch schöne Bilder.

## Warum es so geschnitten ist

- **Vorgriff:** 0,75 s vom Finale, Standbild in Schwarz-Weiß, "PLATZ 3 IST SICHER. Oder?". Die Frage hält die Leute dran.
- **Gegner vorstellen:** Standbild mit Kreis und "Merkt euch den da." Ohne diese Stelle würde das Ende niemand verstehen.
- **Tempo:** Start und Runde 2 nur kurz. Die Zeitlupe gibt es genau einmal, an der Wende.
- **Text erzählt, was man nicht sieht.** "Final lap!" schreibt das Spiel schon selbst, also kein eigener Text dazu.
- **`hud`:** Minikarte und Platz wären im Hochformat weggefallen, sind aber die halbe Geschichte. Texte stehen deshalb darunter.
- **`follow` mit Spur** nur dort, wo sich beide Karts bewegen. Sonst reicht ein fester Ausschnitt.
- **Ton:** Jeder Sound gehört zu etwas Sichtbarem: Auslöser beim Standbild, Schlag beim Rempler, Anstieg vor der Wende.

## Der Plan

```json
{
  "format": "short",
  "look": "gaming",
  "hud": [
    {"area": [0.81, 0.66, 0.19, 0.338], "x": 0.81, "y": 0.125, "width": 0.28, "shape": "circle"},
    {"area": [0.02, 0.58, 0.16, 0.4], "x": 0.18, "y": 0.13, "width": 0.26, "shape": "rounded"}
  ],
  "output": "rennen-short.mp4",
  "music": {"file": "musik.mp3", "volume_db": -20, "fade_in": 0.3},
  "segments": [
    {"source": "rennen.mp4", "start": 107.5, "end": 108.25, "x": 0.44},
    {"source": "rennen.mp4", "start": 108.25, "freeze": 1.2, "x": 0.44, "effects": [{"type": "black_white"}]},
    {"source": "rennen.mp4", "start": 8.6, "end": 11.9, "x": 0.5},
    {"source": "rennen.mp4", "start": 56.4, "end": 58.0, "x": 0.5},
    {"source": "rennen.mp4", "start": 88.4, "end": 89.85, "x": 0.4},
    {"source": "rennen.mp4", "start": 89.85, "freeze": 1.3, "x": 0.38},
    {"source": "rennen.mp4", "start": 90.0, "end": 92.4, "x": 0.5, "follow": "schnitt/rennen.mp4/kart.json", "effects": [{"type": "shake", "from": 0.75, "to": 1.3, "strength": 0.6}, {"type": "rgb_split", "from": 0.75, "to": 1.05}]},
    {"source": "rennen.mp4", "start": 97.9, "end": 100.4, "x": 0.5, "follow": "schnitt/rennen.mp4/kart.json", "moments": [{"type": "win", "t": 0.3, "zoom": 1.2, "text": "PLATZ 3!", "y": 0.32}]},
    {"source": "rennen.mp4", "start": 107.0, "end": 107.9, "x": 0.45},
    {"source": "rennen.mp4", "start": 107.9, "end": 109.15, "x": 0.42, "speed": 0.45, "camera": [{"t": 0, "zoom": 1}, {"t": 2.7, "zoom": 1.35, "x": 0.62, "y": 0.6, "ease": "linear"}]},
    {"source": "rennen.mp4", "start": 109.15, "end": 111.3, "x": 0.5, "moments": [{"type": "fail", "t": 0.1, "text": "PLATZ 4", "y": 0.32, "zoom": 1.25}]}
  ],
  "texts": [
    {"text": "PLATZ 3\nIST SICHER.", "segment": 2, "y": 0.31, "size": 0.06, "animation": "stamp"},
    {"text": "Oder?", "segment": 2, "offset": 0.45, "y": 0.42, "size": 0.06, "color": "#FFFFFF"},
    {"text": "Start: Platz 6", "segment": 3, "offset": 0.2, "duration": 2.4, "y": 0.28, "size": 0.05, "box": "#141021", "animation": "slide_right"},
    {"text": "Merkt euch\nden da.", "segment": 6, "y": 0.3, "size": 0.055, "animation": "pop"},
    {"shape": "circle", "segment": 6, "offset": 0.15, "x": 0.7, "y": 0.79, "w": 0.58, "h": 0.36, "color": "#FF4D4D", "line": 0.008},
    {"text": "nein", "segment": 10, "offset": 0.3, "duration": 0.7, "y": 0.27, "size": 0.05, "color": "#FFFFFF"},
    {"text": "nein", "segment": 10, "offset": 1.0, "duration": 0.7, "y": 0.31, "size": 0.07, "color": "#FFFFFF"},
    {"text": "NEEEIN!", "segment": 10, "offset": 1.75, "y": 0.35, "size": 0.075, "color": "#FF4D4D", "animation": "stamp"}
  ],
  "sounds": [
    {"file": "sfx:shutter", "segment": 2, "volume_db": -6},
    {"file": "sfx:tick", "segment": 3, "offset": 0, "volume_db": -8},
    {"file": "sfx:ding", "segment": 4, "volume_db": -12},
    {"file": "sfx:error", "segment": 6, "offset": 0.1, "volume_db": -10},
    {"file": "sfx:hit", "segment": 7, "offset": 0.75, "volume_db": -4},
    {"file": "sfx:whoosh_long", "segment": 8, "volume_db": -12},
    {"file": "sfx:riser", "segment": 10, "offset": 0.7, "volume_db": -14}
  ]
}
```
