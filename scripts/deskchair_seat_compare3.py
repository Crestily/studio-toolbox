"""deskchair_seat_compare3: three seats, same camera/light/scale, all meshed at nu=144:
 A shipped rim START .75 at t=16 (clean), B candidate START .60 at t=24 (clean), C shipped rim START .75 at t=24 (FOLDS: cushion() refuses it, so the wall is built with shell_wall.wall directly and labelled).
usage: deskchair_seat_compare3.py out.png. Harness render, not the chair build."""
import sys, numpy as np; sys.path[:0]=['scripts','core']
from PIL import Image, ImageDraw
import bool1, shell_wall as sw, deskchair_parts as P, deskchair_seat_rim_scan as R
from deskchair_sheet import render
cfg=[('A  shipped rim START 0.75, wall 16 mm: clean',0.75,16.0),('B  candidate rim START 0.60, wall 24 mm: clean',0.60,24.0),('C  shipped rim START 0.75, wall 24 mm: FOLDS at the corners',0.75,24.0)]
M=[]
for nm,st,t in cfg:
    V,F=R.build(3.0,38.0,st,144); fo=sw.folds(V,F,t); V2,F2,_=sw.wall(V,F,t); c=bool1.check((V2,F2))
    print(nm,'| folded faces',fo['count'],'min cos %.3f'%fo['min_cos'],'| closed',c['closed'],'bnd',c['boundary_edges'],'nonman',c['nonmanifold_edges'],'vol %.0f'%bool1.volume((V2,F2)),flush=True)
    M.append((V2,F2))
c=np.array([0,0,(M[0][0][:,2].min()+M[0][0][:,2].max())/2]); W,H=620,400
def cam(az,el):
    q=np.radians(az); e=np.radians(el); ez=np.array([np.sin(q)*np.cos(e),np.cos(q)*np.cos(e),np.sin(e)])
    ex=np.cross([0,0,1.0],ez); ex/=np.linalg.norm(ex); return ex,np.cross(ez,ex)
rows=[('three-quarter 22 deg up',35,22),('low corner 8 deg up',35,8)]
S=Image.new('L',(W*3,H*2+60),236); d=ImageDraw.Draw(S)
d.text((10,8),'SEAT RIM CHOICE. All three meshed at nu=144, same camera, light and scale. Harness render, not the chair build.',fill=10)
d.text((10,28),'Fold onset at converged grids: rim START 0.75 about 17 mm (18.00 measured at nu=432); rim START 0.60 about 32 mm (32.44 at nu=432).',fill=40)
for r,(nm,az,el) in enumerate(rows):
    ex,ey=cam(az,el)
    for k,m in enumerate(M):
        im=render([m],ex,ey,W,H,W/580,c); ImageDraw.Draw(im).text((8,6),cfg[k][0]+'  |  '+nm,fill=20); S.paste(im,(k*W,60+r*H))
S.save(sys.argv[1])
