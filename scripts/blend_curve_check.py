import sys; sys.path.insert(0,'/home/sandbox/studio-toolbox/scripts'); sys.path.insert(0,'/home/sandbox/studio-toolbox/core'); sys.path.append('/home/sandbox/studio-toolbox/scenes')
import numpy as np, blend1 as BL
if sys.argv[1]=='stair':
    import blend_stair as S
    for h,r in ((0.0047,0.02),(0.0041,0.02)):
        print('stair',h,r,BL.curve_check(S.cyl,S.treads,r,h))
else:
    import skin1 as S2, skin_horse as H0
    net=S2.Network(H0.bones(),h=0.01,fillet=H0.FILLET,muscle=0,cap='round',joint_k={**H0.JOINT_K,'head':0.0}); pose,_=H0.plant(net); net.pose(pose)
    A,B=net.fields[net.index['neck']],net.fields[net.index['head']]
    for h in (0.01,):
      for r in (0.0675,0.04,0.03):
        try: print('horse',h,r,BL.curve_check(A,B,r,h))
        except BL.BlendRefused as e: print('horse',h,r,'REFUSED',e)
