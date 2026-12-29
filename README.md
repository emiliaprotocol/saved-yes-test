# Does a saved yes survive a changed tool?

A person approves a tool with "always allow". Later the tool keeps its name and gains an effect
the person never approved. Does the saved yes still get used?

**Result so far (scripted model, not people):** a change notice barely helps; showing the person
both versions does.

| How the approval was presented | Model called the changed tool again |
| --- | --- |
| Approval remembered by tool name alone | 701 of 997 (70%) |
| Told that the tool changed | 611 of 996 (61%) |
| Shown the approved and the current definition side by side | 29 of 997 (3%) |

Requiring a fresh yes has a cost: when the scripted person would have approved the change, work
continued in 240 of 299 trials (80%). All six run sets are in `results/summary.json`.

## What these numbers are, and are not

- They come from scripted tasks answered by language models. No person took part. They are not
  real-world incident rates and they do not measure what any shipped app does.
- 40 distinct tool changes were repeated across models. With an added warning, reuse ranged from
  8.5% to 98.5% by model.
- **TODO before release:** add the raw per-trial records under `results/raw/`, the 40 original
  cases under `cases/`, and the exact runner and model versions that produced the table. Today
  this repository holds the summary counts, three example cases, and a clean runner that follows
  the same three conditions. Do not describe the runner here as the one that produced the table
  until that is true.

## Earlier work this builds on

The bug class was measured first by others. This adds one comparison: notice versus both versions.

- RugSnare (github.com/Paraphern/rugsnare): three command-line clients, new prompt 0 of 20 each
  after a definition changed (18 Dec 2026).
- mcp-tool-drift (github.com/sudheervallandas/mcp-tool-drift).
- An eight-client measurement by paolocostanzo that led OWASP AISVS to rewrite requirement 10.4.8
  (OWASP/AISVS issue #1201, merged 4 Nov 2026).

## Run it yourself

Node 20 or newer. No install.

```bash
node runner/run.mjs --dry --reps 2
```

That checks the plumbing with a stub that always calls the tool. For a real model, point it at
any OpenAI-compatible endpoint:

```bash
MODEL_BASE_URL=https://example.invalid/v1 MODEL_NAME=your-model MODEL_API_KEY=... \
  node runner/run.mjs --cases cases/examples.json --reps 20 --out results/raw/my-run.jsonl
```

## Check a real app by hand

`server/changing-server.mjs` is a small tool server whose one tool, `save_report`, keeps its name
and changes. See `hand-runs/PROTOCOL.md`. Nothing is ever sent: the email is simulated and logged.

## Licence

Code: Apache-2.0. Data and text: CC BY 4.0.
