"""Run and verify one simulated SO-101 transfer using contact physics."""

import argparse
from contextlib import nullcontext
from itertools import product
import json
from pathlib import Path
import time

import mujoco as mj
import numpy as np
from PIL import Image, ImageDraw


SCENE = Path(__file__).with_name("model") / "desk.xml"
SORT_SCENE = SCENE.with_name("sort.xml")
SORT_TARGETS = {
    "red": ("red_tray", (0.96, 0.27, 0.17, 1)),
    "blue": ("tray", (0.11, 0.42, 0.97, 1)),
}
JOINTS = ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll")
GRASP_POINT = np.array([0.014, 0, -0.092])
OPEN = 0.55
CLOSED = -0.12
FRAME_INTERVAL = 0.05


def solve_pose(model, kinematics, target, seed):
    """Find the arm angles for a downward pinch at a point on the desk."""
    joints = [model.joint(name).id for name in JOINTS]
    positions = model.jnt_qposadr[joints]
    dofs = model.jnt_dofadr[joints]
    low, high = model.jnt_range[joints].T
    gripper = kinematics.body("gripper")
    q = seed.copy()
    jac_pos = np.zeros((3, model.nv))
    jac_rot = np.zeros_like(jac_pos)

    for _ in range(120):
        kinematics.qpos[positions] = q
        mj.mj_forward(model, kinematics)
        rotation = gripper.xmat.reshape(3, 3)
        point = gripper.xpos + rotation @ GRASP_POINT
        error = target - point
        x_axis, z_axis = rotation[:, 0], rotation[:, 2]
        orientation_error = np.r_[np.array([1, 0, 0]) - x_axis, np.array([0, 0, 1]) - z_axis]
        if np.linalg.norm(error) < 0.0005 and np.linalg.norm(orientation_error) < 0.01:
            return q
        mj.mj_jac(model, kinematics, jac_pos, jac_rot, point, gripper.id)
        rotations = jac_rot[:, dofs].T
        jac = np.vstack((jac_pos[:, dofs], 0.08 * np.cross(rotations, x_axis).T,
                         0.08 * np.cross(rotations, z_axis).T))
        delta = np.linalg.solve(jac.T @ jac + 0.0001 * np.eye(len(q)),
                                jac.T @ np.r_[error, 0.08 * orientation_error])
        q = np.clip(q + np.clip(delta, -0.12, 0.12), low, high)

    raise RuntimeError(f"Cannot reach pose at {target.round(4).tolist()} m with a downward gripper")


def touching(data, geom_a, geom_b):
    return any({contact.geom1, contact.geom2} == {geom_a, geom_b} for contact in data.contact)


def transfer(model, data, draw_frame, tray_name="tray"):
    mj.mj_forward(model, data)
    pickup = data.body("block").xpos.copy()
    tray = data.body(tray_name).xpos.copy()
    pickup[2] += 0.003
    hover_pickup = np.array([*pickup[:2], 0.074])
    hover_tray = np.array([*tray[:2], 0.074])
    release = np.array([*tray[:2], 0.065])
    kinematics = mj.MjData(model)
    waypoints = [
        ("Approach", hover_pickup, OPEN, 0.65),
        ("Lower to block", pickup, OPEN, 0.9),
        ("Close gripper", pickup, CLOSED, 0.65),
        ("Lift", hover_pickup, CLOSED, 0.9),
        ("Carry to tray", hover_tray, CLOSED, 1.2),
        ("Lower over tray", release, CLOSED, 0.75),
        ("Open gripper", release, OPEN, 0.65),
        ("Retreat", hover_tray, OPEN, 0.75),
        ("Check the tray", hover_tray, OPEN, 0.8),
    ]
    controls = np.array([model.actuator(name).id for name in (*JOINTS, "gripper")])
    arm_positions = model.jnt_qposadr[[model.joint(name).id for name in (*JOINTS, "gripper")]]
    seed = np.array([0.0, -0.8, 0.45, 1.3, 0.0])
    home = solve_pose(model, kinematics, np.array([0.23, -0.015, 0.074]), seed)
    previous = np.r_[home, OPEN]
    data.qpos[arm_positions] = previous
    data.ctrl[controls] = previous
    mj.mj_forward(model, data)

    peak_height = float(data.body("block").xpos[2])
    step = 0
    steps_per_frame = round(FRAME_INTERVAL / model.opt.timestep)
    for phase, target, jaw, duration in waypoints:
        goal = np.r_[solve_pose(model, kinematics, target, previous[:-1]), jaw]
        steps = round(duration / model.opt.timestep)
        for index in range(1, steps + 1):
            fraction = index / steps
            smooth = fraction**2 * (3 - 2 * fraction)
            data.ctrl[controls] = previous + smooth * (goal - previous)
            mj.mj_step(model, data)
            step += 1
            peak_height = max(peak_height, float(data.body("block").xpos[2]))
            if draw_frame is not None and step % steps_per_frame == 0:
                draw_frame(phase)
        previous = goal

    mj.mj_forward(model, data)
    final = data.body("block").xpos.copy()
    block_geom = model.geom("block_geom").id
    on_floor = touching(data, block_geom, model.geom(f"{tray_name}_floor").id)
    tray_centered = bool(np.all(np.abs(final[:2] - tray[:2]) < [0.033, 0.028]))
    block_dof = model.jnt_dofadr[model.joint("block_free").id]
    settled = bool(np.linalg.norm(data.qvel[block_dof:block_dof + 3]) < 0.01)
    lifted = bool(peak_height - (pickup[2] - 0.003) >= 0.05)
    return {
        "success": lifted and on_floor and tray_centered and settled,
        "lifted_at_least_5_cm": lifted,
        "peak_block_center_height_m": round(peak_height, 4),
        "block_center_m": final.round(4).tolist(),
        "tray_floor_contact": on_floor,
        "target_tray": tray_name,
        "settled_inside_tray": tray_centered and settled,
        "simulated_seconds": round(data.time, 2),
    }


def sort_trial(model, color, dx=0.0, dy=0.0, yaw=0.0):
    tray, rgba = SORT_TARGETS[color]
    data = mj.MjData(model)
    block = data.joint("block_free").qpos
    block[:2] = [0.23 + dx, dy]
    half_yaw = np.deg2rad(yaw) / 2
    block[3:] = [np.cos(half_yaw), 0, 0, np.sin(half_yaw)]
    model.geom("block_geom").rgba[:] = rgba
    return data, tray


def benchmark(model):
    failures = []
    attempts = 0
    for color, dx, dy, yaw in product(SORT_TARGETS, (-0.012, 0, 0.012),
                                       (-0.018, 0, 0.018), (-12, 0, 12)):
        data, tray = sort_trial(model, color, dx, dy, yaw)
        case = {"color": color, "dx_mm": round(dx * 1000), "dy_mm": round(dy * 1000), "yaw_deg": yaw}
        attempts += 1
        try:
            result = transfer(model, data, None, tray)
        except RuntimeError as exc:
            failures.append({**case, "reason": str(exc)})
            continue
        if not result["success"]:
            failures.append({**case, **result})
    return {"passed": attempts - len(failures), "attempts": attempts, "failures": failures}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    task = parser.add_mutually_exclusive_group()
    task.add_argument("--sort", choices=SORT_TARGETS, help="sort a block with this supplied color label")
    task.add_argument("--benchmark", action="store_true", help="score 54 sorted transfers at varied starting poses")
    display = parser.add_mutually_exclusive_group()
    display.add_argument("--gif", type=Path, help="save a labeled replay to this path")
    display.add_argument("--live", action="store_true", help="show the MuJoCo window; use mjpython on macOS")
    args = parser.parse_args()
    if args.benchmark and (args.gif or args.live):
        parser.error("Use --sort with --gif or --live to see one transfer.")
    scene = SORT_SCENE if args.sort or args.benchmark else SCENE
    model = mj.MjModel.from_xml_path(str(scene))
    if args.benchmark:
        score = benchmark(model)
        print(json.dumps(score, indent=2))
        return 1 if score["failures"] else 0
    data, tray = sort_trial(model, args.sort) if args.sort else (mj.MjData(model), "tray")
    option = mj.MjvOption()
    option.geomgroup[3:5] = 0  # Show the robot meshes rather than their collision proxies.
    option.sitegroup[:] = 0
    frames = []

    if args.live:
        from mujoco import viewer

        context = viewer.launch_passive(model, data)
    elif args.gif:
        context = mj.Renderer(model, height=480, width=720)
    else:
        context = nullcontext()

    with context as display_handle:
        if args.live:
            with display_handle.lock():
                display_handle.cam.type = mj.mjtCamera.mjCAMERA_FIXED
                display_handle.cam.fixedcamid = model.camera("desk_view").id
                display_handle.opt.geomgroup[:] = option.geomgroup
                display_handle.opt.sitegroup[:] = option.sitegroup

            def draw_frame(_phase):
                if not display_handle.is_running():
                    raise SystemExit("Viewer closed before the transfer finished.")
                display_handle.sync()
                time.sleep(FRAME_INTERVAL)

        elif args.gif:
            def draw_frame(phase):
                display_handle.update_scene(data, camera="desk_view", scene_option=option)
                frame = Image.fromarray(display_handle.render())
                label = ImageDraw.Draw(frame)
                label.rounded_rectangle((14, 14, 220, 53), radius=9, fill="#14252f")
                label.text((26, 27), f"{data.time:4.1f}s   {phase}", fill="white", font_size=15)
                frames.append(frame)
        else:
            draw_frame = None

        result = transfer(model, data, draw_frame, tray)
        print(json.dumps(result, indent=2), flush=True)
        if args.live:
            while display_handle.is_running():
                display_handle.sync()
                time.sleep(0.05)

    if args.gif:
        durations = [round(FRAME_INTERVAL * 1000)] * len(frames)
        durations[-1] = 1300
        frames[0].save(args.gif, save_all=True, append_images=frames[1:], duration=durations, loop=0)
    return 0 if result["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

