# System Status

**Current target:** competition-scoped STRATHMARK V2/V3 selection in STRATHEX 7.4.6
**Status date:** 2026-10-19

## Implemented

- Complete separate Linux V3 competition lifecycle, explicit outcomes/corrections, persistent signed authority, verified backup, and installed synthetic end-to-end verification.

- Direct-Python STRATHMARK v2 calculation as the offline default.
- Explicit FastAPI `POST /calculate` demo transport.
- Exact API and result engine-version checks with no silent fallback.
- Stable competitor identity and fixed exclusive evidence cutoffs.
- Full v2 interval, provenance, optimizer, warning, and degraded metadata.
- V2 bracket seeding and championship prediction.
- Atomic tournament-state persistence with full-byte installation binding, structural validation and preserved backups requiring reviewed recovery.
- Canonical Excel result writes plus clearly documented best-effort ResultStore writes.
- Pre-v2 ResultStore backup and stable competition IDs.
- Single/multi-event replay and bracket-bye regression coverage.
- Maintained docs, in-app help, and versioned wiki source aligned to v2.
- Deliberate no-default engine selection at single-event or tournament root.
- Tournament-wide inheritance with no child-event override and no engine fallback.
- Readiness-gated V3 rehearsal using authenticated loopback lifecycle calls.
- Mark-free V3 pre-field seeding forecasts followed by exact-field mark assembly.
- Durable V3 recovery identities and exception-first approval review.

## Explicit boundaries

- Excel and ResultStore are not transactionally atomic together.
- Public HTTP calculation is stateless and unauthenticated.
- V2 PredictionLedger trusted routes remain separate; V3-selected scopes use signed V3 lifecycle receipts.
- HTTP calculations require verified HTTPS even on loopback; direct Python is the default V2 transport.
- Simulation remains local and is not transport-parity with the capped REST simulation endpoint.
- Undated and same-day results are excluded by the v2 prior-only contract.
- Wood quality and same-tournament times do not change v2 numerics.
- Retired legacy local XGBoost/LLM predictor modules (`woodchopping/predictions/`) have been removed; championship historical normalization lives in `woodchopping/data/history_normalization.py`, and all live handicap predictions come from STRATHMARK.
- V3 authenticated V7 production mode remains unavailable in this STRATHEX release (only V2 production, local Linux V3 competition mode, and V3 rehearsal are permitted); a separate explicit cutover release is required for full Windows/V7 production qualification.

## Verification and remaining qualification

The current release workflow runs full isolated tests, Ruff, documentation links, distribution build, and installed terminal startup/exit on Linux and Windows. The portable launcher accepts an explicit workbook and operator-data directory. The engine selector and ASCII Wizard are merged; wiki source is published separately and verified by the publication tool.

V3 production mode still requires the designated STRATHMARK installation, exact-source/model evidence, native Windows capacity proof, CNG identities, signed eligibility, and a consumer release explicitly permitting production selection. Current Linux/V2 operation does not satisfy those installation gates.
