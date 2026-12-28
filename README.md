# Prove the Drop

**Both jaws report open. Both camera checks say done. One part is still in the gripper.**

An SO-101 lifts 52 mm while the tray is still underneath. If the part comes along, the arm lowers it and flags the job for review. The packaging station gets a chance to catch a missing part before the arm leaves.

![A released part stays on the tray while a held part rises with the arm. Motion reconstructed from Cyberwave simulation records.](demo/lift.gif)

**[Play the challenge](https://lymnal.github.io/prove-the-drop/)** · **[Watch the film](https://lymnal.github.io/prove-the-drop/demo/ProveTheDrop.mp4)** · **[Audit the results](proof/README.md)**

*For an offline or review copy, open the included [index.html](index.html) and [59.5 second film](demo/ProveTheDrop.mp4). Web links point to the published version.*

## Try it in one minute

1. Open `index.html` from the downloaded project in a browser. It works offline and uses the original Cyberwave camera images.
2. Guess which part is stuck. Lift both grippers, switch camera views, then choose **Recovery**.
3. Freeze the side view in the pixel check. See why an unmoving image alone cannot prove release.
4. Try **Fool the checker** in the local experiment. Both jaws really open. A flexible attachment can still defeat the test.

For the older animated local comparisons, including a case where retreat wins, open [the local replay](demo/ProveTheDrop.html). It starts with the earlier 30 mm test.

## What ran on Cyberwave

The Python SDK sent joint targets to a simulated SO-101. Two cameras and the joint readings informed the check. The block position from the simulator was kept separate for scoring.

| Six planned episodes | Before lift | After lift | Block rise |
|---|---|---|---:|
| Released · 1, 4, 6 | All approved | Three approved | 0 mm |
| Held · 2, 3, 5 | All approved incorrectly | Three lowered for review | 49.8–50.4 mm |

We scripted the held fault by withholding the open command and reporting an open jaw. The real jaw angle alone would have caught all three scripted faults. The robot checks desk footprint first and uses the side view to confirm height. All six runs share a starting pose and scene. They establish a working demonstration in [Cyberwave simulation](hosted/README.md). They cannot establish a general success rate. The original failed trial and [SDK lessons](docs/CYBERWAVE_NOTES.md) are included.

## What happened on a public test?

We posted the [seed, methods and four targets](https://github.com/lymnal/prove-the-drop/blob/4f2c07418bd4a1ae2ca35daf18dee4a18c29e69b/proof/PUBLIC.md) before running **1,134 more local cases**. The longer wait met **3 of four** targets. All six original Cyberwave recordings remain unchanged.

| 1,008 new main cases · local MuJoCo | Verified releases | False approvals | Mean time |
|---|---:|---:|---:|
| Lift and look once | 745 | 0 | 1.89 s |
| Check motion in both cameras | 742 | 0 | 1.89 s |
| Same check with 0.20 s extra settling | 705 | 0 | 2.13 s |

The fast motion check gave up three verified releases against one look and referred all 90 frozen-camera cases, including 52 physically successful releases. One look incorrectly approved two of those 90. The longer wait also referred all 90 and falsely approved 5 of 36 longer bonds. [See every criterion and the earlier trials](proof/README.md) or run `python3 -m proof` offline. These deliberately fault-heavy simulations do not predict a factory failure rate.

## What if the hand really opens?

The [new local tests](proof/README.md) use the real simulated jaw reading, rounded to encoder counts. Scripted bonds can hold the part even when the fingers are open. None of these tests adds a hosted run.

| Local MuJoCo comparison | Outcome |
|---|---|
| First camera check versus lifting, 1,008 main cases | 676 false approvals before lifting. Both lift methods missed the same single moving block. A lift can also detach the part. |
| Freeze the side feed in 90 separate cases | One look after lifting falsely approved four. Comparing frames sent all 90 to review, including 53 physically successful releases. |
| Add 0.20 s to settle, 1,008 fresh main cases | Five false approvals fell to zero. Verified releases fell from 707 to 687. The longer check took an extra 0.23 simulated seconds on average. |
| Let the bond stretch further, 36 separate cases | The longer wait increased false approvals from four to six. |

Use `from proof import verify_release` to [test an existing pair of sensor readings](proof/README.md#reuse-the-check). The gate sends no commands. The updated check replays the six Cyberwave recordings offline. The original controller is preserved.

## Earlier local benchmarks

| Question | Result |
|---|---|
| Why lift over the tray? | In 1,200 paired states, the first check made 696 false approvals. Lifting and retreating made zero. Lifting kept 103 more parts supported and saved 1.56 simulated seconds versus retreat. |
| Is a simpler check enough? | In 1,080 other states a one-look lift verified 751 releases versus 731 for our original method. In 90 separate frozen-camera cases, one look falsely approved five. |
| Can we keep the speed and check for motion? | In a separate 180-case main set, reusing the first frame matched one look at 123 verified and zero false approvals. Mean time fell from 2.31 s for the original method to 1.97 s. |
| Where does that fail? | The earlier check referred all 54 frozen-camera cases and wrongly approved four of 72 flexible attachments. It can also add manual reviews. |

[First two benchmarks](docs/BENCHMARK.md) · [Earlier 306-case study and its limits](challenge/README.md)

## Verify the entry

```sh
python3 verify_release.py       # Offline hashes, six outcomes and the local ledgers
./judge.sh --no-open            # Recompute original camera decisions and replay faults
```

The offline audit uses only Python 3.10 or later. It combines the original published checksum list with the [release changes](proof/RELEASE.sha256). For an updated file the newer entry takes precedence. Use the script above to check the whole archive. It checks the recorded outcomes against measured heights. The separate camera replay uses Python 3.12 or uv, NumPy, Pillow and a pinned public robot description. The first setup needs internet. It needs no Cyberwave account, compiler, simulator, credits or hardware. Omit `--no-open` to launch the challenge.

For the full local tests install Python 3.12 or uv and a C++17 compiler. Chrome and Node enable the older page tests.

```sh
./setup.sh
./check.sh
./proof/reproduce.sh           # Rerun the 3,582 local cases, including the public repeat
./challenge/reproduce.sh       # Rerun the earlier 306 cases
./reproduce.sh                 # Rerun the original physics studies
```

## Credits and licence

The arm is Cyberwave's public [SO-101 description](https://github.com/cyberwave-os/Catalog/blob/a7e2f178411f84b9b63f839afa9289500f1ef548/Lerobot/SO101/urdf/CybModSO101.urdf). For the local tests we added the actuators, cameras, trays and finger contact shapes.

This project's own code and documents are under the [MIT licence](LICENSE). These parts are not ours and keep their own licences:

| Part | Where | Licence |
|---|---|---|
| SO-101 robot model and meshes | `catalog/source/model/`, `harness/engine/model/` | Apache 2.0, in `LICENSE` in each folder |
| Camera frame format from Cyberwave's SDK | `catalog/source/`, `harness/engine/` | MIT, © 2025 Cyberwave S.p.a., in `SDK-LICENSE` in each folder |

Ethan Sam · Cyberwave Builders · Simulation Track
