"""Headless CPU RGB views of MuJoCo geometry. Requires C++17, NumPy and MuJoCo."""
import ctypes as ct
import numpy as np
import mujoco as mj
from pathlib import Path
import subprocess,sys
from itertools import product
HERE=Path(__file__).resolve().parent
def compile_renderer():
    lib=HERE/'raster.so'
    subprocess.run(['c++','-std=c++17','-O3','-shared','-fPIC',str(HERE/'raster.cpp'),'-o',str(lib)],check=True)
    dll=ct.CDLL(str(lib))
    p,i=ct.c_void_p,ct.c_int
    dll.draw.argtypes=[p,p,i,i,ct.c_float,p,p,p,i,p,i,p]
    dll.draw.restype=None
    return dll
def arr(a):
    return np.ascontiguousarray(a,dtype=np.float32)
BOX=arr(list(product([-1,1],repeat=3)))
FACES=np.array([[0,1,3],[0,3,2],[4,6,7],[4,7,5],[0,4,5],[0,5,1],[2,3,7],[2,7,6],[0,2,6],[0,6,4],[1,5,7],[1,7,3]],np.int32)
def sidecam(elev=9):
    theta=np.deg2rad(elev)
    x,z=np.cos(theta),np.sin(theta)
    return arr([0,1,0,-z,0,x,-x,0,-z,.22+.50*x,0,.03+.50*z]),45.
class Cameras:
    def __init__(self,model):
        self.lib=compile_renderer()
        self.m=model
        self.objs=[]
        for i in range(model.ngeom):
            if model.geom_group[i] in (3,4,5):continue
            geom=model.geom(i)
            kind=int(model.geom_type[i])
            if kind==mj.mjtGeom.mjGEOM_MESH:
                mesh=int(model.geom_dataid[i])
                va,fa=int(model.mesh_vertadr[mesh]),int(model.mesh_faceadr[mesh])
                v=arr(model.mesh_vert[va:va+model.mesh_vertnum[mesh]])
                f=np.ascontiguousarray(model.mesh_face[fa:fa+model.mesh_facenum[mesh]],np.int32)
            elif kind==mj.mjtGeom.mjGEOM_BOX:
                v,f=arr(BOX*model.geom_size[i]),FACES
            elif kind==mj.mjtGeom.mjGEOM_CYLINDER:
                radius,height=model.geom_size[i][:2]
                angles=np.arange(24)*np.pi/12
                v=arr([(radius*np.cos(a),radius*np.sin(a),z) for z in (-height,height) for a in angles]+[(0,0,-height),(0,0,height)])
                f=[]
                for k in range(24):
                    l=(k+1)%24
                    f.extend([(k,l,k+24),(l,l+24,k+24),(48,l,k),(49,k+24,l+24)])
                f=np.array(f,np.int32)
            else:
                raise ValueError(f'Unsupported visual geom {kind}')
            assert 0<=f.min()<=f.max()<len(v) and v.shape[1]==f.shape[1]==3
            self.objs.append((i,v,f))
    def render(self,d,view='desk',scale=1):
        if view=='desk':
            cam=d.camera('desk_view')
            m=cam.xmat.reshape(3,3).T.copy()
            m[-1]*=-1
            pose,fov=arr(np.r_[m.ravel(),cam.xpos]),float(self.m.cam_fovy[cam.id])
        else:pose,fov=sidecam(9 if view=='side' else 18)
        h,w=480*scale,720*scale
        im=np.empty((h,w,3),np.uint8)
        im[:]=np.linspace([22,35,49],[50,72,92],h)[:,None,:]
        depth=np.zeros((h,w),np.float32)
        for idx,v,f in self.objs:
            mat=self.m.geom_matid[idx]
            color=arr(self.m.geom_rgba[idx] if mat<0 else self.m.mat_rgba[mat])
            world=arr(np.r_[d.geom_xmat[idx],d.geom_xpos[idx]])
            self.lib.draw(im.ctypes.data,depth.ctypes.data,w,h,.5*h/np.tan(np.deg2rad(fov*.5)),pose.ctypes.data,world.ctypes.data,
                          color.ctypes.data,len(v),v.ctypes.data,len(f),f.ctypes.data)
        return im
