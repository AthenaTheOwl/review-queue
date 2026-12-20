# review-queue

A draft came in claiming the ERCOT large-load queue doubled quarter over quarter. The source was one screenshot. It sits in the queue now with a recorded verdict — rejected, by a named human, at 14:55:10 — because "doubled quarter over quarter" with no queue export behind it is a headline, not a fact. review-queue is the thing that made someone stop and say no before it shipped.

## Try a review

Run `streamlit run streamlit_app.py` and choose a proposal. You get the diff,
the target and the source reference before the reviewer’s note. Decide whether
to ship, edit, reject or ask for evidence. The skill proposal shows the exact
line the reviewer changed. “Need more evidence” is a practice response only.
Switch to **Inspect the queue** to inspect the records. The exercise writes
no verdicts.

## What it does

An agent produces a candidate — a test case, a memory update, a draft brief, a skill, a contract clause. Most pipelines auto-promote it. This one doesn't. The candidate lands in a queue as a typed record carrying its provenance, its diff against current state, and a verdict slot that starts empty. A human approves, rejects, or edits. The action is logged. Only then does anything ship.

The record is the point. A `candidate` is whatever the upstream agent wrote. A `promotion-record` wraps it with where it came from, what it changes, and who signed off. A `target` is where an approved record goes — a file path, a PR, a post. review-queue doesn't write candidates; it receives them and stands between them and production. The CLI is the queue, the verdict-recorder, and the publisher, and nothing else.

## Try it

No args, no setup. It reads the committed records and prints the queue, rows awaiting a verdict first:

```
python -m review_queue show
```

```
review-queue - promotion-record queue
5 record(s) - pending=2  approved=1  published=1  rejected=1 (ranked: rows awaiting a verdict first, then most recent)

id                     status      type           decision  created              target
---------------------------------------------------------------------------------------
rec-2026-12-08-001     pending     test-case      -         2026-12-08T18:56:34Z file://docs/reviewed/langgraph-checkpoint-roundtrip.md
rec-2026-08-18-001     pending     test-case      -         2026-08-18T09:12:00Z file://tests/test_loader_bare_scheme.py
rec-2026-08-17-001     approved    skill          edit      2026-08-17T10:00:00Z file://skills/redact-check.md
rec-2026-08-14-001     published   memory-update  approve   2026-08-14T12:34:56Z file://docs/memory/scoring-pipeline-quirks.md
rec-2026-08-16-001     rejected    brief          reject    2026-08-16T14:20:00Z file://drafts/ercot-queue-doubled.md

needs attention: 2 record(s) pending a human verdict - oldest is rec-2026-08-18-001 (test-case, queued 2026-08-18T09:12:00Z). decide with `python -m review_queue decide --record-id rec-2026-08-18-001 --verdict approve --reviewer <you>`.
```

Two records are pending. The December candidate asks whether a database-backed checkpoint preserves the W47 in-memory reset result on an application route. The original replay records two package versions and stops before the storage boundary. [Candidate, source and proposed assertions](examples/candidates/langgraph-checkpoint-roundtrip.md)

## The rest of the verbs

```
python -m review_queue validate                       # schema + state-machine check on every record
python -m review_queue list --status pending          # filter the queue
python -m review_queue submit --candidate path/to/candidate.md \
    --provenance trace://run/1 --target file://out.md  # wrap a candidate as a record
python -m review_queue decide --record-id <id> --verdict approve --reviewer you
python -m review_queue publish --record-id <id>        # ship an approved record to its target
python -m review_queue score --dry-run                 # calibration metrics over the queue
python -m review_queue report                          # read the calibration ledger
```

`--reviewer` is a self-asserted label, not an authenticated identity: the CLI
records the name it is given and does not check who typed it. It trims surrounding
whitespace and accepts 1-64 characters, a letter, digit or underscore first, then
letters, digits or `. _ @ + -` (for example `vignesh` or `jane.doe@example.com`);
a blank value or one with spaces or line breaks is refused.

`score` prints the approve-unchanged rate with its sample size and a one-sided 95%
lower confidence bound (exact Clopper-Pearson). 19 of 20 meets the DEC-RQ-001 bar,
yet its lower bound is about 0.784; see `docs/METHODOLOGY.md`.

## Publishing

Before deciding, open the queued record by ID. The command displays the submitted diff,
its source and destination, and any reviewer notes or edit patches already recorded.
The same ID follows the record into the published archive.
Repeating a completed publish returns that archived record and preserves later edits
to the destination.

```bash
python -m review_queue show --record-id rec-2026-08-18-001
```

New submissions pin `candidate_sha256` from the same bytes used to build their
review diff. File publishing reads the candidate once, checks that digest, and
writes the approved bytes. If the candidate changes after submission, publication
stops and the record stays approved; submit a fresh candidate and obtain a new review.

An `edit` verdict approves the edited candidate. `decide --verdict edit` applies
`--edit-diff`, a unified diff made against the submitted candidate file (for example
`diff -u candidate.md edited.md` or `git diff --no-index`), and refuses one that does
not apply cleanly. Build the edit from the file, not from the review diff in the
record body. The record keeps `candidate_sha256` for the submitted bytes and
adds `approved_sha256` for the edited bytes (UTF-8, LF line endings). `publish`
re-applies the edit to the verified candidate, checks the result against
`approved_sha256`, and writes those bytes. Leave the source file as submitted:
changing it after the verdict stops publication, as it does for a plain approval.

Historical records remain readable. Publishing an old approval without a digest
requires resubmission and a fresh review; the tool does not invent an old digest.
An edit verdict recorded without `approved_sha256` is treated as not approved
(DEC-RQ-002): `publish` refuses it, ships neither the pre-edit bytes nor an edit
computed at publish time, and asks for the candidate to be resubmitted and re-reviewed. On such a record (no `candidate_sha256`, like
`queue/rec-2026-08-18-001.md`), `decide --verdict edit` has no pinned bytes to apply
the edit to: it stores `--edit-diff` as text without checking it and adds no
`approved_sha256`, and `publish` refuses the record until the candidate is resubmitted.
The digest binds a candidate to its recorded review input. It does not authenticate
the reviewer, verify a provenance URI, or replace access controls on queue files.

Publishing writes local files only; this CLI has no network publishing adapter.
A post or other external action needs its own explicit authorization.

## Live demo

A Streamlit page renders the same human-gate queue interactively: status metrics, a ranked queue table, and a record inspector — pick a record, read its diff, its provenance, and its verdicts. It reads the committed records directly. No network, no secrets.

```
python -m uv run --with streamlit streamlit run streamlit_app.py
# or, if streamlit + this repo are installed:
streamlit run streamlit_app.py
```

Deploy on Streamlit Community Cloud: New app -> repo `AthenaTheOwl/review-queue`, branch `main`, main file `streamlit_app.py`. The root `requirements.txt` pins `streamlit` plus this repo (`.`).

<!-- live url: (paste the Streamlit Community Cloud URL here once deployed) -->

## How it connects

review-queue is the gate the rest of the portfolio empties into. Other repos produce the candidates; this one holds them until a human acts:

- [ai-field-brief](https://github.com/AthenaTheOwl/ai-field-brief) — drafts briefs that land here as candidates. The rejected ERCOT row above came off one of its traces.
- [procurement-negotiation-lab](https://github.com/AthenaTheOwl/procurement-negotiation-lab) — shares the factory-checkpoint pattern, where an agent's output waits on a recorded decision before it counts.

## Layout

```
review_queue/   cli, show, decide, publish, submit, score, report, schema, state, ledger
schemas/        promotion-record, candidate, target
queue/          typed records, one file per pending candidate
decided/        approved / rejected records
examples/       a published record + the candidates the queue rows wrap
specs/  docs/  scripts/  data/  decisions/
```

## License

MIT. See [LICENSE](LICENSE).
