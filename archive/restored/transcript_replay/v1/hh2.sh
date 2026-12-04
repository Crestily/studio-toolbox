cd /downloads/replay/studio/v1
sh fr.sh hh2
CAM='{"pos":[5.0,-5.0,1.4],"target":[-0.1,0,0.58],"fov":29}' sh -c "python3 car_scene.py 640 360 rounds/hh2/front34.png 1 0 && python3 car_scene.py 640 360 rounds/hh2/front34.png 1 1 && python3 car_scene.py 640 360 rounds/hh2/front34.png 1"
echo done > rounds/hh2/DONE
