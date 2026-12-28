# What if the jaw really opened?

The six hosted runs isolate a signal failure. The unaltered encoder alone would have separated all six. In the local tests below the encoder reports the actual angle, rounded to encoder counts, with no substituted value and no added jaw noise. A scripted bond can hold a block even when the jaw is fully open.

## Public repeat · [original commitment](https://github.com/lymnal/prove-the-drop/blob/4f2c07418bd4a1ae2ca35daf18dee4a18c29e69b/proof/PUBLIC.md) · [all 1,134 rows](public-results.jsonl)

The public branch fixed the new seed, ordered state hash, candidate, controls and thresholds before any case in this repeat ran. The earlier results were known and disclosed. The local study uses the same jaw signal and unchanged methods. None of these cases ran on Cyberwave. The final film reports the results of this repeat. The preregistered candidate is the longer wait. Its 40-release deficit missed the one-point threshold. The fast motion check trailed by only three, a useful secondary finding. It remains the control.

| Target for the longer wait | Observed | Result |
|---|---:|---|
| No false approvals in main set | 0 | Met |
| At most 1 percentage point below one look | 4000.00 pp deficit | Missed |
| At most 0.25 s above fast motion check | 0.2432 s added | Met |
| All 90 frozen cases reviewed | 90 reviews | Met |

| Cases | Method | Verified | False | Review | Reject | Physically released | Mean s |
|---|---|---:|---:|---:|---:|---:|---:|
| Main · 1008 | One look | 745 | 0 | 12 | 251 | 751 | 1.89 |
| Main · 1008 | Fast motion check | 742 | 0 | 266 | 0 | 748 | 1.89 |
| Main · 1008 | Longer wait | 705 | 0 | 303 | 0 | 748 | 2.13 |
| Frozen · 90 | One look | 52 | 2 | 1 | 35 | 52 | 2.07 |
| Frozen · 90 | Fast motion check | 0 | 0 | 90 | 0 | 52 | 2.79 |
| Frozen · 90 | Longer wait | 0 | 0 | 90 | 0 | 52 | 2.99 |
| Long bonds · 36 | One look | 26 | 4 | 1 | 5 | 26 | 1.75 |
| Long bonds · 36 | Fast motion check | 26 | 4 | 6 | 0 | 26 | 1.76 |
| Long bonds · 36 | Longer wait | 25 | 5 | 6 | 0 | 26 | 1.96 |

The frozen-camera result costs 52 physically successful releases sent to review. The one-look method made 2 false approvals there. The longer-bond results are separate, with no pass target. The full set of false-approval case IDs for each arm is listed in [summary.json](summary.json) under `public_main`, `public_frozen` and `public_stretch`. Set up the project and use `.venv/bin/python -m proof.locked reproduce` to compare each row with the public repeat.

## Check it

Run from the project root. No command below connects to a Cyberwave workspace.

```sh
python3 -m proof                        # standard library, Python 3.10+
python3 -m unittest proof.test_gate
./judge.sh --no-open                    # includes the full JPEG and packet replay
./proof/reproduce.sh                    # rerun all 3,582 local cases, compare every row
```

The last command needs the local simulation dependencies described in the [root instructions](../README.md). It runs setup if needed. All four experiments use the existing calibrated MuJoCo scene family. The first three plans were frozen privately before their respective runs. Only the fourth plan was published in advance. The follow-ups explicitly use knowledge of the earlier outcomes. No policy was retuned within a trial.

## Reuse the check

The decision module needs only Python. This example recomputes the decision for a recorded release from saved features.

```python
import json
from pathlib import Path
from proof import Evidence, verify_release

runs = json.loads(Path("proof/replay.json").read_text())
features = runs[0]["tests"]["clean"]["features"]
decision = verify_release(Evidence(**features), window_s=45)
print(decision.verdict, decision.reason)
```

For two existing Cyberwave simulation packets, use a fresh calibrated Reader and the same tray center. [replay.py](replay.py) is a complete offline example. The caller owns acquisition and any action on a review.

```python
from proof.adapters import from_packets

features, decision = from_packets(reader, before, after, center, window_s=45)
```

The Reader checks freshness, encoder agreement, target footprint and height. The gate checks the starting pose, measured travel within 5 mm of 52 mm, interval, final approval and image change in both views. It needs at least 40 of 21,600 brightness samples per view to change by more than 25. The side image is registered and the desk image is a direct thumbnail. Missing evidence triggers review. Camera vibration, lighting or an unrelated moving object can satisfy a change test. A changing image does not prove a camera is live.

The hosted interval is 45 s using receipt times. The 52 mm local interval is 1.8 s. Applying the local time limit to the hosted packets rejects every pair. The new gate ran on saved packets and in local simulation only. It did not control the original six runs. The original controller, scoring logs and scenes are unchanged.

## What the six recordings establish

| Comparison on the recorded images and angles | Approved runs |
|---|---|
| Supplied jaw reading before lift | 1–6 |
| Unaltered jaw reading before lift | 1, 4, 6 |
| Initial camera and jaw check | 1–6 |
| Desk footprint alone after lift | 1, 4, 6 |
| Side position and height alone after lift | 1, 4, 6 |
| Final reading after lift | 1, 4, 6 |
| Two-frame check with original timing | 1, 4, 6 |
| Freeze desk, side or both, remove frames, delay six seconds, remove lift, or use local timing | None in each condition |

The single-view rows test geometry on the saved clean frames. The original controller checked the desk footprint first. The three held parts failed that check before the side view was needed. The earlier [side-only movement rule](../challenge/shadow.py) still accepts the three releases if just the desk frame freezes. The new rule refers those too. All comparisons reuse six recordings. They add zero hosted runs.

## Local trials

Each policy gets a private copy of the same starting state. Within a case the later trials may reuse sensor packets for identical histories. The physical effects of opening and lifting matter. A lift can break the bond. A first look is a passive baseline with zero additional motion time. Differences against a passive baseline include that intervention.

The main samples deliberately overrepresent faults. Each follow-up uses 32 placements without injected bonds and 80 scripted attachments in each of three layouts times three block sizes. Randomized factors include position, tray offsets, color, camera gain, pixel noise, dropped visibility, encoder quantization and delay. The separate frozen set uses an attached block and repeats the same side image from the first look. The longer-bond cases extend the nominal stretch from at most 44 mm into the 44–99 mm range. These are model parameters, not measured material properties.

**Verified** means the method says done and the independent scorer confirms the part is centered, supported, clear of fingertip contact, detached and slow enough over 100 ms. **False** counts any approval outside that definition. The scorer sees physics state. The method sees only readings. **Review** includes refusals. **Reject** is a separate definite miss from the one-look baseline. Time is simulated elapsed time after the first look, averaged across every case including recovery. Each main table uses a new set of starting states.

### Pilot · [plan](plan.json) · [216 rows](cases.jsonl)

In 144 main cases, the first jaw reading falsely approved 88 and the initial combined check 84. A final look after lifting verified 105 and the two-frame probe verified 106, both with zero false approvals. Both falsely approved two of 36 longer bonds. In 36 separate frozen cases the two-frame check sent all 36 to review and the single look made one false approval. The exploratory 80 mm command was unreachable in all 216 cases. Zero approvals there is a refusal to act. [Three example pairs](frames/) include a miss, pilot 18.

### Follow-up · [protocol](protocol.json) · [1,098 rows](results.jsonl)

| 1,008 main cases | Verified | False | Review | Reject | Mean s |
|---|---:|---:|---:|---:|---:|
| First jaw reading or review | 284 | 709 | 15 | 0 | 0 |
| Initial camera and jaw check | 270 | 676 | 62 | 0 | 0 |
| Lift and look once | 723 | 1 | 22 | 262 | 1.92 |
| Lift and compare motion | 720 | 1 | 287 | 0 | 1.91 |

The motion check stayed within one percentage point on verified releases. It missed the zero-false-approval target. Both lifts approved [case 787](incident.json) while peak speed was 23.3 mm/s against a 10 mm/s limit. In 90 separate frozen cases a final look verified 50 and incorrectly approved four. Comparing frames referred all 90, including 53 physically successful releases. All valid jaw samples were unaltered. The shared reader can withhold an out-of-sync encoder reading.

### One revision · [plan](settle-plan.json) · [1,134 rows](settle.jsonl)

Changing the wait from 0.25 to 0.45 seconds resolved case 787 on diagnostic retest. We then held the motion, tolerances and observation window fixed and generated fresh cases.

| 1,008 fresh main cases | Verified | False | Review | Reject | Mean s |
|---|---:|---:|---:|---:|---:|
| Lift and look once | 710 | 5 | 9 | 284 | 1.93 |
| Lift and compare motion | 707 | 5 | 296 | 0 | 1.92 |
| Same check, longer wait | 687 | 0 | 321 | 0 | 2.15 |

The longer wait met the targets for false approvals, added time and frozen frames. It missed the target for retaining verified releases. Both verified 681 cases, 26 only passed the fast check and six only passed the slower one. A retry can run past the unchanged 1.8 s window. The slower check adds 0.229 s on average. The two-frame checks referred all 90 new frozen cases. A final look alone falsely approved seven and verified 51. On 36 longer bonds false approvals were four for each fast method and six with the extra wait. This trade-off depends on the fault mix.

In the interactive comparison one verified release earns one point. At four points per false approval the two timing settings tie on the fresh main set. Review labor, elapsed time and deployment prevalence could change the choice. The score is an illustration with no claim of savings or production reliability.

[Computed tables and paired counts](summary.json) · [Scorer](../catalog/source/score_release.py) · [Detector](../study/evidence.py) · [Simulation bridge](adapters.py)
