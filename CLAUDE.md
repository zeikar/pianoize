# CLAUDE.md

Project-specific instructions for pianoize. The global ~/.claude/CLAUDE.md still applies; this only adds project rules.

## Documentation map

- [README.md](README.md): what pianoize is and the quick start, direction, the rules, layout, dev commands
- [docs/decisions.md](docs/decisions.md): the design decisions in force, the reason for each, and the license records
- [docs/preparing.md](docs/preparing.md): `pianoize setup` and `prepare`, and what they install and write, and `extract-nds`
- [docs/arranging.md](docs/arranging.md): the score format, the arranging commands and the check's limits
- [docs/rendering.md](docs/rendering.md): rendering a MIDI file, the arrangement JSON, the viewer and the video commands
- [docs/pypi.md](docs/pypi.md): the package's page on PyPI
- CLAUDE.md (this file): rules to follow while working

## Rules

The [rules in the README](README.md#rules) apply. The reasons for those and for the rules below are in [docs/decisions.md](docs/decisions.md).

- **No analysis is the answer key.** tsumugi's transcription, its chord markers and web chord charts are evidence to weigh, not truth. Where they disagree, check the notes before calling anything a mistake.
- **No GPL/AGPL code in the repo or its dependencies.** That covers vendored code and anything imported or bundled, Python or npm; Neothesia and YourMT3+ are out. LGPL is allowed, and so is GPL code under a linking exception, such as the GCC runtime libraries a scipy wheel bundles. A tool the user installs separately and pianoize runs as a subprocess is allowed whatever its license.
- **Check the license before adding a dependency, model or sample library.** Weights included. Record the date and the source in docs/decisions.md. Weights with non-commercial terms are allowed. They are installed once into the user's cache (`~/.cache/pianoize`, with Hugging Face weights in `~/.cache/huggingface`), never into `work/` or the repository, with their terms shown.
- **docs/decisions.md holds the decisions in force, each with its reason.** When a decision changes, edit its entry in place rather than adding a dated section; git keeps the history. Run logs, results tables and measurements don't go there, beyond the one line a decision's reason may need.
- **The CLI never calls an LLM.** An agent session writes the score into `work/`. Code validates it and builds it into MIDI, deterministically: the same inputs give byte-identical output.
- **Arrangements are playable, or full by mode.** The arrangement is written for two hands, and `pianoize check-arrangement` verifies notes per hand, hand span, jumps and no crossed hands; a score must keep it passing. A full arrangement, for listening, drops those four limits (`check-arrangement --full`) and keeps the rest. `arrange-vocal`, the default for a sung song, writes a full right hand over a left hand that passes the four limits on its own (`check-arrangement --full` for the whole, then without `--full` for the left hand). One from a cover is playable unless the user asks for a full one; an instrumental's, from the transcription alone, and a DS game's, from its own notes, are full unless they ask for a playable one. On request, any arranging skill writes an intermediate arrangement, both hands within the intermediate limits (`check-arrangement --level intermediate`).
- **Models with conflicting dependencies run in their own environments**, not in the core package.
- Tests synthesize their audio. The default suite runs no model and downloads nothing.
- **Keep the version identical in `pyproject.toml`, `.claude-plugin/plugin.json` and `.codex-plugin/plugin.json`.** Run `uv lock` after changing it; code reads it through `importlib.metadata`. A plugin copied into a user's cache gets new commits only when the version changes, so a push that changes anything in the repository but `README.md`, `CLAUDE.md`, `tests/` and `.github/` raises it: the minor where a command, skill, option or rule is added or removed, or a command, skill or option changes what it asks for, or a format breaks, while the version is 0.x; the patch for the rest, a rule's wording or thresholds adjusted included. `docs/` counts, since the skills read it.
- **Publish to PyPI only when the user asks,** by pushing the version's tag (README, "Publishing"). A published version can't be replaced.
- The arrangement JSON's schema is in docs/rendering.md; changes to it are breaking.
- **The viewer is plain HTML, CSS and ES modules, with no bundler.** Its only npm dependency is playwright-core. npm keeps its default cache (`~/.npm`).
- **Commit to `main` and push, once the tests pass:** `uv run pytest`, and `npm test` in `viewer/` where it changed, for a text-only change too, since `tests/test_skills.py` reads the skills and docs. Work done on a separate branch is merged into `main` and pushed once it's finished. Commit messages are conventional commits (`feat(scope): …`, `chore: …`).
- **Lessons generalize; no song is fine-tuned.** Keep a song's listening rounds few, and say when it is good enough. Turn what it shows into a general rule or tool, never a tweak or a constant fit to it, and build tooling once a pattern shows on a second song. A new arranging rule goes into the text it belongs to, reworded to hold it, not beside it as another exception. Keep a song's arranging choices out of auto-memory, which an arranger can read past its clean room.
