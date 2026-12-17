# Owner decisions after the v4 readout (2026-12-16, AskUserQuestion)

1. **Next step:** "Placement v2 + fresh pre-H1".
   - A declared recipe delta targets end-of-window stability (the placement-fit anneal and floor). It is developed
     on dev hosts only.
   - The v4 proxy `api-line1d-proxy-exact` becomes a labelled selection task: it was observed once at the v4
     readout.
   - A new pre-registered 1-D identity is frozen, with thresholds admitted, before any v2 candidate run. It keeps the
     pre-H1 check clean.
   - Then a v5 selection, then H1 once if SELECTED.
2. **mixed_derivative pin:** "Declared task revision".
   - A new source-bound revision of `mixed_derivative_r1r2` is pinned to the capability branch's
     `particlegan/training.py`.
   - The original receipt stays byte for byte, with a scope note.
3. **v4 report:** "Add to PR #2". A compact v4 section and the records go into fork PR #2.
