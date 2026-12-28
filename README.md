# Prove the Drop

**Both jaws report open. Both camera checks say done. One part is still in the gripper.**

An SO-101 lifts 52 mm while the tray is still underneath. If the part comes along, the arm lowers it and flags the job for review. That keeps a bad placement from turning into a missing part at the next station.

![A released part stays on the tray while a held part rises with the arm. Motion reconstructed from Cyberwave simulation records.](demo/lift.gif)

**[Watch the 83-second film](demo/ProveTheDrop.mp4)** · **[Download the interactive challenge](https://github.com/lymnal/prove-the-drop/raw/refs/heads/main/index.html)** · **[Check the evidence](docs/EVIDENCE.md)**

## Try it in one minute

1. Open `index.html` from the downloaded project in a browser. It works offline and uses the original Cyberwave camera images.
2. Guess which part is stuck. Lift both grippers, switch camera views, then choose **Recovery**.
3. Freeze the side view in the pixel check. See why an unmoving image alone cannot prove release.

If the download link displays code, save it as `index.html` or use the repository ZIP. Open the page from the unzipped repository to include the movie and local comparisons.

For the older animated local comparisons, including a case where retreat wins, open [the local replay](demo/ProveTheDrop.html). It starts with the earlier 30 mm test.

## What ran on Cyberwave

The Python SDK sent joint targets to a simulated SO-101. Two cameras and the joint readings informed the check. The block position from the simulator was kept separate for scoring.

| Six planned episodes | Before lift | After lift | Block rise |
|---|---|---|---:|
| Released · 1, 4, 6 | All approved | Three approved | 0 mm |
| Held · 2, 3, 5 | All approved incorrectly | Three lowered for review | 49.8–50.4 mm |

We scripted the held fault by withholding the open command and reporting an open jaw. All six runs share a starting pose and scene. They establish a working demonstration in [Cyberwave simulation](hosted/README.md). They cannot establish a general success rate. The original failed trial and [SDK lessons](docs/CYBERWAVE_NOTES.md) are included.

## What changed in local simulation

| Question | Result |
|---|---|
| Why lift over the tray? | In 1,200 paired states, the first check made 696 false approvals. Lifting and retreating made zero. Lifting kept 103 more parts supported and saved 1.56 simulated seconds versus retreat. |
| Is a simpler check enough? | In 1,080 other states a one-look lift verified 751 releases versus 731 for our original method. In 90 separate frozen-camera cases, one look falsely approved five. |
| Can we keep the speed and check for motion? | In a new 180-case main set, reusing the first frame matched one look at 123 verified and zero false approvals. Mean time fell from 2.31 s for the original method to 1.97 s. |
| Where does that fail? | The new local check referred all 54 frozen-camera cases and wrongly approved four of 72 flexible attachments. It can also add manual reviews. |

[First two benchmarks](docs/BENCHMARK.md) · [New 306-case study and its limits](challenge/README.md)

## Verify the entry

```sh
python3 verify_release.py       # Offline hashes, 6 measured outcomes and 306 local results
./judge.sh --no-open            # Verify the six recordings and six frozen replays
```

The offline audit uses only Python 3.10 or later. It checks the recorded outcomes against measured heights. The separate camera replay uses Python 3.12 or uv, NumPy, Pillow and a pinned public robot description. The first setup needs internet. It needs no Cyberwave account, compiler, simulator, credits or hardware. Omit `--no-open` to launch the challenge.

For the full local tests install Python 3.12 or uv and a C++17 compiler. Chrome and Node enable the older page tests.

```sh
./setup.sh
./check.sh
./challenge/reproduce.sh       # Rerun all 306 new cases and compare every recorded row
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
