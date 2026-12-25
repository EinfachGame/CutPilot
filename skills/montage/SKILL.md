---
name: montage
description: Schneidet eine Montage aus Höhepunkten im Takt der Musik, etwa Kills, Siege oder Stunts. Verwenden bei "mach eine Montage", "Highlight-Video mit Musik", "schneid das auf den Beat".
argument-hint: "[video] [musik]"
model: claude-opus-5-6
allowed-tools: Read Write Edit Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *) Bash(python "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *) Bash(py "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *)
---

# Montage im Takt

Auftrag: $ARGUMENTS

Zuerst `${CLAUDE_PLUGIN_ROOT}/skills/schneiden/SKILL.md` lesen, falls noch nicht geschehen.

1. **Musik:** Datei der Person nehmen oder mit dem Skill `elevenlabs` erzeugen. Bekannte Lieder können auf YouTube gesperrt werden, das einmal sagen.
2. **Takt:** `takt MUSIK`. Liegt `sure` unter 0.3, ist das Tempo unsicher: der Person sagen und die Schnitte lieber nach `strong_hits` setzen.
3. **Höhepunkte:** `momente`, `anzeige` (etwa die Kills), `geraeusche` und laute Stellen sammeln. Für jeden mit `bilder` im Abstand von 0,3 s den genauen Augenblick bestimmen: der Treffer, nicht die Meldung danach.
4. **Reihenfolge:** zweitbester zuerst, bester zum Schluss. Die Zeiten in dieser Reihenfolge angeben.
5. `montage VIDEO MUSIK --zeiten 48.2,12.6,91 --laenge 45 --schlaege 4`. Ruhige Musik eher 8 Schläge, schnelle Stellen 2. `--start` für den Einstieg kurz vor dem Refrain, `--format short` für hochkant.
6. Den Plan verfeinern: nicht jeder Schnitt braucht einen Zoom. Vor dem größten Moment einmal `speed` 0.4, danach harter Schnitt. Wer Abschnitte verlängert oder verkürzt, verschiebt alles danach aus dem Takt. Darum Zeitlupe immer so rechnen, dass der Abschnitt gleich lang bleibt.
7. Vorschau, Bilder ansehen, bauen, `pruefen`.
