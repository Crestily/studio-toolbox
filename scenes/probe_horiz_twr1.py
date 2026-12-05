import sys, numpy as np
sys.path[:0]=['/downloads','/downloads/core']
exec(open('/downloads/scenes/probe_reveal_twr1.py').read().split("print('[reveal] mouth foot")[0])
foot=mid-wn*float((mid-wc)@wn); W3=np.array([wn[0],wn[1],0.0]); T3=np.array([ex[0],ex[1],0.0])
cen=tri.mean(1)
n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]); n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-12)
dwall=(cen[:,:2]-foot)@wn; dt=(cen[:,:2]-foot)@ex
nt=n@T3; nz=n@Z3
print('[pair] the two horizontal faces separated by HEIGHT, not only by normal: a face whose normal is +z but which spans the whole opening height is not the sill',flush=True)
for nm, zlo, zhi, sgn in (('sill', 32.35, 32.45, 1), ('soffit', 33.55, 33.65, -1)):
    m=(np.abs(dt)<1.35)&(dwall<0.05)&(dwall>-0.95)&(cen[:,2]>zlo)&(cen[:,2]<zhi)&(nz*sgn>0.75)
    tri3=tri[m]
    a3=0.5*np.linalg.norm(np.cross(tri3[:,1]-tri3[:,0],tri3[:,2]-tri3[:,0]),axis=1).sum()
    tt=(tri3[:,:,:2]-foot)@ex; dd=(tri3[:,:,:2]-foot)@wn
    print('[pair] %-6s faces %3d  area %.4f m2  tangent extent %.4f m  depth extent %.4f m  z %.4f..%.4f  depth mean %.4f'
          %(nm,m.sum(),a3,tt.max()-tt.min(),dd.max()-dd.min(),tri3[:,:,2].min(),tri3[:,:,2].max(),dd.mean()),flush=True)
# and what the contaminated sill group was catching
m=(np.abs(dt)<1.35)&(dwall<0.05)&(dwall>-0.95)&(np.abs(cen[:,2]-Z)<0.75)&(nz>0.75)
zs=tri[m][:,:,2]
print('[pair] the sill group before the height filter held faces at z %.4f..%.4f: %.4f m of height inside a group that should be one plane'%(zs.min(),zs.max(),zs.max()-zs.min()),flush=True)
