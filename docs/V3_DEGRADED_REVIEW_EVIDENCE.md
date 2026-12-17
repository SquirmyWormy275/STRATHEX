# Linux V3 deliberate degraded review

STRATHEX 7.4.7 makes the Linux council-unavailable path explicit at the decision
point. Previously, the batch prompt said only "degraded" and displayed a count.
It now states that the LLM council is unavailable, identifies Formula + trained
ML as the active assessors, and lists the exact fields, disagreement classes and
causal rules before asking for approval. A separate confirmation still issues
the approved marks.

For new queue reviews, the consumer also refuses contradictory Linux evidence before prompting,
checkpointing or sending a decision: an ordinary-eligible row, a red row offered
as degraded, a mismatched lane/class, or a missing council-unavailable reason.
Red fields retain individual accept/exclude/defer review. V7 rehearsal review is
unchanged and remains separate from the Linux profile.
Already checkpointed decisions retain their exact recovery path; this guard does
not reinterpret or rewrite a previously accepted decision.

## Scope and retained boundaries

This closes the concrete **formalize and test the council-degraded operational
path** item. It does not make the council runnable, improve numerical accuracy,
reach the Accuracy Preview 5% bar or qualify Windows CNG.

- STRATHMARK stays at the reviewed 3.0.0rc14 source and implementation identity.
  Formula, ML models, V2 receipts and both frozen V3 contracts are unchanged.
- Existing 7.4.6/rc14 and older profiles keep their original runtime and saved
  competition authority. This change does not migrate or activate a profile.
- Declining review writes no decision. Declining the separate issue keeps
  `approved_unissued`. Exact-command recovery and signed receipt validation
  remain active; a review response never substitutes for an issue acknowledgment.

## Evidence and reproduction

The focused suite passed **41 tests** on Linux / Python 3.13.15 on 2026-12-17:

| Evidence | What it checks |
| --- | --- |
| [Review and issue tests](../tests/test_v3_issue_settlement_workflow.py) | Four green/amber accept/decline cases check disclosure before prompting and no accidental issue; seven contradictory-row cases stop before any prompt or mutation; red review stays individual. Existing tests retain approval checkpointing, lost acknowledgments, issue and settlement recovery. |
| [Engine routing](../tests/test_engine_selection_routing.py) | The locked selected engine remains authoritative; failure never authorizes fallback. |
| [Signed Linux client](../tests/test_linux_competition_client.py) | Signature tampering, cross-command replay, source/version mismatch and changed retry input are refused. Retained reviewed profile identities remain valid. |

These are synthetic workflow tests. Real Formula/ML and producer-side review
refusal are exercised separately in the [STRATHMARK evidence package](https://github.com/SquirmyWormy275/STRATHMARK/blob/handover/v3-degraded-review-20261217/docs/V3_DEGRADED_REVIEW_EVIDENCE.md).

The complete isolated consumer suite passed **626 tests, with one skipped**.
Ruff, format and documentation-link checks passed. The wheel and sdist built;
both installed outside the checkout, started and restarted the actual app with
unchanged synthetic history. No operator data or installed profile was changed.

The installed 7.4.7 consumer also completed `scripts/smoke_linux_competition.py`
against the unchanged rc14 producer and a synthetic trained bundle. It displayed
the new council disclosure and exact fields, and exercised separate review/issue,
signed outcomes, restart, later-round learning, closure and official correction.
The first attempt correctly stopped when test dependencies were installed into
its selected producer environment during execution. After setup was complete,
a fresh synthetic installation completed with the runtime guard unchanged.
The successful command was:

```bash
/private/installed-consumer/bin/python -I scripts/smoke_linux_competition.py \
  --v3-python /private/rc14-producer/bin/python \
  --ml-bundle /private/synthetic-model/ml-bundle \
  --output /private/fresh-synthetic-competition
```

The synthetic bundle is produced with the rc14 command
`python -I -m strathmark.v3.factory.synthetic_fixture --output /private/synthetic-model`.
Complete both environment installations before this check; do not install packages
or replace the selected runtime while a competition is active.

```bash
python3.13 -m venv /private/strathex-review-env
/private/strathex-review-env/bin/python -m pip install -e '.[dev,api-test]'
test_root=$(mktemp -d)
export STRATHMARK_TEST_DB=1 STRATHEX_TEST_DB=1
export STRATHMARK_DB_PATH="$test_root/v2.sqlite3"
export STRATHMARK_V3_DB_PATH="$test_root/v3.sqlite3"
export STRATHEX_PREDICTION_AUTHORITY_DB="$test_root/authority.sqlite3"
export STRATHEX_V3_COMMAND_DB="$test_root/commands.sqlite3"
/private/strathex-review-env/bin/python -m pytest \
  tests/test_v3_issue_settlement_workflow.py \
  tests/test_engine_selection_routing.py \
  tests/test_linux_competition_client.py \
  -q --basetemp="$test_root/pytest" -p no:cacheprovider
```

For full regressions, use `tests -m 'not ollama'` with a new `test_root`.
The existing CI also builds and exercises installed applications and the
reviewed runtime pair on Linux and Windows. A successful hosted Windows run
does not provision a production CNG identity or close Windows qualification.
