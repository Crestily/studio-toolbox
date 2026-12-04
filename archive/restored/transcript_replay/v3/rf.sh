R=$1; mkdir -p rounds/$R
CAM='{"pos":[8.5,-1.2,0.75],"target":[0,0,0.55],"fov":20}' python3 car_scene.py 640 360 rounds/$R/front.png 1 0 && CAM='{"pos":[8.5,-1.2,0.75],"target":[0,0,0.55],"fov":20}' python3 car_scene.py 640 360 rounds/$R/front.png 1 1 && CAM='{"pos":[8.5,-1.2,0.75],"target":[0,0,0.55],"fov":20}' python3 car_scene.py 640 360 rounds/$R/front.png 1
echo done > rounds/$R/FDONE
