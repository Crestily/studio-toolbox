R=$1; mkdir -p rounds/$R
CAM='{"pos":[8.5,-1.2,0.75],"target":[0,0,0.55],"fov":20}' sh -c "python3 car_scene.py 640 360 rounds/$R/front.png 1 0 && python3 car_scene.py 640 360 rounds/$R/front.png 1 1 && python3 car_scene.py 640 360 rounds/$R/front.png 1"
echo done > rounds/$R/FDONE
