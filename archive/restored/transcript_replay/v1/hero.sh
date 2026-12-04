R=$1; mkdir -p rounds/$R
V=$2
if [ "$V" = side ]; then CAM='{"pos":[-0.1,-8.0,0.95],"target":[-0.1,0,0.62],"fov":23.3}'; else CAM='{"pos":[5.0,-5.0,1.4],"target":[-0.1,0,0.58],"fov":29}'; fi
export CAM
python3 car_scene.py 800 450 rounds/$R/$V.png 1 0 && python3 car_scene.py 800 450 rounds/$R/$V.png 1 1 && python3 car_scene.py 800 450 rounds/$R/$V.png 1
