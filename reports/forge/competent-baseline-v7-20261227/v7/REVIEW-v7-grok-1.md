# Grok review of SPEC-v7 draft 1 (2026-12-19, session ses_d6ead85c6ffevuv6s5Zfu3O3RG), summarised; all 7 findings adopted in draft 2

1. Both laws computable before any candidate exists (draw-first): adopt commit-then-draw; H drawn only after pre-H selection final. (SPEC §2)
2. "No candidate before" used git time / wrong clock: use a timestamp over `recipe_dict_sha256`. (SPEC §2.4, §9 ii)
3. Holdout choosable/reusable (re-draw after NOT_ADMITTED, per-recipe locks, declined H writes no lock): no re-draw, laws retired on first observation, `H_NOT_RUN`, one lock. (SPEC §4)
4. Stream rule can false-block/invalidate/pass (short-prefix control; `check` length-aware branch; unequal budgets 1200/2400): one frozen `update_budget`, host-iterator hash, COMPLETE-run control, no `check`. (SPEC §6)
5. pre-H and H are one conditioned draw: separate rounds. (SPEC §1, §2)
6. Tie-break/rerun/label gaps: preference order (not margin), DIVERGED → DEV_FLOOR_FAIL, rerun rules. (SPEC §7, §8)
7. Selection bias: entry/stop rule frozen before arm 1, arm count printed, margin recorded only, `H_FAIL` does not rank vs r4. (SPEC §5, §7)
