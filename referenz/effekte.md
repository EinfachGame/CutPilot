# Kamera, Effekte, Ebenen, Texte, Ton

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
| `fisheye` | `strength` -1 bis 1 |
| `cinema_bars` | `size`, Höhe der schwarzen Balken |
| `hide` | `area` verdecken, `mode`: `blur`, `pixelate`, `black`; `path` für bewegte Bereiche |
| `spotlight` | `area` bleibt hell, der Rest wird dunkel |

`hide` wirkt vor dem Zoom. Für Passwörter und Adressen `black` nehmen, Unschärfe kann man manchmal zurückrechnen. Danach mit `bilder` jede Stelle prüfen, an der sich etwas bewegt.

## Übergänge (`transition`)

`fade`, `fadeblack`, `fadewhite`, `dissolve`, `wipeleft/right/up/down`, `slideleft/right/up/down`, `smoothleft/right/up/down`, `circleopen`, `circleclose`, `circlecrop`, `rectcrop`, `zoomin`, `pixelize`, `radial`, `hblur`, `squeezeh`, `squeezev`, `coverleft`, `coverright`, `revealleft`, `revealright`, `diagtl`, `diagbr`, `hlwind`, `hrwind`, `vertopen`, `horzopen`.

Harter Schnitt ist der Normalfall. Übergänge für Orts- oder Zeitwechsel, meist 0,2 bis 0,5 s.

## Wann etwas kommt

`overlays`, `texts` und `sounds` brauchen entweder `at` (Zeit im fertigen Video) oder `segment` (Nummer ab 1) mit `offset`. `segment` ist besser, weil es bei Änderungen mitwandert. Ende mit `duration` oder `end`.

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
- `volume_db` nimmt den Ton des Videos mit, ohne die Angabe bleibt es stumm.

## Texte und Formen (`texts`)

```json
{ "text": "WAS?!", "segment": 2, "offset": 0.4, "duration": 1.2, "x": 0.5, "y": 0.25,
  "size": 0.12, "color": "#FFD400", "animation": "pop", "rotate": -5 }
```

- `size` im Verhältnis zur Bildhöhe, `font`, `color`, `outline`, `outline_width`, `box` (Farbe des Kastens), `layer` (höher liegt vorn).
- `animation`: `none`, `fade`, `pop`, `slide_left/right/up/down`, `typewriter`.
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

## Rezepte

- **Schreck- oder Witz-Zoom:** `camera` in 0,15 s mit `fast_start` auf das Gesicht, `shake` für 0,4 s, tiefer Soundeffekt.
- **Facecam groß, dann zurück:** `focus` auf die Facecam, halten, in 0,4 s zurück.
- **Facecam einfrieren:** Abschnitt mit `freeze` 1,2 s, `black_white`, Text mit `pop`.
- **Wiederholung in Zeitlupe:** gleicher Zeitraum noch einmal mit `speed` 0.4 und `cinema_bars`, davor `flash`.
- **Zeitraffer:** `speed` 6, Originalton -25 dB, Musik darunter.
- **Tempo anziehen:** eine Szene in 3 bis 5 Abschnitte teilen, `speed` 1, 1.6, 2.5, 4.
- **Schnitt auf den Beat:** Zeiten aus `takt` nehmen und Abschnitte so lang machen, dass Schnitte darauf fallen. Die Zeiten sind geschätzt, an 2 bis 3 Stellen prüfen.
- **Erklärung:** `spotlight` auf die Stelle, Pfeil mit `slide_right`, kurzer Text im Kasten.
