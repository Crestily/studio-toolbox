from studio import *
import numpy as np
GY=610
def cr(pts,n=24,closed=False):
    pts=[np.array(p,float) for p in pts]; out=[]
    q=[pts[0]]+pts+[pts[-1]]
    for i in range(1,len(q)-2):
        p0,p1,p2,p3=q[i-1],q[i],q[i+1],q[i+2]
        for t in np.linspace(0,1,n,endpoint=False):
            out.append(0.5*((2*p1)+(-p0+p2)*t+(2*p0-5*p1+4*p2-p3)*t*t+(-p0+3*p1-3*p2+p3)*t**3))
    out.append(pts[-1]); return [tuple(p) for p in out]
top=cr([(246,585),(238,535),(246,492),(275,478),(340,474),(450,462),(560,432),(640,380),(730,330),(850,305),(975,306),(1070,326),(1140,375),(1200,408),(1300,428),(1385,446),(1425,480),(1432,535),(1420,572)])
body=top+[(1380,590),(1330,592),(300,592),(262,592)]
bm=mask_poly(body)
# cut arches
m=Image.new('L',(w,h),0); d=ImageDraw.Draw(m)
CX=(425,1215);CY=515;R=96
for cx in CX: d.ellipse([(cx-R)*S,(CY-R)*S,(cx+R)*S,(CY+R)*S],fill=255)
bm=ImageChops.subtract(bm,m)
img=backdrop((14,16,22),(46,50,60),1.1)
fl=Image.new('RGBA',(w,h),(0,0,0,0)); fl.paste(gradient_fill((w,h-GY*S),[(0,(78,82,92)),(0.25,(36,38,44)),(1,(10,10,12))]),(0,GY*S)); img.alpha_composite(fl)
shadow(img,[(250,GY-14),(1430,GY-14),(1450,GY+22),(230,GY+22)],210,16)
# --- curved surface shading from a height field (blurred silhouette = rounded body)
a=np.asarray(bm).astype(float)/255
hf=np.asarray(bm.filter(ImageFilter.GaussianBlur(26*S))).astype(float)/255
hf2=np.asarray(bm.filter(ImageFilter.GaussianBlur(9*S))).astype(float)/255
Hh=hf*1.0+hf2*0.5
gy,gx=np.gradient(Hh)
nx,ny=-gx*60*S,-gy*60*S; nz=np.ones_like(nx); L=np.sqrt(nx**2+ny**2+nz**2); nx,ny,nz=nx/L,ny/L,nz/L
yy=np.linspace(0,1,h)[:,None]
# environment reflection: bright overhead softbox, dark horizon band, mid floor bounce; sampled by normal.y and position
refl_y=np.clip(0.5+ny*0.9+(yy-0.5)*0.0,0,1)
env=np.interp(refl_y,[0,0.25,0.45,0.6,1],[250,150,40,12,35])
base=np.array([14,38,110],float)  # deep BMW blue (Portimao-ish)
lit=np.clip(0.35+0.9*np.clip(-nx*0.3-ny*0.8+nz*0.3,0,1),0,1.4)
col=base[None,None,:]*lit[...,None]
spec=np.clip((env/255.0)**2.2,0,1)[...,None]
col=col*(1-spec*0.5)+np.array([235,240,255])*spec*0.55
# long softbox streak along shoulder
sh=np.exp(-((np.arange(h)[:,None]-(425*S))/(14*S))**2)*0.5
sh=sh*((np.arange(w)[None,:]>350*S)&(np.arange(w)[None,:]<1380*S))
col=col+sh[...,None]*np.array([200,215,255])*0.6
# rocker darkening
rk=np.clip((np.arange(h)[:,None]-550*S)/(40*S),0,1)*0.6
col=col*(1-rk[...,None])
paintimg=Image.fromarray(np.clip(col,0,255).astype('uint8')).convert('RGBA')
# reflection on floor
tmp=Image.new('RGBA',(w,h),(0,0,0,0)); tmp.paste(paintimg,(0,0)); tmp.putalpha(bm)
r=ImageChops.offset(tmp.transpose(Image.FLIP_TOP_BOTTOM),0,2*GY*S-h)
ra=np.asarray(r).copy(); yv=np.arange(h)[:,None]
k=np.clip(1-(yv-GY*S)/(170*S),0,1)**1.5*0.45*(yv>GY*S)
ra[...,3]=(ra[...,3]*k).astype('uint8')
rr_=Image.fromarray(ra).filter(ImageFilter.GaussianBlur(2*S)); img.alpha_composite(rr_)
img.alpha_composite(tmp)
# glass (greenhouse) with gradient + B pillar + chrome-delete trim
glass=cr([(585,425),(655,372),(735,330),(850,314),(975,315),(1062,334),(1118,376),(1160,404)],12)+[(1100,412),(900,418),(700,426)]
gm=mask_poly(glass)
gimg=gradient_fill((w,h),[(0.30,(150,170,200)),(0.38,(40,48,64)),(0.5,(10,12,18)),(0.7,(6,7,10))])
paint(img,ImageChops.multiply(gm,bm),gimg)
paint(img,mask_poly([(846,312),(860,420),(886,420),(870,312)]),solid((8,8,10,255)))
paint(img,ImageChops.multiply(mask_poly([(640,385),(740,335),(800,325),(740,424),(660,424)]),gm),solid((255,255,255,38)),4)
# hood crease + door shut lines + sills
for pts,al in (([(1210,412),(1300,430),(1380,448)],90),([(870,420),(872,570)],110),([(1040,418),(1042,570)],100),([(560,440),(560,568)],0)):
    ImageDraw.Draw(img).line(P(pts),fill=(0,0,10,al),width=2*S)
ImageDraw.Draw(img).line(P([(470,462),(700,440),(1000,432),(1180,440),(1310,452)]),fill=(255,255,255,120),width=3*S)
# kidney grilles, headlight, intakes, taillight, mirror, door handle
for gx0 in (1396,1406):
    pass
paint(img,mask_poly([(1396,478),(1428,480),(1430,515),(1402,512)]),solid((6,6,8,255)),0.5)
paint(img,mask_poly([(1306,430),(1380,448),(1395,468),(1330,458)]),solid((220,235,255,255)),0.8)
paint(img,mask_poly([(1380,540),(1424,540),(1420,568),(1388,566)]),solid((8,8,10,255)),0.8)
paint(img,mask_poly([(250,490),(300,484),(306,496),(252,505)]),solid((200,18,28,255)),1.0)
paint(img,mask_poly([(1085,385),(1135,392),(1130,408),(1090,410)]),solid((10,12,24,255)),1.0)   # mirror
paint(img,mask_poly([(985,448),(1020,448),(1020,454),(985,454)]),solid((180,190,210,255)),0.6)
# wheels with deep arch shadow
for cx in CX:
    m2=Image.new('L',(w,h),0); ImageDraw.Draw(m2).ellipse([(cx-R)*S,(CY-R)*S,(cx+R)*S,(CY+R)*S],fill=255)
    paint(img,m2,solid((2,2,3,255)),1)
    wheel(img,cx,CY+2,R-8)
# darken body edge above arches: arch lip highlight
for cx in CX:
    ImageDraw.Draw(img).arc([(cx-R-3)*S,(CY-R-3)*S,(cx+R+3)*S,(CY+R+3)*S],200,340,fill=(170,190,255,170),width=2*S)
shadow(img,[(330,GY-12),(520,GY-12),(520,GY),(330,GY)],255,2)
shadow(img,[(1120,GY-12),(1310,GY-12),(1310,GY),(1120,GY)],255,2)
finish(img).save('bmw_m4_studio_v2.png')
