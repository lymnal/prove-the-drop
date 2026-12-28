# Evidence table

Every row is local simulation unless it says otherwise. `./check.sh` recomputes the rows marked ●. `./reproduce.sh` reruns the physics behind the rows marked ◆.

| Claim | Where to check it | Status |
|---|---|---|
| Two starts look alike: both jaws read 0.55 rad and both cameras approve (trials 5 and 182) | `catalog/source/catalog_run/ledger.jsonl`, `python3 harness/pod.py trial 182` | ● ◆ |
| After a 30 mm lift, A stays at 231 px and B goes from 231 to 212 px | Same ledger. The page's live readouts are in `demo/clips.json` | ● ◆ |
| B goes back on the tray, still attached, and is sent to review | Same ledger, trial 182, `return` | ● ◆ |
| Blind retreat carries block 182 away | Same ledger, trial 182, `blind` | ● ◆ |
| Blind retreat wins trial 222. The bond breaks at 6 mm and the 30 mm lift stops 0.2 mm short | Same ledger, `dev/losses.txt`, `python study/losses.py` | ● ledger |
| Original totals: 164 against 156 verified, 188 against 164 supported | `audit/frozen_audit.json` | ● ◆ |
| The original 240 trials reproduce byte for byte | `audit/rerun_comparison.json` | ◆ |
| Rules were frozen before the 1,200-state test | `holdout/plan.json`, `holdout/plan.sha256` | ● hashes. The time comes from this computer's clock, with no outside timestamp |
| New test 819 verified and 0 false, rival 824 and 0, original 674 and 3 | `holdout/ledger.jsonl`, `holdout/analysis.json` | ● ◆ |
| 103 more blocks supported and 1.56 s less than the rival | `holdout/analysis.json` | ● ◆ |
| A simpler partial retreat beats the new test: 751 against 731 verified of 1,080, 0 false for both, 0.33 s faster | `holdout2/ledger.jsonl`, `holdout2/analysis.json`, plan in `holdout2/plan.json` | ● ◆ |
| The new test beats the original in three layouts and with three block sizes | `holdout2/analysis.json`, `gain_vs_original` | ● ◆ |
| Policies cannot reach simulator truth | `study/tests/test_boundary.py`. 42 replays run where MuJoCo cannot load. The simpler rival has the same check in `study2/tests/test_rival.py` | ● |
| The new bench matches the original code | `study/tests/equivalence_run.py` | ● |
| 30 mm lifts miss soft bonds, 52 mm lifts miss softer ones | `dev/sweep.json`, trial 536 in clip 4 | ◆ trial 536 |
| Beyond the tested range the new test approves 29 of 300 wrongly | `stress/summary.json`, `python study/stress.py` | Saved result |
| The page shows recorded data and its downloads match the ledgers | `demo/browser_test.mjs` | ● |
| The arm is Cyberwave's public SO-101 file at commit a7e2f178 | `catalog/source/catalog_sources.json`, `fetch_catalog.py` | Checked by hash |
| It runs in Cyberwave's hosted simulator: 6 of 6 scored runs, 3 released and 3 held by a scripted fault | `hosted/evidence_v2/`, `python verify.py evidence_v2` in `hosted/` | ● Hosted simulation |
| Before the lift, the camera check said "done" in all six hosted runs | `hosted/evidence_v2/run_*/log.jsonl` | Hosted simulation |
| The held block rose about 50 mm and the released one 0 mm, by the simulator's own block position | `hosted/RESULTS.txt`, `block.jsonl` in each run | ● Hosted simulation |
| Order, limits and pass rules were frozen before the first scored hosted run | `hosted/plan.json`. Each `run.json` holds its hash | Hash. The time comes from this computer's clock |
| The first hosted trial failed, and the block slipped 6 mm in the second | `hosted/evidence/trial/`, `hosted/evidence_v2/trial/` | Hosted simulation |
| Six hosted runs show a success rate | None | **Not claimed.** One scene, one starting position |
| It works on a real robot | None | **Not claimed** |
| Scripted bonds behave like real sticking | None | **Not claimed** |

## Additional checks, December 28

| Claim | Reproduce from the repository root | Scope |
|---|---|---|
| All six initial camera approvals, three releases, three held cases and six frozen replays | `./judge.sh --no-open` | Six hosted episodes plus offline perturbations |
| Eight timing and camera conditions applied to six recordings | `.venv/bin/python challenge/shadow.py` | Offline, no new motion |
| Thirty-six fixed-view pixel tests | `PYTHON=.venv/bin/python node challenge/test_pixels.mjs` | Offline visual cross-check |
| New motion check, 306 cases and four decision criteria | `python3 challenge/report.py` to check totals or `./challenge/reproduce.sh` to replay the physics | Local only |
| The six camera sequences and local tables in the new page match their sources | `.venv/bin/python challenge/build.py --check` | Embedded evidence |

See [methods and limitations](../challenge/README.md). One look can make confident negative decisions. Our new motion check asks for review in those cases, which can add work for an operator.
