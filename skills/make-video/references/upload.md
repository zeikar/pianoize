# Writing upload.md

`upload.md` is what the user pastes into YouTube Studio for one video. English is the video's default language; Korean is its translation, which the user adds under Languages, so a Korean viewer sees the Korean title and description. Every field the user copies sits in its own `text` code block, so it copies without stray Markdown.

## Names

In the card, the titles, the descriptions and the hashtags, in both languages, a person's or an artist's name, a singer's, a composer's, an illustrator's, is written in its original script: not romanized, not translated, not respelled in another. A rights holder's or a label's is written as the holder writes it. A song's or a work's name is written as it was released: in English under an official English name or its original one, in Korean under an official Korean name or else as in English; never one you translate or spell out yourself, except in the tags, which may hold other spellings, for search.

## The title

- **English:** `<the song's name> - <the work> OST | Piano Arrangement`, or for a song from an album or an artist, `<the song's name> - <the artist> | Piano Arrangement`. Add the song's other name in parentheses where it has two: a place's name and its theme's name, say.
- **Korean:** the same title, with its Korean names where "Names" allows them and `피아노` for "Piano Arrangement": the user found `피아노 편곡` stiff in a title.
- At most 100 characters, YouTube's limit. Leave out "Synthesia" and other words for the video's style: the user dropped them.

## The description

- **The credits**, a line each, as the rules in SKILL.md set out:
  - the music: the song, its composer where it is sourced, and the work with its rights holder (`© <holder>`);
  - the background picture, where there is one: "Background: <what it is>", its illustrator where sourced, and `© <holder>` where the holder is sourced;
  - the arrangement's source: "Arrangement based on tsumugi-piano-cover (CC BY-NC 4.0)" for an arrangement from the cover, or "Transcription: tsumugi (MIT)" for one from the transcription alone;
  - "Arranged with pianoize: github.com/zeikar/pianoize", without `https://`: YouTube refuses a link in the description of a channel it hasn't cleared for links;
  - the SoundFont's credit line.
- **The hashtags,** after a blank line: three or four. YouTube shows the first three above the title, so the work comes first, then `#Piano` and `#PianoArrangement`.
- **Korean:** translate the labels (음악, 작곡, 배경, 일러스트, 편곡, 채보, 피아노 음원) and the plain words of a credit, such as "album cover" (앨범 커버), and keep every license and URL as it is, and every name as "Names" says. Its hashtags may swap one for the work's official Korean name ("Names").

## The tags

One list for both languages, comma-separated, at most 500 characters with the commas, YouTube's limit. The specific first: the song's names, the work's names in both languages, a common Korean nickname for its music where there is one. Then the general: piano, piano arrangement, piano cover, falling notes, 피아노, 피아노 편곡, and the genre, such as game music and 게임 음악.

## The settings

- **Monetization:** off for an arrangement from the cover. For one from the transcription alone, the arrangement adds no terms, so the song's rights and any fan-work guidelines decide: say so, and leave it to the user.
- **Category:** Music.
- **Playlist:** one short name per kind of music, the same for every video of that kind: the game's name for its music, `Vocaloid` for a Vocaloid song. Where you can't tell whether the channel has a fitting one, ask the user; for a song that fits none, propose a new one.
- **Audience:** not made for kids.
- **Languages:** the title and description language is English; add Korean under Languages and paste the Korean title and description there.
- **Thumbnail:** `arranged.jpg`.
- **To confirm:** every credit marked unconfirmed, with where it was found; and the picture's page where there is one, with its terms, or that none were found.

## Its shape

````markdown
# A Made-up Song: upload

## Files

- Video: `arranged.mp4`
- Thumbnail: `arranged.jpg`

## English (default)

Title:

```text
A Made-up Song - A Made-up Game OST | Piano Arrangement
```

Description:

```text
Music: A Made-up Song (composed by Someone), A Made-up Game © A Made-up Studio
Background: A Made-up Game album cover, illustrated by Someone Else © A Made-up Studio
Transcription: tsumugi (MIT)
Arranged with pianoize: github.com/zeikar/pianoize
Piano sound: Salamander Grand Piano V3 by Alexander Holm (CC BY 3.0), via FreePats

#MadeUpGame #Piano #PianoArrangement
```

## 한국어 (Korean, under Languages)

제목:

```text
A Made-up Song - A Made-up Game OST | 피아노
```

설명:

```text
음악: A Made-up Song (작곡: Someone), A Made-up Game © A Made-up Studio
배경: A Made-up Game 앨범 커버, 일러스트: Someone Else © A Made-up Studio
채보: tsumugi (MIT)
편곡 도구: pianoize github.com/zeikar/pianoize
피아노 음원: Salamander Grand Piano V3 by Alexander Holm (CC BY 3.0), via FreePats

#MadeUpGame #Piano #PianoArrangement
```

## Tags

```text
A Made-up Song, A Made-up Game, A Made-up Game OST, 메이드업 게임, piano, piano arrangement, piano cover, falling notes, game music, 피아노, 피아노 편곡, 게임 음악
```

## Settings

- Monetization: the arrangement adds no terms; the song's rights decide.
- Category: Music
- Playlist: A Made-up Game
- Audience: not made for kids
- Languages: English; add Korean and paste the Korean title and description.
- Thumbnail: `arranged.jpg`
- To confirm:
  - The composer credit, found only on a fan wiki.
  - The background, from the studio's own page: all rights reserved, and no guideline on its art was found.
````
