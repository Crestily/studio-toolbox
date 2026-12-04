# usage: sh rr.sh ROUND  -> renders side + front34 at 640x360, 2 passes
R=$1; mkdir -p rounds/$R
r(){ n=$1; python3 car_scene.py 640 360 rounds/$R/$n.png 1 0 && python3 car_scene.py 640 360 rounds/$R/$n.png 1 1 && python3 car_scene.py 640 360 rounds/$R/$n.png 1; }
CAM='{"pos":[-0.1,-8.0,0.95],"target":[-0.1,0,0.62],"fov":23.3}' r side
CAM='{"pos":[5.0,-5.0,1.4],"target":[-0.1,0,0.58],"fov":29}' r front34
echo done > rounds/$R/DONE
