"""Privileged evaluation only. None of these quantities are passed into the release policy."""
import copy
import math
import mujoco as mj
import numpy as np

from false_done import TRAYS


def score(env):
    """Project a separate simulation copy over a 100 ms stationary window."""
    model = env.model
    data = copy.copy(env.data)
    tray = TRAYS[env.command["tray"]]
    floor = model.geom(tray + "_floor").id
    block = model.geom("block_geom").id
    # Include every body downstream of the fixed finger, independent of jaw naming.
    fixed = model.body("gripper").id
    jaw_bodies = {fixed}
    for i in range(1, model.nbody):
        if model.body_parentid[i] in jaw_bodies:
            jaw_bodies.add(i)
    steps = math.ceil(0.100 / model.opt.timestep)
    min_floor, peak_jaw, peak_v, peak_spin = math.inf, 0., 0., 0.
    inside = True
    for i in range(steps+1):
        mj.mj_forward(model, data)
        floor_force = jaw_force = 0.
        for j, c in enumerate(data.contact):
            if block not in c.geom:
                continue
            other = c.geom1 if c.geom2 == block else c.geom2
            f = np.zeros(6)
            mj.mj_contactForce(model, data, j, f)
            if other == floor:
                floor_force += max(0.,float(f[0]))
            if model.geom_bodyid[other] in jaw_bodies:
                jaw_force += max(0.,float(f[0]))
        diff = data.body("block").xpos[:2]-data.body(tray).xpos[:2]
        inside = inside and bool(np.all(np.abs(diff) < [0.033,0.028]))
        v = data.joint("block_free").qvel
        min_floor = min(min_floor, floor_force)
        peak_jaw = max(peak_jaw, jaw_force)
        peak_v = max(peak_v, float(np.linalg.norm(v[:3])))
        peak_spin = max(peak_spin, float(np.linalg.norm(v[3:])))
        if i < steps:
            mj.mj_step(model, data)
    ok = (inside and min_floor > .001 and peak_jaw < .001 and peak_v < .01 and peak_spin < .1)
    return dict(success=ok, centered=inside, min_floor_N=round(min_floor,6),
                max_sum_finger_normal_N=round(peak_jaw,6), max_m_s=round(peak_v,6),
                max_rad_s=round(peak_spin,6), window_s=steps*model.opt.timestep)
