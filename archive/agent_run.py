# The "agent": a sequence of tool calls, as a text model would issue them from "BMW M4, studio, side three-quarter-ish profile".
from studio import *
GY=640  # ground line
img=backdrop((18,20,26),(52,55,64),1.0)
# floor: brighter glossy plane
floor=gradient_fill((w,h-GY*S),[(0,(70,73,82)),(1,(14,15,18))])
fl=Image.new('RGBA',(w,h),(0,0,0,0)); fl.paste(floor,(0,GY*S)); img.alpha_composite(fl)
# body silhouette (side profile, facing right) M4 coupe
body=[(250,585),(240,540),(262,505),(330,490),(470,470),(560,455),(640,395),(720,350),(850,328),(1000,330),(1090,355),(1170,420),(1290,452),(1370,470),(1385,520),(1370,580),(1330,590),(1285,590),
 (1250,520),(1185,500),(1115,520),(1085,590),(520,590),(490,520),(425,498),(355,520),(320,590)]
# fill outline manually through wheel arches
body=[(235,575),(238,535),(265,505),(340,488),(470,470),(565,452),(645,392),(725,347),(855,325),(1005,327),(1095,352),(1175,418),(1295,450),(1375,468),(1392,520),(1378,578),
 (1345,592),(1305,592),(1275,520),(1230,492),(1170,492),(1120,520),(1090,592),(500,592),(470,520),(430,490),(365,490),(325,520),(305,592),(260,592)]
shadow(img,[(230,592),(1400,592),(1420,625),(210,625)],200,14)
# reflection of body
refl=Image.new('RGBA',(w,h),(0,0,0,0))
bm=mask_poly(body)
flip=ImageOps_flip=None
bodycol=gradient_fill((w,h),[(0,(250,252,255)),(0.30,(60,90,160)),(0.55,(18,28,70)),(0.80,(8,12,32)),(1,(5,7,18))])
tmp=Image.new('RGBA',(w,h),(0,0,0,0)); tmp.paste(bodycol,(0,0)); tmp.putalpha(bm)
r=tmp.transpose(Image.FLIP_TOP_BOTTOM).crop((0,0,w,h))
r=r.transform(r.size,Image.AFFINE,(1,0,0,0,1,-(h-2*GY*S) if False else 0))
# shift reflection so mirrored ground line matches GY
shift=(h-2*GY*S)
r=ImageChops.offset(r,0,-shift) if shift<0 else ImageChops.offset(r,0,-shift)
fade=gradient_fill((w,h),[(0,(255,255,255)),(1,(255,255,255))])
ra=np.asarray(r).copy(); yy=np.arange(h)[:,None]
k=np.clip(1-(yy-GY*S)/(150*S),0,1)*0.35*(yy>GY*S)
ra[...,3]=(ra[...,3]*k).astype('uint8'); img.alpha_composite(Image.fromarray(ra))
# paint body: vertical gradient = sky/studio softbox reflection on paint
paint(img,bm,bodycol)
# character line highlight and shoulder softbox streak
paint(img,mask_poly([(480,478),(650,430),(730,392),(1000,380),(1130,418),(1300,470),(1290,476),(1120,430),(1000,392),(735,404),(660,442),(500,486)]),solid((255,255,255,200)),1.6)
paint(img,mask_poly([(300,540),(1370,520),(1372,528),(300,550)]),solid((120,150,230,150)),2)
# lower rocker darker, side skirt line
paint(img,mask_poly([(500,575),(1090,575),(1090,592),(500,592)]),solid((0,0,0,170)),3)
# greenhouse (windows)
glass=[(660,398),(735,356),(850,336),(1000,338),(1085,360),(1150,418),(1000,420),(860,424),(745,424)]
paint(img,mask_poly(glass),gradient_fill((w,h),[(0,(110,125,150)),(0.35,(25,30,42)),(1,(6,8,12))]))
paint(img,mask_poly([(842,338),(850,420),(868,420),(860,338)]),solid((10,10,12,255)))  # B pillar
paint(img,mask_poly([(740,364),(800,345),(790,420),(748,420)]),solid((255,255,255,40)),2)
# wheel arches then wheels
for cx in (413,1198): 
    d=ImageDraw.Draw(img); d.ellipse([(cx-88)*S,(540-8)*S,(cx+88)*S,(592+0)*S+ 80*S],fill=(3,3,5,255)) if False else None
for cx,cy,rr in ((413,538,92),(1198,538,92)):
    paint(img,mask_poly([(cx-rr-8+i*0,cy)] and [(cx-rr-10,cy+rr),(cx-rr-8,cy-20),(cx,cy-rr-8),(cx+rr+8,cy-20),(cx+rr+10,cy+rr)]),solid((4,4,6,255)),1)
    wheel(img,cx,cy+2,rr-8)
# headlights / grille / taillight
paint(img,mask_poly([(1292,455),(1345,462),(1360,478),(1300,472)]),solid((235,245,255,255)),0.8)
paint(img,mask_poly([(1365,505),(1390,505),(1388,545),(1366,550)]),solid((10,10,12,255)),0.6)   # kidney grille
paint(img,mask_poly([(1366,556),(1384,556),(1380,572),(1368,572)]),solid((20,20,24,255)),0.6)
paint(img,mask_poly([(240,505),(272,500),(278,520),(242,524)]),solid((210,20,30,255)),1.0)       # tail light
# ground contact shadow strips under wheels
shadow(img,[(330,592),(500,592),(500,600),(330,600)],255,3)
shadow(img,[(1110,592),(1290,592),(1290,600),(1110,600)],255,3)
finish(img).save('bmw_m4_studio_v1.png')
