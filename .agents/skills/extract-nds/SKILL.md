---
name: extract-nds
description: Use when the user wants a song's arranging input read straight from a Nintendo DS game's ROM, a `.nds` file, instead of transcribed from a recording, for example "extract the MIDI from this DS ROM", "get the champion battle theme from pokemon.nds", "list the music in this .nds file". Has the local pianoize CLI list the game's sequences, extracts the one the user means into `source.mid`, with a track per instrument at the pitch it sounds, and offers it to arrange-nds. Not for a YouTube link or an audio file (that is prepare-song), other consoles' games, or the arranging.
---

# Extract a song from a Nintendo DS game

Many DS games hold their music as sequences, notes the console plays through sampled instruments, in an SDAT sound archive. `pianoize extract-nds` reads a sequence into `source.mid`, the file the arranging starts from. The notes are the game's own, so nothing is transcribed and no model runs. No command here calls an LLM; you find the song the user means and check the meter.

## Rules

- **The user brings the ROM,** a dump of their own game. Never search for, download or link to one.
- **Never commit, and never paste song content into the repository.** The ROM stays where it is, and what is read from it stays in `<song>` under `work/`. The song's title, track list and note counts go into no docs, tests, code, commit messages or issues.
- **An existing `source.mid` is kept.** The command refuses a directory that has one. Use another `<song>`, or delete the file when the user says so.

## Inputs

Ask the user for any input that is missing and stop until you have it.

- `<rom>`: the `.nds` file.
- The song: its title, where it plays in the game, or its sequence's name.
- `<song>`: a new directory for it, `work/<name>/`; propose a name.

Single-quote every path in a command, writing a `'` inside it as `'\''`.

## Running pianoize

- **Plugin root.** In Codex, resolve `../../..` from the directory containing this `SKILL.md` to get the plugin root. In Claude Code, use `${CLAUDE_PLUGIN_ROOT}`. If it is missing, unexpanded or lacks `pyproject.toml`, use the current pianoize checkout. If neither is available, tell the user to install the pianoize plugin and stop.
- **Command line.** Set `<root>` to the absolute path of that directory. Run `uv run --project '<root>' pianoize <command> …` from the user's working directory so `work/` stays there. Without `uv` on `PATH`, tell the user to install it (https://docs.astral.sh/uv/) and stop.
- **Codex's sandbox** blocks this command line by default, since it writes to `~/.cache` and `<root>`: request the user's approval to run it outside the sandbox.
- Below, `pianoize <command> …` stands for that command line. `<root>/docs/preparing.md`, "Extracting from a Nintendo DS game", documents the command, its output and its limits.
- **Errors.** A failing command prints `error: …` and exits 1; exit 2 is a usage error. Show the message and stop. `no SDAT sound archive` means the game keeps its music in another format: offer `../prepare-song/SKILL.md` with a recording instead.

## Workflow

1. **List the sequences:** `pianoize extract-nds '<rom>'`, a line each: the name, the length with the loop played once, the tempo, the tracks and the notes. A game has hundreds, most of them sound effects, so write the list to a scratch file and search it.
2. **Find the song.** The names are the developers' abbreviations, often romanized Japanese, such as `BA` for a battle or `TOWN01_D` for a town by day. Match them with the user's words, the length and the tempo. Where more than one fits, or the match is a guess, name the candidates and ask. Never present a guess as known.
3. **Extract it:** `pianoize extract-nds '<rom>' --song '<name>' -o '<song>'`. The data holds no meter, so the command writes 4/4 from the first note unless you say otherwise. Two lines of its output check that, and both are hints to weigh:
   - `loop:` gives the loop's length, which is usually a whole number of bars in the right meter. Where it isn't, try `--meter 3/4` or `--meter 6/8`. Where the loop starts says nothing: it is often inside a bar. A song in three can still pass in 4/4, so where you know its meter, give it.
   - `weight by beat:` is usually heaviest on beat 1. Where another beat clearly is, the song may start inside a bar: `--pickup 2` puts the first downbeat two quarter notes in. Off by a beat or two, every bar line in the arrangement is wrong, so check a guess in the notes: extract with it and see in the first bars of `pianoize dump-bars '<song>/source.mid' --source '<song>/source.mid' --every-bar --drums` whether the bass and the chords change on position 0.

   To change either, delete the `source.mid` you just made and extract again. Then write the command you settled on and all it printed to `<song>/extract.txt`: the arranging needs the loop, which `source.mid` doesn't hold.
4. **Let the user hear it,** where FluidSynth and a SoundFont are set up: `pianoize render '<song>/source.mid' --no-drums -o '<song>/preview.wav'` plays every melodic track on the piano. It is for checking that this is the song, and its octaves, not an arrangement.
5. **Report** the length, bars, meter, pickup, tempos and loop, the instruments that carry the most notes, any whose octave was moved, the echoes left out, and the files.
6. **Hand off, without starting the arrangement,** to **`../arrange-nds/SKILL.md`**, with `<song>/source.mid` as its `<source>` and the `loop:` line in `<song>/extract.txt`. Arranging starts when the user asks for it. Where the song loops in the game, tell them it has no ending of its own: the arranger writes a short one, and can play a short loop twice.
