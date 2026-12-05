import os, sys, importlib.util as iu, numpy as np
from collections import defaultdict
from PIL import Image, ImageDraw, ImageFont
os.environ['CUT']='1'
sys.path[:0]=['/downloads','/downloads/core','/downloads/scenes']
s=iu.spec_from_file_location('twr','/downloads/scenes/twr1.py'); m=iu.module_from_spec(s); s.loader.exec_module(m)
V,F=m.G['stone'][0]; V=np.asarray(V,float); F=np.asarray(F,int)
Z=float(sys.argv[1]) if len(sys.argv)>1 else 32.23
segs=[]
for tri in V[F]:
    z=tri[:,2]-Z; pts=[]
    for a,b in ((0,1),(1,2),(2,0)):
        if (z[a]>0)!=(z[b]>0):
            t=z[a]/(z[a]-z[b]); pts.append(tri[a]+t*(tri[b]-tri[a]))
    if len(pts)==2: segs.append((pts[0][:2],pts[1][:2]))
segs=np.array(segs)
adj=defaultdict(list)
for a,b in segs:
    ka=(round(a[0],4),round(a[1],4)); kb=(round(b[0],4),round(b[1],4)); adj[ka].append(kb); adj[kb].append(ka)
st=next(iter(adj)); poly=[st]; prev=None; cur=st
while True:
    nx=[p for p in adj[cur] if p!=prev]
    if not nx or nx[0]==st: break
    poly.append(nx[0]); prev,cur=cur,nx[0]
P=np.array(poly); n=len(P)
# recess: residual against a 1 m arc-length median of the radius. A chord fit and a circular mean both fail here - a
# straight line across a curved wall flags ~4 m of wall, and a circular mean rounds the plan's corners off.
c=P.mean(0); r=np.linalg.norm(P-c,axis=1)
sg=np.linalg.norm(np.diff(np.vstack([P,P[:1]]),axis=0),axis=1); arc=np.r_[0,np.cumsum(sg)[:-1]]
res=np.array([r[i]-np.median(r[np.abs(((arc-arc[i]+arc[-1]/2)%arc[-1])-arc[-1]/2)<0.5]) for i in range(n)])
idx=np.where(res<-0.15)[0]
cl=[]
for i in idx:
    if cl and i-cl[-1][-1]<=3: cl[-1].append(i)
    else: cl.append([i])
cl=[q for q in cl if len(q)>=3]
best=max(cl,key=len) if cl else None
if best:
    a,b=best[0],best[-1]
    width=float(np.linalg.norm(P[a]-P[b]))
    # depth measured from the mouth line (jamb to jamb) to the deepest point of the recess, perpendicular to that line:
    # the residual against a 1 m median under-reads because the median window contains the recess itself (0.328 vs 0.60)
    _ja,_jb=P[a],P[b]; _t=(_jb-_ja)/np.linalg.norm(_jb-_ja); _n=np.array([-_t[1],_t[0]])
    depth=float(np.max(np.abs((P[a:b+1]-_ja)@_n)))
    R=P[a:b+1]
else:
    R=P; width=depth=float('nan')
print('[sheet] z %.2f: %d segments, loop %d pts, recess %s, width %.3f m, depth %.3f m'
      %(Z,len(segs),n,len(best) if best else 0,width,depth))
W,H=1700,1200
img=Image.new('RGB',(W,H),'white'); dr=ImageDraw.Draw(img)
def fnt(sz):
    try: return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',sz)
    except Exception: return ImageFont.load_default()
F1,F2,F3=fnt(20),fnt(16),fnt(26)
PX_PER_MM=2.0
def scale_transform(scale_den, box, centre):
    # 1:scale_den -> metres to px
    s_px=(1000.0/scale_den)*PX_PER_MM
    cx=(box[0]+box[2])/2; cy=(box[1]+box[3])/2
    return (lambda Q: np.stack([cx+(Q[:,0]-centre[0])*s_px, cy-(Q[:,1]-centre[1])*s_px],1)), s_px
# detail panel 1:20
box2=(880,110,1660,860)
cen=R.mean(0) if best else c
t2,s2=scale_transform(20,box2,cen)
dr.rectangle(box2,outline='#ddd')
near=np.linalg.norm(P-cen,axis=1)<5.0
qd=t2(P[near])
dr.line([tuple(p) for p in qd],fill='#999',width=2)
if best:
    dr.line([tuple(p) for p in t2(R)],fill='black',width=3)
    # depth dimension: from the wall face line through the jambs to the recess back, drawn along the local normal
    ja,jb=P[a],P[b]
    tdir=(jb-ja)/np.linalg.norm(jb-ja); ndir=np.array([-tdir[1],tdir[0]])
    if ndir@(c-ja)>0: ndir=-ndir
    face=(ja+jb)/2.0
    back=face+ndir*0.0
    bpts=R-res[best].argmin() if False else R[int(np.argmin(res[best]))]
    q_face=t2(face[None,:])[0]; q_back=t2(bpts[None,:])[0]
    dr.line([tuple(q_face),tuple(q_back)],fill='#c00',width=2)
    for pt in (q_face,q_back):
        dr.line([tuple(pt+np.array([-9,-9])),tuple(pt+np.array([9,9]))],fill='#c00',width=2)
    mx=(q_face[0]+q_back[0])/2; my=(q_face[1]+q_back[1])/2
    dr.text((mx+26,my-44),'%.0f'%(depth*1000),font=F1,fill='#c00')
    # width dimension along the mouth
    qa,qb=t2(np.array([ja,jb]))
    off=np.array([-tdir[1],tdir[0]])*26
    dr.line([tuple(qa+off),tuple(qb+off)],fill='#06c',width=2)
    for pt in (qa+off,qb+off):
        dr.line([tuple(pt-np.array([0,8])),tuple(pt+np.array([0,8]))],fill='#06c',width=2)
    dr.line([tuple(qa),tuple(qa+off)],fill='#06c',width=1); dr.line([tuple(qb),tuple(qb+off)],fill='#06c',width=1)
    dr.text(((qa[0]+qb[0])/2-18+off[0]*1.9,(qa[1]+qb[1])/2+off[1]*1.9+6),'%.0f'%(width*1000),font=F1,fill='#06c')
dr.text((box2[0]+8,box2[1]-32),'opening detail   scale 1:20',font=F3,fill='black')
# scale bar 1 m
p0=np.array([box2[0]+20,box2[3]-24]); dr.line([tuple(p0),tuple(p0+np.array([s2,0]))],fill='black',width=4)
dr.text((p0[0],p0[1]-22),'1 m',font=F2,fill='black')
# locator panel 1:100, no numbers
box1=(50,110,820,860)
t1,s1=scale_transform(100,box1,c)
dr.rectangle(box1,outline='#ddd')
q1=t1(P); dr.line([tuple(p) for p in q1]+[tuple(q1[0])],fill='black',width=2)
if best:
    dr.line([tuple(p) for p in t1(R)],fill='#c00',width=5)
dr.text((box1[0]+8,box1[1]-32),'locator, plan at z = %.2f m   scale 1:100 (no dimensions)'%Z,font=F3,fill='black')
y0=H-206
dr.rectangle([50,y0,W-50,H-30],outline='black',width=2)
lines=[("twr1  twisting terraced tower  |  section at z = %.2f m, cut from the same mesh the scene renders"%Z,F1),
 ('opening declared 2400 x 1200 mm, depth 600 mm, proud 250 mm, pier 600 mm, module 3000 mm; scene reports it at z = 32.23 m',F2),
 ('measured on this cut: depth %.0f mm, mouth width %.0f mm  |  mesh median edge 375 mm, so 600 mm = 1.60 cells'%(depth*1000,width*1000),F2),
 ("precond1.feature_cells: REFUSED, needs >= 2 cells  |  call: REFINE THE CELL AT THE OPENING to 300 mm",F2),
 ('facet step on this mesh: 0.98 deg median, 1.00 max at 600 section samples  |  %d section segments, 1 loop'%len(segs),F2)]
for i,(t,f) in enumerate(lines): dr.text((70,y0+16+i*35),t,font=f,fill='black')
img.save('/downloads/renders_adv1/twr_p45_section_dims.png')
print('[sheet] saved')
