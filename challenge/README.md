# Can a quicker check catch a frozen camera?

**The experiment.** Use the image the robot already has before it opens its fingers. After a 52 mm lift, require a current reading, a measured lift of 47–57 mm, and visible change in the side image. Refer doubtful cases to a person. The [rule](guard.py) receives camera and encoder evidence only. It reuses the original study’s image-change threshold. It does not see labels, simulator contacts or the scoring position.

**Three separate checks** answer three different questions.

## 1. Does the new rule help locally?

We kept the second study's simulator and changed the seed to 28122026. The [plan](plan.json) fixes all 306 states, the methods, hashes and selection criteria. It was saved locally before a successful simulation. The first launch produced no results because the native renderer had not been compiled. We built the renderer and reran the entire unchanged plan. Every case ran. No refusals, exclusions or errors occurred on the completed run. A second complete run gave a byte-identical [ledger](results.jsonl).

| Local cases | Rule | Verified | False approvals | Review | Definite rejection | Supported | Mean seconds |
|---|---|---:|---:|---:|---:|---:|---:|
| Main · 180 | Original lift | 121 | 0 | 59 | 0 | 143 | 2.309 |
| | One look | 123 | 0 | 0 | 57 | 143 | 1.964 |
| | **One look with motion check** | **123** | **0** | **57** | **0** | **143** | **1.968** |
| Softer attachments · 72 | Original lift | 60 | 6 | 6 | 0 | 72 | 2.067 |
| | One look | 62 | 4 | 3 | 3 | 72 | 1.657 |
| | One look with motion check | 62 | 4 | 6 | 0 | 71 | 1.623 |
| Frozen side feed · 54 | Original lift | 0 | 0 | 54 | 0 | 42 | 3.282 |
| | One look | 33 | 4 | 2 | 15 | 39 | 1.965 |
| | One look with motion check | 0 | 0 | 54 | 0 | 42 | 2.793 |

Main cases per layout and size include six ordinary releases, four failed openings and ten simulated bonds. Each of the nine combinations also has eight soft bonds and six frozen-camera cases. [Every combination](summary.json) is available in the interactive table. These are matched local trials with scripted failures. This follow-up tests the same simulator assumptions with new random draws. It does not measure a factory failure rate.

**Decision.** The new rule satisfied the four prespecified conditions against one look. It reduced false approvals on frozen feeds, had none on the main sample, stayed within five percentage points on verified releases and added less than 250 ms to the mean main check. It saved 0.3406 simulated seconds per main case versus the original lift. The 4.4 ms difference versus one look is the measured mean on these states, not processing latency. Neither small difference in verified releases establishes a general advantage.

**What the averages hide.** On the main sample the new rule referred 57 cases to a person. The one-look method recorded 57 definite rejections. On frozen feeds it gave up 33 correct approvals to avoid four wrong ones. Stretch still fooled it in four of 72 cases. At a station with expensive reviews, a fresh camera or another sensor is preferable to accepting those referrals indefinitely.

## 2. Can the check use Cyberwave recordings?

The [original verifier](../hosted/verify.py) recomputes the six actual decisions. The [recording audit](recordings.py) checks the hosted plan, its 14 inputs, the initial judgments, lift, recovery and file hashes. It then holds both views fixed after lifting, leaving receipt times and joints intact. The original rule refers all six offline replays.

The [shadow comparison](shadow.py) feeds the measured pre-lift and first post-lift looks into a separate decision function using the original hosted time limits. It never sends a command. Eight conditions on the same six recordings give these results.

| Offline input | Approved runs |
|---|---|
| Original | 1, 4, 6 |
| Freeze both cameras or only the side view | None |
| Freeze the desk view only | 1, 4, 6 |
| Delay the post-lift images by six seconds, omit them, or remove measured travel | None |
| Force the local 1.8 s observation window | None |

Here the gap between looks was 6.57–6.96 seconds by receipt time. The hosted code allows 45 seconds between looks and five seconds for a reading. Frame capture times are unavailable. The desk-only freeze is a blind spot in this motion check. A changing side image alone cannot establish the freshness of both feeds. This offline check cannot show how a different controller would have moved the arm.

## 3. Can a judge see the decision without installing anything?

Open [index.html](../index.html). The independent pixel check tracks the bottom of the white fingertips and the upper edge of the blue block in a fixed crop of each original side image. It uses neither saved labels nor simulator positions. We set its thresholds after seeing these images. It illustrates the measurement on a known scene.

The 36 checks combine six source pairs and six input conditions. Original frames and frames with deterministic ±12-level noise approve runs 1, 4 and 6. Frozen, noisy frozen, missing and six-second delayed inputs refer all six. This separate browser measurement uses raw 640 × 426 images. The hosted code uses calibrated 720 × 480 images, so pixel counts differ.

## Reproduce

From the repository root, use Python 3.12 for the physics, recorded replay and pixel tests. The summary check uses only the standard library.

```sh
python3 challenge/report.py
./judge.sh --no-open
./setup.sh
.venv/bin/python challenge/shadow.py
.venv/bin/python challenge/build.py --check
PYTHON=.venv/bin/python node challenge/test_pixels.mjs
.venv/bin/python challenge/build.py --portable
.venv/bin/python challenge/test_page.py
./challenge/reproduce.sh
```

The final script compiles the renderer before starting workers. It stores a new ledger in the ignored logs directory and checks it against the recorded follow-up. The two historical studies stay unchanged.
