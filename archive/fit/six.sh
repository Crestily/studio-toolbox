r(){ n=$1; CAM="$2" python3 car_scene.py 800 450 six/$n.png 1 0 && CAM="$2" python3 car_scene.py 800 450 six/$n.png 1 1 && python3 car_scene.py 800 450 six/$n.png 1; }
r front '{"pos":[9.5,0,0.9],"target":[-0.1,0,0.6],"fov":22}'
r front34 '{"pos":[5.0,-5.0,1.4],"target":[-0.1,0,0.58],"fov":29}'
r side '{"pos":[-0.1,-8.0,0.95],"target":[-0.1,0,0.62],"fov":23.3}'
r rear34 '{"pos":[-5.2,-5.0,1.4],"target":[-0.1,0,0.58],"fov":29}'
r rear '{"pos":[-9.5,0,0.9],"target":[-0.1,0,0.6],"fov":22}'
r top '{"pos":[-0.1,-0.4,9.0],"target":[-0.1,0,0.5],"fov":30}'
echo done > six/DONE
