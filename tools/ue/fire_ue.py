"""Fire: /Game/Lumen/FX/BP_Fire - a burning spot for missions and the world (Night Shift: Tide's men set the jetty
boats alight). Built without Niagara: three crossed flame cards and three smaller licks around them (M_Fire: additive, unlit; a flame silhouette whose
UVs are bent by turbulence panning upward, colour from deep red at the edges to yellow-white in the core), two smoke
cards above (M_Smoke: translucent, dark, slow upward drift, lit orange from below at night), an orange point light
that flickers, and a crackling loop (attenuated).  BP variables: On (bool, the target), Level (0..1, follows On over
~1.5 s; flames, light and sound scale with it).  Graph: tools/ue/fire/EventGraph.dsl.
Sources: tools/tex/fx_fire.py -> assets/textures/T_FX_*.png, assets/audio/S_Fire_Loop.wav.
import fire_ue; fire_ue.run()"""
import importlib
import os
import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
DST = "/Game/Lumen/FX"
EAL = unreal.EditorAssetLibrary
M = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
BT = importlib.import_module("editor_toolset.toolsets.blueprint").BlueprintTools


def _import(path):
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", path)
    t.set_editor_property("destination_path", DST)
    t.set_editor_property("automated", True)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("save", True)
    AT.import_asset_tasks([t])
    return unreal.load_asset(DST + "/" + os.path.splitext(os.path.basename(path))[0])


def assets():
    tex = {}
    for n in ("T_FX_FireNoise", "T_FX_FlameMask", "T_FX_SmokeMask"):
        t = _import(os.path.join(REPO, "assets", "textures", n + ".png"))
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_GRAYSCALE)
        t.set_editor_property("srgb", False)
        if n != "T_FX_FireNoise":
            t.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
            t.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
        EAL.save_loaded_asset(t)
        tex[n] = t
    w = _import(os.path.join(REPO, "assets", "audio", "S_Fire_Loop.wav"))
    w.set_editor_property("looping", True)
    att = DST + "/SA_Fire"
    sa = unreal.load_asset(att) if EAL.does_asset_exist(att) else AT.create_asset("SA_Fire", DST, unreal.SoundAttenuation, unreal.SoundAttenuationFactory())
    s = sa.get_editor_property("attenuation")
    s.set_editor_property("falloff_distance", 3500.0)
    s.set_editor_property("attenuation_shape_extents", unreal.Vector(300.0, 0, 0))
    sa.set_editor_property("attenuation", s)
    EAL.save_loaded_asset(sa)
    w.set_editor_property("attenuation_settings", sa)
    EAL.save_loaded_asset(w)
    return tex, w


def _e(mat, cls, x, y, **kw):
    e = M.create_material_expression(mat, cls, x, y)
    for k, v in kw.items():
        e.set_editor_property(k, v)
    return e


def _mat(name):
    path = DST + "/" + name
    if EAL.does_asset_exist(path):
        mat = unreal.load_asset(path)
        M.delete_all_material_expressions(mat)
    else:
        mat = AT.create_asset(name, DST, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    return mat


def _bent_mask(mat, noise_tex, mask_tex, speed, bend, y0):
    """mask texture sampled at UV + (noise(UV panned up) - 0.5) * bend; returns (mask, noise)"""
    uv = _e(mat, unreal.MaterialExpressionTextureCoordinate, -1400, y0)
    pn = _e(mat, unreal.MaterialExpressionPanner, -1200, y0, speed_x=0.02, speed_y=speed)
    M.connect_material_expressions(uv, "", pn, "Coordinate")
    nz = _e(mat, unreal.MaterialExpressionTextureSample, -1000, y0, texture=noise_tex)
    M.connect_material_expressions(pn, "", nz, "UVs")
    sub = _e(mat, unreal.MaterialExpressionSubtract, -800, y0)
    M.connect_material_expressions(nz, "R", sub, "A")
    M.connect_material_expressions(_e(mat, unreal.MaterialExpressionConstant, -1000, y0 + 150, r=0.5), "", sub, "B")
    # bend grows with height (V: 0 top .. 1 bottom on the card): the base stays put, the tips lick about
    om = _e(mat, unreal.MaterialExpressionOneMinus, -1000, y0 + 220)
    cv = _e(mat, unreal.MaterialExpressionComponentMask, -1200, y0 + 220, r=False, g=True, b=False, a=False)
    M.connect_material_expressions(uv, "", cv, "")
    M.connect_material_expressions(cv, "", om, "")
    amt = _e(mat, unreal.MaterialExpressionMultiply, -800, y0 + 220)
    M.connect_material_expressions(om, "", amt, "A")
    M.connect_material_expressions(_e(mat, unreal.MaterialExpressionConstant, -1000, y0 + 300, r=bend), "", amt, "B")
    off = _e(mat, unreal.MaterialExpressionMultiply, -600, y0)
    M.connect_material_expressions(sub, "", off, "A")
    M.connect_material_expressions(amt, "", off, "B")
    uv2 = _e(mat, unreal.MaterialExpressionAdd, -400, y0)
    M.connect_material_expressions(uv, "", uv2, "A")
    M.connect_material_expressions(off, "", uv2, "B")
    mk = _e(mat, unreal.MaterialExpressionTextureSample, -200, y0, texture=mask_tex)
    M.connect_material_expressions(uv2, "", mk, "UVs")
    return mk, nz


def fire_material(tex):
    mat = _mat("M_Fire")
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    mk, nz = _bent_mask(mat, tex["T_FX_FireNoise"], tex["T_FX_FlameMask"], -0.9, 0.35, 0)
    # heat = mask * (0.55 + 0.9 * noise): flickering tongues
    hn = _e(mat, unreal.MaterialExpressionMultiply, 0, 120)
    M.connect_material_expressions(nz, "R", hn, "A")
    M.connect_material_expressions(_e(mat, unreal.MaterialExpressionConstant, -200, 220, r=0.9), "", hn, "B")
    ha = _e(mat, unreal.MaterialExpressionAdd, 150, 120)
    M.connect_material_expressions(hn, "", ha, "A")
    M.connect_material_expressions(_e(mat, unreal.MaterialExpressionConstant, 0, 220, r=0.55), "", ha, "B")
    heat = _e(mat, unreal.MaterialExpressionMultiply, 300, 0)
    M.connect_material_expressions(mk, "R", heat, "A")
    M.connect_material_expressions(ha, "", heat, "B")
    # colour ramp: red-orange -> yellow-white by heat^2
    h2 = _e(mat, unreal.MaterialExpressionMultiply, 450, 150)
    M.connect_material_expressions(heat, "", h2, "A")
    M.connect_material_expressions(heat, "", h2, "B")
    lc = _e(mat, unreal.MaterialExpressionLinearInterpolate, 600, 50)
    M.connect_material_expressions(_e(mat, unreal.MaterialExpressionConstant3Vector, 400, -150, constant=unreal.LinearColor(1.0, 0.18, 0.02, 1)), "", lc, "A")
    M.connect_material_expressions(_e(mat, unreal.MaterialExpressionConstant3Vector, 400, -50, constant=unreal.LinearColor(1.0, 0.78, 0.35, 1)), "", lc, "B")
    M.connect_material_expressions(h2, "", lc, "Alpha")
    em = _e(mat, unreal.MaterialExpressionMultiply, 800, 0)
    M.connect_material_expressions(lc, "", em, "A")
    sc = _e(mat, unreal.MaterialExpressionMultiply, 650, 200)
    M.connect_material_expressions(heat, "", sc, "A")
    M.connect_material_expressions(_e(mat, unreal.MaterialExpressionConstant, 450, 300, r=14.0), "", sc, "B")
    M.connect_material_expressions(sc, "", em, "B")
    df = _e(mat, unreal.MaterialExpressionDepthFade, 800, 200)          # soft where cards cut the deck/boat
    M.connect_material_expressions(_e(mat, unreal.MaterialExpressionConstant, 600, 400, r=40.0), "", df, "FadeDistance")
    out = _e(mat, unreal.MaterialExpressionMultiply, 1000, 50)
    M.connect_material_expressions(em, "", out, "A")
    M.connect_material_expressions(df, "", out, "B")
    M.connect_material_property(out, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    M.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    return mat


def smoke_material(tex):
    mat = _mat("M_Smoke")
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mk, nz = _bent_mask(mat, tex["T_FX_FireNoise"], tex["T_FX_SmokeMask"], -0.18, 0.6, 0)
    op = _e(mat, unreal.MaterialExpressionMultiply, 0, 0)
    M.connect_material_expressions(mk, "R", op, "A")
    M.connect_material_expressions(nz, "R", op, "B")
    o2 = _e(mat, unreal.MaterialExpressionMultiply, 200, 0)
    M.connect_material_expressions(op, "", o2, "A")
    M.connect_material_expressions(_e(mat, unreal.MaterialExpressionConstant, 0, 150, r=1.1), "", o2, "B")
    df = _e(mat, unreal.MaterialExpressionDepthFade, 200, 200)
    M.connect_material_expressions(_e(mat, unreal.MaterialExpressionConstant, 0, 300, r=80.0), "", df, "FadeDistance")
    o3 = _e(mat, unreal.MaterialExpressionMultiply, 400, 50)
    M.connect_material_expressions(o2, "", o3, "A")
    M.connect_material_expressions(df, "", o3, "B")
    M.connect_material_property(o3, "", unreal.MaterialProperty.MP_OPACITY)
    # colour: dark grey smoke, its underside warmed by the fire (V high = bottom of the card)
    uv = _e(mat, unreal.MaterialExpressionTextureCoordinate, 0, 400)
    cv = _e(mat, unreal.MaterialExpressionComponentMask, 200, 400, r=False, g=True, b=False, a=False)
    M.connect_material_expressions(uv, "", cv, "")
    lc = _e(mat, unreal.MaterialExpressionLinearInterpolate, 400, 300)
    M.connect_material_expressions(_e(mat, unreal.MaterialExpressionConstant3Vector, 200, 250, constant=unreal.LinearColor(0.035, 0.033, 0.032, 1)), "", lc, "A")
    M.connect_material_expressions(_e(mat, unreal.MaterialExpressionConstant3Vector, 200, 330, constant=unreal.LinearColor(0.45, 0.16, 0.05, 1)), "", lc, "B")
    pw = _e(mat, unreal.MaterialExpressionPower, 300, 450)
    M.connect_material_expressions(cv, "", pw, "Base")
    M.connect_material_expressions(_e(mat, unreal.MaterialExpressionConstant, 200, 520, r=4.0), "", pw, "Exp")
    M.connect_material_expressions(pw, "", lc, "Alpha")
    M.connect_material_property(lc, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    M.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    return mat


def blueprint(fire_m, smoke_m, sound):
    import boat_ue
    import traffic_ue
    path = DST + "/BP_Fire"
    if EAL.does_asset_exist(path):
        bp = unreal.load_asset(path)
    else:
        f = unreal.BlueprintFactory()
        f.set_editor_property("parent_class", unreal.Actor)
        bp = AT.create_asset("BP_Fire", DST, unreal.Blueprint, f)
    root = boat_ue._add(bp, None, unreal.SceneComponent, "Root")
    plane = unreal.load_asset("/Engine/BasicShapes/Plane")
    # flame cards: 1.6 m wide x 2.6 m tall, crossed at 0/60/120 degrees; the plane is XY, so roll 90 stands it up
    # main body: 3 crossed cards 2.4 x 3.2 m; licks: 3 smaller cards around it (offset, own angles) for volume
    cards = [(0, 0, 160, 60.0 * k, 2.4, 3.2) for k in range(3)] + \
            [(70, 40, 100, 25.0, 1.5, 2.0), (-60, 55, 90, 95.0, 1.3, 1.8), (10, -75, 110, 150.0, 1.6, 2.2)]
    for k, (ox, oy, oz, yaw, wd, ht) in enumerate(cards):
        c = boat_ue._add(bp, "Root", unreal.StaticMeshComponent, "Flame%d" % k)
        c.set_editor_property("static_mesh", plane)
        c.set_editor_property("relative_location", unreal.Vector(ox, oy, oz))
        c.set_editor_property("relative_rotation", unreal.Rotator(90.0, 0.0, yaw))
        c.set_editor_property("relative_scale3d", unreal.Vector(wd, ht, 1.0))
        c.set_material(0, fire_m)
        c.set_collision_profile_name("NoCollision")
        c.set_editor_property("cast_shadow", False)
    for k in range(2):
        c = boat_ue._add(bp, "Root", unreal.StaticMeshComponent, "Smoke%d" % k)
        c.set_editor_property("static_mesh", plane)
        c.set_editor_property("relative_location", unreal.Vector(0, 0, 420.0 + 120.0 * k))
        c.set_editor_property("relative_rotation", unreal.Rotator(90.0, 0.0, 90.0 * k + 20.0))
        c.set_editor_property("relative_scale3d", unreal.Vector(4.0, 5.0, 1.0))
        c.set_material(0, smoke_m)
        c.set_collision_profile_name("NoCollision")
        c.set_editor_property("cast_shadow", False)
    lt = boat_ue._add(bp, "Root", unreal.PointLightComponent, "Glow")
    lt.set_editor_property("relative_location", unreal.Vector(0, 0, 150.0))
    lt.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
    lt.set_editor_property("intensity", 0.0)
    lt.set_editor_property("light_color", unreal.Color(r=255, g=128, b=40, a=255))
    lt.set_editor_property("attenuation_radius", 1800.0)
    lt.set_editor_property("cast_shadows", True)
    snd = boat_ue._add(bp, "Root", unreal.AudioComponent, "Crackle")
    snd.set_editor_property("sound", sound)
    snd.set_editor_property("auto_activate", False)
    have = [str(v) for v in BT.list_variables(bp)]
    for n, t in (("On", "bool"), ("Level", "float"), ("Seed", "float")):
        if n not in have:
            BT.add_variable(bp, n, t)
    BT.compile_blueprint(bp)
    unreal.get_default_object(bp.generated_class()).set_editor_property("tags", ["Fire"])
    return bp, traffic_ue._put(bp, "EventGraph", "fire/EventGraph.dsl")


def run():
    tex, w = assets()
    fm = fire_material(tex)
    sm = smoke_material(tex)
    bp, st = blueprint(fm, sm, w)
    EAL.save_loaded_asset(bp)
    return st
