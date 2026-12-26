---
name: modelle-3d
description: Setzt 3D-Modelle, 3D-Schrift, Münzen, Würfel und Karten animiert ins Video. Verwenden bei "mach 3D-Text", "lass das Modell drehen", "blende mein Blender-Modell ein", "3D-Münze", "Minecraft-Block einfliegen lassen" oder wenn die Person eine STL-, 3MF-, OBJ-, GLB-, FBX- oder BLEND-Datei nennt.
argument-hint: "[modell oder wort] [was es tun soll]"
model: claude-opus-5-6
allowed-tools: Read Write Edit Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *) Bash(python "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *) Bash(py "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *)
---

# 3D ins Video

Auftrag: $ARGUMENTS

Zuerst `${CLAUDE_PLUGIN_ROOT}/skills/schneiden/SKILL.md` lesen, falls noch nicht geschehen. Fehlt der Baustein, nach einem Ja `einrichten --modelle` ausführen.

`modell WAS` macht daraus einen Film mit durchsichtigem Hintergrund (`.mov`) und nennt unter `overlay` den fertigen Eintrag für den Schnittplan. Nur noch `segment`, `offset`, `x`, `y` und `width` anpassen.

| WAS | Beispiel |
|---|---|
| Schrift | `modell "text:SIEG!" --rein fallen --schatten --farbe "#FFC21F"` |
| Datei | `modell C:\Modelle\schwert.glb --dauer 3 --rein pop` (auch `.stl`, `.3mf`, `.obj`, `.gltf`) |
| Blender | `modell szene.blend --dauer 4`: Bewegung, Licht und Kamera kommen aus der Datei. Auch `.fbx`. Blender muss installiert sein |
| `wuerfel` | mit `--bild block.png` auf allen Seiten, kleine Bilder bleiben pixelig (Minecraft) |
| `muenze` | `--material metall --bild logo.png` |
| `karte` | Foto oder Screenshot als dicke Karte: `--bild foto.png --bewegung pendeln` |

- `--bewegung`: `drehen` (mit `--grad`, 360 läuft rund), `pendeln`, `schweben`, `still`. Schrift lieber `pendeln`, gedreht ist sie von hinten nicht zu lesen.
- `--rein`: `pop`, `fallen` (mit Hüpfer), `heranfliegen`. `--raus`: `pop`, `wegfliegen`.
- `--winkel`, `--kamera` (Blick von oben), `--takt` (Tempo beim Pendeln), `--schatten`, `--leuchten`, `--farbe`, `--rand`, `--schrift`, `--tiefe`, `--material matt|glanz|metall`. Liegt das Modell auf der Seite, `--oben z` oder `--oben y`.
- Eigene Bewegung mit `--punkte bewegung.json`: `[{"t":0,"turn":-90,"y":1.5},{"t":0.4,"turn":0,"y":0,"ease":"over"},{"t":3}]`. Möglich sind `turn`, `tilt`, `roll` in Grad, `size`, `x`, `y`, `alpha`, dazu `ease`: `smooth`, `linear`, `fast_start`, `over` (schwingt über), `snap`.

## Ablauf

1. Zuerst ein Bild: `--bild-nur --ziel test.png`, mit Read ansehen. Steht das Modell richtig, ist es gut zu erkennen?
2. Dann den Film. Gerechnet wird auf dem Prozessor, je Sekunde Film etwa 5 bis 20 Sekunden. Für kleine Einblendungen `--groesse 500` nehmen, das geht viel schneller.
3. In den Plan einsetzen. Soll es auf ein Wort kommen: `"segment": 3, "on": "Sieg"` statt `offset`. An ein Objekt im Bild hängt es mit `track`. Beim Aufprall von `fallen` (die Hälfte von `--rein-dauer`) passt `sfx:hit` oder `sfx:boom`.
4. Vorschau, Bilder ansehen: Verdeckt es Gesicht, Untertitel oder Spielgeschehen?

Ein starker 3D-Moment wirkt mehr als fünf. Fremde Modelle nur nehmen, wenn die Person sie nutzen darf.

Nicht möglich: Modelle in die Kamerabewegung der Aufnahme einrechnen, Figuren ohne Blender bewegen (Animationen in `.glb` werden nicht abgespielt, das Modell steht in seiner Grundhaltung).
