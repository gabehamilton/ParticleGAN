# V2-execution: proxy FAIL of t4_nash_v3_placement is a faithful result of the exact resolved recipe

Verdict: CONFIRMED (one wording nit, no verdict-changing defect).

## Checks and results
1. Receipt (runs/api-line1d-proxy-exact/t4_nash_v3_placement/cell.json, host/receipt.json): recipe_requested == recipe_name == resolved name
   t4_nash_v3_placement; resolved_recipe has placement_weight 1000, placement_lr .01, placement_lr_floor .01, placement_fit_steps 16.
   placement_shift_rows (16384) and the other placement_* knobs are not in the receipt's recipe dict (dict lists only non-default-inert fields), but
   the preset (particlegan/recipes.py:3838) and recipes.py:66 defaults give shift_rows 16384 (inert in d=1, step (b) is inactive for dim 1).
   final-state.pt trainer['recipe'] shows the same 4 placement fields; trainer has 'placement' + 'placement_optimizer' state.
2. Placement actually active: final-state placement: count=cursor=307200 (=1200 updates x 256 seen rows, no wrap in 524288 memory), table (256,1),
   hist (1,8192), CPU generator state (5056) saved; placement Adam lr 1.0011e-4 = 1e-2 x floor .01 after anneal (consistent).
3. RNG stream: the stream is the trainer's placement_generator (default torch.Generator().manual_seed(seed+10), CPU, required separate from _STREAMS,
   training.py:824-828), checkpointed under trainer['placement']['generator']. The literal label "noise/placement/anchors" appears nowhere in the
   receipt, state or code (nit: wording only; in d=1 the anchor stream is never drawn, radial step inactive).
4. Host vs card: receipt case.host: G SimpleMLPGenerator(z4,h96,n3,out1), D SimpleMLPDiscriminator(1,96,3,fourier 3); 256 rows, z_dim 4, sigma 0 table
   (code_law table, sigma_rel 0), law 0.35 N(-1.5,.15^2)+0.65 N(1.5,.45^2), seed 0, default_steps 1200, batch 128, 25 evaluation steps 0..1200 by 50
   (24 post-update), terminal 5, eval_samples 4096. Card sha256 5535d636... and law_sha 14face83... identical in the t4_nash_v3 cell.
5. Matched comparison vs t4_nash_v3 (diff of both host/receipt.json, flattened): only differences are recipe name, the 4 placement fields,
   artifact hashes, elapsed time, initial_state_sha256 (recipe is part of it) and the metrics. Identical: card/manifest/law/runner/common sha256,
   batch_sequence_sha256, initial_models G/D/prior hashes, protocol (steps, cadence, terminal 5), runtime, checkout 38ce16c.
6. Host code (run/run_proxy.py, lib/proxy_host.py read in full): host step() only samples two law batches (seed, seed+101) and calls
   trainer.step(real, generator_real=real_g); no optimizer, prior, weight or table edits; recipe_overrides refused; 'auto' refused; recipe built by
   get_recipe(name, num_particles, z_dim, batch_size, total_steps) with the same options for every candidate; grep for placement/repair/reset/copy_/optim
   in both files: no hits. Eval in h1_host.exact_loop is wrapped in isolated_evaluation and asserts state_digest (includes placement state) unchanged.
7. Seen-data store: re-generated the 1200 x (128 critic seed 0 + 128 generator seed 101) batches with proxy_law.DECLARED.sample in the host's order
   and compared with final-state placement memory (307200 x 1): max abs diff 0.0 (bit-identical).
8. Numbers: failed_bounds = [mix_ks<=, last-5 not all pass]. Terminal steps 1000-1200 passed gates at 1000..1150; step 1200:
   cell_tv 0, outside_mass 0, comp_w1_rel .0824, comp_log_sd .0329, mix_ks .0233 (tau .02037). joint-gate cross check agrees with gap_v3 (False);
   served_source fast, ema off, membership dev 4.8e-7. sustained_metric_passed False, verdict FAIL, status COMPLETE (a numerical FAIL,
   not BLOCKED/ERROR). 4/5 terminal steps pass.

## Commands
python3 json diffs of the two receipts/cells; torch.load of host/final-state.pt (via /tmp/v4-PY.txt python) to inspect placement state and compare the
memory against proxy_law.DECLARED re-sampled batches; sed/grep on run/run_proxy.py, lib/proxy_host.py, lib/h1_host.py, particlegan/training.py:817-885,
1580-1590, 1680-1684, placement.py, recipes.py:3838.
