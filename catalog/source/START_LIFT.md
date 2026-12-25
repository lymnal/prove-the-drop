# Proof of Done

**Which robot let go?** Two cameras and the jaw encoder can agree even when the block will follow the gripper. In this SO-101 simulation, a short vertical motion turns release into an observable test. A flexible attachment can fool even that test.

Watch the one-minute film first. The first split screen uses trials 201 and 101 from the release challenge. The second compares 101 and 102. The third replays the very same starting state from holdout trial 130 under two policies. All views are crops of the simulated scene rendered from motion trajectories at slowed or varying playback speed. The marks refer to calibrated sensor pixels, before magnification. The sound is synthesized.

## Run it locally

Use this directory as the working directory. The tests used Python 3.12, MuJoCo 3.3.7, NumPy 2.3.5 and a C++17 compiler. The headless renderer compiles locally. No Cyberwave credentials, cloud calls or robot are needed. Use a clean writable extraction.

    python -m pip install -r requirements.txt
    python replay.py --case 130
    python replay.py --all
    python audit_lift.py
    python -m unittest discover

The single case should give a first approval, an edge moving from row 231 to 211, then review after 3.3 simulated seconds. The block is supported and still attached. Case 129 shows a successful release. The replay checks the recorded observations, action time, verdict and physical outcome. Differences in native solvers between platforms can cause strict replay assertions to flag a mismatch. The arithmetic audit needs only Python.

## The result to defend

On **256 new paired simulations**, the revised check and blind reopen with retreat approved exactly the same 176 cases. Both had zero approvals with a bond still active. The revised policy lowered the other 80 blocks for review. All 80 remained attached, including 48 that were again supported by the tray. Blind retreat left all 80 failing the final physics check. The revised behavior changes how the robot leaves a failed attempt. It did not increase the number of confirmed releases.

| Method | Approved | Failed physics among approvals | Still attached among approvals | Mean simulated seconds |
|---|---:|---:|---:|---:|
| Original combined check | 256 | 64 | 192 | 0.000 |
| Wait and recheck | 256 | 64 | 192 | 0.750 |
| Lift first, 15 mm | 192 | 16 | 32 | 1.825 |
| Reopen first, 15 mm | 192 | 8 | 16 | 1.650 |
| Blind reopen and retreat | 176 | 0 | 0 | 3.900 |
| Reopen first, 30 mm, return on uncertainty | 176 | 0 | 0 | 2.475 |

The two error columns overlap. The privileged physics scorer checks centering, floor load, finger contact, speed and spin on a separate 100 ms simulation copy. A soft tether can coexist with a resting block. The second check reads the actual simulated bond flag separately. Neither signal drives the policy. The experiment harness implements injected actuator behavior and reads truth for scoring. Arm travel comes from forward kinematics on joint readings. A return over the same tray is only tested on this fixture.

The holdout used 192 attachment cases with six time constants and optional detachment at 6 mm of simulated constraint error, plus 64 parked true releases. The 32 controls labelled jaw in this follow-up use parked open fingers and an open telemetry override. They are true releases, unlike the original clamped-jaw group. The response to an open command is scripted. Half of the attachment injections clear on reopen. Some others break on extension. The probe can cause release. It verifies the end state. It cannot reconstruct whether the first release succeeded. This family resembles the earlier sweep and is not a new rig or material. These are deliberately selected stress tests, not a production error estimate.

## What changed after critique

Personal Claude Opus 5.6 reviewed aggregate outcomes and challenged the speed comparison and the use of idealized retention. It suggested a matched in-place control, a compliance sweep, a side-by-side opening and a persistent failure ending. The execution, trajectory recording and checks were local. The reviewer did not independently run the simulator.

* The first version lifts 15 mm, checks measured travel and a new registered top edge, then lowers and reopens once only if the block rose. It checks again. See lift_policy.py, lift_bench.py and fixture.py.
* In 160 new compliant cases, lift-first falsely approved 16 by the physics test. Reopening first with the same lift falsely approved 8. Both can disturb blocks that initially pass the support test. These results remain under compliance.
* The revision first reopens in place. It lifts 30 mm over 0.65 s and settles for 0.55 s. It requires fresh agreement, 25–35 mm of measured travel and an edge change of at most 4 pixels. Otherwise it returns over the tray after the lift and sends the case to review. See separation.py and approach.py. A missing or invalid pre-lift reading prevents the lift.
* In a follow-up on the original challenge, trying to lift from the already retracted home position exceeded reach. The dispatcher now checks joint-derived distance and height, rechecks from a clear pose without another lift, and preflights near-tray waypoints. All 256 holdout observations and decisions matched after adding that guard. The first 556 records of additional.py matched before and after it. The revised dispatcher had 296 approvals, 104 reviews and zero false approvals on the original 400. This is a retrospective check.
* Longer travel, settling, reopening and returning changed together. Time measures simulated motion after the first verdict. Blind retreat travels farther. In-place reopen with a short lift is faster but made errors. No general speed advantage or hardware safety follows. A stronger future test would match path lengths and separately vary lift height, dwell and return behavior.

## Original comparison

| All 400 release challenges | Final placements | False approvals | Reviews |
|---|---:|---:|---:|
| Original | 200 | 183 | 17 |
| Wait | 200 | 183 | 17 |
| Blind retreat | 300 | 0 | 0 |
| Lift first | 296 | 0 | 17 |

The 400 include 100 clamped jaws reporting open, 100 synthetic attachments with an open jaw and 200 true releases. Of these, 383 received initial approval. The remaining 17 were initially withheld. Among the 383, both blind and lift-first achieved 296 placements. Lift-first reissued open 183 times versus 383, with 383 initial lifts and 183 repeat lifts. A later in-place reopen then lift control also placed 296 in 1.65 s on average. There is no recovery-rate win on this comparison.

The other 144 cases cover six common placement patterns. Original, wait and lift-first placed 107 versus 59 blind at ten seconds. The original targeted re-pick accounts for the difference. At five seconds all four placed 59. The targeted methods each timed out on 48. The first run stopped when the 9.65 s re-pick exceeded the planned five seconds. The revised cap applies only to ordinary cases. The original 424 records match the resumed prefix. See initial, trial_run, PROTOCOL.md and deadline.json.

The 472 archived regression cases are separate. Original and lift-first both placed 437, with 428 and 427 verified respectively. Blind placed 349 with 340 verified. All three had zero false approvals there. The 30 mm revision was evaluated on release cases only.

## Reproduction and evidence

* For a new run use **python lift_bench.py repro** followed by **python summarize_lift.py repro**. Compare with fresh/results.csv. Each method gets a copy of the same state.
* Use **python compliance.py new_sweep** and **python holdout.py new_holdout** for the two stress suites. The frozen inputs and code fingerprints are in the respective plan.json files. Inspect holdout/ledger.jsonl for all observations and replay_results.json for the final bond and physics checks.
* The original paths are inputs to local_control.py, deadline.py, report_holdout.py and extra_stats.py. In a scratch extraction move additional.jsonl aside before rerunning additional.py, and move the regression directory aside before rerunning regression_lift.py. Those programs create new output exclusively. additional.jsonl supplies original, wait and blind outcomes on the holdout and revised outcomes on the original challenge. Additional controls were exploratory.
* For the film run **python film_lift.py**, **python film_control.py**, **python lift_sound.py**, then **node lift_demo.cjs movie.mp4**. Node with sharp, ffmpeg and a writable parent directory are required. The render scripts check the selected trajectories against saved decisions and readings. Earlier project materials are included for provenance. See README.md for the current Station B tests.

This is a local simulation prototype on one calibrated SO-101 scene. No hosted Cyberwave twin run, hardware validation, field reliability result or competition ranking is claimed.
