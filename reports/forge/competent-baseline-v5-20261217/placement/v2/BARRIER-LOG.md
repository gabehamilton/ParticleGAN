# Placement v2: information-barrier log

Barrier rule: `design/DESIGN.md` section 0. The pre-H1 identity is frozen and admitted (gate F open at
2026-12-17T07:18:08Z; the receipt is held by the orchestrator). Each entry is a disclosure, not a waiver.

| # | When (UTC) | Who | What was seen | Effect on v2 |
|---|---|---|---|---|
| 1 | 2026-12-17 ~05:30 | orchestrator (main session) | the drawn pre-H1 law formula, in the stage-P build summary, before the freeze | The orchestrator does not author v2 numerics. v2 inputs are limited to the v4 ring8, g1d and proxy records. Not in any v2 builder prompt. |
| 2 | 2026-12-17 (design) | design attempt B | lines 1-30 of `v4/lib/tables.py`: a docstring naming the H1 identity and its mass allocation | B was not selected. Nothing from it is used (B's statement). `tables.py` was added to the do-not-read list. |
| 3 | 2026-12-17 (understand) | understand agent | `MAP.md` says both that `v4/lib/proxy_host.py` was read and that it was not | To be reconciled in the design revision (critique C2). `proxy_host.py` holds no held-out law; it imports `h1_host`. |
| 4 | 2026-12-17 (P3) | orchestrator | pre-H1 admission taus and the gate summary (`v5/logs/preh1-admission.log`) | As in 1. |

v2 branch: `gabehamilton/placement-v2` (`work/wt-placement-v2`). Its first delta commit `669b164f1` carries
`Preh1-Freeze-Receipt` and `Preh1-Barrier: attested`. The attestation covers v2 builders, testers and dev agents,
not the orchestrator (entry 1).

Appended 2026-12-17 (design revision r1):

| # | When (UTC) | Who | What was seen | Effect on v2 |
|---|---|---|---|---|
| 3a | 2026-12-17 (design r1) | design reviser | Entry 3 is resolved: a correction note is appended to `understand/MAP.md`, which records the worst case (`proxy_host.py` possibly opened on 2026-12-16, before the ban) | None; no v2 input depends on it. The proxy wrapper now runs it only in a subprocess with private logs (DESIGN 6.2). |
| 5 | 2026-12-17 (design r1) | design reviser | Two directory listings showed only the names `preh1/` (listing `placement/`) and `run_h1.py` (listing `v4/run/`). Both names are already in the rule. Nothing under `preh1/` was listed, and no barrier file was opened. Separately, the allowed v4 proxy card was read: its `fairness` field begins "...why it is not H1", and `host.architecture_source` names `v3/declarations/api-line3-shapes-exact.json`. That file was not opened, and no law was shown | None. |

Appended 2026-12-17 (build review fixes):

| # | When (UTC) | Who | What was seen | Effect on v2 |
|---|---|---|---|---|
| 6 | 2026-12-17 (review M5) | dev harness builder | `run/proxy_child.py` patches a frozen barrier-module attribute in memory: it rebinds `h1_host.JsonlLog` (the name comes from the allowed `v4/run/run_proxy.py:80`) so the runner's event log goes to `logs/private/<cell>.events.log`, and checks it with `isinstance`. The `h1_host` source was never opened. | None. The patch only redirects the event-log path, as D4 requires. |
| 7 | 2026-12-17 (review fixes) | review fixer | Smoke cells `proxy__blocked` (2 updates, refused override) and `proxy__C0-smoke50` (v4 preset, 50-update prefix) ran the frozen proxy runner in the private child under `/tmp/pv2fix/smoke/`. Their private logs were not read; only `cells/<cell>/` outputs (status, tap hashes, tables, telemetry rows) were read. | None. Used to confirm the exit-4 BLOCKED path and that served tables equal the telemetry rows (review M3). |
