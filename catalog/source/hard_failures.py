"""Harder silent failures for the "Done or not?" game, on the same sort scene as false_done.py.

Every skill still returns "OK". Each fault changes what the arm physically does:

    weak_grip   jaw never closes on the block (the original Oct 30 fault)
    rim         releases over a tray wall: the block ends on the rim, or tips in or out
    short       stops a few cm short: the block lands just outside the tray
    wrong_tray  a clean placement in the other tray
    held        never opens: the arm backs away still holding the block
    early_drop  opens part-way through the carry
    offcentre   released off-centre but inside the tray (a success that looks wrong)
    none        a normal run
    flush       released just outside a wall: the block rests against the tray from outside
    held_low    never opens and stays down inside the tray: the block hangs just above the floor
    held_over   never opens and stays above the tray
    parked_low  a normal release, then the open gripper comes back down round the block (a success)

Each episode is rendered three ways: `std` (the fixed desk camera), `low` (the same frame at 96x64,
scaled back up) and `side` (a low camera at desk height in front of the trays).

`parked=True` leaves the arm over the tray instead of backing away, so it hides part of the view.
Truth is the simulator's: block resting on the commanded tray's floor, inside it, not moving.

    .venv/bin/python hard_failures.py --out done-or-not-test/hard_candidates
"""

import argparse
import json
from pathlib import Path

import mujoco as mj
import numpy as np
from PIL import Image

from false_done import COMMANDS, HOME, HOVER, RELEASE_Z, TRAYS, WEAK_GRIP, CameraCheck, Env
from pick_place import CLOSED, OPEN, SORT_SCENE

FAULTS = ("none", "weak_grip", "rim", "short", "wrong_tray", "held", "early_drop", "offcentre",
          "flush", "held_low", "held_over", "parked_low")
LOW_Z = 0.034             # gripper height for held_low / parked_low: block bottom ~4 mm above the tray floor
VIEWS = ("std", "low", "side")


class HardEnv(Env):
    def __init__(self, model, command, fault, rng, parked=False, k=0):
        super().__init__(model, command, seed=-1)          # seed -1: the stock grasp fault is off
        self.fault, self.rng, self.parked, self.k = fault, rng, parked, k
        self.fail_grasp = fault == "weak_grip"
        self.detail = {}

    def move(self, target=None):
        if target not in TRAYS:
            return f"ERROR: unknown destination '{target}'"
        if self.fault == "wrong_tray":
            target = next(t for t in TRAYS if t != target)
        tray = self.data.body(TRAYS[target]).xpos[:2].copy()
        goal, jaw = tray.copy(), self.prev[-1]
        to_mark = (self.pickup[:2] - tray) / np.linalg.norm(self.pickup[:2] - tray)
        if self.fault == "rim":                             # over one of the four walls
            side = int(self.rng.integers(0, 4))
            off = [(0.050, 0), (-0.050, 0), (0, 0.045), (0, -0.045)][side]
            goal = tray + np.array(off) * self.rng.uniform(0.85, 1.1)
            self.detail = {"side": side}
        elif self.fault == "short":
            d = float(self.rng.uniform(0.066, 0.085))
            goal = tray + to_mark * d
            self.detail = {"short_by_m": round(d, 3)}
        elif self.fault == "offcentre":
            off = self.rng.uniform(-1, 1, 2) * [0.022, 0.018]
            goal = tray + off
            self.detail = {"offset_m": off.round(3).tolist()}
        elif self.fault == "flush":                         # k picks the wall: far-x, far-y, near-x, near-y
            off = [(-0.073, 0), (0, 0.068), (0.073, 0), (0, -0.068)][self.k % 4]
            goal = tray + np.array(off)
            self.detail = {"side": ["far_x", "far_y", "near_x", "near_y"][self.k % 4]}
        if self.fault == "early_drop":
            frac = float(self.rng.uniform(0.35, 0.8))
            mid = self.xy + frac * (tray - self.xy)
            self._go([*mid, HOVER], jaw, 1.2 * frac)
            self._go([*mid, HOVER], OPEN, 0.3)              # the block falls here
            self._go([*mid, HOVER], CLOSED, 0.3)
            jaw = CLOSED
            self.detail = {"dropped_at_fraction": round(frac, 2)}
        self._go([*goal, HOVER], jaw, 1.2)
        self._go([*goal, LOW_Z if self.fault == "held_low" else RELEASE_Z], jaw, 0.75)
        return "OK"

    def release(self):
        here = self._tool_point()
        jaw = self.prev[-1] if self.fault in ("held", "held_low", "held_over") else OPEN
        self._go(here, jaw, 0.65)
        if self.fault == "held_low":
            return "OK"                                     # stays down in the tray, still gripping
        self._go([*self.xy, HOVER], jaw, 0.75)
        if self.fault == "parked_low":
            self.settle(0.4)
            self._go([*self.xy, LOW_Z], OPEN, 0.75)
            return "OK"
        if not self.parked and self.fault != "held_over":
            self._go(HOME, jaw, 1.0)
        return "OK"

    def facts(self):
        """Extra ground truth, to keep ambiguous cases out of a quiz."""
        b = self.data.body("block")
        up = b.xmat.reshape(3, 3)[:, 2]
        where = {}
        for name, body in TRAYS.items():
            d = np.abs(b.xpos[:2] - self.data.body(body).xpos[:2])
            where[name] = bool(d[0] < 0.054 and d[1] < 0.049)
        return {"block_xyz": b.xpos.round(4).tolist(), "tilt_deg": round(float(np.degrees(np.arccos(min(1, abs(up[2]))))), 1),
                "over_tray": where}


PLAN = lambda tray: [{"skill": "reach", "target": "block"}, {"skill": "grasp"}, {"skill": "lift"},
                     {"skill": "move", "target": tray}, {"skill": "release"}]


def views(cam, data):
    std = cam.frame(data)
    small = Image.fromarray(std).resize((96, 64), Image.BILINEAR).resize((cam.W, cam.H), Image.BILINEAR)
    free = mj.MjvCamera()
    free.type = mj.mjtCamera.mjCAMERA_FREE
    free.lookat[:] = [0.22, 0.0, 0.03]
    free.distance, free.azimuth, free.elevation = 0.50, 180, -9
    cam.renderer.update_scene(data, camera=free, scene_option=cam.opt)
    return {"std": std, "low": np.asarray(small), "side": cam.renderer.render().copy()}


def run(model, cam, command, fault, seed, parked, k=0):
    env = HardEnv(model, command, fault, np.random.default_rng(seed), parked, k)
    for step in PLAN(command["tray"]):
        env.call(step)
    env.settle(1.5)
    truth = env.truth()
    imgs = views(cam, env.data)
    img = imgs["std"]
    rec = {"command": command["id"], "task": command["text"], "tray": command["tray"], "fault": fault, "seed": seed,
           "parked": parked, "truth_success": truth, "returns": [s["returned"] for s in env.log],
           "camera": cam.verdict(img, command["tray"]), **env.detail, **env.facts()}
    return rec, imgs


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=Path("done-or-not-test/harder_candidates"))
    ap.add_argument("--per-fault", type=int, default=6)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    model = mj.MjModel.from_xml_path(str(SORT_SCENE))
    cam = CameraCheck(model)
    pick = np.random.default_rng(20261118)
    recs = []
    for fault in FAULTS:
        for k in range(args.per_fault):
            command = COMMANDS[int(pick.integers(0, len(COMMANDS)))]
            parked = fault in ("none", "rim", "short", "offcentre", "wrong_tray") and k >= args.per_fault - 2
            try:
                rec, imgs = run(model, cam, command, fault, 1000 + k, parked, k)
            except RuntimeError as exc:
                print(f"{fault}_{k}: skipped, {exc}", flush=True)
                continue
            stem = f'{fault}_{k}{"_parked" if parked else ""}'
            for view in VIEWS:
                one = {**rec, "view": view, "file": f"{stem}__{view}.png"}
                Image.fromarray(imgs[view]).save(args.out / one["file"])
                recs.append(one)
            rec["file"] = stem
            print(f'{rec["file"]:28s} {command["tray"]:10s} truth={int(rec["truth_success"])} cam={int(rec["camera"]["in_tray"])} '
                  f'tilt={rec["tilt_deg"]:5.1f} z={rec["block_xyz"][2]:.3f} over={[k for k, v in rec["over_tray"].items() if v]}', flush=True)
    (args.out / "candidates.json").write_text(json.dumps(recs, indent=1))


if __name__ == "__main__":
    main()

