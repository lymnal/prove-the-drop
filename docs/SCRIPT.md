# Lift before you leave

The [59.5 second film](../demo/ProveTheDrop.mp4) is silent, with on-screen explanations and [captions](../demo/ProveTheDrop.srt).

| Time | What to look for |
|---|---|
| 0–5.5 s | Two similar starts. The fault is scripted. We withhold an open command and supply a false reading. |
| 5.5–22 s | The gripper lifts 52 mm. One block stays on the tray, the other rises and is lowered for review. |
| 22–27.5 s | Six recorded outcomes. The unaltered jaw angle alone separates these six. |
| 27.5–33 s | Cyberwave SDK commands, two camera views and separate scoring. |
| 33–41 s | Local pilot cases 1 and 7. The jaws really open. A simulated bond lifts the block above the red tray. |
| 41–47.5 s | Local case 787 and the retest with more time to settle. |
| 47.5–54.5 s | The public repeat shows the lost releases. A separate frozen feed fools the one-look method. Longer bonds fool every method. |
| 54.5–59.5 s | Try the six runs and inspect the check. |

The white-arm stills come from Cyberwave hosted simulation. White-arm motion uses recorded joints and block positions. Block rotation was unavailable, so the replay shows the block level. The motion reconstruction required a private scene export. The public images, logs and decision replay stand on their own.

The yellow-arm sequences are local MuJoCo replays at quarter speed. Run `python -m proof.motion` after setup to regenerate the clean views directly from physics steps. The challenge displays exported observation frames, including sensor effects. All six hosted runs share one scene and starting position. No hardware was used.
