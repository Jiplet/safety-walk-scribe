# safety-walk-scribe

A kit that turns a voice memo from the car after a safety walk into a
completed record in your safety system's own field structure, so the ten
minutes of admin actually gets done instead of skipped.

```mermaid
flowchart LR
    A[safety walk] --> B[voice memo in the car]
    B --> C[transcript]
    C --> D["scribe (+ your-org picklists)"]
    D --> E[draft record]
    E --> F[you review]
    F --> G[paste into your safety system]
    G --> H[share with other leaders]
```

## The idea

A senior leader doing a safety walk, a site visit, a leadership safety
conversation, whatever your organisation calls it, is one of the highest-value
hours they spend on site. They plan it with the site's safety adviser and
manager, observe the work against the risks that actually matter, and have an
honest two-way conversation with the people doing the work. Then it dies at
the recording step.

The recording step is form-heavy admin, usually done days later from memory,
covering fields a leader doesn't visit often enough to remember by heart. So
it gets skipped, or it gets done badly, which is worse than skipped because it
looks like the practice happened when it didn't. I've watched this play out on
a real safety programme: the plan, observe, and engage steps ran fine, and the
record sat unwritten because nobody had ten spare minutes in the right
headspace at the right time.

The fix isn't a better form. It's moving the admin to a machine and keeping
the judgement human. You talk into your phone on the drive out, straight after
the visit while it's still fresh. The scribe turns that into a completed
record in your safety system's exact field structure. You read it, fix
anything wrong, and paste it in. What used to be an evening's admin, or more
often no admin at all, becomes a ten-minute review.

This is not a product and I'm not going to support it as one. It's a working
reference implementation of a practice: prompts, a schema, a question bank,
and two small scripts, built to be forked and rewritten around your own
organisation's system, not run as-is against anything that matters.

**Not safety advice.** This kit doesn't tell you what's safe. It helps you
record what you observed. Your organisation's safety management system, its
critical risk framework, and its people govern the actual practice: this is
admin tooling sitting downstream of all of that.

## What happens when you run it

1. You do the safety walk: plan it, observe the work, talk to people. See
   `guide/process.md` for the four-step shape and `guide/question-bank.md`
   for what to actually ask.
2. Straight after, in the car or wherever, you record a voice memo, or just
   type scrappy notes if that's faster for you.
3. If it's audio, `transcribe.py` turns it into text (optional: skip this
   entirely if you type your notes directly).
4. `scribe.py` combines your notes, your organisation's picklists
   (`your-org.md`), and the drafting rules in `prompts/scribe.md`, and asks
   a model to draft the record.
5. The model fills in what the notes support and marks everything else
   `[confirm]`. It never invents a name, a date, or an outcome.
6. You read the draft, fix the `[confirm]` gaps and anything it got wrong,
   and paste the result into your actual safety system.
7. You share what's worth sharing, good and bad, with other leaders. See the
   design notes on why this step matters as much as the record itself.

## Quick start

Prerequisites: Python 3.10+, and one of: an Anthropic API key, an OpenAI
API key, or Claude Code already installed and logged in (no key needed for
that last option). A local Whisper install is an alternative to any of
those if you only want the transcription step to run without a key.

```bash
git clone https://github.com/Jiplet/safety-walk-scribe.git
cd safety-walk-scribe
python3 -m venv .venv && source .venv/bin/activate
pip install anthropic openai requests pytest

cp .env.example .env
# edit .env, add ANTHROPIC_API_KEY (or OPENAI_API_KEY)
# skip this step entirely if you're using --provider claude-cli

cp your-org.md.example your-org.md
# edit your-org.md with your own organisation's picklists

# see the prompt the model will receive, no API call, no network
python scribe.py examples/riverside-depot/notes-raw.md --org your-org.md.example --dry-run

# draft the real example record
python scribe.py examples/riverside-depot/notes-raw.md --org your-org.md.example --out examples/riverside-depot/record.md

# run it on your own notes
python scribe.py my-notes.md --out my-record.md
```

Expect `--dry-run` to print the full assembled prompt (instructions, your
organisation's settings, the record template, then your notes) and exit with
no API call. Expect the real run to print the completed record in
`guide/record-schema.md`'s field structure, with `[confirm]` in any field the
notes didn't support.

**No API key on hand?** If you have Claude Code installed and logged in,
add `--provider claude-cli --model sonnet` (or `haiku` / `opus`) to any of
the commands above. It shells out to the `claude` CLI instead of an API,
billed on your existing subscription rather than per-token pricing. The call
passes `--setting-sources ""` and runs from a neutral directory, so your own
CLAUDE.md and memory never bleed into a drafted record. This is
how `examples/riverside-depot/record.md` in this repo was actually
generated; see the footer of that file.

Run the test suite (no network calls, safe to run anywhere):

```bash
pytest -q
```

Or use the Makefile shortcuts: `make dry-run`, `make example`, `make test`.

## What's here

| Path | What it is | When you touch it |
|---|---|---|
| `guide/process.md` | The plan, observe, engage, act model, with what raises risk on the day | Read before your first visit, or when training someone else to run one |
| `guide/question-bank.md` | Fourteen open questions for the engage step, grouped by intent | Read before a visit, adapt the wording to your own voice |
| `guide/critical-risks.md` | Ten industry-standard critical risk categories with observation prompts | Read before a visit; replace with your organisation's own list if it differs |
| `guide/record-schema.md` | What a good record needs, field by field, with weak vs strong examples | Reference when reviewing a drafted record, or when adapting the schema |
| `your-org.md.example` | Template for your organisation's own settings and picklists | Copy to `your-org.md` once, edit as your picklists change |
| `prompts/scribe.md` | Model-agnostic drafting instructions | Edit if you want the model to behave differently (stricter tone, extra rules) |
| `scribe.py` | CLI: notes + org settings -> drafted record | Run after every visit |
| `transcribe.py` | Optional CLI: audio -> text | Run if you recorded audio instead of typing notes |
| `templates/record.md` | Blank record structure | Reference, or hand-fill if you're not using the model step |
| `examples/riverside-depot/` | A synthetic worked example, notes and drafted record | Read to see the whole pipeline end to end |
| `tests/test_scribe.py` | Prompt-assembly tests, no network | Run after any change to `scribe.py` or the prompt files |
| `.claude/skills/safety-walk-scribe/` | Claude Code skill wrapper around the same prompt | Use if you're running this inside Claude Code rather than the CLI |

## Adapting it to your setup

**Your picklists.** `your-org.md` is the one file you're expected to edit.
Organisation name, safety system name, risk area options, finding
categories, hierarchy-of-control levels, sharing channel, default owner
role, date format. Everything in it gets pasted straight into the model
prompt, so keep the wording identical to your system's actual dropdowns:
that's what makes the drafted output match without hand-editing.

**Your field names.** If your safety system's fields don't match
`templates/record.md`, edit the template. `scribe.py` fills in whatever
structure the template gives it; it has no hardcoded knowledge of field
names.

**Another model or provider.** `scribe.py --provider openai --model gpt-4o-mini`
swaps to OpenAI; `scribe.py --provider claude-cli --model sonnet` swaps to
the Claude Code CLI, no API key needed. The prompt assembly is identical
across all three, so output quality differences come down to the model, not
the tooling.

**No transcription.** If you type notes directly, or dictate into a notes
app that already gives you text, skip `transcribe.py` entirely and hand
`scribe.py` your typed file.

**Your own critical risk list.** `guide/critical-risks.md` uses ten common
industrial categories as a default. If your organisation's list differs
(and most do, at least in naming), replace it and update the risk area
picklist in `your-org.md` to match.

## Design notes

**Why the picklists live in one file.** Everything else in the repo is
meant to be read once and reused. The picklists are the one thing that
actually varies by organisation and changes over time, so isolating them
means updating a dropdown option doesn't mean re-reading or re-editing five
other files.

**Why the scribe marks gaps instead of filling them.** A model that
confidently invents a due date or an owner name produces a record that
looks finished and isn't. `[confirm]` is deliberately ugly in the output:
it's meant to catch your eye in the review pass, not blend in. The
alternative, a model that quietly makes something plausible up, is worse
than no automation at all, because it moves the failure from "obviously
incomplete" to "wrong and unnoticed."

**Why one action per opportunity, with a named owner and a real date.** A
finding with three bundled actions and one shared owner is a finding where
nothing gets done, because no one person is accountable for the whole
thing, and "as needed" is not a date anyone acts on. Splitting findings is
more admin at drafting time and far less admin at follow-up time.

**Why the record gets drafted in the car, not the office.** Memory of a
site visit decays fast, and it decays selectively: the vivid observation
survives, the exact wording a worker used doesn't, and the small detail
that would have made an action specific instead of generic gets smoothed
away first. Capturing raw notes within minutes of leaving the site, even
messy ones with tangents and false starts, keeps far more of that detail
than a same-day-but-not-immediately summary does.

**What changed when the admin step took ten minutes instead of an
evening.** The honest answer is that the visits which previously produced
no record at all started producing one. The gap this kit closes isn't
"good record versus mediocre record," it's "record versus no record." A
leader who has done a genuinely useful walk and then not written it up has,
from the organisation's point of view, done nothing: the insight doesn't
spread, the action doesn't get tracked, and the next leader doing the same
walk starts from zero again.

**Why the visit has to reach the people actually doing the work.** A safety
walk that only talks to supervisors and site leadership only ever sees what
supervisors and site leadership choose to show. This isn't a tooling
problem and `scribe.py` can't fix it: it's a planning discipline, so it
lives in `guide/process.md` as a standing rule, not a suggestion.

## Limitations and non-goals

- This is not a safety management system, an incident register, or a
  compliance tool. It drafts text for a human to review; it makes no
  judgement about what's actually safe.
- It doesn't integrate with any specific safety system's API. The output is
  markdown you paste in by hand, on purpose: fewer moving parts, no
  credentials for a system this kit has no business writing to directly.
- The critical risk list and question bank are generic starting points, not
  a substitute for your organisation's own risk framework and training.
- It has no memory across visits. Trends, repeat findings, and whether last
  visit's actions actually closed out are things you track in your safety
  system, not in this repo.
- The model can still get things wrong even with the gap-marking rule. Read
  every draft before you paste it in. This is a drafting aid, not an
  approval step.

## FAQ

**Do I need to use a model at all?**
No. `templates/record.md` is a plain structure you can fill in by hand.
The model step exists because filling it in by hand at 9pm is exactly the
step that gets skipped.

**What if my organisation's form has different fields?**
Edit `templates/record.md` to match. `scribe.py` has no hardcoded
knowledge of field names; it fills in whatever structure the template
gives it.

**Why Haiku as the default model?**
It's cheap and fast enough for a same-day turnaround, and drafting a
structured record from clear notes doesn't need a frontier model. Swap
`--model` for anything stronger if your notes are messier or your schema
more demanding.

**Can I run this without any audio at all?**
Yes. Type your notes into a markdown file and skip `transcribe.py`
entirely.

**Is my organisation's data going to a third party?**
Whatever you pass to `scribe.py` goes to whichever model provider's API
you configure (Anthropic or OpenAI, by default). Check your organisation's
policy on sending notes to an external API before you use this on anything
sensitive.

## Related

`guide/process.md` and `guide/question-bank.md` stand alone as a leadership
safety walk guide, independent of the tooling, if all you want is the
practice, not the automation.

## Licence

MIT. See `LICENSE`.
