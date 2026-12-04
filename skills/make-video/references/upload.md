# Writing upload.md

`upload.md` is what the user pastes into YouTube Studio for one video. It is in English, unless the user asks for another language too. Every field the user copies sits in its own `text` code block, so it copies without stray Markdown.

## Other languages

Only where the user asks for one: a section of its own after the English, headed with the language's name, with the title and the description in that language, which the user adds under Languages in YouTube Studio, so a viewer in that language sees them. Translate the labels and the plain words of a credit, such as "album cover", and the title's "Piano Arrangement" into that language's usual wording; keep every license and URL as it is, and every name as "Names" says. The hashtags stay as in English, except that the work's may take its official name in that language. The tags stay one list, with that language's words where the user wants them.

## Names

In the card, the title, the description and the hashtags, in every language, a person's or an artist's name, a singer's, a composer's, an illustrator's, is written in its original script: not romanized, not translated, not respelled in another. A rights holder's or a label's is written as the holder writes it. A song's or a work's name is written as it was released: under its official name in the section's language, or else its original one; never one you translate or spell out yourself (the card is written as in English), except in the tags, which may hold other spellings, for search.

## The title

- `<the song's name> - <the work> OST | Piano Arrangement`, or for a song from an album or an artist, `<the song's name> - <the artist> | Piano Arrangement`. Add the song's other name in parentheses where it has two: a place's name and its theme's name, say.
- At most 100 characters, YouTube's limit. Leave out "Synthesia" and other words for the video's style: the user dropped them.

## The description

- **The credits**, a line each, as the rules in SKILL.md set out:
  - the music: the song, its composer where it is sourced, and the work with its rights holder (`© <holder>`);
  - the background picture, where there is one: "Background: <what it is>", its illustrator where sourced, and `© <holder>` where the holder is sourced;
  - the arrangement's sources, as the rules in SKILL.md set out: "Transcription: tsumugi (MIT), with SheetSage2-Refined (CC BY-NC 4.0)", or "Transcription: tsumugi (MIT)" for a transcription known to be older; and for an arrangement from the cover, "Arrangement based on tsumugi-piano-cover (CC BY-NC 4.0)" too;
  - "Arranged with pianoize: github.com/zeikar/pianoize", without `https://`: YouTube refuses a link in the description of a channel it hasn't cleared for links;
  - the SoundFont's credit line.
- **The hashtags,** after a blank line: three or four. YouTube shows the first three above the title, so the work comes first, then `#Piano` and `#PianoArrangement`.

## The tags

One list, comma-separated, at most 500 characters with the commas, YouTube's limit. The specific first: the song's names, the work's names, in its own script, romanized where that isn't Latin, and any official name in another language the user asked for. Then the general: piano, piano arrangement, piano cover, falling notes, and the genre, such as game music.

## The settings

- **Monetization:** off, unless the arrangement is from the transcription alone and that transcription is known to be older than SheetSage2-Refined (the rules in SKILL.md). Then the arrangement adds no terms, so the song's rights and any fan-work guidelines decide: say so, and leave it to the user.
- **Category:** Music.
- **Playlist:** one short name per kind of music, the same for every video of that kind: the game's name for its music, `Vocaloid` for a Vocaloid song. Where you can't tell whether the channel has a fitting one, ask the user; for a song that fits none, propose a new one.
- **Audience:** not made for kids.
- **Languages:** the title and description language is English, and any language the user asked for is added under Languages with its title and description.
- **Thumbnail:** `arranged.jpg`.
- **To confirm:** every credit marked unconfirmed, with where it was found; and the picture's page where there is one, with its terms, or that none were found.

## Its shape

````markdown
# A Made-up Song: upload

## Files

- Video: `arranged.mp4`
- Thumbnail: `arranged.jpg`

## English

Title:

```text
A Made-up Song - A Made-up Game OST | Piano Arrangement
```

Description:

```text
Music: A Made-up Song (composed by Someone), A Made-up Game © A Made-up Studio
Background: A Made-up Game album cover, illustrated by Someone Else © A Made-up Studio
Transcription: tsumugi (MIT), with SheetSage2-Refined (CC BY-NC 4.0)
Arranged with pianoize: github.com/zeikar/pianoize
Piano sound: Salamander Grand Piano V3 by Alexander Holm (CC BY 3.0), via FreePats

#MadeUpGame #Piano #PianoArrangement
```

## Tags

```text
A Made-up Song, A Made-up Game, A Made-up Game OST, piano, piano arrangement, piano cover, falling notes, game music
```

## Settings

- Monetization: off; the transcription was made with SheetSage2-Refined (CC BY-NC 4.0).
- Category: Music
- Playlist: A Made-up Game
- Audience: not made for kids
- Languages: English
- Thumbnail: `arranged.jpg`
- To confirm:
  - The composer credit, found only on a fan wiki.
  - The background, from the studio's own page: all rights reserved, and no guideline on its art was found.
````
