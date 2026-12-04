import sys,numpy as np
from PIL import Image
from scipy.ndimage import median_filter, binary_erosion, label
def count(fn,rel=0.75):
    g=np.asarray(Image.open(fn).convert('RGB'),float); a=g.mean(2)
    fg=np.abs(g-127.5).max(2)>3
    interior=binary_erosion(median_filter(fg.astype(np.uint8),size=5)>0,iterations=10)
    m=median_filter(a,size=11)
    d=(a<rel*m)&interior
    return int(d.sum()),int(label(d)[1])
for f in sys.argv[1:]: print(f,count(f))
