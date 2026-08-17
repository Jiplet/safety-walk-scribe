---
name: safety-walk-scribe
description: Draft a completed safety walk record from raw notes or a voice memo transcript, matched to your organisation's own field structure and picklists. Use right after a safety walk, site visit, or leadership safety conversation when you have rough notes or an audio recording and want a record ready to review and paste into your safety system.
---

# Safety walk scribe

Wraps `prompts/scribe.md` so Claude Code can draft a record directly inside a
session, as an alternative to (or alongside) running `scribe.py` from the
command line.

## When to use

- You've just done a safety walk and have rough notes, a voice memo, or a
  transcript.
- You want a completed record in your safety system's field structure,
  ready to review and paste in, without doing the admin by hand.

## What it needs

- Your raw notes or transcript: paste them directly, or point at a file.
- `your-org.md` in the repo root, copied from `your-org.md.example` and
  filled in with your organisation's own picklists. Set it up once, reuse it
  every time after that.

## Steps

1. If the input is audio, run `python transcribe.py <path>` first to get a
   transcript (needs `OPENAI_API_KEY`, or pass `--local` to use a local
   Whisper CLI instead).
2. Read `prompts/scribe.md`, `your-org.md` (or `your-org.md.example` if
   nothing's been set up yet), and `templates/record.md`.
3. Apply the rules in `prompts/scribe.md` to the notes: use only what's in
   the notes, mark gaps `[confirm]`, keep the worker's own words where they
   matter, one action per finding with a named owner and a real due date.
4. Return the completed record in the template's structure, nothing else.
   No commentary before or after it.
5. Tell the user to review it, resolve anything marked `[confirm]`, and
   paste it into their actual safety system.

## Notes

- This produces a draft, not a submission. A human reviews every record
  before it goes anywhere near the real safety system: that review is the
  whole point, the admin is what gets automated, not the judgement.
- If the notes are missing something a field needs, leave `[confirm]`.
  Never guess a name, a date, or a number to fill a gap.
