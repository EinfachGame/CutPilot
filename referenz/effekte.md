# Kamera, Effekte, Ebenen, Texte, Ton

## Momente: fertige Effekt-Pakete

Der schnelle Weg. Zoom, Wackeln, Blitz, Text und Sound passen sich dem `look` an.

```json
"moments": [
  { "type": "punch", "t": 1.2, "focus": [0.72, 0.65, 0.25, 0.3], "text": "WAS?!" },
  { "type": "win", "t": 6 }
]
```

| `type` | Wirkung |
|---|---|
| `punch` | harter Zoom, kurz halten, zurück |
| `push` | ruhig heran und zurück |
| `shock` | Schreck: Ruck, Farbversatz, Blitz |
| `fail` | schwarz-weiß, langsam näher |
| `win` | Blitz, Leuchten, leicht näher |

Angaben: `t` ab Beginn des Abschnitts oder `"on": "wort"` (siehe unten), `focus` oder `zoom`, `hold` in Sekunden, `text` mit Höhe `y` (0.22), `sound` (`true`, `false`, `"sfx:boom"` oder eigene Datei). Momente dürfen sich nicht überschneiden. Nicht zusammen mit `camera`. Eigene Looks liegen als JSON in `~/.cutpilot/looks/`, Aufbau wie in `looks/` im Plugin.

## An ein Objekt hängen (Spuren)

`verfolgen VIDEO --von 12 --bis 18 --bereich 0.4,0.3,0.1,0.2` merkt sich ein Objekt und schreibt `spur-1.json` in den Arbeitsordner. Den Bereich eng um das Objekt an einem Standbild bei `--von` ablesen, danach das Kontrollbild ansehen. Die Spur endet bei einem Bildwechsel oder wenn das Objekt verschwindet, `lost` sagt wo. Dann ab dort neu verfolgen.

| Zweck | Angabe |
|---|---|
| Ausschnitt folgt (hochkant) | im Abschnitt `"follow": "spur-1.json"` |
| Kamera folgt mit Zoom | im Abschnitt `"camera": {"track": "spur-1.json", "zoom": 2}` |
| Mitwandernd verdecken | `{"type":"hide","track":"spur-1.json","mode":"pixelate","grow":1.35}` |
| Text, Form oder Ebene klebt am Objekt | `"segment": 2, "track": "spur-1.json", "dx": 0, "dy": -0.15` |

Beim Verdecken muss die Spur die ganze Zeit abdecken, sonst meldet das Werkzeug einen Fehler. Trotzdem jede Sekunde im Ergebnis ansehen. Texte an einer Spur können nur `none` und `fade`. Spuren gehen nicht mit `split`.

## Zoom-Fahrten (`camera` im Abschnitt)

Punkte über die Zeit. Was fehlt, bleibt wie beim Punkt davor.

```json
"camera": [
  { "t": 0, "zoom": 1 },
  { "t": 0.4, "focus": [0.72, 0.65, 0.25, 0.3] },
  { "t": 2.5 },
  { "t": 2.9, "zoom": 1, "x": 0.5, "y": 0.5 }
]
```

- `focus`: Bereich, der das Bild füllen soll, etwa die Facecam. Oder `zoom` (1 bis 8) mit `x`, `y`.
- Bereiche gelten im fertigen Bild, also nach dem `layout`. Bei `crop` oder `split` am Vorschaubild ablesen.
- `ease`: `smooth` weich, `linear`, `fast_start` schnell los, `snap` springt am Zielpunkt.
- `rotate` in Grad, dabei mindestens `zoom` 1.2, sonst sieht man Ränder.

Übliche Werte: harter Witz-Zoom 0,1 bis 0,2 s mit `fast_start`, ruhiger Zoom 0,5 bis 1 s, langsames Heranfahren über den ganzen Abschnitt von 1 auf 1.1. Mehr als `zoom` 3 wird bei 1080p unscharf.

## Bildeffekte (`effects`)

Im Abschnitt oder fürs ganze Video. `{"type":"flash","from":1.2,"to":1.5,"strength":0.7}`. Ohne `from` und `to` gilt der Effekt durchgehend.

| `type` | Angaben |
|---|---|
| `color` | `brightness` -1 bis 1, `contrast`, `saturation`, `gamma` (1 ist normal) |
| `temperature` | `kelvin`: 3500 warm, 8000 kühl |
| `lut` | `file`: Farb-Look als `.cube` |
| `black_white`, `sepia`, `invert`, `mirror`, `upside_down` | keine |
| `blur`, `pixelate`, `sharpen`, `denoise`, `grain`, `vignette`, `glow`, `vhs`, `glitch`, `rgb_split`, `flash`, `shake` | `strength` 0 bis 1 |
| `posterize` | `levels` 3 bis 16, wenige Farbstufen |
| `duotone` | `dark`, `light` als Farben, `strength` |
| `color_splash` | `color` bleibt bunt, der Rest wird grau, `similarity` |
| `neon_edges` | leuchtende Kanten, `color`, `strength` |
| `frame` | Rahmen, `color`, `size` |
| `split_screen` | `count` 2 bis 4, Bild mehrfach |
| `pulse` | sanftes Pulsieren, `bpm`, `strength` |
| `rainbow` | `speed` |
| `scanlines`, `ghost` (Nachbild), `trails` (Lichtspuren), `comic`, `oil`, `film` (alter Film), `dream`, `tilt_shift`, `light_leak`, `disco`, `wobble`, `zoom_echo`, `drift_colors`, `strobe` | `strength` 0 bis 1 |
| `mirror_halves`, `mirror_four`, `pop_art`, `sketch`, `emboss`, `blueprint`, `heat`, `night_vision`, `handheld`, `swap_colors` | keine |
| `fisheye` | `strength` -1 bis 1 |
| `cinema_bars` | `size`, Höhe der schwarzen Balken |
| `hide` | `area` verdecken, `mode`: `blur`, `pixelate`, `black`; `path` für bewegte Bereiche |
| `spotlight` | `area` bleibt hell, der Rest wird dunkel |

Geschmackvolle Mischungen davon: `vorlagen filter`, `vorlagen effekte`. Kräftige Effekte nur kurz mit `from` und `to`, ein Filter gilt am besten für alle Abschnitte über `effects` im Plan.

`hide` wirkt vor dem Zoom. Für Passwörter und Adressen `black` nehmen, Unschärfe kann man manchmal zurückrechnen. Danach mit `bilder` jede Stelle prüfen, an der sich etwas bewegt.

## Übergänge (`transition`)

`fade`, `fadeblack`, `fadewhite`, `dissolve`, `wipeleft/right/up/down`, `slideleft/right/up/down`, `smoothleft/right/up/down`, `circleopen`, `circleclose`, `circlecrop`, `rectcrop`, `zoomin`, `pixelize`, `radial`, `hblur`, `squeezeh`, `squeezev`, `coverleft`, `coverright`, `revealleft`, `revealright`, `diagtl`, `diagbr`, `hlwind`, `hrwind`, `vertopen`, `horzopen`.

Harter Schnitt ist der Normalfall. Übergänge für Orts- oder Zeitwechsel, meist 0,2 bis 0,5 s.

## Wann etwas kommt

`overlays`, `texts` und `sounds` brauchen entweder `at` (Zeit im fertigen Video) oder `segment` (Nummer ab 1) mit `offset`. `segment` ist besser, weil es bei Änderungen mitwandert. Ende mit `duration` oder `end`.

**Genau auf ein Wort:** `"segment": 3, "on": "Creeper"` statt `offset`, auch mehrere Wörter (`"on": "ein Creeper"`). `"shift": -0.1` verschiebt etwas. In `moments` ebenso statt `t`. Braucht vorher `text`; es zählt, was in `text.json` steht, nicht `replace`. Das ist besser als gerechnete Zeiten, weil es bei jeder Änderung stimmt.

## Ebenen (`overlays`): Bild-im-Bild, Fotos, Memes, Greenscreen

```json
{ "file": "aufnahme.mp4", "start": 95.2, "segment": 3, "duration": 3,
  "crop": [0.72, 0.65, 0.25, 0.3], "shape": "circle", "border": 0.006, "border_color": "#FFD400",
  "width": 0.22, "x": 0.85, "y": 0.2, "enter": "slide_left", "leave": "fade" }
```

- `file`: Bild oder Video. `start`: Einstieg in die Datei. `loop` für Wiederholung.
- `width`: Breite im Verhältnis zum Bild, `x`, `y`: Mitte der Ebene. `fill: true` füllt alles, gut für Zwischenbilder, während der Ton weiterläuft.
- `crop` schneidet einen Teil heraus, `shape`: `rect`, `rounded`, `circle`.
- `remove_color: "#00FF00"` entfernt den Greenscreen, dazu `similarity` (0.15) und `smooth_edge` (0.05). Die Farbe am Standbild ablesen.
- `path`: Bewegung `[{"t":0,"x":0.2,"y":0.3},{"t":1,"x":0.6}]`. `enter`, `leave`: `none`, `fade`, `slide_left/right/up/down`.
- `opacity`, `rotate`. `blend`: `screen`, `add`, `multiply`, nur mit `fill`, etwa für Lichteffekte auf Schwarz.
- **Ohne Greenscreen:** `freistellen VIDEO --von 5 --bis 12` macht aus echten Menschen eine `.mov` mit durchsichtigem Hintergrund, mit `--bereich` nur aus der Facecam. Als Ebene einsetzen. Dauert auf dem Prozessor etwa fünfmal so lang wie der Ausschnitt.
- `above_text: true` legt die Ebene vor die Schrift. **Text hinter einer Person:** Abschnitt normal, Text darüber, freigestellte Person mit `fill` und `above_text` zur gleichen Zeit.
- `volume_db` nimmt den Ton des Videos mit, ohne die Angabe bleibt es stumm.

- **3D:** `modell` macht aus Modellen und Schrift solche Ebenen, siehe Skill `modelle-3d`.

## Texte und Formen (`texts`)

```json
{ "text": "WAS?!", "segment": 2, "offset": 0.4, "duration": 1.2, "x": 0.5, "y": 0.25,
  "size": 0.12, "color": "#FFD400", "animation": "pop", "rotate": -5 }
```

- `size` im Verhältnis zur Bildhöhe, `font`, `color`, `outline`, `outline_width`, `box` (Farbe des Kastens), `layer` (höher liegt vorn).
- `animation`: `none`, `fade`, `pop`, `slide_left/right/up/down`, `typewriter`, `stamp` (knallt herein), `blur_in` (wird scharf), `wipe` (fährt auf). `glow` 0 bis 1 lässt den Rand leuchten.
- Zähler: `"text": "Noch # Herzen", "count": [10, 0]`.
- Formen: `"shape": "arrow"`, `"circle"` oder `"rect"` mit `w`, `h`, `color`, `line`, `filled`, `rotate`. Der Pfeil zeigt ohne Drehung nach rechts, `rotate` dreht im Uhrzeigersinn.
- Die Schrift muss auf dem Rechner installiert sein, sonst wird eine andere genommen. Farbige Emojis gehen nicht, dafür ein Bild als Ebene nehmen.

`"progress_bar": true` zeigt einen Fortschrittsbalken, oder mit `color`, `height`, `position` (`top`, `bottom`).

## Ton

`sounds`: Sprecherstimmen, Soundeffekte, einzelne Töne.

```json
{ "file": "ton/whoosh.mp3", "segment": 2, "offset": 0.1, "volume_db": -8 }
{ "file": "ton/sprecher.mp3", "at": 12, "duck": true, "captions": true }
```

- Eingebaute Soundeffekte ohne Datei: `"file": "sfx:whoosh"`. Es gibt `whoosh`, `whoosh_long`, `pop`, `click`, `ding`, `boom`, `hit`, `riser` (2 s, endet auf dem Höhepunkt), `success`, `fail`, `error`, `glitch`, `shutter`, `tick`, `coin`, `levelup`, `laser`, `jump`, `powerdown`, `heartbeat`, `drumroll`, `bassdrop`, `sparkle`, `swipe`, `typing`, `alarm`, `rewind`, `whistle`, `notification`, `explosion`.
- `duck: true` macht alles andere leiser, solange der Sound läuft.
- `start`, `duration`, `speed`, `fade_in`, `fade_out`, `audio_effects`, `track`.
- Ton soll vor oder nach dem Bild wechseln: Abschnitt mit `mute`, den Ton aus derselben Videodatei als `sounds` mit `start` und früherem `at` legen.

`music`: ein Stück unter dem ganzen Video, wiederholt sich. `file`, `volume_db` (-22), `start`, `fade_in`, `fade_out`, `duck` (Standard an). Mehrere Stücke als `sounds` mit `duration` und Blenden.

`audio_effects`: `[{"type":"denoise"},{"type":"low_cut"}]`

| `type` | Wirkung |
|---|---|
| `denoise` (`strength`), `low_cut` (`hertz`), `compress` (`ratio`), `soften_s` | Stimme sauberer |
| `bass`, `treble` (`db`) | Klang |
| `pitch` (`factor`), `deep_voice`, `high_voice`, `robot` | Stimme verändern |
| `echo`, `reverb` (`strength`), `telephone`, `muffled` (`hertz`) | Raum und Witz |

## Spielmomente erkennen

- `momente VIDEO --spiel NAME`: Wortlisten für `allgemein`, `minecraft`, `fortnite`, `f1`, `fussball`. Eigene Wörter mit `--worte "Epischer Sieg,Runde gewonnen"`, dauerhaft in `~/.cutpilot/spiele.json`.
- `--bereich 0.2,0.1,0.6,0.4` sucht nur dort, wo die Meldung erscheint. Das ist schneller und genauer.
- Für Symbole ohne Schrift: Ausschnitt mit `standbild VIDEO --at 1:02 --bereich x,y,b,h --ziel kill.png` speichern, dann `momente VIDEO --vorlage kill.png`.
- Lange Aufnahmen werden gröber abgesucht. `--schritt 1` sucht jede Sekunde und dauert länger.
- Die Einblendung kommt nach dem Geschehen. Den Schnitt meist 5 bis 10 Sekunden davor beginnen und das Bild ansehen.

## Rezepte

- **Schreck- oder Witz-Zoom:** `camera` in 0,15 s mit `fast_start` auf das Gesicht, `shake` für 0,4 s, tiefer Soundeffekt.
- **Facecam groß, dann zurück:** `focus` auf die Facecam, halten, in 0,4 s zurück.
- **Facecam einfrieren:** Abschnitt mit `freeze` 1,2 s, `black_white`, Text mit `pop`.
- **Wiederholung in Zeitlupe:** gleicher Zeitraum noch einmal mit `speed` 0.4 und `cinema_bars`, davor `flash`.
- **Zeitraffer:** `speed` 6, Originalton -25 dB, Musik darunter.
- **Tempo anziehen:** eine Szene in 3 bis 5 Abschnitte teilen, `speed` 1, 1.6, 2.5, 4.
- **Schnitt auf den Beat:** für mehrere Höhepunkte `montage`. Mit `music` im Plan macht das `timing`, soweit die Abschnitte Luft haben.
- **Erklärung:** `spotlight` auf die Stelle, Pfeil mit `slide_right`, kurzer Text im Kasten.
