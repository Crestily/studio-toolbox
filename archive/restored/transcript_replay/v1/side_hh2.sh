cd /downloads/replay/studio/v1
CAM='{"pos":[-0.1,-8.0,0.95],"target":[-0.1,0,0.62],"fov":23.3}' sh -c "python3 car_scene.py 640 360 rounds/hh2/side.png 1 0 && python3 car_scene.py 640 360 rounds/hh2/side.png 1 1 && python3 car_scene.py 640 360 rounds/hh2/side.png 1"
echo done > rounds/hh2/SDONE
