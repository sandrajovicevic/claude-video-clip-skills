# Video clip Skills for Claude

[![tests](https://github.com/sandrajovicevic/claude-video-clip-skills/actions/workflows/test.yml/badge.svg)](https://github.com/sandrajovicevic/claude-video-clip-skills/actions/workflows/test.yml) [![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Two Claude Skills that turn a long recording into short, captioned vertical clips, one per language. You ask in plain words, for example:

> Make a vertical video of every time Mara talks about travel expenses. Captions in English, German, French and Serbian.

![One frame of the recording, and the finished clip in four languages](examples/all-hands/before-after.png)

**Contents:** [Why I built this](#why-i-built-this) · [Before and after](#before-and-after) · [How it works](#how-it-works) · [What went wrong](#what-went-wrong-and-what-changed) · [Who decided what](#who-decided-what) · [Limits](#limits) · [Install](#install) · [License](#license)

## Why I built this

It started with two separate problems.

**At work,** a regional manager's video had to reach employees in many European countries, each in their own language. The first plan was dubbing. I asked whether subtitles alone would do the job, which removed the cost, the voice cloning and the consent questions that come with it. Claude and I built the subtitle process and saved it as the first Skill, `burn-in-multilingual-subtitles`.

**A few days later,** I was watching a session of the Serbian parliament, which I had also [analysed as text](https://github.com/sandrajovicevic/skupstina-srbije-sentiment-analysis). The same lines kept coming back, and I wanted one clip with every repetition. I gave Claude the official transcript and the recordings, asked it to find exactly where the sentences were said, and had it cut, reframe and caption them. That became the second Skill, `vertical-speech-clips`, which uses the first one for translations.

The two stay separate because each is useful alone: one subtitles a whole video, the other finds and cuts moments.

The same process works for company recordings, where most people need two minutes out of an hour. That is what the example below shows.

## What I have made with them

| | Subtitles | Vertical clip |
|---|---|---|
| Source | One internal talk, about 6 minutes | Five excerpts from a parliament session, about 14 minutes |
| Result | 22 videos, one per language, each with an SRT file | One 2:21 video with eight statements in time order |
| Checked against | The English audio | The official transcript: 16 mentions of two phrases, all found |
| Translations I checked myself | Serbian, Croatian, English and Spanish, out of 22 | Serbian |
| Time | About 20 minutes to encode all 22 | About 15 minutes from start to finish |

Neither video is in this repository.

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

I checked the Serbian captions myself. The German and French translations are Claude's and have not been reviewed by a native speaker.

## How it works

| Step | Who does it |
|---|---|
| Transcribe with word times | Script (open speech model, runs locally) |
| Find the statements, choose where to cut, write captions | Claude |
| Follow the right speaker's face and crop to vertical | Script |
| Compare every caption with the spoken words, and find cuts inside a sentence | Script |
| Look at every caption on a contact sheet before rendering | Claude |
| Translate the captions, keeping their timing | Claude |
| Render, burn in captions, check audio sync | Script |
| Approve the cuts and the translations | A person |

## What went wrong, and what changed

| Problem | What we did | Where it is now |
|---|---|---|
| YouTube blocked the download from Claude's workspace | I installed the tools on my own computer through PowerShell, downloaded the excerpts and uploaded them | The Skill doesn't work around a block. It gives you the command to run |
| Sound ran ahead of the picture, by 0.26 seconds at the end of the first version | A sync check caught it after delivery. Claude rebuilt the soundtrack at exact lengths and sent a second version | `reel.py check` must say `SYNC OK` before anything is delivered |
| The times I supplied were the start of each speech, not the moment of the statement | The label was changed to say "Speech from 18:47" | The label must be true |
| `SYNC OK` compared only sound and picture. A test clip with a sentence cut in half and the wrong month in a caption still passed | Claude added a check of the words and the cuts | `verify.py`, with the same two mistakes among the [tests](tests/test_clips.py) |
| The newest OpenCV version has no face model of the kind used here | Pinned an older version | The install command below |
| The speech model has no Serbian and writes it with Croatian spelling | Captions follow the audio, with spelling and names from the transcript | A rule in the Skill |
| Two-line subtitles were drawn as overlapping boxes | I asked for them not to overlap, and each line became its own box | Step 3 of the subtitle Skill |

## Who decided what

**My decisions**
- Subtitles instead of dubbing.
- Whole sentences with enough context around the exact words, never a bare phrase.
- The frame follows the face of whoever is speaking.
- Smooth transitions between clips, in time order.
- Captions say what was actually said.

**Claude's suggestions, which I kept**
- A time label that can't mislead.
- A short, visible fade at each cut, so nobody mistakes the clip for one continuous speech.
- Reporting uncertain words instead of hiding them.
- A script that checks the words and the cuts, because a written instruction alone didn't catch mistakes.

**Claude's work**
- All the code, the translations, and the technical checks.

## Rules built into the Skill

- Real footage and real words only. It never reorders words to change the meaning, and never generates a voice or a face.
- It says where a viewer could misread the clip without context, and suggests linking the full recording.
- It is not for clips that target a private person.

## Limits

- Transcription covers 25 European languages. Serbian is not one of them: it comes out in Croatian spelling, so Serbian captions need an official transcript or a careful check. For such languages `verify.py` only lists places to look at.
- `verify.py` compares captions with a speech model, which makes mistakes of its own. It doesn't replace a person listening, and it doesn't check translations.
- The bundled font covers Latin and Cyrillic. Other scripts, such as Greek, need another font (`REEL_FONT`).
- Every translation needs a review by someone who speaks the language.
- The speaker has to face the camera for tracking to work. Otherwise you set the crop by hand. In the parliament clip the face was found in 35 to 48% of samples while the speaker stood and turned, and in 88 to 100% while he sat. The crop moves smoothly across the gaps, so check the contact sheet.
- Clips are always 25 frames per second. A 30 or 50 fps recording loses some frames.

## Install

Download the repository and copy both folders from `skills/` into `~/.claude/skills/`:

```
git clone https://github.com/sandrajovicevic/claude-video-clip-skills
mkdir -p ~/.claude/skills
cp -r claude-video-clip-skills/skills/* ~/.claude/skills/
```

Then install what the scripts need:

```
pip install sherpa-onnx "opencv-python-headless<5" pillow numpy
```

You also need `ffmpeg`. The speech model (about 490 MB) downloads on first use.

| Skill | What it does |
|---|---|
| [vertical-speech-clips](skills/vertical-speech-clips/SKILL.md) | Finds, cuts, reframes and captions the statements |
| [burn-in-multilingual-subtitles](skills/burn-in-multilingual-subtitles/SKILL.md) | Translation rules, and subtitles for whole horizontal videos |

### Run the scripts yourself

Claude normally runs these. To rebuild the example, run them from the repository's main folder. They are written for a Linux or Mac terminal. In Windows PowerShell, write `$S = "skills/vertical-speech-clips/scripts"` and `$E = "examples/all-hands"` on the first two lines, and `python` instead of `python3`.

```
S=skills/vertical-speech-clips/scripts
E=examples/all-hands
python3 $S/transcribe.py work $E/before/all-hands.mp4        # words with times
python3 $S/analyze.py work $E/before/all-hands.mp4 13 23     # pauses, camera cuts, faces
python3 $S/verify.py $E/project.json work                    # captions match the speech, sentences whole
python3 $S/reel.py stills $E/project.json out                # contact sheet to check first
python3 $S/reel.py render $E/project.json out                # clean video and captions.srt
python3 $S/reel.py burn out/clean.mp4 $E/after/travel-expenses-German.srt out/German.mp4
python3 $S/reel.py check $E/project.json out/German.mp4      # must say SYNC OK
```

[`project.json`](examples/all-hands/project.json) is the whole edit in one readable file: where each clip starts and ends, its label, which face to follow, and every caption with its time.

To run the tests: `python3 -m unittest discover -s tests -v`. GitHub is set to run them on Linux, Windows and Mac after every change. Linux and Windows pass. The Mac run has not been confirmed yet.

## License

[MIT](LICENSE) for the Skills, the code and the text. Two parts keep their own terms: the Montserrat font ([SIL Open Font License](skills/vertical-speech-clips/fonts/OFL.txt)) and the voices in the example videos (see Credits).

## Credits

Built with Claude. Example voices: Piper `en_GB-alba-medium` ([dataset](https://datashare.ed.ac.uk/handle/10283/3270), CC BY 4.0) and `en_GB-northern_english_male-medium` ([dataset](http://www.openslr.org/83/), CC BY-SA 4.0).
