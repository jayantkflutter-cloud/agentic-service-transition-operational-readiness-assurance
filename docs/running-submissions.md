# Running a tester's pack

For the maintainer. This is how a pack sent through the challenge (see `CHALLENGE.md`) is run, so
the promise to testers is kept the same way every time: run once, unmodified, on the commit
named in the issue, and post the raw result.

## Steps

1. Download the zip from the issue. Do not unzip it yourself. The tool reads it safely.
2. Check out the commit the tester named. Make sure `git status` is clean for `src/`.
3. **Check for free** (no model call, nothing spent):

   ```
   readiness run-submission PACK.zip --out runs/submissions/NAME --tier Medium --expect-commit COMMIT
   ```

   It validates the pack, prints its hash and the tool commit, and stops. A pack outside the
   published limits (markdown only, 13 files, about 100 KB) is refused here with every problem listed.
4. **Choose the tier yourself.** `--tier` is your confirmation, or `--accept-recommended-tier`
   if you accept what intake recommends. The tool never picks it for you.
5. **Run it**, adding `--yes` and the sealed-key hash from the issue:

   ```
   readiness --backend claude-code run-submission PACK.zip --out runs/submissions/NAME --tier Medium \
       --expect-commit COMMIT --key-hash SHA256_FROM_THE_ISSUE --yes
   ```

   This makes model calls on your subscription or API account. One Medium-tier pack made 20 (9 review,
   11 Challenger) when measured once, and a High-tier pack has more criteria so expect more. The exact
   number, and how many answers came from the cache, is printed afterwards and written into the result.
6. Read `runs/submissions/NAME/RESULT.md` yourself, then post it to the issue as it is.
   Do not edit the findings. If something looks wrong, say so in a separate comment.
7. The tester reveals their key. Score it together, then add the result to `docs/EVALUATION.md`.
   Misses and false alarms go in too.

## What the command does for you

| Protection | How |
|---|---|
| Hostile archive | Entries are read as bounded bytes, never extracted by path. Absolute or `..` paths, links, encrypted entries, folders, non-`.md` files, more than 13 files and more than 100 KB are refused. |
| Unmodified tool | Refuses to run if `src/` or `pyproject.toml` has uncommitted changes. `--allow-modified-tool` overrides it, and the result then says "NOT the unmodified tool". |
| Right commit | `--expect-commit` refuses any other commit. The commit is written into the result. |
| One run, one folder | The output folder must be new or empty. A second run cannot overwrite the first. |
| Nothing sent before checks pass | Pack and tool checks happen before any model client is built. Without `--yes` it is a dry run. |
| No answer key | The runner has no way to read a key. A file named like a key is warned about. |
| Safe to post | Quoted pack text is HTML-escaped, shortened, table-safe, and every `@` gets a zero-width space so a quote cannot notify a GitHub user. |
| Not a model's summary | The decision pack is written without a model-drafted narrative, so there is nothing extra to dispute. |

## Outputs (all in the new folder, all git-ignored under `runs/`)

`RESULT.md` (post this), `result.json` (machine-readable, marked `"scored": false`),
`review.json`, `challenger-report.json`, `decision-pack.md` and `.html`, and `pack/` (the exact
files that were run).

## Limits

- Safe unpacking does not make the content safe to believe. The pack is still tester-written
  text that the model reads. Text in it is treated as data, like every pack, but the injection
  defences have only the limited testing described in `docs/EVALUATION.md`.
- It runs the review as a model reads it, so the same model weaknesses apply. A result is one run.
- If the model backend fails part-way, the folder is left half-written. Delete it and run again,
  and say so in the issue.
- Names in the pack are the tester's. Tell testers not to use real people or companies.
