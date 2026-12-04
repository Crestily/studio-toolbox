                 (np.radians(165), 0.55, 0.09, 0.6, 3.8, 1), (np.radians(-165), 0.5, 0.09, 0.6, 2.0, 1), (np.radians(-20), 0.12, 0.6, 0.10, 0.9, 1),
                 (np.radians(-60), 0.62, 1.1, 0.05, 2.2, 1), (np.radians(120), 0.45, 1.0, 0.04, 1.6, 1), (np.radians(-135), 0.3, 0.2, 0.6, 1.0, -1)])
scene = Scene(objs, lights)

if __name__ == '__main__':
    W, H, path = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    ss = int(sys.argv[4]) if len(sys.argv) > 4 else 1
    cam = dict(pos=(6.2, -6.0, 1.75), target=(0.05, 0.0, 0.85), fov=29)
    offs = [(0.0, 0.0), (0.5, 0.5), (0.5, 0.0), (0.0, 0.5)]
    hdr = sum(np.minimum(scene.render(W, H, cam, np.array(offs[k % 4]) - 0.5), 60.0) for k in range(ss)) / ss
    develop(hdr, path); print('TOOLS', tool_report())
