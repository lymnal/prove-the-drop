# The hosted Cyberwave runs

On December 24, 2026 the 52 mm lift check ran in Cyberwave's own simulator, through the Cyberwave Python SDK 0.7.6. **Six scored runs, six right answers.** Simulation only, no hardware.

| Run | Case | Check before the lift | Final verdict | Block rose |
|---|---|---|---|---:|
| 1, 4, 6 | Released | done | done | 0.0 mm |
| 2, 3, 5 | Held by a scripted fault | done (wrong) | review | 49.8, 50.4 and 50.4 mm |

Recompute this from the saved files. It needs no account and trusts none of the saved verdicts:

```sh
../.venv/bin/python verify.py evidence_v2
```

## What these runs do not show

- **Scripted fault.** In the held runs the script withholds the open command and gives the check a false "jaw open" reading.
- **Not a success rate.** One scene, one starting position, one motion, six runs.
- **How the held runs were caught.** The block left its place over the tray in the pictures, so the check sent it to a person. `verify.py` measured the 55 px rise afterwards.
- **No capture times.** Cyberwave's pictures came without them, so we only know when each one arrived.

## Two trials came first

Trials set the camera calibration and are not scored.

1. **Failed** (`evidence/trial/`, scripts in `v1/`). We sent joint positions, so the simulator moved the joints straight there without the motors. The block slipped out of the jaw and the arm knocked it off the tray. We now send joint targets, and the script stops early if the motors are not driving the arm.
2. **Worked, with a slip** (`evidence_v2/trial/`, scripts in `v2/`). The block dropped about 6 mm in the jaw, then held. We do not know why, and could not reproduce it. The first lift went from 30 to 40 mm to leave room for it. Order, limits and pass rules stayed the same, and `plan.json` was frozen again before run 1.

In the six scored runs the block shifted at most 1 mm in the jaw.

## Files

| File | Job |
|---|---|
| `link.py` | The only file that talks to Cyberwave. Simulation mode only, and it refuses anything it cannot confirm |
| `runner.py` | Runs one episode and stops on any doubt |
| `check.py` | The 52 mm lift check, with time limits a network can meet |
| `verify.py` | Recomputes every result from saved files |
| `plan.json` | Frozen order, rules, limits and script hashes |
| `scene.json`, `scene/*.urdf`, `motion.json` | The scene and the joint angles. `design.py` made them |
| `setup_scene.py`, `check_export.py` | Build the scene in a Cyberwave environment and check it |
| `calibrate.py` | Reads the camera calibration from a trial, once |
| `evidence/`, `evidence_v2/` | Commands, measured joints, block positions, original pictures and verdicts |
| `rehearse.py`, `rehearsal/` | The same plan played locally with a stand-in for Cyberwave. Dates in it are artificial (year 2001) |
| `tests/` | `run_all.sh` runs them. No network, no account |
| `footage.py`, `make_video.py` | Build the entry video from the recorded runs |
| `publish.py` | Makes the public copy of this folder |

The block position comes from the simulator. The runner saves it for scoring and never gives it to the check.

In the public copy, account and item ids are replaced by plain names, so file hashes differ from the originals. `ORIGINALS.json` lists the original hashes. The scene file exported by Cyberwave is not included, so `footage.py`, `make_video.py` and the tests that need it do not run there.

Cyberwave's SDK has its own environment. From the folder above:

```sh
uv venv --python .venv/bin/python .venv-cyberwave && uv pip install --python .venv-cyberwave/bin/python cyberwave==0.7.6 numpy==2.3.5 pillow==13.0.0
```

A new run uses credits. It needs your own environment, `target.json` and token: `./run_hosted.sh trial`.
