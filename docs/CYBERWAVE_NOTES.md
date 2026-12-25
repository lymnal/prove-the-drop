# What we learned building on Cyberwave

Notes from eight hosted simulations on December 24, 2026, with the Python SDK 0.7.6. They are what we saw in one scene, not a review of the platform.

| What we saw | What we did | What could help other builders |
|---|---|---|
| Sending plain joint positions moved the joints straight there, without the motors. The jaw could not hold the block, and our first trial failed | Sent joint targets: `update_joints_state(..., source_type='sim_tele', as_targets=True)`. The motors then lifted the block | The SDK help says `as_targets` marks a command. It could also say that grasping needs it |
| `get_frame()` returns the picture without a capture time | Logged when each one arrived, stopped the arm, and asked again until the picture stopped changing | A capture time on every frame, so pictures can be matched to joint readings |
| In the second trial the block slipped about 6 mm in the jaw, then held. We could not reproduce it | Made the first lift 10 mm higher, then froze the plan again | We don't know the cause |

What worked well: the catalog SO-101 arm, two cameras, and our own block and tray ran in one environment, and the simulator reported the block's position. That let us score the check without showing it the answer.
