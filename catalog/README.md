# Proof of Done

**Could you tell whether a robot released a block if both cameras and the gripper said yes?**

Open [the interactive replay](ProofOfDone_Catalog.html). Press **Test both lifts** or use **See lift** to pause at 2.10 seconds. Watch the top edge of the blue block. One stays put and the other rises 19 camera pixels. The robot lowers the attached block back to the tray and flags it for review.

Choose **Compare** to see a blind retreat carry the stuck block away. Choose **Find the limit** for a weaker attachment that breaks during retreat. Expand **Inspect these two trials** to see the camera, jaw and independent physics readings. Download either pair as JSON or the full table as CSV. The [48-second video](ProofOfDone_Catalog.mp4) covers all three examples.

## What came from Cyberwave?

We used [Cyberwave's public SO-101 model](https://github.com/cyberwave-os/Catalog/blob/a7e2f178411f84b9b63f839afa9289500f1ef548/Lerobot/SO101/urdf/CybModSO101.urdf) at commit `a7e2f178411f84b9b63f839afa9289500f1ef548`. The six numbered joints, joint limits, link geometry, masses and inertias come from the URDF. All 13 referenced mesh files in the original project match the catalog’s Git LFS hashes. [Model manifest](source/catalog_sources.json)

We ran the physics locally in MuJoCo 3.3.7. No hosted run, signed-in workspace, paired robot or hardware result is represented here. The public file has no actuators. The [adapter](source/catalog_arm.py) aligns the base, maps the six joint names and adds simulated position control, damping, cameras, the sorting fixture and a disabled attachment constraint. The frame converter uses the packaged camera frame interface.

On trial 5 the original collision geometry caused base-to-shoulder contact after every action. Disabling that pair alone still missed placement. We also split the convex finger contacts using the reference fixture’s contact shapes. This configuration placed the block and was used for every reported trial. [Three-way contact check](source/catalog_run/smoke.txt)

All 335 sampled joint poses from the five clips fit the original limits. After rigid alignment we compared six moving link frames per sample with the original numbered joints. The largest position difference was below 0.001 mm. This checks coordinate conversion only. It does not establish physical accuracy or hosted compatibility. [Pose comparison](source/catalog_run/poses.json)

## Does moving help?

Each method starts from a copy of each of 240 simulated states. We kept every attempted trial. The initial check uses two RGB views and a jaw reading. The proposed method reopens once over the tray and checks for 25–35 mm of measured travel, a second passing check and at most 4 pixels of edge movement. When the block follows, the arm lowers it back for review. A separate 100 ms physics check scores centering, load, finger pressure and motion. A verified release also requires an affirmative verdict and no active synthetic attachment.

| Method | Verified releases | False approvals | Supported by tray | Mean extra time |
|---|---:|---:|---:|---:|
| Initial check | 48 | 185 | 144 | 0.00 s |
| Blind retreat | 164 | 0 | 164 | 3.90 s |
| Lift and stop high | 156 | 0 | 156 | 2.04 s |
| Lift and lower on doubt | 156 | 0 | 188 | 2.42 s |

Lowering restored support in 32 cases relative to stopping high and lost support in none. All 32 remained attached. Lift-and-lower sent 84 trials to review and left 24 more blocks supported than blind retreat. Blind retreat verified eight more releases. Four had uncertain initial height readings. Four attachments broke on retreat. The rate and duration of release depend on the motion as well as perception.

The test deliberately oversamples faults. It includes 48 ordinary releases, 48 clamped jaws reporting open and 144 scripted attachments, half programmed to clear on reopening. Other attachments can persist or break at selected extensions. Trial 222 includes sensor noise. Replays show clean views of the recorded motion. The new pose and noise seeds use the existing station B fault grid. The three selected clips come from this same run. Observing zero false approvals does not establish the error rate in deployment.

[Trial CSV](source/catalog_run/results.csv) · [Full ledger](source/catalog_run/ledger.jsonl) · [Inputs and source hashes](source/catalog_run/plan.json) · [Group results](source/catalog_run/summary.json)

## Reproduce the local test

The HTML and video work without installing anything. For source reproduction, use a writable extracted directory, Python 3.12, a C++17 compiler and the pinned dependencies. Run the following in a shell from the package root.

```sh
cd source
python -m pip install -r requirements.txt
python fetch_catalog.py
python catalog_check.py
python catalog_poses.py
python validate_catalog.py rerun
python -m unittest discover
node check_catalog.cjs
```

The URDF is fetched from the pinned public GitHub commit and checked against its SHA-256 and Git blob ID before use. To use an existing exact copy without a download, substitute `python fetch_catalog.py --source /path/to/CybModSO101.urdf`. No Cyberwave account or credential is needed for these commands. The tests for the older SDK integration use mocks. Use separate processes for the station configurations because the simulator sets camera calibration globally.

The full run writes a new directory and refuses to overwrite it. Compare its summary against [the included summary](source/catalog_run/summary.json). The Node check exercises the interactive controls and exports with simulated UI elements. It does not check browser rendering. For a frame rebuild use `python catalog_frames.py`, then `python build_catalog.py`. To regenerate the video use `python lift_sound.py` then `node catalog_video.cjs` with sharp and FFmpeg available. Rebuilds write media to source and intermediates to its parent. The builder checks the exact reported counts and fails on discrepancies.

## Separate account validation

An owner-supplied, trusted, compatible SO-101 scene ZIP can be tested separately with `python judge.py --scene scene.zip` from source. This runs the original reference examples locally. It requires the flat, namespaced position-controlled arm described in [the reference guide](source/README.md). It rejects different joint limits, numbered exports and unknown frames. The catalog adapter does not override those checks. The reference files in source document a previous experiment with different seeds and counts. Do not combine the two studies.

Before describing a hosted result, verify a simulation-only environment with no paired device and record the live run, timestamp, target model, camera frames and measured state at release, lift and recovery. A visualization of joint motion alone cannot prove release. Keep private scene archives, account identifiers and credentials out of any judge package.

Ethan Sam · Cyberwave Builders · Simulation Track
