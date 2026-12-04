# Studio toolbox: each function is one tool the agent can call.
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops
W,H,S=1600,900,2
w,h=W*S,H*S
def P(pts): return [(x*S,y*S) for x,y in pts]
def backdrop(top,bot,spot):
    y=np.linspace(0,1,h)[:,None,None]; x=np.linspace(-1,1,w)[None,:,None]
    t=np.array(top)[None,None,:]; b=np.array(bot)[None,None,:]
    img=t*(1-y)+b*y
    g=np.exp(-((x*1.0)**2*1.6+((y-0.55))**2*5))*spot
    img=img+g*np.array([1,1,1.05])*60
    return Image.fromarray(np.clip(img,0,255).astype('uint8')).convert('RGBA')
def gradient_fill(size,stops,vertical=True):
    n=size[1] if vertical else size[0]
    ys=np.linspace(0,1,n); cols=np.zeros((n,3))
    pos=[s[0] for s in stops]
    for c in range(3): cols[:,c]=np.interp(ys,pos,[s[1][c] for s in stops])
    arr=np.repeat(cols[:,None,:],size[0],axis=1) if vertical else np.repeat(cols[None,:,:],size[1],axis=0)
    return Image.fromarray(arr.astype('uint8')).convert('RGBA')
def mask_poly(pts):
    m=Image.new('L',(w,h),0); ImageDraw.Draw(m).polygon(P(pts),fill=255); return m
def paint(img,mask,fill_img,blur=0):
    if blur: mask=mask.filter(ImageFilter.GaussianBlur(blur*S))
    layer=Image.new('RGBA',(w,h),(0,0,0,0)); layer.paste(fill_img,(0,0)); layer.putalpha(mask)
    img.alpha_composite(layer)
def solid(c): return Image.new('RGBA',(w,h),c)
def shadow(img,pts,alpha,blur):
    paint(img,mask_poly(pts).point(lambda v:v*alpha//255),solid((0,0,0,255)),blur)
def wheel(img,cx,cy,r):
    d=ImageDraw.Draw(img)
    def circ(rr,col): d.ellipse([(cx-rr)*S,(cy-rr)*S,(cx+rr)*S,(cy+rr)*S],fill=col)
    circ(r,(12,12,14,255)); circ(r*0.93,(24,24,27,255)); circ(r*0.70,(70,72,78,255))
    circ(r*0.66,(30,31,34,255)); circ(r*0.62,(150,155,165,255)); circ(r*0.55,(38,39,43,255))
    import math
    for i in range(10):
        a=i*math.pi/5+0.3
        d.line([(cx+math.cos(a)*r*0.12)*S if False else (cx+math.cos(a)*r*0.12)*S,(cy+math.sin(a)*r*0.12)*S,(cx+math.cos(a)*r*0.58)*S,(cy+math.sin(a)*r*0.58)*S],fill=(175,180,190,255),width=int(r*0.07*S))
    circ(r*0.14,(120,125,135,255)); circ(r*0.07,(20,20,22,255))
    # brake caliper (BMW M blue-ish red)
    d.pieslice([(cx-r*0.5)*S,(cy-r*0.5)*S,(cx+r*0.5)*S,(cy+r*0.5)*S],-60,-10,fill=(200,30,30,255))
def finish(img):
    out=img.resize((W,H),Image.LANCZOS).convert('RGB')
    a=np.asarray(out).astype(float)
    yy,xx=np.mgrid[0:H,0:W]; v=1-0.35*(((xx-W/2)/(W/2))**2+((yy-H/2)/(H/2))**2)*0.6
    a=a*v[...,None]+np.random.default_rng(1).normal(0,2.2,a.shape)
    return Image.fromarray(np.clip(a,0,255).astype('uint8'))
