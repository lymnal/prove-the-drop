# Prove the Drop

**Did the robot actually let go?** Two robot hands read open. Both camera checks approve. One block is still attached.

**[Watch the 70-second video](demo/ProveTheDrop.mp4)**. It opens with the test running in Cyberwave's own simulator.

Open [demo/ProveTheDrop.html](demo/ProveTheDrop.html) in a browser. It works offline. Pick the block you think is free, then press **Test both lifts**. The free block's edge stays at 231 px. The attached one rises from 231 to 212 px as the hand goes up 30 mm.

The software behind it is called **Proof of Done**. It reopens the hand over the tray, lifts a few centimetres and looks again with cameras that do not move. If the block follows, it puts the block back and asks a person to check.

## On Cyberwave

We ran the 52 mm lift check in Cyberwave's hosted simulator through its Python SDK. Order, limits and pass rules were frozen before the first scored run.

| Runs | Case | Check before the lift | Final verdict | Block rose |
|---|---|---|---|---:|
| 1, 4, 6 | Released | done | done | 0 mm |
| 2, 3, 5 | Still held | done (wrong) | asked a person | about 50 mm |

**Six runs, six right answers.** The held runs are a scripted fault: we withheld the open command and gave the check a false "jaw open" reading. All six share one scene and one starting position, so this is not a success rate.

Two unscored trials came first. The first failed, and in the second the block slipped 6 mm in the jaw but held. Both are on file. The code, recordings and pictures are in [hosted/](hosted/README.md), and `verify.py` recomputes every verdict from them.

## What we measured locally

**First test.** We froze the rules, then ran 1,200 new simulated starting states across two tray and camera layouts.

| Method | Verified releases | False approvals | Block on tray | Sent to review | Mean added time |
|---|---:|---:|---:|---:|---:|
| Trust the first check | 347 | 696 | 679 | 157 | 0.00 s |
| Blind retreat | 785 | 0 | 840 | 154 | 3.90 s |
| Blind retreat + one repeat look | **824** | 0 | 840 | 118 | 3.93 s |
| Original 30 mm lift test | 674 | 3 | 864 | 523 | 2.09 s |
| **New 52 mm lift test** | 819 | 0 | **943** | 381 | 2.37 s |

- The new test verified 145 more releases than our original one.
- It does **not** verify more releases than the blind retreat with a repeat look. 819 against 824 is a tie.
- It left 103 more blocks on the tray than that rival, and took 1.56 s less on average.

**Second test: a simpler method beat ours.** We added a rival we had missed. It opens the hand, lifts 52 mm, looks once, and lowers the hand if the block came along. It takes no picture before the lift. We froze the rules again and ran 1,080 new states with three layouts and three block sizes.

| Method | Verified releases | False approvals | Block on tray | Mean added time |
|---|---:|---:|---:|---:|
| **Simpler test: lift 52 mm, one look** | **751** | 0 | **852** | **1.95 s** |
| New 52 mm lift test | 731 | 0 | 847 | 2.28 s |
| Blind retreat + one repeat look | 709 | 0 | 761 | 3.93 s |
| Original 30 mm lift test | 611 | 1 | 776 | 1.97 s |

Lifting over the tray is what helps. The picture before the lift did not earn its cost: ours needs three good camera looks, and the simpler test needs one. Ours is safer in one case we tried, a side camera that is already stuck.

## Where it fails

A soft, stretchy bond can stretch further than the arm lifts. The block then stays put while still attached. Our original 30 mm lift misses bonds that stretch about 28 mm or more. The 52 mm lift misses them from about 50 mm. In 300 extra states with softer bonds, run after the main test, the new lift wrongly approved 29 and the blind retreat with a repeat look 33. In the second test's 360 softer bonds, the new lift wrongly approved 44 and the simpler test 22.

The two tests above are local MuJoCo simulation with scripted faults. Nothing here ran on hardware. These numbers are not real-world failure rates.

## Run it yourself

You need Python 3.12 (or `uv`) and a C++17 compiler. Node 22 and Chrome are optional, for the browser checks. The first line installs pinned packages and downloads one pinned public robot file.

```sh
./setup.sh
./check.sh
```

`./check.sh` runs every fast check in about a minute. `./reproduce.sh` reruns all the physics, 240 original states, 1,560 from the first test and 1,530 from the second, and compares every result with the saved ledgers. Expect 10 to 15 minutes on 8 cores.

## What is here

| Folder | Contents |
|---|---|
| `hosted/` | The Cyberwave runs: scripts, frozen plan, recordings, original pictures and the verifier |
| `demo/` | The page and the video. `Benchmark.mp4` is an older 101-second cut about the local tests |
| `study/` | The policies, sensor code, frozen rules and tests |
| `holdout/` | The frozen plan, all 1,560 raw results and the analysis |
| `study2/`, `holdout2/` | The second test: the simpler rival, new layout and blocks, frozen plan and all 1,530 raw results |
| `stress/` | The softer bonds, run afterwards |
| `harness/` | Command-line and read-only agent tools for the original 240 trials |
| `catalog/` | The original experiment and its simulator. **Its page and 48-second video are the older cut.** They cover only the original 240 trials and the 30 mm lift |
| `docs/` | [Benchmark report](docs/BENCHMARK.md), [evidence table](docs/EVIDENCE.md), [video script](docs/SCRIPT.md) |

## Credits

The arm is Cyberwave's public [SO-101 description](https://github.com/cyberwave-os/Catalog/blob/a7e2f178411f84b9b63f839afa9289500f1ef548/Lerobot/SO101/urdf/CybModSO101.urdf). Its actuators, cameras, trays and finger contact shapes here are local additions.

## Licence

This project's own code and documents are under the [MIT licence](LICENSE). These parts are not ours and keep their own licences:

| Part | Where | Licence |
|---|---|---|
| SO-101 robot model and meshes | `catalog/source/model/`, `harness/engine/model/` | Apache 2.0, in `LICENSE` in each folder |
| Camera frame format from Cyberwave's SDK | `catalog/source/`, `harness/engine/` | MIT, © 2025 Cyberwave S.p.a., in `SDK-LICENSE` in each folder |

Ethan Sam · Cyberwave Builders · Simulation Track
