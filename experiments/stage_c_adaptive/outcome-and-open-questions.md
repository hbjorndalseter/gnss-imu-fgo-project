# Stage C step 4: outcome and open questions (handoff, 4 Nov 2026)

**For the next session.** Step 4 (D39) ran and is a negative result: the adaptive method made accuracy worse (9.5–23.8 m against 6.48 m) and did not make the uncertainty more credible (95% coverage 0.27–0.29). The numbers, the checks and the commands are in the [results log](../../notes/results.md); the specification and its pre-run amendments are in this folder's [README](README.md). This page records what the review established, the user's own critique of the design (raised in conversation on 4 Nov), and the open task. Nothing here is a decision: how to read step 4 and what comes next are the user's call.

## What is established

- The pipeline is correct: the null map reproduces goGPS + Cauchy exactly, so every difference comes from the adaptive factors.
- The declared method fails T1, T2 and T3 against goGPS + Cauchy in all four cases, for both window lengths.
- Inflating sigma switches off the Cauchy loss's outlier rejection (strongly down-weighted codes 4.3% to 0.0–0.2%).
- With `f`, code measurements keep 15–23% of their pass-0 information while Doppler (1 m/s) and the IMU are unchanged.
- The second re-solve makes every case worse than the first; pass 1 alone is still worse than the comparator.
- The loss sits in the street canyons, the first 140 s and the 60 s before the receiver gap; the errors there are smooth and slow, not spikes.

Reproduce the diagnostics with `diagnostics.py` (its docstring gives the command); it reads saved outputs only.

## The user's critique (4 Nov), with what the data says

1. **Why two passes?** Planned so the factors agree with a solution that used them (the logic of iterated reweighting). In practice pass 2 learns from pass 1's residuals, which already contain pass 1's position error, so errors feed back. One pass is a legitimate alternative but would not have beaten the comparator.
2. **The starting guess.** Every solve starts from the same seed (GNSS-only fixes, IMU attitude); the seed is not in the cost, and factors are never compounded (always relative to the goGPS prior). Not tested: whether a different seed lands in the same minimum when code measurements are weak.
3. **The foundation conflicts with the method.** goGPS sets the prior sigma (it rejects nothing); the Cauchy loss rejects outliers relative to sigma. Adaptive sigma on top of a sigma-relative robust loss undermines it: `m` (a 31 s median) catches persistent errors and deliberately ignores spikes, Cauchy caught isolated ones, and `f` disables Cauchy, so isolated errors pass both.
4. **Spikes or drift?** The large position errors are slow drift from weakened code measurements, not spikes; handling spikes would help but probably not fix `f` and `mf`.
5. **Comparator or foundation?** goGPS + Cauchy is the right comparator (the best existing model; uniform + Cauchy is the second). Using it as the method's foundation is what created the conflict in point 3.
6. **Where a method works.** In the stable stretch the adaptive idea is slightly better; per-stretch reporting could show where a method helps, but stretches must be declared before a run to count as evidence.

## Open task for the next session

Find a truth-free approach that beats goGPS + Cauchy on credibility without losing accuracy, judged by the rules already declared (D35 T1–T3 against goGPS + Cauchy raw and uniform + Cauchy residual-scaled, 656 GNSS epochs, gap excluded per D38). **It need not be a repair of the step 4 method**: any approach is open (the literature notes in Notion and check 5's gap analysis are the starting points). Propose options with their reasoning, cost and the result that would make each wrong; the user decides; declare parameters and expectations before any run; label anything designed after seeing step 4 as exploratory. Held-out testing on HK-Deep (Stage D) remains the final check for whatever is chosen.

Small checks still undone, if useful: credibility of the pass-1 runs; seed sensitivity of a weak-code solve.

## Where things are

| Item | Location |
| --- | --- |
| Specification, amendments, run guide | [README](README.md) |
| Results and diagnostics | [notes/results.md](../../notes/results.md) (4 Nov entries) |
| Review with figures and paths considered | claude.ai document "Stage C step 4: results review and paths ahead" |
| Design rationale and decision record | Google Drive, "Stage C step 4: adaptive per-satellite reliability design" |
| Results slides for the supervisor | claude.ai deck "Step 4 results: adaptive per-satellite weighting" |
| Run outputs | user's checkout: `results/full_sequence/stage_c_adaptive/`, `stage_c_adaptive_null/` |
