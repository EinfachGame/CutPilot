![Cut Pilot: Claude cuts your footage, you just say what you want](bilder/cut-pilot.gif)

# Cut Pilot

[Deutsch](README.de.md)

**Drop in a video, say what you want, get a finished cut.** Cut Pilot is a video editor with Claude inside. It turns long recordings into YouTube videos and Shorts, and it can animate completely new videos without any footage. It runs on your own computer, as an app with a timeline and as a plugin for Claude Code.

*The animation above was made with Cut Pilot and no camera: [watch it with sound](https://github.com/EinfachGame/CutPilot/blob/medien/cut-pilot-trailer.mp4) or [look at its scenes](beispiele/trailer).*

```
/plugin marketplace add EinfachGame/CutPilot
/plugin install cut-pilot@einfachgame
```

Type both lines into Claude Code, then `/cut-pilot:programm` opens the app. Starting from zero? See [Install](#install). The app and the plugin speak German; you can write to Claude in any language.

## The app

![Preview, timeline, effects and chat](bilder/programm.png)

*Example footage: the free game SuperTuxKart. Claude's reply on the right was staged for this picture.*

1. **Drop in a recording** and write what Claude should make of it. Or leave that empty and cut it yourself.
2. **Or pick "Neues Video von Claude"** (new video by Claude): describe an idea, and Claude writes, designs and animates the whole thing.
3. **Click anything in the timeline** and tell Claude how it should change. Undo always works, for Claude's edits too.
4. **Export.** The finished video lands in `Videos/Cut Pilot`.

### Ready to click

![Filters and effects](bilder/effekte.jpg)

*All 94 filters and effects on the same shot, really rendered.*

| Panel | What is inside |
|---|---|
| Scenes | 12 animated templates: title, chapter, countdown, ranking, bar chart, versus, steps, quote, outro, lower third, subscribe reminder, particles such as confetti and snow |
| Effects | 30 filters and 64 effects, every tile previews your own picture |
| Transitions | 36, for one cut or for all of them |
| Motion | 20 camera moves and 10 speed curves |
| Text | 28 text styles, 10 caption styles |
| Sound | 30 built-in sounds, 6 kinds of music, plus a sound library through ElevenLabs |
| 3D | 3D lettering and your own models (STL, 3MF, OBJ, GLB, Blender) |

### Keys

| Key | What it does |
|---|---|
| Space | play |
| `S` | split the clip |
| `Q` / `W` | cut away everything left or right of the playhead in the clip |
| `F` | insert a freeze frame |
| `Z` | draw a box in the picture to zoom there |
| `Del`, `Ctrl+Z`, `Ctrl+D` | delete, undo, duplicate |
| Arrows | frame by frame, with Shift one second |

## What Claude can do for you

- **Understand the recording:** speech with word timing, pauses and ums, retakes, laughter and screams, scene changes, the facecam, wins and deaths in games, numbers on screen.
- **Cut it:** rough cut without dead air, highlights, cuts on the beat, timing that leaves room before a punchline, zooms exactly on a word.
- **Dress it up:** captions, text, moments such as a scare or a win, blurring that follows an object, people cut out without a green screen, split layouts for Shorts.
- **Mix the sound:** separate OBS tracks, game quieter under the voice, even loudness.
- **Create from nothing:** Claude writes scenes as small web pages, Cut Pilot renders them frame by frame, with sounds on each movement and music whose beat matches the cuts. These are animated graphics, not filmed or photorealistic footage.
- **Check the result:** cuts in the middle of a word, unreadable text, words nobody can understand.

Not possible: cutting out game characters, placing 3D into a moving camera, retouching.

## What it costs

| | |
|---|---|
| Cutting by hand, effects, scenes, built-in music | nothing |
| Claude with your Claude subscription | counts toward the usage limits of your plan |
| Claude with your own API key | billed by Anthropic. The app shows the approximate cost after each request and stops at the limit you set |
| A local AI through Ollama or LM Studio | nothing, it runs on your computer. Expect more mistakes than with Claude, and you need a strong graphics card |
| ElevenLabs | credits from your ElevenLabs account for everything you generate |

You switch between subscription, API key and local AI in the settings. To save usage, your computer does the groundwork first (speech, sounds, game events, facecam) and Claude only gets a short summary; the "Sparsam" mode uses Sonnet, "Gründlich" uses Opus. Either way [Claude Code](https://claude.com/claude-code) must be installed, because it carries out the requests. Keys stay on your computer; on Windows they are encrypted for your user account.

### ElevenLabs sounds: what is allowed

With your own key you can pick from suggestions or describe a sound, a piece of music or a voice-over. You may use the results in your videos. You may not pass them on by themselves or as a collection, which is why none are included here. On the free ElevenLabs plan, videos that earn money are excluded and ElevenLabs has to be named in the title. The [ElevenLabs terms](https://elevenlabs.io/creative-terms) apply.

## Install

**1. Python and FFmpeg.** On Windows, open the command prompt and enter:

```
winget install Python.Python.3.12
winget install Gyan.FFmpeg
```

On a Mac with Homebrew: `brew install python ffmpeg`. Then close the window and open it again. The app window also needs Microsoft Edge (already on Windows) or Google Chrome.

**2. The plugin.** In Claude Code:

```
/plugin marketplace add EinfachGame/CutPilot
/plugin install cut-pilot@einfachgame
```

**3. Set up.** Restart Claude Code, then run `/cut-pilot:einrichten`. It checks Python and FFmpeg. Speech recognition, facecam detection and 3D are optional and can be installed from the app's settings with one click.

**4. Open the app** with `/cut-pilot:programm`. It can put an icon on your desktop.

To update later: `/plugin marketplace update einfachgame`.

## Use it without the app

```
/cut-pilot:shorts C:\Videos\recording.mp4 3
/cut-pilot:langvideo C:\Videos\recording.mp4 about 10 minutes
/cut-pilot:videos-erzeugen A short video about the five best karts, 40 seconds
/cut-pilot:schneiden zoom to the facecam at 1:23 and add the text "WHAT?!"
/cut-pilot:montage C:\Videos\recording.mp4 C:\Music\song.mp3
/cut-pilot:modelle-3d "WIN!" drops into the picture at 1:23
/cut-pilot:thumbnail C:\Videos\recording.mp4
```

The [German guide](README.de.md) lists every feature and command.

## What it runs and sends

Everything Cut Pilot does is plain Python and JavaScript in this repository. It starts these programs: FFmpeg, Python, Edge or Chrome (for the window and for rendering scenes, offline), Claude Code for your requests, PowerShell on Windows (for the desktop icon, file dialog and key encryption) and Blender, if you open Blender files.

| Goes to | What and when |
|---|---|
| Anthropic, through Claude Code | your request, the recognised text and single frames |
| api.anthropic.com | your API key, only to check it when you enter one |
| Ollama or LM Studio at the address you set | the same as for Claude, if you choose the local AI |
| api.elevenlabs.io | your key and what you ask it to generate or transcribe, only if you connected it |
| PyPI, Hugging Face, GitHub | downloads of the optional add-ons, only when you click install or first use one |
| YouTube | the link you give when you ask for popular moments |

There is no telemetry and no server of our own.

## Privacy

Your original videos are never changed, and cutting happens on your computer. Claude receives single frames and the recognised text so it can decide. ElevenLabs receives only what you ask it to generate or transcribe. The app only listens on your own machine.

## Good to know

- Tested on Linux with FFmpeg 6. Windows and macOS are supported by the code but have had little testing so far; please open an issue if something breaks.
- Preview effects are close approximations. "Genaue Vorschau" renders the exact picture.
- Self-test: `python3 tests/test_alles.py`

## License

Cut Pilot is free under the [MIT License](LICENSE): use it, change it and share it, just keep the copyright notice. These parts keep their own licences:

Fonts: Unbounded and Figtree (SIL Open Font License). Face detection YuNet (MIT) and tracking VitTrack (Apache 2.0), licences are next to the files in `modelle/`. The example pictures show the free game SuperTuxKart and belong to its authors.
