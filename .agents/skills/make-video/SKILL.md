---
name: make-video
description: This skill should be used when the user wants a finished pianoize arrangement made into a falling-notes video and its YouTube upload prepared, e.g. "make the video", "render the falling-notes video for this song", "prepare the YouTube upload", "write the title, description and tags", "make the thumbnail". Writes the title card, finds the song's official art for behind the notes, adds the sheet music above them when the user asks for it, has the local pianoize CLI render the MP4 and its thumbnail, and writes upload.md beside them, with the title and the description, its credits and hashtags, in English, and in another language the user asks for, the tags, and the upload settings the arrangement's terms allow. Leaves the uploading to the user. Not for preparing a song (prepare-song) or arranging it (arrange-vocal, arrange-transcription, arrange-nds, arrange-cover).
---

# Make the video and its upload

pianoize renders an approved two-hand arrangement as a falling-notes video. This skill writes the title card, finds a picture for behind the notes, adds the sheet music above them where the user asks for it, has `pianoize render-video` write the MP4 and its thumbnail, and writes `upload.md`: what the user pastes into YouTube Studio, in English, and in another language where the user asks for one.

## Rules

- **Credits are facts, with a source.** The song's title, the work it comes from, its composer and its rights holder come from the user, the arrangement's `notes.md` or a source you name. Write nothing you can't source. A credit found only on a fan wiki or the like is marked unconfirmed in `upload.md`, and you name it to the user.
- **The terms follow the arrangement's sources.** An arrangement of a song `extract-nds` read from a game, whose "Grid tracks" in `notes.md` are named like `t00-p039`, used no model: it carries no model's terms and no transcription credit. Every other arrangement reads tsumugi's transcription: its tempo map and its melody, and its band too for one from the transcription alone. The transcription is MIT unless SheetSage2-Refined (CC BY-NC 4.0) took its beats and melody, which the song's `transcribe.log`, beside its `source.mid`, shows by naming SheetSage2-Refined: every transcription made with `prepare --sheetsage`, and every one made by pianoize 0.7.x, did. Where there is no log, the `pianoize:` line under "Dispatch" in the arrangement's `notes.md` decides: 0.7.x means SheetSage2-Refined, below 0.7.0 means MIT; for any other version, or none, ask the user. With SheetSage2-Refined the arrangement is treated as non-commercial, with the credit "Transcription: tsumugi (MIT), with SheetSage2-Refined (CC BY-NC 4.0)"; without it the credit is "Transcription: tsumugi (MIT)" and the transcription adds no terms. An arrangement made from tsumugi-piano-cover's cover, an `arrange-cover` run whose folder holds `cover.regrid.mid`, is non-commercial whatever its transcription, with the credit "Arrangement based on tsumugi-piano-cover (CC BY-NC 4.0)" as well. Either way the song's own rights holder decides: where the song is under a creator's fan-work guidelines, follow them (pianoize's `docs/decisions.md`, "What goes into a video").
- **A background picture is official art or the user's choice, and credited.** Fan art, another channel's thumbnail and an image from a search page are never used on your own. The description credits the picture, with its illustrator where a source names one, and `upload.md` records the page it came from and what its terms are, or that none were found. It stays in `work/`.
- **The SoundFont's credit line goes in every description:** "Piano sound: Salamander Grand Piano V3 by Alexander Holm (CC BY 3.0), via FreePats" for the default, or another SoundFont's own required credit.
- **Never paste song content into the repository.** The title card, the picture, the video and `upload.md` stay in `<out>` under `work/`, which is never committed.
- **Audio never leaves the machine.** Upload nothing: the user uploads.
- **Nobody but the user can watch it.** Look at the thumbnail yourself, but never claim the video looks or sounds right.

## Inputs

Ask the user for any input that is missing and stop until you have it.

- `<out>`: the arrangement's folder under `work/`, with `arranged.mid` and `notes.md`. If `notes.md` records no approval under "Revisions", ask whether the arrangement is final, and stop until they answer.
- The song's facts: its title, the work it comes from (a game, a film, an album, an artist), its composer and its rights holder. Take what `notes.md` and the user give, and ask for the rest, or look it up and say where you found it.
- A background picture, optional: the user's own, or their word for none. Without either, step 3 finds one.
- The sheet music, only when the user asks for it, and only where the song's guidelines don't forbid showing sheet music: where they do, tell the user and go on without it. It needs a playable arrangement, its `<out>/score.txt` and its keys, `<keys>` in the form `--keys` takes ("The sheet music" in the docs). Take the keys from "Keys" in `notes.md`, where the arranger recorded them, or else from the score's notes; the transcription's key signatures are evidence to weigh, never the answer. A change counts where the notes of the bars after it fit the new signature.
- For the render: FluidSynth and ffmpeg on `PATH`, Node.js with `npm ci` run in `<root>/viewer`, again after each plugin update, the installed Google Chrome, and a piano SoundFont, `<sf2>`, unless `$PIANOIZE_SOUNDFONT` names one. `render-video` names whatever is missing: tell the user, and stop.

## The command line

- **Plugin root.** In Codex, resolve `../../..` from the directory containing this `SKILL.md` to get the plugin root. In Claude Code, use `${CLAUDE_PLUGIN_ROOT}`. If it is missing, unexpanded or lacks `pyproject.toml`, use the current pianoize checkout. If neither is available, tell the user to install the pianoize plugin and stop.
- **Command line.** Set `<root>` to the absolute path of that directory. Run `uv run --project '<root>' pianoize <command> …` from the user's working directory so `work/` stays there. The docs are in `<root>/docs/`. Below, `pianoize <command> …` stands for that command line.
- **Codex's sandbox** blocks this command line by default, since it writes to `~/.cache` and `<root>`, and `render-video` opens Chrome. It blocks a `uvx` download the same way. Request the user's approval to run them outside the sandbox, rather than stopping or working around it.
- Without `uv` on `PATH` (`command -v uv`), tell the user to install it (https://docs.astral.sh/uv/) and stop.
- **The docs:** `rendering.md` in the docs directory documents `render-video`, the cards file, the thumbnail and the timeline. `pianoize render-video --help` lists the options.
- **Quoting.** Single-quote every path and URL in a command, writing a `'` inside it as `'\''`.
- **Errors.** A failing command prints `error: …` and exits 1; exit 2 is a usage error. Show the user the message and stop.

## Workflow

1. **Inputs.** Check `<out>`, the approval and the facts. From the folder and the top of `notes.md`, note whether the arrangement came from the cover or the transcription alone, and whether its transcription was made with SheetSage2-Refined ("The terms follow the arrangement's sources" in Rules), for its terms.
2. **The title card:** write `<out>/cards.txt`, the lines drawn over the opening notes and on the thumbnail ("The cards file" in the docs): the song's name first, then where it comes from, two or three lines in all. The first line is drawn large. On a thumbnail with a picture two lines leave it the most room; on one without, the last is a small tag. For example:
   ```
   A Made-up Song
   A Made-up Game OST
   ```
3. **The picture,** before the render, which is too slow to run twice for it. The user wants none: render without one, whatever the folder holds, and skip this step. Otherwise it is `<out>/background.<ext>`, a JPEG, PNG or WebP (convert another format), saved there only once it passes or the user chose it, replacing any other `background.*`. One already there is used again unless the user asks for another, with its credit from `upload.md`; with none there, treat it as the user's own.
   - **The user's own picture:** copy it there. Where they didn't give its source and artist, and for fan art whether the artist allowed it, ask once and stop until they answer. What they can't say is marked unconfirmed, and the choice to use it is theirs.
   - **Otherwise official art,** trying in this order and using the first that passes, without asking which: the album's or single's cover, on the artist's or label's own page (its site, Bandcamp), a store or a streaming service; the work's official art; a frame of the official music video, without lyrics or a logo on it: the video fetched into `<out>` with `uvx --from 'yt-dlp[default,deno]@latest' yt-dlp --no-playlist -I 1 -P '<out>' -- '<url>'`, so nothing is installed, the frame taken with ffmpeg, and the video deleted after. A press article republishing the official art will do where its own page refuses the download. A reupload's thumbnail is no source.
   - **It passes** when you have looked at it and it is this song's release or work, with its subject in what the video and the thumbnail keep of it, a wide one's middle band and middle square ("The background" and "The thumbnail" in the docs), and its page or the rights holder's guidelines don't forbid the use outright, a ban on reposting say. "All rights reserved" alone is the usual case and no ban. Where one fails, for any of these, try the next source. If none passes and one failed only for such a ban, ask the user about that one and stop until they answer.
   - **None passes, or none can be had:** show the user the candidates you found, with their sources and whose they are, or say there are none, offer the plain dark background, and stop until they choose. Fan art needs its artist's permission: offer it only as a candidate, say so, and use it once the user says it is cleared.
4. **Show them before the render.** In one message, give the user the card's lines, the title in each language, and the name of everyone the description will credit, each spelled as it will appear ("Names" in `references/upload.md`), and the picture with its source, or that there is none; with the sheet music, also the keys, each with the bar it starts at. Say so where the card's first line is long enough to come out small on the thumbnail: without a picture, longer than about 18 Latin letters or 10 wide characters, such as Japanese; with one, than about 14 or 8, counting the longer half of a title that breaks in two at a space. Stop until they answer. A change after the render renders the whole video again.
5. **Render:** `pianoize render-video '<out>/arranged.mid' --cards '<out>/cards.txt' -o '<out>/arranged.mp4'`, adding `--soundfont '<sf2>'` when you have one, `--background '<out>/background.<ext>'` when step 3 left one, and `--sheet '<out>/score.txt' --keys '<keys>'` for the sheet music, as a background task: it takes a few times the song's length. It prints the peak, the loudness it matched the audio to ("The loudness" in the docs), the frame count, the length and the thumbnail's path, `<out>/arranged.jpg`. Where the loudness line says `held`, the video is quieter than the target: tell the user. If it warns that the peak could clip, render again with a lower `--gain`. Where it refuses the sheet, as for a score that is not playable, give the user its message, with the count and the `check-arrangement` command it names, and stop until they choose: render without the sheet, or revise the arrangement with its arranging skill first. Never edit the score here to get past it.
6. **Look at the thumbnail,** `<out>/arranged.jpg`: the title readable, not cut, not shrunk to a small size. A first line too long for its room shrinks to fit: say so in the report and offer shorter lines, rather than change the card they approved. With a wide picture, see that its subject is in the square. Where it is cut off, say so in the report, for the user to decide; a new render is slow.
7. **Write `<out>/upload.md`** following **`references/upload.md`**.
8. **Report** in the user's language: the video, the thumbnail and `upload.md`; the monetization the terms allow; the playlist, saying if it is a new one; the picture, its source and its terms, or that there is none; every credit marked unconfirmed; and that they watch the video before uploading it. Stop until they answer.
9. **Revise** what they ask. A change to the title card or the picture goes through step 4 and renders again, and a changed picture changes its credit and its "To confirm" entry in `upload.md` too; a change to the text edits `upload.md`.

## Output files

All in `<out>`:

| file | written by | holds |
| --- | --- | --- |
| `cards.txt` | you | the title card |
| `background.<ext>` | you | the picture behind the notes, where there is one |
| `arranged.mp4` | `render-video` | the video, 1920×1080 at 60 fps |
| `arranged.jpg` | `render-video` | the thumbnail, 1280×720 |
| `upload.md` | you | the title, the description and the tags, in English and any language the user asked for, and the upload settings |

## Additional resources

- **`references/upload.md`:** what `upload.md` holds, its shape, and how to write its title, description, hashtags and tags, and any other language the user asks for.
- **pianoize's `docs/rendering.md`:** `render-video`, the cards file, the sheet music, the thumbnail and the timeline.
