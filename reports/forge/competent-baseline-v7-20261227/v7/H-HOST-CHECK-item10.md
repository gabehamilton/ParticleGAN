# H-host check: BUILD-v7 "Review fixes 13", item 10 (2026-12-27)

Owner cleared a fresh isolated agent to read the H host (AskUserQuestion, 2026-12-27). Recorded by Claude from that
agent's report; the recorder did not open the host.

**Verdict: the H and pre-H runs CANNOT write a receipt with a recipe block but no initial models.**

- One writer: `run_preh2.run` -> `h1_host.exact_run`; only `h1_host._finish` writes `host/receipt.json`.
- Build failure: the receipt has a null recipe, no reproducibility block and 0 completed updates (nothing E59 binds).
- After a build: `h1_host.exact_loop` records initial models before the recipe, in one `try`.
- Initial models cannot be an empty map; the write is atomic; a non-empty out directory is refused.

Limits: covers the receipt's shape only, not the v6 scorer's status for a build-failed cell. Checked against
`work/wt-candidate-v6` at 090cfb28b.

sha256: h1_host.py (v6/lib) 87d8a19691464dfb4fbaf745987f1a1a390269cdc2a40a97a9f184900c130bc7;
run_preh2.py 414d2b765a0a36afd5d9018f3e39423c3640fc1026146f77239e5e8d71d18dea;
preh2_host.py 76e491412825945ede7377d64b0ef6d97e9f524bbee94d36716357b26679e46d;
score_cells_v7.py fd148c36a524d756ea76d466bc42143f616ffc590175ead247e6859fa781a89a.
