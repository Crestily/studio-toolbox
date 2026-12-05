"""deskchair_seat_compare: shipped seat rim (START .75, nu=72) vs candidate (START .60, nu=144), t=24, same camera/light/size. Harness.
usage: deskchair_seat_compare.py out.png   (reads /tmp/seat_pair.pkl: [(V,F) shipped, (V,F) candidate], both centred)"""
import sys, pickle, numpy as np; sys.path[:0]=['scripts']
from PIL import Image, ImageDraw
from deskchair_sheet import render
A,B=pickle.load(open('/tmp/seat_pair.pkl','rb'))
# undo the layout offsets used for the side-by-side pickle
A=(A[0]+np.array([280,0,0]),A[1]); B=(B[0]-np.array([280,0,0]),B[1])
c=np.array([0,0,(A[0][:,2].min()+A[0][:,2].max())/2]); W,H=760,420
def cam(az,el):
    q=np.radians(az); e=np.radians(el); ez=np.array([np.sin(q)*np.cos(e),np.cos(q)*np.cos(e),np.sin(e)])
    ex=np.cross([0,0,1.0],ez); ex/=np.linalg.norm(ex); return ex,np.cross(ez,ex)
rows=[('three-quarter, 22 deg up',35,22),('low corner view, 8 deg up',35,8),('front, edge-on',0,0.01)]
S=Image.new('L',(W*2,H*3+60),236); d=ImageDraw.Draw(S)
d.text((10,8),'SEAT RIM, wall t=24 mm. LEFT: shipped START 0.75 (meshed nu=72; true offset folds above about 17-18 mm). RIGHT: candidate START 0.60 (nu=144, folds above about 32).',fill=10)
d.text((10,28),'Same camera, light and scale. Harness render, not the chair build.',fill=40)
for r,(nm,az,el) in enumerate(rows):
    ex,ey=cam(az,el)
    for k,M in enumerate((A,B)):
        im=render([M],ex,ey,W,H,W/560,c); ImageDraw.Draw(im).text((8,6),('shipped 0.75  ' if k==0 else 'candidate 0.60  ')+nm,fill=20); S.paste(im,(k*W,60+r*H))
S.save(sys.argv[1])
