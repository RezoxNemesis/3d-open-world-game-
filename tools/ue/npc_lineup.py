"""Line up every pedestrian look in the editor world and photograph the upper bodies (front + back) to check the clothes.
import npc_lineup; npc_lineup.run()"""
import os
import re
import unreal
import ue_shot

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.expanduser("~/Games/LumenCity/tests_stage/lineup")


def looks():
    s = open(os.path.join(HERE, "civilian.dsl")).read()
    return re.findall(r'"(/Game/NYC/People/MPFB4/[^"]+)"', s)


def run(base=unreal.Vector(0, 300, 1530)):
    os.makedirs(OUT, exist_ok=True)
    made, shots = [], []
    for i, p in enumerate(looks()):
        m = unreal.load_asset(p.split(".")[0])
        loc = base + unreal.Vector(i * 120.0, 0, 0)
        a = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.SkeletalMeshActor, loc, unreal.Rotator(0, 0, -90))
        a.skeletal_mesh_component.set_skinned_asset_and_update(m)
        made.append(a)
    for i, a in enumerate(made):
        loc = base + unreal.Vector(i * 120.0, 0, 0)
        tgt = loc + unreal.Vector(0, 0, 140)
        shots.append(ue_shot.shot(tgt + unreal.Vector(0, -110, 10), tgt, "%s/f%02d.png" % (OUT, i), 480, 480, 50))
        shots.append(ue_shot.shot(tgt + unreal.Vector(0, 110, 10), tgt, "%s/b%02d.png" % (OUT, i), 480, 480, 50))
    for a in made:
        a.destroy_actor()
    return len(shots)
