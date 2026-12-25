# Der Schnittplan

Eine JSON-Datei. Pfade gelten ab dem Ordner des Plans, sicherer sind ganze Pfade mit `/`. Zeiten sind Sekunden (`83.5`) oder Text (`"1:23.5"`). Positionen und Größen gehen von 0 bis 1: `x` 0 ist links, `y` 0 ist oben. Unbekannte Angaben meldet das Werkzeug als Fehler, `note` ist in Unterblöcken erlaubt.

```json
{
  "format": "long",
  "output": "C:/Videos/fertig.mp4",
  "captions": false,
  "segments": [
    { "source": "C:/Videos/aufnahme.mp4", "start": "0:12.4", "end": "0:20.1", "chapter": "Einstieg" },
    { "source": "C:/Videos/aufnahme.mp4", "start": 95, "end": 130, "speed": 4, "volume_db": -20 }
  ]
}
```

## Ganzes Video

| Angabe | Bedeutung |
|---|---|
| `format` | `long` 1920x1080, `short` 1080x1920, `square` 1080x1080, `portrait` 1080x1350 |
| `resolution`, `fps` | eigene Größe `[breite, höhe]` und Bildrate. Ohne Angabe wie das erste Video, höchstens 60 |
| `quality` | 10 bis 32, kleiner ist besser und größer als Datei. Standard 18 |
| `codec` | `h264` (Standard) oder `h265` |
| `captions` | Untertitel ins Bild. Braucht vorher `text`. Eine `.srt` entsteht immer, wenn Text da ist |
| `caption_style` | `font`, `size`, `color`, `outline`, `box`, `highlight` (Farbe fürs gesprochene Wort), `uppercase`, `words`, `bottom` (Abstand von unten), `animation` (`none`, `pop`, `build`: Wörter erscheinen beim Sprechen), `emphasis` (Liste wichtiger Wörter), `emphasis_color`, `emphasis_scale`, `emphasis_numbers`, `stack` (untereinander) |
| `replace` | falsch erkannte Wörter: `{"Mindcraft": "Minecraft"}` |
| `loudness` | Lautheit, Standard -14 |
| `look` | fertiger Stil: `ruhig`, `gaming`, `kino`, `retro`, `neon`, `sport` oder eigener. Eigene Angaben im Plan gehen vor |
| `jump_zoom` | 1.05 bis 1.15: jeder zweite Schnitt in derselben Aufnahme etwas größer |
| `hud` | Anzeigen aus dem Spiel (Minikarte, Leben, Platz, Killfeed), die im Hochformat wegfallen würden, als kleine mitlaufende Ausschnitte: `[{"area":[0.02,0.58,0.16,0.4],"x":0.18,"y":0.13,"width":0.26,"shape":"rounded"}]`. `area` im Original, `x`, `y` Mitte und `width` im fertigen Bild, `shape` `rect`, `rounded`, `circle`, dazu `opacity`. Gilt für alle Aufnahmen; ein Abschnitt kann eigene haben oder mit `"hud": []` keine. Abschnitte mit `hide` zeigen keine |
| `outro` | Abspann: Text oder `{"text":"Bis morgen!","duration":8,"background":"#101418"}` |
| `music`, `sounds`, `overlays`, `texts`, `effects`, `progress_bar` | siehe `effekte.md` |

## Abschnitte (`segments`)

Sie laufen in dieser Reihenfolge. Genau eine Quelle je Abschnitt:

- `source` mit `start` und `end`, oder mit `start` und `freeze` (Standbild für so viele Sekunden)
- `image` (Foto) mit `duration`
- `background` (Farbe `"#102040"`) mit `duration`, etwa für Texttafeln

| Angabe | Bedeutung |
|---|---|
| `speed` | 0.1 bis 20. `smooth_slowmo: true` rechnet Zwischenbilder: nur bei zu wenig Bildern nötig, langsam und bei schnellen Bewegungen verschmiert |
| `reverse` | rückwärts, bis 30 Sekunden |
| `layout` | `fit` ganz sichtbar, `crop` füllt das Bild, `blur` ganz sichtbar vor unscharfem Hintergrund, `split` Facecam oben und Spiel unten. Standard: quer `fit`, sonst `crop` |
| `x`, `y`, `zoom` | fester Ausschnitt im Original: Mitte und Vergrößerung |
| `follow` | bewegter Ausschnitt bei `crop` und `split`: `[{"t":0,"x":0.3},{"t":2,"x":0.7}]` oder eine Spur: `"spur-1.json"` |
| `cam`, `cam_height` | nur `split`: Bereich der Facecam im Original und Höhe des oberen Teils (0.35) |
| `moments` | fertige Effekt-Pakete statt `camera`, siehe `effekte.md` |
| `camera` | Zoom-Fahrt, siehe `effekte.md` |
| `effects`, `audio_effects` | siehe `effekte.md` |
| `transition` | Übergang vom vorigen Abschnitt: `"fade"` oder `{"type":"wipeleft","duration":0.4}`. Beide überlappen, das Video wird um die Dauer kürzer |
| `fade_in`, `fade_out` | aus und in Schwarz, in Sekunden |
| `stabilize` | verwackelte Kamera beruhigen |
| `track` | nur diese eine Tonspur nehmen, ab 0. Meist unnötig, siehe `mix` |
| `mix` | Hat die Aufnahme getrennte Spuren für Mikrofon und Spiel (OBS), werden sie von selbst gemischt und das Spiel unter der Stimme leiser. Anpassen: `{"voice":1,"game":0,"game_db":-4,"duck":true}`, `game_db` macht das Spiel leiser oder lauter, `false` schaltet das Mischen ab. Geht im Abschnitt und für den ganzen Plan |
| `audio` | bereinigte Tondatei für das ganze Original, ersetzt den Ton |
| `mute`, `volume_db` | stumm, lauter oder leiser |
| `text` | Zeile oben im Bild über den ganzen Abschnitt |
| `captions: false` | keine Untertitel in diesem Abschnitt |
| `chapter` | Kapitelname, beginnt hier |

Zeiten in `camera`, `follow` und `effects` eines Abschnitts zählen ab dessen Anfang im fertigen Video, also nach `speed`.

## Mehrere Aufnahmen

Mit `sync A B` den Versatz bestimmen. Ist `sure` wahr, gilt: Zeit in B = Zeit in A minus `offset_s`. Dann abwechselnd Abschnitte aus A und B nehmen. Soll der Ton durchlaufen, die B-Abschnitte mit `mute` und den Ton aus A über `sounds` legen, oder B als `overlays`-Ebene mit `fill` über A legen.
