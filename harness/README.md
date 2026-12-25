# Proof of Done · Cyberwave harness

Use this package to answer a specific question quickly, then rerun physics only when it adds evidence. The three agent tools work on local data. They cannot start a hosted session, move a robot, edit a workspace or fetch credentials.

## First minute

Extract the ZIP. From its folder, use Python 3.11 or newer. These commands use only the standard library.

    python3 pod.py compare
    python3 pod.py trial 182
    python3 pod.py compare adhesion
    python3 -m unittest -v test_pod

The first command checks the original ledger digest, validates the scoring flags and recalculates all four policies across 240 starting states. Try case 5 for a genuine release, 182 for a retained block and 222 for a weak attachment that breaks during blind retreat. The group names are park (ordinary releases), jaw (false-open telemetry) and adhesion (temporary or persistent attachments).

**What to show a judge.** In trial 182 the jaw reports 0.55 rad and both cameras initially approve. The arm lifts about 30 mm. The block rises 19 pixels, beyond the 4-pixel threshold. Blind retreat leaves the block suspended away from the tray. Lowering leaves it supported and still attached, so the robot requests review. In 222, the longer retreat wins. Show both.

## Connect a local coding agent

For a client supporting MCP over standard input and output, register the local process with the absolute paths of your Python executable and agent_tools.py. You can get both paths with this command from the extracted directory.

    python3 -c "import sys,pathlib,json; print(json.dumps({'mcpServers':{'proof-of-done':{'command':sys.executable,'args':[str(pathlib.Path('agent_tools.py').resolve())]}}},indent=2))"

Use the resulting entry only in clients that accept this JSON format. Merge it with existing entries. A terminal works without MCP. No configuration has been installed. This process implements the basic JSON-RPC lifecycle and tools over stdio. It advertises only these fixed read-only tools.

| Tool | Example input | Result |
|---|---|---|
| pod_compare | {"group":"all"} | Recomputed totals, gains, losses and the exact cases won by each method |
| pod_trial | {"case":182} | Measured lift and edge motion plus independent scoring for each policy |
| pod_inspect_scene | {} | Structural checks on inbox/scene.zip, including joint naming, cameras, free bodies and limitations |

Try asking the agent to “Use pod_compare to find all blind-only wins. Use pod_trial for the first and last IDs. Explain what differs in the observations. Keep synthetic fault labels separate from the controller inputs.”

## Connect to a scene file

Keep only a trusted, authorized MuJoCo export at inbox/scene.zip. Run the following locally.

    python3 pod.py inspect

Inspection reads a bounded ZIP directory and the root mujoco_scene.xml. It reports structural counts and a SHA-256 fingerprint. It never follows URLs or runs the model. The preflight is deliberately conservative. An export with a free block, a separate tray, scene cameras or multiple robots needs its own calibration. The harness does not remove those objects or pretend it ran the original scene. An integrated wrist_cam can remain on the arm. For an export you do not trust, do not use the physics command.

### Optional fresh physics

Use Python 3.12, a C++17 compiler and the included dependency versions. In an isolated environment, install the dependencies once.

    python3.12 -m venv .venv
    .venv/bin/python -m pip install -r engine/requirements.txt

For a compatible, trusted, flat, arm-only model, run the following.

    .venv/bin/python pod.py rerun export 5 182 222

The export adapter expects a single fixed-base SO-101 with six named joints prefixed by a 32-character hexadecimal UUID and two underscores, position actuators, 5 ms steps and matching kinematics. It uses the exported arm with the local station, cameras, scripted faults and independent evaluator. An incompatible model stops the run. There is no fallback.

For the original catalog experiment, put the exact [public robot description](https://github.com/cyberwave-os/Catalog/blob/a7e2f178411f84b9b63f839afa9289500f1ef548/Lerobot/SO101/urdf/CybModSO101.urdf) in inbox/CybModSO101.urdf. It is intentionally separate from this distribution. The robot description and all 13 mesh files are checked against engine/catalog_sources.json. The local model uses aligned coordinates, position actuators, an exclusion for base-to-shoulder contact and decomposed gripper contact surfaces.

    .venv/bin/python pod.py rerun catalog 5 182 222

Each rerun compiles the renderer in a temporary copy, loads one model for the selected cases, applies all four methods to matched starting states and prints a JSON report including changes_vs_catalog. That comparison covers the displayed measurements and outcomes, not all internal states. The time limit is 240 seconds per invocation. Omit the IDs for the three demo cases. Redirect stdout to a new JSON file if you want a permanent report. No rerun is exposed through the read-only MCP server.

## Where Cyberwave fits

Cyberwave publishes its own [agent connection guide](https://github.com/cyberwave-os/docs-mintlify/blob/main/ai/connect-your-ai-tool.mdx) and [MCP tool reference](https://github.com/cyberwave-os/docs-mintlify/blob/main/overview/tools/mcp-server.mdx). That service is a separate permission boundary. It is not installed or connected by this package. For a future approved integration, keep scene inspection and export separate from commands that change state. Require explicit simulation-only routing and a run identifier plus time-aligned observations before claiming hosted validation. A rendered preview or exported file proves neither motion nor release.

The bundled ledger comes from the earlier local MuJoCo 3.3.7 catalog experiment. Each policy has 240 outcomes, not 960 independent trials. Lowering verified 156 releases and left 188 blocks supported. Blind retreat verified 164 and left 164 supported. Both had zero observed false approvals on this scripted mix. Support and release are distinct. These counts cannot establish field performance.

The physics subset is drawn from ProofOfDone_Catalog.zip. engine/playground.py retains only the joint names and engine/judge.py retains only the local archive detector. Existing model and camera-frame license files are under engine/model/LICENSE and engine/SDK-LICENSE. Keep private exports and any credentials out of shared copies.
