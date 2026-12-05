"""stage chain: build a list of stages (each a list of fields), print boundary and non-manifold edge counts at every stage.
Scene-specific stage lists live in the scene; this script only meshes and counts."""
import sys; sys.path[:0]=['scenes','core','scripts']
import numpy as np, mass1
def counts(V,F):
    e=np.sort(np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]),1)
    u,c=np.unique(e,axis=0,return_counts=True)
    return u,c
def report(name,fields,radii,h):
    V,F=mass1.fillet_fuse(fields,radii,h=h,slabs=max(1,int(round(0.06/h))))
    u,c=counts(V,F)
    print('%-28s h %g V %d F %d boundary %d nonmanifold %d  bbox %s %s'%(name,h,len(V),len(F),int((c==1).sum()),int((c>2).sum()),V.min(0).round(3),V.max(0).round(3)),flush=True)
    return V,F,u,c
if __name__=='__main__':
    import capital as S
    h=float(sys.argv[1]); only=set(sys.argv[2:])
    L,U=S.leaf('lower'),S.leaf('upper')
    if not only or '1' in only: report('1 single leaf (no fold)',[S.leaf('lower',fold=False)],[0.012],h)
    if not only or '2' in only: report('2 lower row folded',[L],[0.012],h)
    if not only or '3' in only: report('3 both rows',[L,U],[0.012]*2,h)
    if not only or '4' in only: report('4 both rows + bell',[S.bell(),L,U],[0,0.012,0.012],h)
    if not only or '5' in only: report('5 + abacus',[S.bell(),S.abacus(),L,U],[0,0.02,0.012,0.012],h)
    if not only or '6' in only: report('6 + volutes (full)',[S.bell(),S.abacus(),S.volutes(),L,U],[0,0.02,0.025,0.012,0.012],h)
