// Minimal pinhole renderer. Coordinates in meters, row-major transforms.
// No scene labels, object IDs or depth maps are exported to the policy.
#include <algorithm>
#include <vector>
#include <cmath>
#include <stdint.h>
using namespace std;
struct V {float x,y,z;};
inline V sub(V a,V b){return {a.x-b.x,a.y-b.y,a.z-b.z};}
inline V cross(V a,V b){return {a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
inline float dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
inline float len(V a){return sqrtf(dot(a,a));}
struct Pt {float x,y,d;};
extern "C" void draw(uint8_t* im, float* depth, int w,int h,float f, const float* view,const float* world,
                const float* col, int nv, const V* vertices, int nt,const int* tris){
 vector<Pt> points(nv);
 vector<V> verts(nv);
 const V eye{view[9],view[10],view[11]};
 const V sun{.35f,-.34f,.87f};
 auto rot=[](const float* m,V p)->V{
   return {m[0]*p.x+m[1]*p.y+m[2]*p.z,m[3]*p.x+m[4]*p.y+m[5]*p.z,m[6]*p.x+m[7]*p.y+m[8]*p.z};
 };
 for(int i=0;i<nv;i++){
    V p=rot(world,vertices[i]);
    p.x+=world[9];p.y+=world[10];p.z+=world[11];verts[i]=p;
    V c=rot(view,sub(p,eye));
    float inv=(c.z>.004f)?1.f/c.z:0.f;
    points[i]={.5f*w+f*inv*c.x,.5f*h-f*inv*c.y,inv};
 }
 for(int t=0;t<nt;t++){
   int ai=tris[t*3],bi=tris[t*3+1],ci=tris[t*3+2];
   Pt a=points[ai],b=points[bi],c=points[ci];
   if(!a.d||!b.d||!c.d)continue;
   float det=(b.x-a.x)*(c.y-a.y)-(b.y-a.y)*(c.x-a.x);
   if(det>=-1e-6f)continue;
   int xl=max(0,int(ceilf(min({a.x,b.x,c.x})-.5f))),xr=min(w-1,int(floorf(max({a.x,b.x,c.x})-.5f)));
   int yl=max(0,int(ceilf(min({a.y,b.y,c.y})-.5f))),yr=min(h-1,int(floorf(max({a.y,b.y,c.y})-.5f)));
   if(xr<xl||yr<yl)continue;
   V u=verts[ai],n=cross(sub(verts[bi],u),sub(verts[ci],u)),look=sub(eye,u);
   float inv=1.f/max(1e-12f,len(n));
   float light=.60f+.35f*max(0.f,dot(n,sun)*inv)+.19f*max(0.f,dot(n,look)*inv/len(look));
   uint8_t color[3];for(int k=0;k<3;k++)color[k]=uint8_t(min(255.f,col[k]*255*light));
   for(int y=yl;y<=yr;y++)for(int x=xl;x<=xr;x++){
      float dx=x+.5f-a.x,dy=y+.5f-a.y;
      float v=((c.y-a.y)*dx-(c.x-a.x)*dy)/det;
      float z=((b.x-a.x)*dy-(b.y-a.y)*dx)/det;
      if(v<0||z<0||v+z>1.00001f)continue;
      int id=y*w+x;
      float d=a.d+v*(b.d-a.d)+z*(c.d-a.d);
      if(d>depth[id]){depth[id]=d;for(int k=0;k<3;k++)im[3*id+k]=color[k];}
   }
 }
}
