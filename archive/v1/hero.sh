R=$1; mkdir -p rounds/$R
CAM='{"pos":[-0.1,-8.0,0.95],"target":[-0.1,0,0.62],"fov":23.3}' sh -c "python3 car_scene.py 960 540 rounds/$R/side.png 1 0 && python3 car_scene.py 960 540 rounds/$R/side.png 1 1 && python3 car_scene.py 960 540 rounds/$R/side.png 1 2 && python3 car_scene.py 960 540 rounds/$R/side.png 1"
CAM='{"pos":[5.0,-5.0,1.4],"target":[-0.1,0,0.58],"fov":29}' sh -c "python3 car_scene.py 960 540 rounds/$R/front34.png 1 0 && python3 car_scene.py 960 540 rounds/$R/front34.png 1 1 && python3 car_scene.py 960 540 rounds/$R/front34.png 1 2 && python3 car_scene.py 960 540 rounds/$R/front34.png 1"
echo done > rounds/$R/HDONE
