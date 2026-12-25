# Study design and limits

The benchmark answers two questions. Can the verifier distinguish a failed placement from a successful one before recovery? Can a single bounded motion restore a failed placement and obtain a fresh confirmation?

## Initial conditions

- Original set. 120 existing scenarios across normal placement, held low, open fingers parked low, wrong tray, weak grasp and off-center release.
- Height set. 80 matched pairs, one held and one released, at commanded tool heights from 27 to 36 mm. Tray, color, initial pose and simulated first side-frame interruption match within each pair. These are correlated cases, not 160 independent samples from deployment.
- Shift set. 192 scenarios with seed 483131, eight conditions including early drops and short placements, two trays and twelve cases per cell. The two blocks measure 26 × 34 × 30 mm at 18 g and 34 × 26 × 30 mm at 29 g. The simulator recompiles geometry and inertial properties for each. Rendered views receive independent integer shifts up to 10 pixels per axis, gain from 0.82 to 1.09 and Gaussian noise with standard deviation 2 on an 8-bit scale. Jaw readings receive Gaussian noise with standard deviation 0.015 rad. A dropped first side response delays acquisition by 30 ms. The initial pose generator gives the scripted arm a known starting location. The verifier receives no fault label or contact truth.

For each attempt, an independent scorer projects the settled state in a copy for 100 ms. Success requires center offsets under 33 and 28 mm, tray support above 0.001 N, finger pressure below 0.001 N, speed below 0.01 m/s and spin below 0.1 rad/s throughout. The label comes from this check, not the intended failure. An early drop can still land correctly. The scorer uses the same physics engine as the task.

## Reproducibility and contrary evidence

The 280 reference cases and 192 shift cases form the main 472. The shift cases alone had 107 failures and 85 successes. Cameras, encoder and combined falsely approved 1, 83 and 0 failures respectively. Combined put eight valid placements into review. That is the cost of the conservative height check.

The preliminary run used seed 197713 for its 192 shifted inputs. It edited dimensions and inertia on an already compiled model. That implementation gave 3 combined false approvals / 116 failures. Its logs are preserved in pilot/ and excluded from the main benchmark. After changing how geometry is compiled, the final implementation reran those same 192 inputs in sensitivity/. Those trials included 113 failures. The combined policy approved none of those failures, detected 111 and deferred two. It accepted 75 of 79 successes. In particular, pilot cases 148, 149 and 158 now counted as physically successful and went to review. The physics labels changed. This result cannot establish that a new policy solved the pilot errors. Neither dataset is a blind external test.

The side-view requirement for regrasping was added after a sensor-loss test identified two blind replans. The 42 fault replays use seven faults across six stored scenes. All withheld approval and none requested motion. Two missing-side cases remained clear desk-camera misses. The rest went to review. These are replays, not new physics trials.

The sweeps deliberately overrepresent held blocks. Report counts by condition, not a real-world failure rate. No confidence interval or competition ranking is inferred. The next evaluation should use independently captured Cyberwave observations with separately calibrated camera poses and precommitted thresholds. Report all rejected controls and any aborted episodes.
