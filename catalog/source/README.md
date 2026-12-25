# Proof of Done

Can an open gripper and two cameras agree on the wrong answer? In a simulated SO-101 sorting task, the arm tests its own success by moving and looking again.

## Try it in 30 seconds

1. Open **[index.html](index.html)** in a modern browser. The file works offline. No installation, sign-in or API key is needed.
2. Look at the blue blocks, then press **Test both lifts**. The left one stays put. The right one rises 20 camera pixels.
3. Press **Compare with blind retreat**. Both arms start in the same state. Watch what happens to the block when the robot backs away.
4. Press **See where blind retreat wins**. A weaker bond breaks during the longer retreat. Both successes and failures are in the results table and CSV.

The [48-second video](ProofOfDone_Judge.mp4) is an alternative introduction. The interactive page replays recorded simulation states. It has no live connection or hardware controls.

## What changed on a second layout?

Station B translates both trays and the calibrated cameras by −16 mm along X and +20 mm along Y, relative to the arm. A 28 g rectangular block replaces the original 23 g cube. The contact friction changes. The geometry of the cameras relative to the trays stays fixed. This is a transfer within one SO-101 setup. We did not test generalization across robot types or arbitrary viewpoints.

| Policy, 240 matched states | Verified releases | False approvals | Blocks with tray support | Mean simulated time after first reading |
|---|---:|---:|---:|---:|
| Initial camera and jaw check | 48 | 186 | 144 | 0.00 s |
| Reopen and retreat blindly | 164 | 0 | 164 | 3.90 s |
| Test the release and stop high | 155 | 0 | 155 | 2.05 s |
| Test the release and lower on uncertainty | 155 | 0 | 187 | 2.44 s |

**What lowering buys.** In all 240 trials the two lift policies received the same observations and returned the same verdict. Lowering left 32 additional blocks supported. All 32 remained attached and went to review. The final controller sent 85 of 240 trials to review. Blind retreat verified nine more releases. Five of those began with an uncertain height reading. Four had bonds that broke on retreat. Trial 222 shows the second mechanism. Extra travel changes the result, so the time difference should not be attributed to smarter perception.

**How the verdict works.** For an initially approved placement over the target tray, reopen once, move up 30 mm over 0.65 s and wait 0.55 s. Require a fresh reading, a measured 25–35 mm of travel, a stable upper edge within 4 pixels and a passing camera and jaw check. If the block follows, lower back and request review. If the initial evidence is inconclusive, withhold approval. See [approach.py](approach.py) and [separation.py](separation.py).

**How we score it.** After the final decision, a separate 100 ms physics copy checks floor load, tray centering, finger pressure, linear speed and spin. A verified release must also have no active synthetic bond. Support means positive floor load above 0.001 N throughout this window. An unsupported block and a supported but still attached block can both fail release. The action code receives sensor readings. The fixture uses scenario labels to inject faults, and the privileged checks score the outcomes.

Station B contains 48 genuine releases, 48 clamped jaws reporting open and 144 synthetic attachments. Half of the attachment injections clear on reopening by design. The rest can persist or break at a specified extension. The selector uses no bond state. Trials include both colors and trays and a subset with noisy readings. The replay shows the simulated geometry before added camera noise. The results are specific to this synthetic mix. A zero observed error count does not establish hardware safety.

## Use an exported Cyberwave SO-101

A compatible arm-only Cyberwave export can replace the reference arm for the judge examples. Execution remains local. The exported arm supplies the kinematics and actuators. Trays, camera views, scripted faults and the block come from this package. The code has passed a synthetic ZIP integration test. A real hosted run is still unverified.

From this directory with Python 3.12 and a C++17 compiler installed, use the following commands.

    python -m pip install -r requirements.txt
    python judge.py --case 182

To run trials 5, 182 and 222 using your own trusted arm export, use the following command.

    python judge.py --scene scene.zip

The runner detects a single SO-101 namespace, checks kinematics and joint limits, and opens a new report with images and evidence. Add `--no-open` to skip opening it. It reports the input hash. It never substitutes the reference model if the archive fails checks. Only use an export you trust. The expected input is a flat arm-only `mujoco_scene.xml` at the ZIP root with a fixed-base arm at the origin, 32-hex-digit UUID joint prefixes followed by two underscores, six position actuators and 5 ms steps. Different exports may require a new calibration or adapter. No keys belong in the ZIP.

## Optional Cyberwave Playground preview

Open a dedicated simulation-only environment with a single unpaired SO-101. This path previews recorded arm positions only. No task objects or physics results are transferred to the hosted service. Do not use a connected physical device. No server-side simulation needs to be launched by these scripts.

Check a clip offline with **python preview.py review**. Choose `released`, `review`, `blind`, `limit` or `breakaway`. Preview uses the archived Cyberwave Python SDK interface, with frame compatibility recorded for version 0.7.6. The routing guard, simulated sender and return to the previous reported joint pose were tested with a mock client. They have not been verified in a signed-in account.

The project owner can optionally configure the Cyberwave SDK locally with CYBERWAVE_API_KEY, CYBERWAVE_ENVIRONMENT_ID and CYBERWAVE_TWIN_ID in the process environment. Keep those values out of the repo and out of any judge-facing page. Only the explicit Playground flag on this preview requests a connection and joint updates.

    python -m pip install cyberwave==0.7.6
    python preview.py review --playground

The exact target, joint names and simulation routing are checked before playback. If the session disconnects or routing changes, playback can halt before restore. A joint pose cannot establish a release. Keep the offline judge demo as the entry point.

## Reproduce and inspect

* [Trial-level CSV](station_b/results.csv) has 960 rows. [Full ledger](station_b/ledger.jsonl) includes actions and measurements. [Plan](station_b/plan.json) contains generated inputs and file hashes from before execution.
* Run **python transfer.py new_run** from this directory to repeat the benchmark. It creates a fresh directory. Use **python -m unittest discover** for verification and **node check_page.cjs** for the replay logic.
* To rebuild the interactive page, run **python judge_frames.py** then **python build_judge.py**. To rebuild the video, run **python lift_sound.py** then **node judge_video.cjs ProofOfDone_Judge.mp4** with sharp and FFmpeg installed. The render tools write temporary files in the parent directory.
* [Earlier tests](START_LIFT.md) explain the 15 mm failure, the 30 mm revision and the 256-case first-layout holdout. Those counts are separate. The two studies use different mixtures and should not be pooled.
* The project includes its original SO-101 [model license](model/LICENSE) and [SDK frame license](SDK-LICENSE). The HTML and video are self-contained. Do not publish keys, private model exports, workspace IDs or local reports.

Ethan Sam · Cyberwave Builders · Cohort 3 · Simulation Track
