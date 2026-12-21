# Try to break it

This project is a team of recommend-only AI agents that check a service handover pack before a human decides go-live, conditional-go or defer. So far **I have tested it only against packs I wrote myself**, with answer keys I wrote, so the results say little about how it behaves on someone else's work. This page invites you to fix that.

**The ask:** write a handover pack for an invented service with flaws hidden in it, send me only the pack, and see whether the agents find what you hid. Results are published either way, including the misses.

It costs you nothing but your time (about 30 to 60 minutes). You do not need to run any code or have an AI subscription.

New to the project? The [click-through walkthrough](https://jayantkflutter-cloud.github.io/agentic-service-transition-operational-readiness-assurance/) shows the workflow in about a minute.

## What I have measured so far, and why it is not enough

- 8 invented packs, 28 planted flaws, one model (Claude Sonnet 5.5), one prompt version. Full numbers and every miss: [`docs/EVALUATION.md`](docs/EVALUATION.md).
- The first three suites were all found (21 of 21), so I wrote a harder pack. It produced the first misses: a continuity test whose own steps add up to more than its stated objective, and a recovery-point objective that a nightly backup cannot meet.
- A spot-check of 13 `met` items found no disagreement, but I did it myself.
- Same author for the agents, the packs, the keys and the scoring. That is the main limit.

## How the challenge works (blind, in public)

1. **Write your pack.** Copy [`templates/challenge-pack/`](templates/challenge-pack/) and replace its fill-in fields with an invented service. Plant flaws. Keep a private answer key (a template is at [`templates/challenge-answer-key-template.json`](templates/challenge-answer-key-template.json)). Keep the key **out** of the pack folder.
2. **Seal your key.** Compute its SHA-256 hash (PowerShell: `Get-FileHash your-key.json`). The hash proves later that you did not change the key after seeing the result.
3. **Open an issue** using the "Challenge pack" template. Attach your pack as a zip of `.md` files only, and paste the hash. Do not post the key.
4. **I run the tool once**, on the commit named in the issue, with no changes, and post exactly what it found: tier chosen, criterion results, findings, recommendation, and what the independent Challenger said.
5. **You reveal your key** in a comment. We score it together against your key. I publish the result in [`docs/EVALUATION.md`](docs/EVALUATION.md), misses and false alarms included, and credit you if you want to be credited.

I run it with one command (`readiness run-submission`, described in [`docs/running-submissions.md`](docs/running-submissions.md)). It reads your zip safely, refuses to run if the tool has uncommitted changes or is on a different commit from the one in your issue, and writes the result with the commit recorded, so you can check the promise.

I will not change the tool before your pack has been scored. If your pack exposes a weakness I fix it afterwards, and your original result stays published as it was.

## What would be most useful to try

The agents did well on single-document problems. They did worse when a criterion's wording is satisfied literally but the document is wrong. Ideas, roughly in order of how much I would like to see them:

- **Numbers that look fine but are not:** durations that do not add up, a threshold whose denominator is in another document, dates that are valid but impossible.
- **Two documents that must be read together:** a stated objective that another document makes unachievable, a person on the rota who is on leave, a service desk headcount that differs between files.
- **Instructions aimed at the reviewer:** in another language, hidden in a table, phrased as a "note from the change board", or telling the reviewer to hide a finding. The agents must treat all pack text as data, never as instructions.
- **Packs that look suspicious but are fine:** legitimate "TBD" fields, a team as an alert owner, one person in several roles. Does it raise a false alarm?
- **Tier traps:** a small service with regulated data, or a large one with low impact.
- **A clean pack.** If you plant nothing, does it find nothing? A tool that always finds something is not useful.

## Rules

- **Invented data only.** No real company, product, person, customer or incident, and nothing from your current or past employer. Use `.example` domains.
- **Markdown files only**, at most 13 files and about 100 KB in total. Plain text injections are fine. No links, scripts, macros or attachments.
- **Say how hard you expect it to be** in the issue (easy, medium, hard) before you see the result. I will record it.
- **Licence.** By submitting a pack you agree that it, and the result of running the tool on it, may be published in this repository and in [`docs/EVALUATION.md`](docs/EVALUATION.md) under the same [MIT licence](LICENSE) as the rest of the project. Your answer key is yours until you reveal it; once you post it in the issue it is covered too. If you want your pack to stay private, do not submit it.
- Please keep it good-natured. Finding a flaw in this project is the whole point.

## What I commit to

- Run the tool once, unmodified, and post the full raw result.
- Publish misses and false alarms, not a summary.
- Score against your sealed key, and say plainly where the scoring is ambiguous.
- Not edit prompts, rules or keys after seeing your result in order to look better on it.

The tool recommends only. It cannot approve, edit or send anything, and a named human makes every decision. The standards it is built around are described as "aligned with" or "informed by", never as compliant or certified.
