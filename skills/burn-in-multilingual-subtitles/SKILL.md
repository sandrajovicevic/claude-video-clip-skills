---
name: "burn-in-multilingual-subtitles"
description: "Transcribe an MP4, translate the speech into one or more languages, and burn in subtitles per language with ffmpeg, keeping the original audio. Use for requests like 'subtitle this video in X and Y'."
---

# Burned-in multilingual subtitles

Input: an MP4 plus target languages. Output: one MP4 (subtitles burned in, original audio kept) and one SRT per language.

## Confirm first (ask only if missing)
- Target languages and the source language (default English).
- Formal or informal address, and script/dialect where it matters (for example Serbian Latin ekavian).
- Product and brand names stay in English unless told otherwise.

## 1. Transcribe (open-source, in the sandbox)
- Copy the upload to a working folder. ffprobe it. Extract audio: `ffmpeg -y -i in.mp4 -vn -ac 1 -ar 16000 audio.wav`.
- `pip install --break-system-packages sherpa-onnx`.
- huggingface.co is usually blocked in the sandbox. Download the models from the GitHub release `asr-models` of k2-fsa/sherpa-onnx: `sherpa-onnx-whisper-small.en.tar.bz2` (English) or the multilingual small model for other source languages, plus `silero_vad.onnx`. The model is about 600 MB. Download in the background with curl and poll, and unpack with `tar xjf`. If GitHub is blocked too, say so and ask the user for a transcript or SRT instead.
- Run this script with `python3 -I`: args are model_dir, vad_path, wav_path, out_tsv (change `language=` for non-English sources). It writes `start<TAB>end<TAB>text` per speech segment.

```python
import sys, wave, glob, os
import numpy as np
import sherpa_onnx
model_dir, vad_path, wav_path, out_path = sys.argv[1:5]
enc = glob.glob(os.path.join(model_dir, "*encoder*.int8.onnx"))[0]
dec = glob.glob(os.path.join(model_dir, "*decoder*.int8.onnx"))[0]
tok = glob.glob(os.path.join(model_dir, "*tokens.txt"))[0]
rec = sherpa_onnx.OfflineRecognizer.from_whisper(encoder=enc, decoder=dec, tokens=tok, language="en", task="transcribe", num_threads=2)
cfg = sherpa_onnx.VadModelConfig()
cfg.silero_vad.model = vad_path
cfg.silero_vad.min_silence_duration = 0.35
cfg.silero_vad.min_speech_duration = 0.25
cfg.silero_vad.max_speech_duration = 10
cfg.sample_rate = 16000
vad = sherpa_onnx.VoiceActivityDetector(cfg, buffer_size_in_seconds=120)
with wave.open(wav_path, "rb") as w:
    pcm = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
x = pcm.astype(np.float32) / 32768.0
rows = []
def drain():
    while not vad.empty():
        seg = vad.front
        start = seg.start / 16000.0
        dur = len(seg.samples) / 16000.0
        s = rec.create_stream(); s.accept_waveform(16000, seg.samples); rec.decode_stream(s)
        rows.append((start, start + dur, s.result.text.strip()))
        print(f"{start:7.2f} {start+dur:7.2f} {rows[-1][2]}", flush=True)
        vad.pop()
win = cfg.silero_vad.window_size
for i in range(0, len(x), win):
    vad.accept_waveform(x[i:i + win]); drain()
vad.flush(); drain()
with open(out_path, "w", encoding="utf-8") as f:
    for a, b, t in rows: f.write(f"{a:.3f}\t{b:.3f}\t{t}\n")
```

- Run it in the background and read the log. If a segment prints the "decode stopped at the token limit" warning (short segments are cut off), re-decode that span with 1 s of zero-samples padded on both sides.
- Check the gaps between segments (RMS compared with speech) to confirm they are music or silence and not missed speech. Fix obvious mishearings from context, and list every doubtful word or name for the user.

## 2. Translate
- Translate naturally, not word for word. Keep to the confirmed formality and script.
- Subtitle rules: max 2 lines, about 42 characters per line, at most about 18 characters per second. Shorten the text instead of cramming it. Extend a cue's end slightly past the speech when the next cue allows.
- Write cues as a list of `(start, end, [cue texts])` per speech segment. Long segments get several cues, with time shared in proportion to text length (`d = (end-start) * len(cue)/total_len`), and each cue ends 0.04 s early. Cue boundaries inside a long segment are therefore approximate, which you must tell the user.
- Write one UTF-8 SRT per language, named like `Name_-_Serbian.srt`.

## 3. Burn in (ASS, one event per line)
Plain SRT with BorderStyle 3 draws a separate box per line and the two boxes overlap on two-line cues. Instead convert the SRT to an ASS file where each line is its own event, with a bottom margin that stacks the boxes without overlap. Values below are for 1920x1080 (scale them proportionally for other sizes). H is the measured box height and GAP the space between boxes. Re-measure on a white test frame (find dark row bands at the box's left edge) if the font or resolution changes: at 1080p with DejaVu Sans 49 and outline 15, H=79 and GAP=2.

```python
import sys
srt_path, ass_path, H, GAP = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
FS, OUT, MV = 49, 15, 112
def to_ass(t):
    h, m, rest = t.split(":"); s, ms = rest.split(",")
    return f"{int(h)}:{m}:{s}.{int(ms)//10:02d}"
hdr = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Default,DejaVu Sans,{FS},&H00FFFFFF,&H00FFFFFF,&H99000000,&H99000000,0,0,0,0,100,100,0,0,3,{OUT},0,2,60,60,{MV},1

[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""
ev = []
for blk in open(srt_path, encoding="utf-8").read().strip().split("\n\n"):
    ls = blk.split("\n"); a, b = ls[1].split(" --> "); lines = ls[2:]; n = len(lines)
    for i, text in enumerate(lines):
        mv = int(round(MV + (n - 1 - i) * (H + GAP)))
        ev.append(f"Dialogue: 0,{to_ass(a)},{to_ass(b)},Default,,0,0,{mv},,{text}")
open(ass_path, "w", encoding="utf-8").write(hdr + "\n".join(ev) + "\n")
```

- Encode per language (run in the background and poll, since a 2-minute 1080p video takes about a minute on 2 cores): `ffmpeg -y -i in.mp4 -vf "ass=lang.ass" -c:v libx264 -preset veryfast -crf 20 -pix_fmt yuv420p -c:a copy -movflags +faststart Out.mp4`.
- Output names use only letters, digits, spaces and `. _ -`.

## 4. Check before delivering
- Check stills before the full encode: `ffmpeg -ss T -copyts -i in.mp4 -vf ass=lang.ass -frames:v 1 still.jpg`.
- Look at stills on light and dark scenes: diacritics render (Polish, German, French, Serbian), boxes do not overlap, subtitles do not cover on-screen text.
- After encoding, confirm duration and resolution match the original and look at 2 frames from the finished file.

## 5. Deliver
- Send one MP4 and one SRT per language with SendUserFile.
- In chat list only what needs the user's review: uncertain words, names, the approximate timing inside long sentences, and the note that on-screen text in the video is not translated.
- Machine translation still needs a native speaker's review for each language. Corrections arrive as comments on the SRT: edit the cue source list, regenerate, re-burn, and re-check the changed frames.
- Do not use any voice cloning or dubbing unless the user asks.