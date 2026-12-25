# Prove the Drop

**A robot can say "done" while the block is still in its hand.** Prove the Drop makes it check: lift 52 mm, look again, and ask a person if the block came along.

![Two runs in Cyberwave's simulator. Both report an open jaw. The arm lifts, and one block comes up with it.](demo/lift.gif)

**On Cyberwave: six scored runs, six right answers.** Before the lift, the camera check said "done" all six times. Three of those were wrong.

## See it in 5 minutes

| Time | Do this | You will see |
|---|---|---|
| 1 min | Watch [the video](demo/ProveTheDrop.mp4) | The whole idea, on Cyberwave |
| 1 min | Download [the demo page](demo/ProveTheDrop.html) and open it | Guess which block is free, then test both |
| 3 min | Run `./judge.sh` | All six Cyberwave verdicts worked out again from the recordings. No account needed |

`judge.sh` needs Python 3.12 (or `uv`), a C++17 compiler and internet the first time.

## Why it matters

A robot that wrongly believes it let go carries the part away and reports success, and the next step starts from a mistake. An open-jaw reading does not settle it, and one picture can miss it. Lifting over the tray does, and if the block is stuck, the tray is still underneath.

## How it uses Cyberwave

- **Scene:** Cyberwave's catalog SO-101 arm, two cameras, and our own tray and block.
- **Control:** joint targets through the Python SDK. The simulator's motors do the lifting.
- **Scoring:** the simulator's block position is saved for scoring. The check never sees it.

| Runs | Case | Before the lift | Final verdict | Block rose |
|---|---|---|---|---:|
| 1, 4, 6 | Released | done | done | 0 mm |
| 2, 3, 5 | Still held | done (wrong) | asked a person | about 50 mm |

Order, limits and pass rules were frozen before run 1. The code, recordings and pictures are in [hosted/](hosted/README.md). We also wrote down [what we learned about the platform](docs/CYBERWAVE_NOTES.md).

## The bigger test

We froze the rules, then ran 1,200 new starting states in local simulation.

| Method | Attached blocks wrongly approved | Blocks left on the tray | Added time |
|---|---:|---:|---:|
| Trust the first check | 696 | 679 | 0 s |
| Back away, then look | 0 | 840 | 3.93 s |
| **Lift 52 mm and look** | **0** | **943** | **2.37 s** |

Backing away confirms releases just as well (824 against 819, a tie). The lift leaves 103 more blocks on the tray and is 1.56 s faster. All the numbers are in the [benchmark report](docs/BENCHMARK.md).

## What it does not show

- **Simulation only.** Nothing ran on a real robot, and the faults are scripted. In the held runs we withheld the open command and gave the check a false "jaw open" reading.
- **Six hosted runs are not a success rate.** They share one scene and one starting position.
- **A simpler version beat ours.** One lift and one look verified 751 of 1,080 releases in a second test, against our 731. Lifting over the tray is the part that works.
- **Very stretchy bonds fool it.** If the bond stretches more than about 50 mm, the block stays put while still attached.
- **Our first Cyberwave trial failed.** The block slipped out. The recording is in `hosted/evidence/trial/`.

Each claim is matched to its proof in the [evidence table](docs/EVIDENCE.md).

## Check everything

```sh
./setup.sh
./check.sh
```

`check.sh` takes a minute or two. `./reproduce.sh` reruns all the local physics and compares every result with the saved ones. Expect 10 to 15 minutes on 8 cores.

| Folder | Contents |
|---|---|
| `hosted/` | The Cyberwave runs: scripts, frozen plan, recordings, pictures and the verifier |
| `demo/` | The page and the video. `Benchmark.mp4` is an older cut about the local tests |
| `study/`, `holdout/` | The check, its frozen rules, and the first test's raw results |
| `study2/`, `holdout2/` | The second test, where the simpler version won |
| `stress/` | Softer bonds, run afterwards |
| `harness/`, `catalog/` | The original 240 trials with a 30 mm lift, and their tools |
| `docs/` | [Benchmark](docs/BENCHMARK.md), [evidence](docs/EVIDENCE.md), [Cyberwave notes](docs/CYBERWAVE_NOTES.md), [video script](docs/SCRIPT.md) |

## Credits and licence

The arm is Cyberwave's public [SO-101 description](https://github.com/cyberwave-os/Catalog/blob/a7e2f178411f84b9b63f839afa9289500f1ef548/Lerobot/SO101/urdf/CybModSO101.urdf). For the local tests we added the actuators, cameras, trays and finger contact shapes.

This project's own code and documents are under the [MIT licence](LICENSE). These parts are not ours and keep their own licences:

| Part | Where | Licence |
|---|---|---|
| SO-101 robot model and meshes | `catalog/source/model/`, `harness/engine/model/` | Apache 2.0, in `LICENSE` in each folder |
| Camera frame format from Cyberwave's SDK | `catalog/source/`, `harness/engine/` | MIT, © 2025 Cyberwave S.p.a., in `SDK-LICENSE` in each folder |

Ethan Sam · Cyberwave Builders · Simulation Track
