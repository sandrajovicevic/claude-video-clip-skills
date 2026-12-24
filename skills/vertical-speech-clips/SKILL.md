---
name: vertical-speech-clips
description: Cut a person's statements on a topic from long recordings (all-hands meetings, webinars, press conferences, interviews, talks) into one vertical 1080x1920 MP4 with speaker tracking, captions and a time label. Use for "make a reel/vertical video of every time X says Y". For translated captions, combine with burn-in-multilingual-subtitles.
---

# Vertical speech clips

Input: video files, the topic or phrases to find, ideally an official transcript. Output: `clean.mp4` (label, no captions), `captions.srt`, and one finished MP4 per language.

Run scripts from this skill's `scripts/` folder. Setup: `pip install --break-system-packages sherpa-onnx "opencv-python-headless<5" pillow numpy` (OpenCV 5 lacks the face model used here), plus ffmpeg.

## 1. Get the material
- Work from files the user attaches. If a site refuses the download (bot check, 403), do not work around it. Give the user a `yt-dlp` command to run on their own computer, one `--download-sections "*START-END"` per range, with `-S "res:1080,ext:mp4:m4a"` and `-o "%(id)s_%(section_start)s.%(ext)s"`.
- With a transcript: count every mention, confirm who says each one, and compare with the count the user gave. Report differences.
- Tell the user early about anything that changes the result, such as times that mark the start of a speech and not the statement.

## 2. Find the exact places
- `transcribe.py work VIDEO...` prints timed text. The model comes from GitHub (about 490 MB, once). It covers 25 European languages. It has no Serbian of its own and spells Serbian as Croatian or splits words ("li muzine"), so search loosely and never paste its spelling into captions.
- `analyze.py work VIDEO START END` prints word times, pauses, camera cuts and faces.
- Cut in pauses at sentence boundaries. Include the neighbouring sentence when the meaning depends on it. Avoid camera cuts inside a segment.
- If someone talks over the end of a sentence, check mouth movement on frames and re-transcribe short spans before choosing the cut. Flag it to the user.

## 3. Write project.json
```json
{"sublabel": "October all-hands",
 "segments": [
  {"src": "/path/all-hands.mp4", "start": 32.35, "end": 38.35, "label": "At 0:32",
   "face": {"x": [1000, 1600]},
   "cues": [[32.6, "Travel expenses under 200 euros"], [35.64, "no longer need a manager's approval."]]}]}
```
- Times are seconds in the source file. A cue lasts until the next one. `src` may be relative to project.json.
- Break cues at phrases, about 45 characters or less. Text follows the spoken words, with spelling and names from the transcript. Where they differ, follow the audio and tell the user.
- Keep segments in chronological order unless the user asks otherwise.
- The label must be true: "Speech from 18:47" when the time is the start of the speech. Never present a speech's start as the moment of the statement.
- `face` (optional, source pixels) picks the speaker among other people: ranges for the face centre `x` and `y`, `min_w`, `max_jump`, and `"fast": true` for a speaker who moves a lot. Read the values off `analyze.py`. `"x": 960` on the segment itself fixes the crop instead.

- `"approximate": true` at the top level is for languages the speech model does not know, such as Serbian.

## 4. Build
1. `verify.py project.json work` compares every caption with the spoken words and finds cuts inside a sentence. Fix each PROBLEM and look into each REVIEW. The speech model also makes mistakes: if the caption is right, confirm it (re-transcribe the short span, check the transcript), add `"reviewed": "what was checked"` to the segment, and tell the user. Never use `reviewed` just to make the message go away. With `approximate` everything is a REVIEW, so read the whole list. A clean result means the captions match the speech model, not that a person has checked them.
2. `reel.py stills project.json out`, then look at every contact sheet: the speaker is in frame, no one else is tracked, captions fit. Fix `face` and repeat.
3. `reel.py render project.json out` (about 2 s per second of video on 2 cores).
4. `reel.py burn out/clean.mp4 out/captions.srt "out/Name.mp4"`. Shorten cues it reports as TOO LONG. FAST is a warning.
5. `reel.py check project.json "out/Name.mp4"` must say SYNC OK. It checks sound against picture only, not the words. Deliver only after both this and step 1 pass.
6. Transcribe the finished file once and confirm that every mention is there and the last sentence is whole.

Run render and burn in the background and poll if they may exceed the shell's time limit.

## 5. Other languages (with burn-in-multilingual-subtitles)
- Take from that skill the questions to ask, the translation rules and the delivery notes. Translate `captions.srt` and keep its cue numbers and times.
- Burn with `reel.py burn out/clean.mp4 LANG.srt OUT.mp4`, not with that skill's ASS step, whose sizes are set for 1920x1080.
- The bundled font covers Latin and Cyrillic. For other scripts, such as Greek, set the environment variable `REEL_FONT` to a font file that has the letters; the script stops if letters are missing.
- `verify.py` checks the original captions only. Translations need a reader of that language.
- The original run does not need repeating: every language uses the same `clean.mp4`. The corner label is part of `clean.mp4`; if it must be translated too, change `label` and `sublabel` and render again.
- To subtitle a whole horizontal video, use that skill alone.

## 6. Honesty
- Use real footage and real words only. Never reorder or trim words so the meaning changes, and never generate or alter a voice or face.
- The short fade between segments stays, so viewers can see each cut.
- Say in the reply which parts are uncertain, and where a viewer could misread the clip without context. Suggest linking the full recordings.
- For public statements by public figures, or the user's own or authorised recordings. Do not build clips that target a private person.

## 7. Deliver
Send the finished MP4, and the SRT if translations are planned. File names use letters, digits, spaces and `. _ -`. List briefly: length, count of mentions, uncertain captions, label choice.
