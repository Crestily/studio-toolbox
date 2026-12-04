r(){ n=$1; CAM="$2" python3 car_scene.py 800 450 out/$n.png 1 0 && CAM="$2" python3 car_scene.py 800 450 out/$n.png 1 1 && CAM="$2" python3 car_scene.py 800 450 out/$n.png 1 2 && python3 car_scene.py 800 450 out/$n.png 1; }
r side '{"pos":[-0.1,-8.0,0.95],"target":[-0.1,0,0.62],"fov":23.3,"aperture":0.008,"focus":8.0}'
r front34 '{"pos":[5.0,-5.0,1.4],"target":[-0.1,0,0.58],"fov":29,"aperture":0.008,"focus":7.2}'
echo done > out/DONE
