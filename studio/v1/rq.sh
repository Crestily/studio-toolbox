# usage: sh rq.sh ROUND  -> rear 3/4 view
R=$1; mkdir -p rounds/$R
CAM='{"pos":[4.6,5.2,1.35],"target":[-0.1,0,0.58],"fov":29}' sh -c "python3 car_scene.py 640 360 rounds/$R/rear34.png 1 0 && python3 car_scene.py 640 360 rounds/$R/rear34.png 1 1 && python3 car_scene.py 640 360 rounds/$R/rear34.png 1"
echo done > rounds/$R/RDONE
