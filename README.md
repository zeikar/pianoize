<p align="center">
  <img src="viewer/images/social.png" width="100%" alt="pianoize: green and blue notes falling onto a lit 88-key piano keyboard, the right hand in green and the left in blue, beside the tagline: Turn any song into a two-hand piano arrangement, played as falling notes.">
</p>

# pianoize

**Turn any song into a two-hand piano arrangement, played as falling notes.**

pianoize is a plugin for [Claude Code](https://claude.com/claude-code) and [Codex](https://developers.openai.com/codex/) with a Python CLI. Give it a YouTube link or an audio file, or a Nintendo DS game's ROM. It transcribes the song on your machine, or reads the game's own notes, and your agent writes a two-hand piano arrangement bar by bar. The CLI builds the score into MIDI, checks it, and renders it as audio and a Synthesia-style falling-notes video. The recording never leaves your computer, and by default every model it runs on your machine is MIT-licensed, so nothing you make carries a model's license terms.

[**Open the viewer**](https://zeikar.dev/pianoize/) · [Watch on YouTube](https://www.youtube.com/@pianoizemusic) · [Quick start](#quick-start) · [How it works](#how-it-works) · [Docs](#documentation)

<p align="center">
  <a href="https://www.youtube.com/watch?v=E8ZKPKiuF8w"><img src="viewer/images/tower-of-flower.webp" width="100%" alt="A looping clip of a pianoize video: green and blue notes fall onto a lit 88-key keyboard, with flares and sparks where they land, over the dimmed jacket of Tower of Flower (花の塔)."></a>
  <br>
  <sub>▶ Four bars of Tower of Flower (花の塔) by さユり, Lycoris Recoil ED; click for the whole video, with sound. Background: the single's jacket ©SL/A,A,B</sub>
</p>

<p align="center">
  <a href="https://www.youtube.com/watch?v=1TtJTxuAGCM"><img src="https://img.youtube.com/vi/1TtJTxuAGCM/maxresdefault.jpg" width="48%" alt="Watch on YouTube: Beacon of Light (光の道標), Kano, Azur Lane ED, arranged and rendered by pianoize"></a>
  <a href="https://www.youtube.com/watch?v=QRrSLk3-vbM"><img src="https://img.youtube.com/vi/QRrSLk3-vbM/maxresdefault.jpg" width="48%" alt="Watch on YouTube: Time Machine (タイムマシン), 1640mP feat. Hatsune Miku, arranged and rendered by pianoize"></a>
  <br>
  <sub>▶ Two sung songs, arranged from tsumugi's transcription and melody and rendered by pianoize</sub>
</p>

## What it does

- **From a link to a piano arrangement.** Paste a YouTube link, or give it a WAV, FLAC, OGG or MP3. pianoize transcribes the band and the sung melody with [tsumugi](https://github.com/anime-song/tsumugi), and the arrangement is written from that.
- **Straight from a Nintendo DS game.** Many DS games store their music as notes, not recordings. Point pianoize at your own dump of a game and it lists the music inside, then reads the song you pick: the notes, timing and tempo the game itself plays, a track per instrument, with nothing transcribed. It moves a part to the octave its sampled instrument really sounds in, where that is clear, and leaves out the echo tracks, ready to arrange ([how](docs/preparing.md#extracting-from-a-nintendo-ds-game)).
- **No model's license terms by default.** The only models the default path runs are MIT-licensed, code and checkpoints, so nothing in an arrangement comes from weights with non-commercial terms. Two options add such weights when you want them, both CC BY-NC 4.0: [SheetSage2-Refined](https://huggingface.co/anime-song/SheetSage2-Refined) for the beats and the sung melody, a little better on some songs and worse on others, and a piano cover from [tsumugi-piano-cover](https://github.com/anime-song/tsumugi-piano-cover) to arrange from. What is made with them is treated as non-commercial. The song keeps its own rights: sharing an arrangement of a song you don't own is up to its rights holders, or their fan-work guidelines.
- **Arranged bar by bar.** An arranger agent reads the melody and the band's parts, or the cover when you ask for it, and writes a two-hand score that keeps the tune, the groove and the song's signature hits. You listen, name the bars to change in plain words, and approve.
- **Checked to be playable.** The accompaniment is checked against the score's chords, and each hand against what an advanced pianist can play: the notes it holds, its span, its jumps and the hands never crossing. A full arrangement, for listening rather than playing, drops the limits on the hands; a sung song's default keeps them on the left hand alone. On request, every arranging skill writes an intermediate arrangement instead, both hands checked against tighter limits an intermediate pianist can play.
- **Deterministic.** Your Claude Code or Codex session writes a plain-text score. The CLI builds it into MIDI, and the same inputs always give the same bytes. The CLI never calls an LLM and needs no API key.
- **Falling notes in the browser or as an MP4.** Drop the arrangement on [the viewer](https://zeikar.dev/pianoize/) to watch it fall, or render a 1920×1080, 60 fps video with glowing notes, flares and sparks. The right hand is green and the left blue, as in Synthesia.
- **Sheet music above the notes.** A playable arrangement is engraved as sheet music, four bars a page, with its key signatures and key changes, in a paper band above the falling notes. The page turns with the music, a cursor follows the notes being played, and those sounding light up in their hand's colour. The arranging skills export it for the viewer, and the video can draw it too.
- **Revisions picked on a timeline.** The viewer shows the whole song as a lane of notes for each hand. Drag over a passage, choose a simpler version, a corrected melody or your own words, and copy the prompt for your agent, which makes the change.
- **Local and private.** The models run on your machine, and the audio and everything made from it stay in the song's folder. The viewer reads your files in the browser and never uploads them; the published page counts only its visits.

<p align="center">
  <img src="viewer/images/sheet.png" width="100%" alt="A frame of a pianoize video: a made-up phrase in G major engraved as two staves in a paper band at the top, a shaded cursor on the notes being played, coloured as they sound, over green and blue notes falling onto a lit 88-key keyboard.">
  <br>
  <sub>The sheet music above the falling notes, drawn from a made-up phrase</sub>
</p>

<p align="center">
  <img src="viewer/images/revise.png" width="100%" alt="The viewer playing a made-up phrase: sheet music and falling notes over a keyboard, a timeline below with a lane of notes for each hand and a left-hand passage picked on it, and beside them the Revise panel with its choices, the prompt and a Copy prompt button.">
  <br>
  <sub>A left-hand passage picked on the timeline, and the prompt that asks for its revision</sub>
</p>

## Quick start

Install the plugin in either client. Both use the same seven skills.

### Claude Code

Run these commands in Claude Code.

```
/plugin marketplace add zeikar/pianoize
/plugin install pianoize@pianoize
```

To update, run these in a terminal, then `/reload-plugins` in Claude Code or start a new session:

```sh
claude plugin marketplace update pianoize
claude plugin update pianoize@pianoize
```

Or open `/plugin` in Claude Code, and on the Marketplaces tab pick pianoize and "Update marketplace". The same tab turns on auto-update, which is off by default. `claude plugin list` shows the version you have.

### Codex

Run these commands in a terminal, then start a new local Codex session in the folder where you want to keep your songs.

```sh
codex plugin marketplace add zeikar/pianoize
codex plugin add pianoize@pianoize
```

Codex's default sandbox blocks pianoize, which writes to `~/.cache` and to the plugin's own directory, so approve its `uv run` and `uvx` commands when Codex asks. With approvals turned off, it needs full access.

To update, run `codex plugin marketplace upgrade pianoize` followed by `codex plugin add pianoize@pianoize`, then start a new session. Check the installed version with `codex plugin list --marketplace pianoize`.

### Using the skills

In either client, ask for each step in your own words.

1. **Prepare the song.** `prepare this song: https://youtu.be/…` The [`prepare-song`](.agents/skills/prepare-song/SKILL.md) skill downloads the audio, installs tsumugi once (about 850 MB of weights, into `~/.cache`), transcribes the song and takes its melody. Out of the box it runs no weights with non-commercial terms; ask for SheetSage2-Refined's melody or for tsumugi-piano-cover's piano cover to add their non-commercial weights. On an Apple-silicon Mac the transcription takes about twice the song's length. For a Nintendo DS game's music, `get the title theme from game.nds` has the [`extract-nds`](.agents/skills/extract-nds/SKILL.md) skill read the notes from your own dump of the game instead, with no transcription.
2. **Arrange it.** `arrange this song for two hands` For a sung song the [`arrange-vocal`](.agents/skills/arrange-vocal/SKILL.md) skill writes from the band's transcription and the melody, a full right hand over a pianist's left hand; for an instrumental, such as game or film music, [`arrange-transcription`](.agents/skills/arrange-transcription/SKILL.md) writes from the band's transcription alone; for a song read from a DS game, [`arrange-nds`](.agents/skills/arrange-nds/SKILL.md) starts from every note the game plays and takes away what is too much on a piano; [`arrange-cover`](.agents/skills/arrange-cover/SKILL.md) writes from the cover and the melody when you ask for it, preparing the cover first. Each one renders `arranged.wav` for you to listen to, then revises the bars you name until you approve.
3. **Watch it.** Drop `arranged.json` and `arranged.wav` from the song's folder on [zeikar.dev/pianoize](https://zeikar.dev/pianoize/), and `sheet.json` for the sheet music, which a playable arrangement has. To change a passage, drag over it on the timeline, pick what to change, and paste the copied prompt into the session that arranged the song.
4. **Render the video** if you want an MP4. The [`make-video`](.agents/skills/make-video/SKILL.md) skill renders the approved arrangement with the song's official art where available, makes a thumbnail and writes the upload's title, description and tags. It needs `npm ci` run in the installed plugin's `viewer/` directory, again after each update; `render-video`'s error names the path.

   You can also render from a checkout with a [cards file](docs/rendering.md#the-cards-file) for the title.

   ```sh
   git clone https://github.com/zeikar/pianoize && cd pianoize
   (cd viewer && npm ci)
   uv run pianoize render-video <song>/arranged.mid --cards cards.txt -o video.mp4
   ```

### Requirements

- Claude Code or Codex with subagents, [uv](https://docs.astral.sh/uv/) and git.
- FFmpeg, for preparing a song; on macOS, Homebrew's (`brew install ffmpeg`); on Windows, a shared build (`winget install Gyan.FFmpeg.Shared`).
- [FluidSynth](https://www.fluidsynth.org/) and a piano SoundFont, named by `PIANOIZE_SOUNDFONT`, for the audio. pianoize uses Salamander Grand Piano V3.
- [Node.js](https://nodejs.org/) and Google Chrome, only for rendering an MP4.

pianoize is developed on an Apple-silicon Mac. Windows support is experimental: fixes and reports are welcome.

## How it works

**prepare** (transcription, melody, stem table; the cover if you ask for it), or **extract** (a DS game's own notes) → **arrange** (the agent writes the score) → **build and check** (two-hand MIDI) → **play** (audio, the viewer, an MP4)

- **An agent writes the arrangement, code builds and checks it.** The arranger dumps the song bar by bar and writes a per-bar score for two hands into `work/`. pianoize turns the score into MIDI on the song's tempo grid, the melody a little louder than the rest, and checks that it is playable, unless it is a full arrangement written for listening, and that it fits the harmony ([decision](docs/decisions.md#an-agent-writes-the-arrangement)).
- **The audio check.** The arranger can't hear, so `check-line` compares a transcribed line with the stem table and lists the notes the recording doesn't support and the stretches it sounds with no note; `read-stem` prints what a stem sounds in a bar the list can't cover. `compare-repeats` lists the sung notes one repeat of a phrase has and another lacks, and `check-piano` the band piano's notes a section it leads leaves out. tsumugi still transcribes everything: the list is evidence to weigh, never flagged ([decision](docs/decisions.md#the-audio-check)).
- **Four paths.** A trial compared the audio-to-piano models that run on a Mac; tsumugi-piano-cover kept the most harmony and sounded best, and its cover was the first starting point ([decision](docs/decisions.md#the-arrangement-starts-from-tsumugi-piano-cover)); it is now the path taken when you ask for it (`prepare --cover`). An instrumental is arranged from tsumugi's transcription of the band alone ([decision](docs/decisions.md#the-transcription-only-arrangement)), and a sung song from the transcription and its melody, the band's parts over a pianist's left hand ([decision](docs/decisions.md#the-vocal-arrangement)). Neither reads the cover. A DS game's song starts from the game's own notes, exact as they are, and is arranged by taking away ([decision](docs/decisions.md#a-games-song-is-arranged-by-taking-away)).
- **Falling notes.** A piano roll drawn over time needs no bar lines or time signature; the optional sheet music above it takes them from the score. One web page draws every frame, so the browser preview and the MP4 can't disagree ([docs/rendering.md](docs/rendering.md)).

## Status

Every step runs, from a link to a video, and the first full-song arrangement and video are approved. The commands behind each:

| step | commands |
| --- | --- |
| song preparation, with the [`prepare-song`](.agents/skills/prepare-song/SKILL.md) skill | `setup`, `prepare` |
| a Nintendo DS game's song, with the [`extract-nds`](.agents/skills/extract-nds/SKILL.md) skill | `extract-nds` |
| an arrangement an agent writes, with the arranging skills | `regrid`, `build-grid`, `dump-bars`, `compare-repeats`, `check-line`, `read-stem`, `build-arrangement`, `check-arrangement`, `check-piano` |
| the audio, the falling-notes viewer and the video; the [`make-video`](.agents/skills/make-video/SKILL.md) skill renders the video and writes its upload | `render`, `export-arrangement`, `export-sheet`, `preview-video`, `render-video` |

`prepare` fits a steady tempo grid to the transcription, measures the recording's separated stems into a table, `stems.npz`, and prepares instrumentals, which have no melody unless `--melody-track` names one.

## Rules

pianoize keeps to these, and so must every change to it. The reasons are in [docs/decisions.md](docs/decisions.md).

- Audio never leaves the machine.
- Recordings and game ROMs, and anything made from them (MIDI, arrangement JSON, video), are never committed. Neither are chord charts copied from websites. All of it stays in the gitignored `work/`. The one exception is the clip at the top of this page, `viewer/images/tower-of-flower.webp`.
- Model weights with non-commercial terms are never committed, and never installed or run by default: `pianoize setup --sheetsage` or `--cover` installs them once into the user's cache (`~/.cache/pianoize`, with Hugging Face weights in `~/.cache/huggingface`), with their terms shown.
- Videos carry only the piano pianoize renders: never the original audio, nor vocals separated from it.

## Documentation

| page | what is in it |
| --- | --- |
| [docs/preparing.md](docs/preparing.md) | `pianoize setup` and `prepare`: what they install, where, and what they write; and `extract-nds`, for a Nintendo DS game's music |
| [docs/arranging.md](docs/arranging.md) | the score format, the arranging commands and what the check covers |
| [docs/rendering.md](docs/rendering.md) | rendering a MIDI file, the arrangement JSON, the cards file, the sheet music, the viewer and the video commands |
| [docs/decisions.md](docs/decisions.md) | every design decision in force, with its reason, and the license records |

## Development

Requires [uv](https://docs.astral.sh/uv/). The viewer also needs [Node.js](https://nodejs.org/); `render-video` needs Node, the installed Google Chrome, ffmpeg and FluidSynth.

Codex started in a checkout finds the seven skills through `.agents/skills`, with nothing to install. With the plugin installed too, it lists each skill twice there. To test the installed plugin itself, run `codex plugin marketplace add .` in a clean checkout, then `codex plugin add pianoize@pianoize`. Codex can copy ignored files into its plugin cache, so use a checkout without recordings in `work/`.

```sh
uv sync --extra dev
uv run pianoize --version
uv run pytest
uv run pytest -m tsumugi   # opt in: the stem worker in tsumugi's environment, needs `pianoize setup`
uv run ruff check . && uv run ruff format --check .
(cd viewer && npm ci && npm test)
```

`.github/workflows/tests.yml` runs `pytest` and the viewer's `npm test` on every push to `main` and every pull request. The tests that need Chrome on macOS, FluidSynth with a SoundFont or tsumugi don't run there.

The CLI runs without the plugin too:

```sh
uv run pianoize prepare song.mp3 -o work/song
uv run pianoize render song.mid -o song.wav
uv run pianoize render-video arranged.mid --cards cards.txt -o video.mp4
```

### Publishing

The package on PyPI is the command line and the viewer it renders with; the skills come with the plugin. A pushed tag, `v` and the version in `pyproject.toml`, has `publish.yml` test, build and publish it ([decision](docs/decisions.md#the-package-on-pypi)). Tag a commit that is on `main` with its tests green:

```sh
git tag v$(uv version --short) && git push origin v$(uv version --short)
```

### Layout

- `src/pianoize/`: the arrangement engine, in Python
- `viewer/`: the falling-notes page, `index.html` with its stylesheets in `css/` and its ES modules in `js/`; the capture script and the script that draws its link preview in `tools/`; the README's pictures in `images/`; plain HTML, CSS and ES modules, with playwright-core installed by `npm ci` in `viewer/`; the page is also on [GitHub Pages](https://zeikar.dev/pianoize/), where it plays an arrangement JSON with its audio, both read in the browser ([docs/rendering.md](docs/rendering.md#on-github-pages))
- `docs/`: the pages listed under [Documentation](#documentation), and `pypi.md`, the package's page on PyPI
- `.agents/skills/`: the seven skills shared by Claude Code and Codex. [`prepare-song`](.agents/skills/prepare-song/SKILL.md) makes a song's inputs, [`extract-nds`](.agents/skills/extract-nds/SKILL.md) reads them from a Nintendo DS game instead, [`arrange-vocal`](.agents/skills/arrange-vocal/SKILL.md) drives the arranging commands from the transcription and the melody, the default for a sung song, [`arrange-transcription`](.agents/skills/arrange-transcription/SKILL.md) the same from the transcription alone, the default for an instrumental, [`arrange-nds`](.agents/skills/arrange-nds/SKILL.md) the same from a DS game's own notes, [`arrange-cover`](.agents/skills/arrange-cover/SKILL.md) the same from the cover, and [`make-video`](.agents/skills/make-video/SKILL.md) renders the video and writes its upload
- `arranging/`: the rule files the arranging skills share: reading the dump, the common rules, a file per right and left hand, a front end per input, the audio check, exceptions for improvised solos and sections the piano leads, the arranger's workflow and the main session's steps
- `agents/`: the [arranger](agents/arranger.md) definition. Claude Code registers it as a named subagent. Codex gives the same instructions to a fresh subagent.
- `.claude-plugin/`: the Claude Code plugin and marketplace manifests
- `.codex-plugin/plugin.json` and `.agents/plugins/marketplace.json`: the Codex plugin and marketplace manifests; `.agents/skills` supplies the skills for Codex in a checkout
- `.github/workflows/`: `pages.yml`, which publishes the viewer to GitHub Pages, `tests.yml`, which runs the tests, and `publish.yml`, which publishes the package to PyPI from a version tag
- `work/`: recordings and everything made from them, gitignored

The engine and the viewer meet at a documented arrangement JSON: the notes and the hand playing each ([docs/rendering.md](docs/rendering.md#the-arrangement-json)).

## License

[MIT](LICENSE). The models pianoize runs are installed separately and keep their own terms ([docs/decisions.md](docs/decisions.md#licenses)). By default the only models pianoize runs are tsumugi's, whose code and checkpoints are MIT, so an arrangement from its transcription carries no model's terms. Two options add weights under CC BY-NC 4.0: `--sheetsage`, SheetSage2-Refined for the beats and the sung melody, and `--cover`, tsumugi-piano-cover's piano cover. A transcription or a cover made with them, and any arrangement made from either, are treated as non-commercial. None of this covers the song itself: how an arrangement of someone else's song may be shared is up to the song's rights holders. The clip of Tower of Flower above, `viewer/images/tower-of-flower.webp`, is not under the MIT license either: its song and its jacket art belong to their rights holders.
