---
name: videos-erzeugen
description: Erzeugt ganze Videos ohne Aufnahme oder einzelne animierte Szenen (Titel, Ranglisten, Schaubilder, Erklärungen, Intro, Abspann) und setzt sie mit Musik und Ton zu einem fertigen Video zusammen. Verwenden bei "mach ein Video über", "generier ein Video", "Erklärvideo", "animiere", "Intro", "Motion Graphics", "Trailer ohne Aufnahme".
argument-hint: "[worum geht es, wie lang, welches Format]"
model: claude-opus-5-6
allowed-tools: Read Write Edit Glob Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *) Bash(python "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *) Bash(py "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *)
---

# Videos selbst erzeugen

Auftrag: $ARGUMENTS

Du schreibst Szenen als Webseiten, `szene` macht daraus Bild für Bild ein Video. Es braucht nur Edge oder Chrome, kostet nichts und läuft ohne Internet. Befehle: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" szene ...` (Windows: `python` oder `py`).

Das sind animierte Grafiken, keine gefilmten oder fotoechten Bilder. Will die Person echte Spielszenen oder Menschen, sag das gleich und frag nach einer Aufnahme.

## Ablauf

1. **Erst die Geschichte.** Schreib zuerst auf, was in jeder Szene zu sehen und zu lesen ist, als Tabelle mit Sekunden. Der erste Satz macht neugierig, die Antwort kommt nicht sofort, am Ende steht der stärkste Moment. Fakten, die du nicht sicher weißt, nachfragen oder weglassen, nie erfinden.
2. **Ein Aussehen festlegen,** passend zum Thema: ein Hintergrund, eine Schriftfarbe, zwei Akzentfarben, eine Art der Bewegung. Das gilt in allen Szenen. Stil aus `~/.cutpilot/stil.md` und einem `look` der Person geht vor.
3. **Musik zuerst bauen:** `musik liste`, dann `musik treibend --dauer 32 --ziel material/musik.m4a`. Die Ausgabe nennt `beat_s` und `bar_s`. Szenen dauern 1, 2 oder 4 Takte, so fallen die Schnitte auf den Schlag.
4. **Szenen bauen,** jede in eine eigene Datei. Einfache Szenen aus Vorlagen, die wichtigsten selbst schreiben.
5. **Ansehen vor dem Rechnen:** `szene material/1.html --bilder 0.3,1,2.5,3.8 --dauer 4` und das Bild mit Read öffnen. `notes` meldet Text am Rand, zu kleine Schrift und Text außerhalb. Alles beheben, erst dann rechnen.
6. **Zusammensetzen** im Plan: jede Szene ein Abschnitt mit `source`, `start` 0 und `end` = `seconds` minus 0.02. Musik unter `music` mit `volume_db` -16 bis -20. Danach `schneiden`, wie in `${CLAUDE_PLUGIN_ROOT}/skills/schneiden/SKILL.md`.
7. **Prüfen:** Bilder des fertigen Videos ansehen und ehrlich sagen, was du nicht prüfen konntest. Anhören kannst du es nicht.

## Vorlagen

`szene liste` zeigt alle mit ihren Angaben. Beispiel:

```
szene vorlage:rangliste --format short --dauer 8 --daten "material/rang.json" --ziel material/2-rang.mp4
```

`--daten` ist eine JSON-Datei oder JSON als Text, unter Windows immer eine Datei. Alle nehmen `farbe`, `farbe2`, `grund`. `bauchbinde`, `abo` und `teilchen` sind durchsichtig (`.mov`) und kommen als Ebene mit `"fill": true, "volume_db": 0` über das Video. Nicht ein ganzes Video nur aus Vorlagen bauen, das wirkt wie eine Präsentation. Höchstens die Hälfte.

## Eigene Szenen

Eine normale HTML-Datei. CSS-Animationen, `requestAnimationFrame`, `setTimeout`, Canvas, SVG und WebGL laufen, die Uhr wird Bild für Bild gestellt. Bilder und Videos (`<video src="file:///...">`) vom Rechner gehen, nichts aus dem Internet. Der Baukasten `S` ist immer schon da:

```html
<!doctype html><html lang="de"><head><meta charset="utf-8"><style>
:root { --grund: #101820; --farbe: #ffb000 }
h1 { position: absolute; left: 8%; right: 8%; top: 30%; font: 800 15vmin/1 Unbounded; letter-spacing: -.04em }
#auto { position: absolute; bottom: 14%; left: 0; width: 34vmin }
</style></head><body><h1>Wer bremst, verliert.</h1><img id="auto" src="auto.png">
<script>
S.worte("h1", { art: "hoch", ab: .2, abstand: .09 });
S.bild(t => { auto.style.transform = `translateX(${S.weg(t, .4, 2.2, -40, 170, "beides")}vmin) rotate(${Math.sin(t * 20)}deg)`; });
S.ton("whoosh", .4); S.ton("hit", 1.4, -8);
</script></body></html>
```

| Baukasten | Wirkung |
|---|---|
| `S.worte(el, {art, ab, abstand, dauer, teile:"wort"})` | Text Wort für Wort oder mit `teile:"buchstabe"`. `art`: `hoch`, `knall`, `auf`, `scharf`, `kippen`, `links`, `rechts`, `blende` |
| `S.rein(el, {...})`, `S.raus(el, {...})` | ein Element auftreten und abtreten lassen |
| `S.weg(t, ab, dauer, von, bis, art)` | Wert über die Zeit. `art`: `raus`, `rein`, `beides`, `stoss`, `feder`, `gleich` |
| `S.bild((t, anteil) => ...)` | wird für jedes Bild gerufen |
| `S.zahl(el, {von, bis, ab, dauer, nach})` | Zahl hochzählen |
| `S.passend(el, größte)` | Schrift so groß, dass sie in den Kasten passt |
| `S.teilchen(art, {menge, farben, ab, vor})` | `konfetti`, `schnee`, `funken`, `regen`, `herzen`, `lichter`, `sterne`, `blasen` |
| `S.ton(name, zeit, db)` | eingebauter Sound genau auf die Bewegung, siehe `sfx` |
| `S.daten`, `S.dauer`, `S.breite`, `S.hoehe`, `S.hoch` | Angaben zur Szene, `html.hoch` gibt es im Hochformat als Klasse |

Schriften: `Unbounded` für Großes, `Figtree` für Text, dazu alle auf dem Rechner. Größen in `vmin`, damit jedes Format passt. Eigene Farben über `:root` oder `--daten`.

## So sieht es gut aus

- **Eine Sache pro Szene.** Höchstens sieben Wörter groß. Wer lesen muss, braucht etwa 0,35 s je Wort plus 0,5 s.
- **Groß.** Überschriften ab 11vmin, nichts unter 3vmin. In Shorts oben 12 % und unten 22 % frei lassen, dort liegen Knöpfe.
- **Immer etwas in Bewegung,** aber nur eins im Mittelpunkt. Auftritt schnell (0,3 bis 0,6 s, `raus` oder `stoss`), danach leicht weitertreiben, zum Beispiel 1 % Zoom pro Sekunde. Kein Standbild länger als 2 Sekunden.
- **Nacheinander, nicht gleichzeitig.** 0,05 bis 0,12 s Abstand zwischen Wörtern oder Zeilen.
- **Zeigen statt schreiben:** Balken wachsen, Karten kippen, Wege zeichnen sich, Dinge stoßen zusammen. Zeichne einfache Formen selbst in SVG, 3D kommt aus `modell`.
- **Verbunden:** Die Bewegung am Ende einer Szene führt in die nächste, gleiche Richtung oder ein Übergang wie `slideleft`. Abwechseln zwischen ruhig und laut, groß und klein.
- **Ton auf jede wichtige Bewegung,** leise (-14 bis -8 dB), nicht auf jede kleine.
- Vermeiden: alles mittig einblenden, Farbverläufe als Füllung, gleiche runde Karten in jeder Szene, Emojis als Bilder, Blinken schneller als dreimal pro Sekunde.
- Keine Figuren, Logos oder Oberflächen fremder Marken nachbauen und keine echten Personen nachmachen.

## Mit Aufnahmen mischen

Szenen sind ganz normale Clips und Ebenen. In einem Gaming-Video reichen oft ein Titel, eine Kapitelkarte oder ein Zähler als `.mov` über dem Bild. Farben aus der Aufnahme übernehmen, damit es zusammenpasst.
