"""ElevenLabs mit dem eigenen Schluessel der Person: Sounds, Musik und Stimmen. Jede Erzeugung kostet Credits von ihrem Konto."""
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from basis import HOME, Fehler, load, probe, save, show
from schluessel import get_key, settings

BASE = os.environ.get("CUTPILOT_ELEVENLABS_URL", "https://api.elevenlabs.io")
SHELF = HOME / "elevenlabs"
LIST = SHELF / "liste.json"


def ask(path, body=None, key=None, timeout=300):
    key = key or get_key("elevenlabs")
    if not key:
        raise Fehler("ElevenLabs ist nicht verbunden. Im Programm unter Einstellungen den eigenen Schlüssel eintragen, nie in den Chat.")
    request = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None,
                                     headers={"xi-api-key": key, **({"Content-Type": "application/json"} if body is not None else {})})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as answer:
            return answer.read(), answer.headers
    except urllib.error.HTTPError as e:
        text = e.read().decode("utf-8", "replace")
        try:
            detail = json.loads(text).get("detail")
            text = detail.get("message") or detail.get("status") if isinstance(detail, dict) else str(detail)
        except (ValueError, AttributeError):
            pass
        if e.code == 401:
            raise Fehler(f"ElevenLabs nimmt den Schlüssel nicht an oder ihm fehlt ein Recht: {str(text)[:200]}") from None
        raise Fehler(f"ElevenLabs meldet: {str(text)[:300]}") from None
    except (urllib.error.URLError, TimeoutError) as e:
        raise Fehler(f"ElevenLabs ist nicht erreichbar: {getattr(e, 'reason', e)}") from None


def account(key=None):
    """Tarif und Restguthaben. Fehlt dem Schluessel dieses Recht, ist beides None."""
    try:
        got = json.loads(ask("/v1/user/subscription", key=key, timeout=30)[0])
    except Fehler as e:
        if "recht" in str(e).lower() and "permission" in str(e).lower():
            return {"tier": None, "left": None}
        raise
    return {"tier": got.get("tier"), "left": max(0, got.get("character_limit", 0) - got.get("character_count", 0))}


def shelf():
    """Alles schon Erzeugte. Diese Sammlung ist privat und darf nicht als Sound-Sammlung weitergegeben werden."""
    items = load(LIST) if LIST.is_file() else []
    return [x for x in items if (SHELF / x["file"]).is_file()]


def keep(kind, text, data, cost, extra):
    SHELF.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^\w]+", "-", text.lower())[:40].strip("-") or kind
    name = f"{kind}-{slug}-{hashlib.sha256(data).hexdigest()[:8]}.mp3"
    (SHELF / name).write_bytes(data)
    item = {"id": name[:-4], "kind": kind, "text": text, "file": name, "seconds": round(probe(SHELF / name)["duration"], 2),
            "cost": cost, "made": int(time.time()), **extra}
    save(LIST, [item] + [x for x in shelf() if x["file"] != name])
    return {**item, "path": str(SHELF / name)}


def cost_of(headers):
    value = headers.get("character-cost")
    return int(value) if value and value.isdigit() else None


def sound(text, seconds=None, loop=False):
    text = str(text).strip()
    if not 3 <= len(text) <= 450:
        raise Fehler("Beschreib den Sound in 3 bis 450 Zeichen.")
    if seconds is not None and not 0.5 <= float(seconds) <= 30:
        raise Fehler("Ein Sound dauert 0.5 bis 30 Sekunden.")
    data, headers = ask("/v1/sound-generation", {"text": text, "model_id": "eleven_text_to_sound_v3", "loop": bool(loop),
                                                 **({"duration_seconds": float(seconds)} if seconds is not None else {})})
    return keep("sound", text, data, cost_of(headers), {"loop": bool(loop)})


def music(text, seconds):
    text = str(text).strip()
    if not 3 <= len(text) <= 2000:
        raise Fehler("Beschreib die Musik in 3 bis 2000 Zeichen.")
    if not 3 <= float(seconds) <= 600:
        raise Fehler("Musik dauert 3 bis 600 Sekunden.")
    data, headers = ask("/v1/music", {"prompt": text, "music_length_ms": round(float(seconds) * 1000), "model_id": "music_v2_5", "force_instrumental": True}, timeout=600)
    return keep("musik", text, data, cost_of(headers), {})


def voices():
    got = json.loads(ask("/v2/voices?" + urllib.parse.urlencode({"page_size": 60}), timeout=60)[0])
    return [{"id": v["voice_id"], "name": v.get("name"), "about": ", ".join(str(x) for x in list((v.get("labels") or {}).values())[:4])} for v in got.get("voices", [])]


def speech(text, voice):
    text = str(text).strip()
    if not 1 <= len(text) <= 5000:
        raise Fehler("Der Sprechertext hat 1 bis 5000 Zeichen.")
    if not re.fullmatch(r"[A-Za-z0-9]{8,40}", str(voice)):
        raise Fehler("Bitte zuerst eine Stimme auswählen.")
    data, headers = ask(f"/v1/text-to-speech/{voice}", {"text": text, "model_id": "eleven_multilingual_v2"})
    return keep("stimme", text, data, cost_of(headers) or len(text), {"voice": voice})


def cmd_elevenlabs(a):
    if a.was == "stand":
        return show({**account(), "vorhanden": [{k: x[k] for k in ("text", "kind", "seconds")} | {"datei": str(SHELF / x["file"])} for x in shelf()[:60]]})
    if a.was == "stimmen":
        return show(voices())
    if not a.text:
        raise Fehler("Es fehlt die Beschreibung oder der Text.")
    if not a.ja:
        raise Fehler("Das kostet Credits der Person. Erst fragen, nach einem Ja mit --ja wiederholen.")
    if os.environ.get("CUTPILOT_IM_PROGRAMM") and not settings()["claude_elevenlabs"]:
        raise Fehler("Im Programm darf Claude kein ElevenLabs-Guthaben ausgeben, bis die Person das in den Einstellungen erlaubt. "
                     "Sie kann den Sound selbst unter Ton erzeugen.")
    if a.was == "sound":
        return show(sound(a.text, a.dauer, a.schleife))
    if a.was == "musik":
        return show(music(a.text, a.dauer or 30))
    return show(speech(a.text, a.stimme))
