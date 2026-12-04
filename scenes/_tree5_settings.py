# Dump the scored tree scene's render settings (read-only import of tree5) to a pickle, so another scene can use
# the identical camera, lights and colours without holding tree5's geometry in memory.
import os, sys, pickle
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
import tree5 as T
d = dict(lights=T.lights, BBOX=T.BBOX, COLORS=T.COLORS, DEFAULT_COLOR=T.DEFAULT_COLOR, MATERIALS=T.MATERIALS, SPACING=T.SPACING,
         VIEWS=T.VIEWS, CLAY_KW=T.CLAY_KW, LIGHT=T.LIGHT, Scene=T.Scene)
pickle.dump({k: v for k, v in d.items() if k != 'Scene'}, open('/tmp/tree5_settings.pkl', 'wb'))
print('saved', list(d))
