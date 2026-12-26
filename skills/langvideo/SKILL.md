---
name: langvideo
description: Schneidet Aufnahmen zu einem langen YouTube-Video im Querformat, mit Einstieg, Zooms, Texten, Musik und Kapiteln. Verwenden bei "schneid mein Video", "mach ein YouTube-Video daraus", "schneid den Stream zusammen", "nimm die Pausen raus".
argument-hint: "[videodateien] [wunschlänge]"
model: claude-opus-5-6
allowed-tools: Read Write Edit Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *) Bash(python "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *) Bash(py "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *)
---

# Langes Video schneiden

Auftrag: $ARGUMENTS

Zuerst `${CLAUDE_PLUGIN_ROOT}/skills/schneiden/SKILL.md` lesen: Werkzeug, Ablauf und Regeln gelten auch hier. Dann `${CLAUDE_PLUGIN_ROOT}/referenz/plan.md` und `${CLAUDE_PLUGIN_ROOT}/referenz/effekte.md`.

## In Runden arbeiten wie ein Cutter

1. **Inhalt.** `regiebuch.txt` lesen und den Ablauf in 4 bis 8 Kapitel teilen. Festhalten, was rausfliegt und warum: Wiederholungen, Technikprobleme, Leerlauf.
2. **Rohschnitt.** `rohschnitt --nach sprache` bei viel Gerede, `--nach ton` bei wenig. Danach `doppelt` prüfen: neue Anläufe und `false_starts`, also direkt doppelt Gesagtes. Versprecher heraus, Ausrufe wie "nein, nein" bleiben. Den Plan von Hand durchgehen: Wichtiges Spielgeschehen ohne Sprache wieder hineinnehmen. Spricht niemand, führen die Änderungen aus `anzeige` und `momente`: um jede Wende 2 bis 5 Sekunden in normalem Tempo, dazwischen raffen.
3. **Einstieg.** Die ersten 5 bis 20 Sekunden zeigen, worum es geht, gern mit einem kurzen Vorgriff auf den Höhepunkt. Langes Intro vermeiden.
4. **Rhythmus.** Nach dem Rohschnitt `timing PLAN --pointe ...` laufen lassen. Schnelle und ruhige Stellen abwechseln. Lange Wege oder Farmen mit `speed` 2 bis 8 raffen und leise machen, wichtige Momente in Zeitlupe.
5. **Bild.** Einen `look` wählen, ohne anderen Wunsch `ruhig`. Bei Schnitten in durchgehendem Gerede `jump_zoom` 1.08 setzen, dann wirken die Sprünge gewollt. Zooms auf Reaktionen und Details, Bild-im-Bild für Erklärungen, Pfeile oder Kreise für Hinweise.
6. **Ton.** Sprache klar vor allem anderen. Musik leise (`volume_db` um -22), unter Sprache automatisch leiser. Störgeräusche mit `denoise` und `low_cut`. Husten und Tippen aus `geraeusche` herausschneiden oder dort leiser machen. Meldet es lange Musik im Original, die Person auf mögliche Sperren hinweisen.
7. **Schluss.** `outro` mit kurzem Text oder gleich Schluss. Kurz, ohne langes Ausklingen. Für den Abspann bei Bedarf 10 bis 20 Sekunden ruhiges Bild.

Bei Ergebnissen über 10 Minuten zuerst Einstieg und ein Kapitel als Vorschau zeigen und eine Rückmeldung holen, bevor alles gebaut wird.

## Mitliefern

- Kapitel: `chapter` am ersten Abschnitt jedes Kapitels. Die Ausgabe nennt fertige Zeilen für die Videobeschreibung.
- Die `.srt`-Datei zum Hochladen als Untertitel. Ins Bild brennen nur auf Wunsch.
- Auf Wunsch die besten Stellen als Shorts und mit `fassungen` andere Formate.
- Drei Titelvorschläge und ein Thumbnail nach dem Skill `thumbnail`.
