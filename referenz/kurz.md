## Plan in Kurzform

Zeiten in Sekunden oder "1:23.5". Positionen und Größen 0 bis 1 (x links, y oben). Falsche Angaben meldet das Werkzeug.

{"format":"short","captions":true,"caption_style":{"uppercase":true,"highlight":"#FFD400","animation":"pop","words":3},
 "segments":[
  {"source":"C:/V/a.mp4","start":12.4,"end":18,"layout":"split","cam":[0.72,0.65,0.25,0.3],"moments":[{"type":"punch","t":1.2,"zoom":1.8,"text":"WAS?!"}]},
  {"source":"C:/V/a.mp4","start":95,"end":101,"speed":1.5,"transition":{"type":"fadewhite","duration":0.2}}],
 "texts":[{"text":"RUNDE 2","segment":2,"offset":0,"duration":1.5,"size":0.1,"y":0.2,"color":"#FFD400","animation":"pop"}],
 "sounds":[{"file":"sfx:boom","segment":1,"offset":1.2,"volume_db":-8}]}

**Plan:** `format` long, short, square, portrait. `look` ruhig, gaming, kino, retro, neon, sport. `captions` nur, wenn gesprochen wird. `replace` {"Mindcraft":"Minecraft"}. `music` {"file","volume_db":-22}. `effects` fürs ganze Video.
**Abschnitt:** `source` mit `start`, `end` (oder `freeze`: Sekunden Standbild), `image` oder `background` mit `duration`. `speed` 0.1 bis 20, `reverse`, `volume_db`, `mute`, `transition` (fade, fadewhite, fadeblack, slideleft, zoomin, circleopen, hblur, wipeleft ...), `fade_in`, `fade_out`, `layout`: `crop` füllt (Mitte mit `x`, `y`, dazu `zoom`), `blur` ganz sichtbar, `split` Facecam oben (`cam` = Bereich im Original), `fit`. `hud`: Anzeigen vom Rand ins Hochformat holen: [{"area":[x,y,b,h],"x":0.2,"y":0.13,"width":0.26}].
**`moments`** (Zoom, Ton und Blitz fertig verpackt, dürfen sich nicht überschneiden, nicht mit `camera`): `type` punch harter Zoom, push ruhig näher, shock Schreck, fail schwarz-weiß, win Sieg. `t` ab Beginn des Abschnitts nach `speed`, dazu `zoom` oder `focus` [x,y,b,h], `hold`, `text`.
**`camera`:** [{"t":0,"zoom":1},{"t":0.2,"zoom":1.8,"x":0.5,"y":0.4,"ease":"fast_start"}].
**`effects`:** {"type":"shake","from":1,"to":1.4,"strength":0.6}. Arten: color, temperature, black_white, vignette, glow, vhs, glitch, rgb_split, flash, shake, blur, zoom_echo, ghost, comic, duotone, light_leak, hide (`area`, `mode`), spotlight (`area`). Fertige Mischungen nennt `cutpilot vorlagen effekte`.
**`texts`:** `segment` (ab 1) mit `offset`, oder `"on":"wort"` genau auf ein gesprochenes Wort, `duration`, `x`, `y`, `size`, `color`, `box`, `rotate`, `animation` (none, fade, pop, stamp, typewriter, slide_up, blur_in, wipe). Zähler: "text":"# Kills","count":[0,3]. Formen: `shape` arrow, circle, rect mit `w`, `h`.
**`sounds`:** sfx:whoosh, pop, click, ding, boom, hit, riser, success, fail, error, glitch, tick, coin, levelup, laser, jump, heartbeat, drumroll, bassdrop, sparkle, swipe, rewind, explosion.
**`overlays`:** Bild oder Video darüber: `file`, `segment`, `offset`, `duration`, `width`, `x`, `y` oder `fill`.

## Guter Schnitt

- Die Geschichte in einem Satz: Wer will was, was kommt dazwischen, wie geht es aus? Dann erst Effekte, jeder mit Grund.
- Short: mit dem spannendsten Bild oder Satz beginnen, 15 bis 45 Sekunden, alle paar Sekunden ändert sich etwas, Ende direkt nach der Pointe. Texte nicht ins untere Fünftel und nicht an den rechten Rand.
- Langvideo: starker Anfang, Leerlauf raus, meist harte Schnitte, wenige Effekte.
- Nie mitten im Wort schneiden: 0,1 s vor dem ersten, 0,2 s nach dem letzten Wort. Spannung und Reaktion brauchen Zeit.
- Einblendungen wie Kill oder Sieg kommen nach dem Geschehen: 5 bis 10 s davor beginnen.
- Kampf im Spiel: letzter Treffer mit `punch` oder kurzer Zeitlupe (`speed` 0.4), Sound genau darauf, Sieg mit `win`.
- Facecam: `cam` aus der Vorarbeit nehmen. Ohne Facecam nie so tun, als gäbe es eine.
- Private Daten im Bild mit `hide` verdecken. Keine fremde Musik ohne Auftrag.
