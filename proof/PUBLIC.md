# Public repeat plan · Prove the Drop

This plan fixes a new comparison before running its cases. The methods were developed in earlier experiments. The results of those experiments were known before this plan and appear in [the protocol](public-plan.json). Only the repeat with seed 45112607 is covered by this public commitment. This is a local MuJoCo study, separate from the six original hosted Cyberwave episodes.

## Question

Does a longer wait after a small lift reduce false approvals without losing useful releases? Each case starts with the hand over the tray. In three layouts and three block sizes, two camera feeds and quantized joint readings are available. The jaw reading is never replaced. Pose, camera, sensor, offset and bond settings follow the frozen generator.

## Methods

Each method opens and lifts 52 mm over the tray. One method waits 0.25 s and uses its final look. Another waits 0.25 s and also requires motion in both images. The candidate requires motion in both images and waits 0.45 s. It uses the same 1.8 s time limit, even if a retry uses up the budget. All choose from the same available motions. Each method starts from a private clone. Within a case only identical histories may reuse packets. The [method code](settle.py) and [sensor decision](gate.py) are fixed.

## Outcomes

A false approval is a done verdict when the part is attached or fails the independent [physics score](../catalog/source/score_release.py). The scorer checks centering, floor contact, finger contact and stability over 100 ms. Verified means a correct done verdict. Time includes recovery. Record every method, error, refusal and elapsed time in every case.

| Group | Count | Criterion for the longer wait |
|---|---:|---|
| Main, including 720 simulated bonds up to 44 mm nominal stretch | 1,008 | Zero false approvals. Verified count within one percentage point of one look or higher. Mean no more than 0.25 s slower than the shorter motion check. |
| Side video frozen from the first frame | 90 | Refer all 90 to review. Report foregone good releases too. |
| Nominal bond stretch 44–99 mm | 36 | Descriptive only. Report errors and no pooling with the main cases. |

All criteria must hold to claim the candidate met the targets. These samples deliberately overrepresent failures. They do not estimate field rates or demonstrate a general safety guarantee.

## Reproduce

At this branch, use the root setup script followed by ` .venv/bin/python -m proof.locked run` to compute every row locally. On the results release use `.venv/bin/python -m proof.locked reproduce` to regenerate the ledger and require byte equality. Three workers are the default. See the root README for prerequisites. The plan binds both the ordered states and method files by SHA-256. No new hosted robot runs are involved.
