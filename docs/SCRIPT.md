# Narration script

For the [70-second video](../demo/ProveTheDrop.mp4). The video is silent with captions, so it also works as is. Timings match `demo/ProveTheDrop.srt`.

| Time | On screen | Say |
|---|---|---|
| 0:00 | Two pictures from Cyberwave | Did the robot actually let go? Both runs report an open jaw. The camera check says done. One block is still in the jaw. |
| 0:08 | Both arms rise | So it lifts fifty-two millimetres and looks again. One block stayed in the tray. The other came along. |
| 0:18 | The two verdicts | If the block follows, the arm puts it back and asks a person to check. |
| 0:24 | Six pictures | Six runs on Cyberwave, six right answers. Before the lift, the check was wrong three times. |
| 0:34 | Fast replay | It runs through the Cyberwave Python SDK. The check never sees the simulator's block position. We froze the rules before the first scored run. |
| 0:45 | Bar chart | In twelve hundred local tests, trusting the first check approved six hundred ninety-six attached blocks. The lift approved none. A simpler one-look lift beat ours in a second test. |
| 0:58 | Block beside the tray | Our first trial on Cyberwave failed. The block slipped out. We found the cause, fixed it and kept it on the record. |
| 1:05 | Title | Prove the Drop. Don't trust open. Lift and look. |

**What is real footage?** The still pictures are Cyberwave's originals. The moving parts are redrawn from the joint and block positions Cyberwave recorded, and are labelled as replays. Block rotation was not recorded, so it is drawn level.

**If a judge asks "is six runs enough?"** No. They show it works in Cyberwave's simulator. The 1,200 and 1,080-state tests are where the numbers come from, and those are local.

**If a judge asks "is your version the best one?"** No. A simpler version, one lift and one look, beat it in our second frozen test. Lifting over the tray is the idea that holds up.

**If a judge asks "why not just retreat?"** Retreat is as good at confirming releases. When the block is stuck, retreat has already carried it off the tray. The lift test finds out while the tray is still underneath.
