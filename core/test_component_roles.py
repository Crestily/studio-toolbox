"""Pin the two ways component_roles is called: with a Mesh (the stable entry point other modules use) and with arrays
(the form the Mesh constructor needs before a Mesh exists). The array form was missing and every multi-component mesh
raised UnboundLocalError inside Mesh() - one component never touched it, so the fault hid until a clipped local mesh
came out as two components at a 2.5 mm cell."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, formcheck1 as FC

def box(c, s=0.1):
    x, y, z = c; h = s / 2
    V = np.array([[x-h,y-h,z-h],[x+h,y-h,z-h],[x+h,y+h,z-h],[x-h,y+h,z-h],
                  [x-h,y-h,z+h],[x+h,y-h,z+h],[x+h,y+h,z+h],[x-h,y+h,z+h]], float)
    F = np.array([[0,2,1],[0,3,2],[4,5,6],[4,6,7],[0,1,5],[0,5,4],[1,2,6],[1,6,5],[2,3,7],[2,7,6],[3,0,4],[3,4,7]])
    return V, F

V1, F1 = box((0, 0, 0)); V2, F2 = box((0.5, 0, 0))
M = FC.Mesh(np.vstack([V1, V2]), np.vstack([F1, F2 + 8]))          # the array form, inside Mesh()
r = FC.component_roles(M)                                          # the stable entry point
one = FC.Mesh(V1, F1)
r1 = FC.component_roles(one)
ok = (int(M.n_comp) == 2 and list(r['role']) == ['solid', 'solid'] and abs(M.volume - 2e-3) < 1e-9
      and int(one.n_comp) == 1 and list(r1['role']) == ['solid'] and abs(one.volume - 1e-3) < 1e-9)
print('two components: %s, volume %.4f m3' % (list(r['role']), M.volume))
print('one component: %s, volume %.4f m3' % (list(r1['role']), one.volume))
print('COMPONENT ROLES:', 'PASS' if ok else 'FAIL')
sys.exit(0 if ok else 1)
