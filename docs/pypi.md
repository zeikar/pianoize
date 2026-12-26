# pianoize

**Turn any song into a two-hand piano arrangement, played as falling notes.**

This package is the command line of [pianoize](https://github.com/zeikar/pianoize). It transcribes a recording on your machine, builds the score an agent writes into MIDI, checks that it can be played, and renders it as audio and a falling-notes video. The CLI never calls an LLM.

The agent that writes the arrangement comes with the [Claude Code and Codex plugin](https://github.com/zeikar/pianoize#quick-start), which brings its own copy of this command line. To arrange a song, install the plugin; to run the commands yourself, install this package:

```sh
uv tool install pianoize
pianoize setup
pianoize prepare song.mp3 -o work/song
pianoize render song.mid --soundfont piano.sf2 -o song.wav
pianoize render-video arranged.mid --soundfont piano.sf2 --cards cards.txt -o video.mp4
```

The commands run tools you install separately:

- `setup` and `prepare`: [uv](https://docs.astral.sh/uv/) and git, and FFmpeg for `prepare`. `setup`, once, downloads the transcriber, about 850 MB of weights, into `~/.cache`.
- `render`: [FluidSynth](https://www.fluidsynth.org/) and a piano SoundFont.
- `render-video`: those of `render`, ffmpeg, [Node.js](https://nodejs.org/), Google Chrome, and `npm ci` run once in the directory its error names.

[Documentation](https://github.com/zeikar/pianoize#documentation) · [Viewer](https://zeikar.dev/pianoize/) · [Videos](https://www.youtube.com/@pianoizemusic)

The code is MIT-licensed. The models and a song you arrange keep their own terms ([licenses](https://github.com/zeikar/pianoize/blob/main/docs/decisions.md#licenses)).
