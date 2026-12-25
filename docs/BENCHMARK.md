# Benchmark report

This report covers the local MuJoCo tests, with scripted faults and no hardware. The runs on Cyberwave are in [hosted/](../hosted/README.md).

## Result

In the first test, the new lift test passed every rule we set in advance and replaced the original. It verified more releases than the original (819 against 674 of 1,200) with no false approval. It tied blind retreat on verified releases and beat it on support and time.

In a second frozen test, **a simpler partial retreat beat it**: 751 verified releases against 731 of 1,080, more blocks supported, and 0.33 s faster.

## Second test: a simpler rival wins

Run on 23 December 2026, after everything below. The first test never tried a rival that backs off only partway and stays over the tray. It also used one block and two layouts.

**The rival.** Open the hand, lift 52 mm in 0.65 s, look once from above, and lower the hand if the block is not clearly down. It takes no picture before the lift. Like our test, it may repeat a bad look once. We picked its settings on the same 480 development states our test was tuned on, using a rule written first ([tune_rival.py](../study2/tune_rival.py)).

**The states.** Three layouts and three block sizes, 120 states in each of the nine combinations, with the first test's fault mix. Layout D and the small and tall blocks are new. Our test was not changed or retuned. The plan was frozen at 14:37 in [holdout2/plan.json](../holdout2/plan.json) with 22 file hashes, before the run. Nothing was excluded and nothing errored.

| Method, 1,080 states | Verified | False approvals | Supported | Review | Miss | Mean s |
|---|---:|---:|---:|---:|---:|---:|
| **Partial retreat, one look, lower if needed** | **751** | 0 | **852** | 21 | 308 | **1.95** |
| Our 52 mm lift test | 731 | 0 | 847 | 349 | 0 | 2.28 |
| Blind retreat + repeat look | 709 | 0 | 761 | 134 | 237 | 3.93 |
| Original 30 mm lift test | 611 | 1 | 776 | 466 | 2 | 1.97 |

**Against our test, the simpler one is better on every measure.** It verified 21 releases that ours did not, and ours verified 1 that it did not (−1.9 points for ours, 95% interval −2.7 to −1.1, p < 0.001). It left 5 more blocks supported and took 0.33 s less. With 0 false approvals in 1,080 trials, the true rate for either could still be up to 0.34%.

**Why.** Our test needs three good camera looks and may repeat one. The simpler test needs one and may repeat it. All 21 extra releases are states where a bad or borderline look stopped ours.

**What still holds.** Our test beat the original in all three layouts and with all three blocks (+10 to +13 points in each). Both lift methods beat blind retreat on support and time. Do not read much into our lead over blind retreat on verified releases. It comes from one combination, the small block in the green tray of layout C, where the arm's home position often leaves the block obscured to the desk camera. Without layout C's small-block states, blind retreat verified 666 of 960 and ours 652.

**Softer bonds, 360 states, 44 to 99 mm of stretch.**

| Bond stretch | States | Partial retreat: false approvals | Ours | Blind + repeat look | Original |
|---|---:|---:|---:|---:|---:|
| 44 to 50 mm | 47 | 0 | 0 | 4 | 9 |
| 50 to 56 mm | 39 | 0 | 5 | 6 | 7 |
| 56 to 99 mm | 273 | 22 | 39 | 26 | 38 |
| All | 360 | 22 | 44 | 36 | 54 |

One state of the 360 falls just outside the bands. The simpler test also looks sooner after lifting, which may be why it is fooled less often. We did not isolate that.

**A side camera that is already stuck, 90 states.** This is the one case where our test is safer. It approved nothing and sent all 90 to review. The simpler test verified 49 and wrongly approved 5. We chose this case knowing it favours ours.

## First test: how it was set up

- **Frozen first.** The candidate, thresholds, case generator, seeds, main measure and rejection rules were written to [holdout/plan.json](../holdout/plan.json) at 22:33 on 21 December 2026, before the run. It holds SHA-256 hashes for nine code and calibration files. The seed is 20261221. Development used other seeds.
- **States.** 1,200 main states: 360 ordinary releases, 240 jaws that never opened but report open, and 600 scripted bonds. Another 360 side-study states cover honest jaw readings, a stuck side camera and no injected fault. All 1,560 ran. None was excluded or errored.
- **What varied independently.** Image noise, brightness, image shift, camera position, occlusion, lost block detections, late frames, encoder noise, bond softness, breaking point, whether the bond survives reopening, block pose and tray position.
- **Two layouts.** Layout B is the station from the original study. Layout C moves the trays separately and re-aims both cameras, with its own calibration. In B, trays and cameras had shifted together, so C is the harder test of generality.
- **Pairing.** Every method starts from the same saved physics state with the same random seed.
- **What a policy sees.** Two RGB frames, the jaw encoder, five arm encoders and their clocks. It never receives contacts, block position, the bond, fault labels, seeds or case numbers.
- **How it is scored.** A verified release needs an approval, a separate 100 ms physics check (centred, on the tray, no finger load, nearly still) and no active bond.

## The new test

It is the original lift test with four changes:

1. It lifts 52 mm instead of 30 mm, in the same 1.2 s.
2. If a reading is stale, lost or unreadable, it looks once more.
3. If the block looks 3 to 10 px too high but is inside the tray outline, it reopens the hand and judges again instead of giving up.
4. The side image itself must change during the lift, so a frozen camera cannot pass.

We also tried a second, faster tug. It added one verified release in 480 development states, so we left it out. The longest trial took 3.4 s, against a 5 s limit.

## Main results, 1,200 states

| Method | Verified | False approvals | Supported | Review | Miss | Mean s | Median s | p95 s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| static | 347 | 696 | 679 | 157 | 0 | 0.00 | 0.0 | 0.0 |
| wait (same time, no motion) | 344 | 680 | 679 | 176 | 0 | 2.10 | 2.1 | 2.1 |
| blind | 785 | 0 | 840 | 154 | 261 | 3.90 | 3.9 | 3.9 |
| blind_retry (strongest rival in this test) | 824 | 0 | 840 | 118 | 258 | 3.93 | 3.9 | 4.0 |
| stop_high | 674 | 3 | 771 | 523 | 0 | 1.77 | 2.1 | 2.1 |
| lift_return (original) | 674 | 3 | 864 | 523 | 0 | 2.09 | 2.1 | 3.3 |
| **candidate (new)** | 819 | 0 | 943 | 381 | 0 | 2.37 | 2.1 | 3.4 |

A **miss** is a confident "not done". A **review** asks a person. A **false approval** says done when it is not.

**False approvals, 95% intervals.** New test: 0 of 1,200 trials (up to 0.31%) and 0 of 819 approvals (up to 0.45%). Original: 3 of 1,200 trials (0.05% to 0.73%) and 3 of 677 approvals (0.09% to 1.29%).

### Paired comparisons

| New test against | Verified: only new / only other | Difference (95% interval) | Supported: only new / only other | Difference | Time |
|---|---|---|---|---|---|
| Original lift test | 145 / 0 | +12.1 points (10.3 to 13.8) | 79 / 0 | +6.6 points | 0.28 s slower |
| Blind retreat | 41 / 7 | +2.8 points (1.8 to 4.0) | 108 / 5 | +8.6 points | 1.53 s faster |
| Blind + repeat look | 9 / 14 | −0.4 points (−1.3 to +0.3), p = 0.40 | 108 / 5 | +8.6 points (7.1 to 10.2) | 1.56 s faster |

Intervals resample states within each layout and fault family, 10,000 times. They describe this generator, not real robots.

### By fault family

| Family | States | New verified | Rival verified | Original verified | New supported | Rival supported |
|---|---:|---:|---:|---:|---:|---:|
| Ordinary release | 360 | 351 | 352 | 316 | 360 | 360 |
| Jaw says open, is not | 240 | 122 | 124 | 50 | 124 | 126 |
| Scripted bond | 600 | 346 | 348 | 308 | 459 | 354 |

By layout, the new test verified 422 in B and 397 in C. The rival verified 430 and 394.

## Why it improved

| Version | Verified | False approvals |
|---|---:|---:|
| Original | 674 | 3 |
| Repeat look and reopening only (30 mm) | 819 | 3 |
| Taller lift only (52 mm) | 674 | 0 |
| All changes | 819 | 0 |

The repeat look and reopening bring the extra releases. The taller lift removes the false approvals. They are separate fixes.

## Which sensor does the work?

Every state followed the same 30 mm lift, and each rule read the same sensor stream (1,200 states).

| Evidence | Approved | False |
|---|---:|---:|
| Camera, before the lift | 1,046 | 698 |
| Encoder, before the lift | 1,186 | 829 |
| Both, before the lift | 1,043 | 696 |
| Camera, across the lift | 775 | 3 |
| Encoder, across the lift | 1,146 | 338 |
| Both, across the lift | 768 | 3 |

Looking again after a lift is what helps. The jaw encoder adds almost nothing to the main result. It matters when it honestly reports a closed hand: there the camera alone made 61 false approvals of 120 before the lift, and both together made none.

## Where it fails

**Soft bonds.** The block moves only when the lift is taller than the bond's stretch. In the development sweep the 30 mm lift was fooled at about 28 mm of stretch and beyond, and the 52 mm lift at about 56 mm. The original grid stopped at 24 mm, so its zero false approvals never tested this. The three states that fooled the original here are 536, 1206 and 1305.

The main test stopped at 44 mm, which is **inside** the new limit. We kept that range knowing the limit from development. So zero false approvals shows the test works within its range. It does not show the range is realistic.

We then ran 300 softer bonds, 100 per band ([stress/](../stress/summary.json)). This came after the main test and changed nothing.

| Bond stretch | New: false approvals | Rival | Original |
|---|---:|---:|---:|
| 44 to 50 mm | 0 | 9 | 15 |
| 50 to 56 mm | 16 | 16 | 21 |
| 56 to 99 mm | 13 | 8 | 10 |
| All 300 | 29 | 33 | 46 |

**A frozen side camera.** In 120 states the new test approved nothing and sent all 120 to review. The original made 33 false approvals. The rival verified 81 with none. The new test is safe here but useless.

**No injected fault.** In 120 wide-pose states the rival verified 117 and the new test 115. Natural placement failed in 0 of 480 uninjected states (95% upper bound 0.77%).

## The eight cases the original lost

In the original 240 trials, blind retreat verified eight releases that the lift test did not. We changed one thing at a time.

- **53, 79, 81, 91.** The release height puts the block's edge right at a 3 to 4 px cut-off. A slightly lower release passes. Turning noise on or off changes nothing.
- **218, 220, 222, 224.** The bond breaks at 6.0 mm of stretch. The 30 mm lift peaks near 5.8 mm. The blind retreat just passes 6.0 mm. Set the breaking point to 5 mm and both win. Set it to 7 mm and neither does. Noise is not the cause.

The new test verifies all eight, but it was designed after we studied them. They are not independent evidence.

## Reproduction

- The original 240 trials, rerun from source, gave a byte-identical ledger.
- The new test bench matches the original code on all 240 states, 15,248 fields with no difference.
- The first test was rerun in full from its frozen plan. All 1,560 states matched the saved ledger exactly.
- The second test was rerun the same way. All 1,530 states matched.

Versions: Python 3.12.13, MuJoCo 3.3.7, NumPy 2.3.5, Pillow 13.0.0.

## Departures from the plan

1. The frozen analysis script crashed: one interval formula overflowed at this sample size. [analyze_logspace.py](../study/analyze_logspace.py) computes the same formula with logarithms. It matches the old one within 1e-10 where both work. The frozen file is unchanged.
2. The stress set was added afterwards and is descriptive only.

## Limits

- Bonds are simulated weld constraints, not glue, tape or suction. We have not measured what real bonds do.
- Fault rates were chosen to stress the test. Do not read the table as field performance.
- One arm model, box-shaped blocks in three sizes, three layouts, one simulator.
- Camera noise is synthetic.
