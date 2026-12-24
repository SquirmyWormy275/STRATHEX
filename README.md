# STRATHEX

STRATHEX is an offline-capable, judge-facing terminal application for running
woodchopping competitions under Australian Axemen's Association (AAA) handicap
rules. It handles competitor rosters, wood setup, handicap and championship
heats, brackets, multi-event tournament days, crash-safe JSON saves, and
canonical Excel result exports, while delegating cutting-time predictions and
handicap mark optimization to [STRATHMARK](https://github.com/SquirmyWormy275/STRATHMARK).

## Ecosystem

```mermaid
flowchart LR
    origin["BMIS-365-Fall-2025-Project<br/>(Archived Fall 2025 academic origin)"] -. evolved into .-> strathex
    strathmark["STRATHMARK<br/>(Prediction & handicap engine)"] --> strathex["STRATHEX (this repo)<br/>(Offline judge-facing CLI)"]
    strathmark --> missoula["Missoula-Pro-Am-Manager<br/>(Flask / PostgreSQL tournament web app)"]
    strathex -. optional shared event handoff .-> strathmark
```

- **[STRATHMARK](https://github.com/SquirmyWormy275/STRATHMARK)** — Statistical & ML prediction engine (`V2` baseline and `V3` Formula + ML candidate) with complete-field mark optimization.
- **STRATHEX** (this repository) — Offline judge-facing terminal CLI for event setup, mark review, bracket/heat management, and canonical Excel recording.
- **[Missoula-Pro-Am-Manager](https://github.com/SquirmyWormy275/Missoula-Pro-Am-Manager)** — Flask + PostgreSQL tournament web application powered by STRATHMARK.
- **[BMIS-365-Fall-2025-Project](https://github.com/SquirmyWormy275/BMIS-365-Fall-2025-Project)** — Archived Fall 2025 academic project where the system originated.

An explicit optional [shared event mode](docs/MANAGED_EVENTS.md) can also launch
the standalone STRATHMARK operations CLI or authenticated workspace against a
shared persistent event without altering local V2/V3 saves or workbooks.

## 3-Command Quickstart

Requires **Python 3.13**, a UTF-8 terminal, and an operator workbook with the
[required sheets](wiki/Data-Model.md) (`Competitor`, `wood`, `Results`).

```bash
python3.13 -m venv .venv && source .venv/bin/activate
python -m pip install -e .
strathex --workbook /absolute/path/to/competition.xlsx --data-dir /absolute/path/to/operator-data
```

<details>
<summary>Windows PowerShell setup</summary>

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
strathex --workbook C:\Users\YourName\Competitions\competition.xlsx --data-dir C:\Users\YourName\STRATHEX-data
```

Quote paths containing spaces. A new dedicated data directory is made private;
existing nonempty data directories are checked without altering permissions, and
unsafe shared access stops startup.

</details>

See the [quick start](wiki/Quick-Start.md) for walking through your first event,
or the [portable installer guide](docs/PORTABLE_INSTALLATION.md) for isolated
Linux release profiles and rollback.

## Engine Modes: V2 Baseline vs. V3 Candidate

Each new event or tournament asks the judge to choose an engine once at the
competition root. Events and rounds inherit that choice, the first numeric
operation locks it in SQLite authority, and failures stop the selected workflow
rather than falling back silently to another engine.

| Choice | Role & Capabilities |
| --- | --- |
| **V2 (Baseline)** | Established offline local prediction and handicap workflow on Linux and Windows. Included with the normal installation. |
| **V3 — LINUX READY** | Full local Linux competition candidate using Formula + trained ML, with signed local authority, review, separate issue confirmation, outcomes, settlement, recovery, and between-round learning. Requires separate setup. |
| **V3 — NUMERIC PREVIEW ONLY** | Older preview installation producing proposed times and marks without official issue or settlement. |
| **V3 — REHEARSAL** | Development loopback lifecycle rehearsal. Rehearsal scopes cannot export official schedules or write official results; Windows V7 production qualification remains separate. |

A V3 pre-field forecast is forbidden from carrying a mark. Create the actual
heats and stands before calculating field marks, then approve and confirm issue
separately. See [engine selection](wiki/Choosing-the-Prediction-Engine.md) and
the [Linux V3 setup guide](docs/V3_LINUX_COMPETITION.md).

## Security Maintenance (v7.4.6)

The current Linux competition pair is **STRATHEX 7.4.6 + STRATHMARK 3.0.0rc14**
(with the unchanged V2 numerical contract). STRATHEX 7.4.6 blocks rehearsal
results and schedules from official use, binds recorded results to reviewed
competitor IDs, checks bounded workbook and JSON inputs before atomic writes,
verifies selected runtime environments before execution, and requires an
independent manifest SHA256 for portable installs and verified HTTPS for
workspace links. See the
[7.4.6 release notes](docs/RELEASE_v7.4.6.md) and
[latest security notes](docs/SECURITY_CLOUD_FINAL_VALIDATION_2026-10-19.md).

Existing **7.4.5/rc13, 7.4.4/rc12, and 7.4.2/rc7 profiles** keep their original
interpreter, source identity, model, signing authority, and saved data. Resume
active competitions through their retained profile; new installations do not
automatically migrate unbound or older saves.

## Run and Save a Competition

Set up the event and competitors, build fields, review marks, record official
outcomes, and generate later rounds. The [workflow guide](wiki/Tournament-Workflow.md)
documents the exact steps for each engine.

Excel is the canonical result record. JSON saves preserve the competition
workflow with installation-authenticated atomic writes and rolling `.bak`
backups. A separate SQLite `ResultStore` write supplies historical evidence;
failure there never rolls back a successful Excel write. Use
[backups and recovery](wiki/Backups-and-Recovery.md) before moving or upgrading
an installation, and [troubleshooting](wiki/Troubleshooting.md) if work is
blocked.

## Accuracy Preview

The [separate preview program](https://github.com/SquirmyWormy275/STRATHMARK/wiki/Accuracy-Preview)
is implemented and runnable. Its calibration candidate reduced historical
average error from 23.12 to 22.47 seconds (a 2.81% gain), which misses the 5%
qualification target and lacks independent prospective validation. It is **not
enabled in competition predictions** and does not add another choice to the
V2/V3 selector.

## Documentation & Links

- [Wiki](https://github.com/SquirmyWormy275/STRATHEX/wiki) — operator guides and explanations.
- [FAQ](wiki/FAQ.md) — common questions about engines, data, and marks.
- [Documentation Index](docs/INDEX.md) — architecture, project structure, and release notes.
- [Current Runtime Contract](docs/CURRENT_RUNTIME_CONTRACT.md) — normative V2/V3 integration rules.
- [Onboarding](ONBOARDING.md) & [Development](wiki/Development.md) — contributor setup and isolated testing.
- [Changelog](CHANGELOG.md) — release history.

STRATHEX is licensed under the [MIT License](LICENSE). STRATHMARK is licensed under Apache 2.0.
