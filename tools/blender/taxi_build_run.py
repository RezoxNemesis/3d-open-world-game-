"""blender -b --factory-startup -P taxi_build_run.py -- out.blend   (builds the taxi and saves it)"""
import bpy, os, sys
out = sys.argv[sys.argv.index("--") + 1]
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "taxi_build.py")).read(), {"__name__": "__main__"})
bpy.ops.wm.save_as_mainfile(filepath=out)
print("BUILD_OK", out)
