#!/bin/bash
# usage: hq.sh scene prefix view  -> renders at 2x with SS=1 and downsamples (fits the 2 GB box)
cd /downloads
SS=1 W=${W:-3000} H=${H:-2000} CLAY=1 python3 scripts/mesh_scene.py $1 $2_big $3 > /tmp/o_$3.txt 2>&1 || { tail -3 /tmp/o_$3.txt; exit 1; }
python3 - <<PY
from PIL import Image
im=Image.open('$2_big_$3.png'); im.resize((im.width//2,im.height//2),Image.LANCZOS).save('$2_$3.png')
PY
