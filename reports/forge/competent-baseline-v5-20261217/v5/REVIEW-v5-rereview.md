# v5 re-review of make_declarations.py (cor-C1 fix)
Verdict: PASS_WITH_MINOR

1. Exactness: preh1_resolution_problems compares canonical_json(json_value(resolve(r).to_dict())) to the frozen expectation for every PRE cell. No tolerance and no fallback. Any mismatch is returned and build_all raises Refused.
2. construction_only: build_preh1 builds the recipe, prior, G and D under construction_rng, then runs only the API shape checks. It never calls step, observe or sample, and the sampler is not touched. preh1_host.py has no ledger write. The ledger append is in run/run_preh1.py:128 only, and step B does not call that code. step() refuses on construction-only fixtures.
3. Step B writes the cards, step-B/*.json, the manifest and the policy (+.sha256). It refuses to overwrite different bytes. The ledger is only read (step C).
4. Mutation in a temp copy (preh1_host_recipe -> bare get_recipe(name)): test_preh1_host_resolution_on_the_real_v4_receipts FAILED. The 5 itests passed on the real file. I did not mutate build_all or run the slow build_all test.

Minor:
- m1 (low): the mutation test only guards the wiring through build_all via a monkeypatch of the resolver. A revert of the call site to an inline resolution that ignores M.preh1_host_recipe would be caught only by the slow test (it fails on real data), not by the fast ones. Fix: none required.
- m2 (low): preh1_host_recipe imports preh1_host lazily after candidate_block, so the checkout is configured first (correct). preh1_host imports h1_host, which is a heavy import and does not write anything. No action.
