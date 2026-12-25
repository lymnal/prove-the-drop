"""Second study: the frozen bench with a third layout and two new block sizes. Imports the frozen files, edits none.

One (layout, block) pair per Station. The block's inertia follows MuJoCo's own box formula at the original density.
"""
import json, sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
FROZEN = HERE.parent/'study'
sys.path[:0] = [str(HERE), str(FROZEN)]
import bench as B                                      # noqa: E402

# half sizes in mm. 'std' is the frozen study's block.
BLOCKS = dict(std=(14., 16., 15.), small=(12., 14., 12.), tall=(14., 16., 19.))
DENSITY = .028/(14*16*15)
B.LAYOUTS['D'] = dict(red=(.196, -.112), green=(.226, .120),
                      side=(B.side_pose(8., .60, 8., (.211, .004, .03)), 40.),
                      desk=(B._look([.52, -.72, .55], [.900, .436, 0], [-.240, .400, .884]), 36.))
CELLS = [(L, b) for L in 'BCD' for b in BLOCKS]


def resize(m, block):
    """Set size, bounds, mass and inertia of the block, and its resting start height."""
    s = np.array(BLOCKS[block])/1000
    g, b, j = m.geom('block_geom').id, m.body('block').id, m.joint('block_free')
    mass = DENSITY*float(np.prod(BLOCKS[block]))
    m.geom_size[g] = s; m.geom_rbound[g] = np.linalg.norm(s); m.geom_aabb[g] = np.r_[0, 0, 0, s]
    m.bvh_aabb[m.body_bvhadr[b]] = np.r_[0, 0, 0, s]
    m.body_mass[b] = mass; m.body_inertia[b] = mass/3*np.array([s[1]**2+s[2]**2, s[0]**2+s[2]**2, s[0]**2+s[1]**2])
    m.body_pos[b, 2] = m.qpos0[j.qposadr[0]+2] = m.qpos_spring[j.qposadr[0]+2] = s[2]
    B.mj.mj_setConst(m, B.mj.MjData(m))


def cal_name(layout, block):
    return layout if block == 'std' and layout in 'BC' else f'{layout}_{block}'


def load_calibration(name):
    if name in 'BC':
        return B.load_calibration(name)
    old, B.HERE = B.HERE, HERE
    try:
        return B.load_calibration(name)
    finally:
        B.HERE = old


class Station(B.Station):
    def __init__(self, layout, block):
        super().__init__(layout)
        self.block = block
        if block != 'std':
            resize(self.model, block)
            self.cam = B.Cameras(self.model, layout)

    def calibration(self):
        return load_calibration(cal_name(self.layout, self.block))


class Trial(B.Trial):
    """Adds one fault: a side feed that is already stuck when the policy starts (`stuck`). Its clock keeps running."""

    def packet(self, env, history, seq, frozen):
        p = super().packet(env, history, seq, frozen)
        if self.case.get('stuck') and seq == 1:
            frozen['image'] = p.side.image
        return p
