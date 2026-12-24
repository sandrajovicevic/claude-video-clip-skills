# Video clip Skills for Claude

Two Claude Skills that turn a long recording into short, captioned vertical clips, one per language. You ask in plain words, for example:

> Make a vertical video of every time Mara talks about travel expenses. Captions in English, German, French and Serbian.

![One frame of the recording, and the finished clip in four languages](examples/all-hands/before-after.png)

## The problem

A company announces a change in an hour-long all-hands. Most people need only the parts about them, on a phone, in their own language. Doing that by hand means finding every mention, cutting, reframing for vertical video, captioning, and repeating the captions for each language.

## Before and after

The example company, people and policy are invented. The people are drawn and the voices are synthetic.

| | Before | After |
|---|---|---|
| Length | 57 seconds | 23 seconds |
| Format | 1920x1080 | 1080x1920 |
| Content | Four topics, two speakers | Every statement on travel expenses, one speaker |
| Captions | None | English, German, French, Serbian |

- Before: [all-hands.mp4](examples/all-hands/before/all-hands.mp4)
- After: [English](examples/all-hands/after/travel-expenses-English.mp4), [German](examples/all-hands/after/travel-expenses-German.mp4), [French](examples/all-hands/after/travel-expenses-French.mp4), [Serbian](examples/all-hands/after/travel-expenses-Serbian.mp4), with an SRT file for each
- The cut list between them: [project.json](examples/all-hands/project.json)

The translations are Claude's and have not been reviewed by native speakers.

## How it works

| Step | Who does it |
|---|---|
| Transcribe with word times | Script (open speech model, runs locally) |
| Find the statements, choose where to cut, write captions | Claude |
| Follow the right speaker's face and crop to vertical | Script |
| Look at every caption on a contact sheet before rendering | Claude |
| Translate the captions, keeping their timing | Claude |
| Render, burn in captions, check audio sync | Script |
| Approve the cuts and the translations | A person |

## Rules built into the Skill

- Real footage and real words only. It never reorders words to change the meaning, and never generates a voice or a face.
- Cuts stay visible, and the time label must be true.
- Uncertain words are reported, not hidden.
- If a site blocks a download, it doesn't work around the block. It gives you a command to run yourself.
- It is not for clips that target a private person.

## Limits

- Transcription covers 25 European languages. Serbian is not one of them: it comes out in Croatian spelling, so Serbian captions need an official transcript or a careful check.
- Every translation needs a review by someone who speaks the language.
- The speaker has to face the camera for tracking to work. Otherwise you set the crop by hand.

## Install

Copy both folders from `skills/` into `~/.claude/skills/`. Then:

```
pip install sherpa-onnx "opencv-python-headless<5" pillow numpy
```

You also need `ffmpeg`. The speech model (about 490 MB) downloads on first use.

| Skill | What it does |
|---|---|
| [vertical-speech-clips](skills/vertical-speech-clips/SKILL.md) | Finds, cuts, reframes and captions the statements |
| [burn-in-multilingual-subtitles](skills/burn-in-multilingual-subtitles/SKILL.md) | Translation rules, and subtitles for whole horizontal videos |

## Credits

Built with Claude. Example voices: Piper `en_GB-alba-medium` ([dataset](https://datashare.ed.ac.uk/handle/10283/3270), CC BY 4.0) and `en_GB-northern_english_male-medium` ([dataset](http://www.openslr.org/83/), CC BY-SA 4.0).
