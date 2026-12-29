# The main session's side of an arranging skill

What you, the main session, do when an arranging skill runs: settle the command line, dispatch the arranger subagent with the prompt your `SKILL.md` gives, relay its report to the user and the user's answers back to it. The arranger follows `workflow.md`, with the front end and the hand files your `SKILL.md` names.

## The command line

- **Plugin root.** Use the plugin root your `SKILL.md` gives. If it is missing, unexpanded or lacks `pyproject.toml`, use the current pianoize checkout. If neither is available, tell the user to install the pianoize plugin and stop.
- **Command line.** Set `<root>` to the absolute path of that directory. Run `uv run --project '<root>' pianoize <command> …` from the user's working directory so `work/` stays there. The docs are in `<root>/docs/`.
- **Codex's sandbox** blocks this command line by default, since it writes to `~/.cache` and `<root>`. Request the user's approval to run `uv run --project '<root>' pianoize` outside the sandbox, rather than stopping or working around it.
- Without `uv` on `PATH` (`command -v uv`), tell the user to install it (https://docs.astral.sh/uv/) and stop.
- The arranger writes score format version 1. If it reports that pianoize expects another version, the skill and pianoize are out of step: tell the user, and stop.

## Rules

- **The arranger arranges.** Changes to the score, the notes or the MIDI go through it, revisions included.
- **Never paste song content into the repository.** A song's chords, notes, markers, lyrics and times stay in `work/`, which is never committed: none of it goes into docs, tests, code, commit messages or issues.
- **Nobody can hear it but the user.** Never claim the arrangement sounds right. The user's listening decides.
- **Audio never leaves the machine.** Upload nothing.

## Workflow

1. **Inputs and tools.** Gather the inputs your `SKILL.md` lists, check for `uv`, settle the command line, and create `<out>` with `mkdir -p`, single-quoting the path.
2. **Dispatch the arranger** with the prompt your `SKILL.md` gives. Use absolute paths and keep the agent's name or ID for revisions.
   - In Claude Code, use the Agent tool with `subagent_type` `pianoize:arranger` and a distinct name such as `arranger-<song>-<skill>`.
   - In Codex, or if the named type is unavailable, spawn a general-purpose subagent with a fresh context: in Codex pass `fork_turns: "none"`, since by default it inherits this whole conversation. Give it only the prompt, prefixed with `First read <root>/agents/arranger.md and act as it says. Use only the shell and local files. Do not access the web or upload anything. If a sandbox blocks the command line you were given, request approval to run it outside the sandbox.` This keeps other arrangements out of the clean room. The tool limits here depend on the agent following these instructions.

   Tell the user in one line that the arrangement has started and that a full song takes a while. Wait for the arranger to finish without polling its files.
3. **Read its report.** If it stopped on an error it can't fix, an input it can't read or a score format pianoize doesn't take, tell the user and stop. If it asks the user something, ask them, send the answer to the same arranger and wait again. For follow-ups use Codex's subagent follow-up tool or Claude Code's SendMessage.
4. **Ask the user to listen.** Relay the report in the user's language: which hands are written for listening and which within the check's limits, as the report says; the WAV to listen to (or the MIDI, without a render), and that they can watch it fall too, since dropping `arranged.json` and `arranged.wav`, and `sheet.json` for its sheet music where the report names one, on https://zeikar.dev/pianoize/ plays them there, read in the browser and uploaded nowhere, and a passage dragged over on its timeline can be copied as a request to revise it, to paste here; the sung notes the report lists as neither transcribed nor heard, before the rest, with what the recording reads; the places to listen first, by bar and time; the repeats a change to a copied-from bar changed; the gaps; each regridded span, where they listen to the song and count its bars; each burst into a section the report lists, for them to call flat, overdone or right; each riff kept low or raised in doubt, and each line taken an octave down, that the report lists, for them to call too high, too low or right; each section's figures the report names, for them to call too thin, too busy or right; and in an arrangement made by taking away, each line taken out whole or kept over the tune and each burst joined or kept, for them to call missed, right or too much. Ask them to approve, or to name the places to change by bar or time, and stop until they answer.
5. **Revise.** Send their words, verbatim, to the same arranger as `Task: revise: <their words>`, wait for its report, and go back to step 4. To change the combination your `SKILL.md` dispatched, another mode say, keep the first version to compare: make a new `<out>`, copy `score.txt` and `notes.md` into it, and send the new `Right hand:`, `Left hand:` and `Out:` lines with the task. If the arranger can't be reached, a new conversation say, read the "Dispatch" lines at the top of `<out>/notes.md` first: whichever arranging skill loaded, they name the combination that wrote the score. If their `Skill:` names another skill than yours, hand off to it, `<root>/.agents/skills/<skill>/SKILL.md`, and follow it from this step. One exception: a source whose tracks are named like `t03-p018` is `arrange-nds`'s whatever they name, with its front end and the hands as recorded, since `arrange-transcription` arranged such sources before it. Otherwise dispatch a new arranger with step 2's prompt, its `Right hand:` and `Left hand:` lines as recorded, and that task: `notes.md` and `score.txt` hold everything decided so far. Without a "Dispatch" section, an older run's, ask the user which skill and mode wrote it.
6. **Approval.** Send `Task: approved: <their words>` to the arranger, which records it in `notes.md`; with no arranger to reach, dispatch a new one as step 5 says, with that task.

## Output files

All in `<out>`, written by the arranger and the commands it runs. Your `SKILL.md` lists the files its front end adds.

| file | written by | holds |
| --- | --- | --- |
| `bars.txt` | `dump-bars` | `C`, the melody, and with a source the drums and the instrument lines, bar by bar |
| `notes.md` | the arranger | pianoize's version, the skill and the rule files it was dispatched with, the inputs and the grid's tracks where the front end records them, the sections, the chords, the melody, the band and what was taken from it, the figures, the hits and stops, what runs into each section, every inferred, filled or copied place, the comparison with the band, the vocal notes left out, the audio check on the transcription paths, the harmony backing, the gaps, and the revisions |
| `score.txt` | the arranger | the two-hand score, format version 1 |
| `arranged.mid` | `build-arrangement` | the two-hand MIDI on the tempo grid the front end made |
| `arranged.wav` | `render` | the render for the user to listen to |
| `arranged.json` | `export-arrangement` | the notes the falling-notes viewer plays with `arranged.wav` |
| `sheet.json` | `export-sheet` | for a playable arrangement, the sheet music the viewer draws above the notes |
