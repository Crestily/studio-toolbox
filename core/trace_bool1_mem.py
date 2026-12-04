import sys, tracemalloc, functools, time
sys.argv=['probe','0.5','20','1']
ROOT='/home/sandbox/w/studio-toolbox'
sys.path[:0]=[ROOT+'/core',ROOT+'/scripts']
import bool1 as B
tracemalloc.start()
rows={}
def wrap(name):
    f=getattr(B,name)
    @functools.wraps(f)
    def g(*a,**k):
        tracemalloc.reset_peak(); base=tracemalloc.get_traced_memory()[0]; t=time.time()
        r=f(*a,**k); pk=tracemalloc.get_traced_memory()[1]
        d=rows.setdefault(name,[0,0,0.0]); d[0]+=1; d[1]=max(d[1],pk-base); d[2]+=time.time()-t
        return r
    setattr(B,name,g)
for n in ('validate','_pairs','_split_pieces','_classify','_cleanup','_fix_tjunctions','_repair','weld','self_intersection_report','inside','_bool_once'): wrap(n)
exec(open(ROOT+'/scripts/probe_bool1_capacity.py').read().replace("import numpy as np, surfpat1 as S, layout1 as L, bool1 as B","import numpy as np, surfpat1 as S, layout1 as L"))
print('--- tracemalloc peak above stage start (MB), calls, seconds')
for k,v in sorted(rows.items(),key=lambda kv:-kv[1][1]): print('%-26s peak +%7.1f MB  calls %3d  %.1fs'%(k,v[1]/1e6,v[0],v[2]))
