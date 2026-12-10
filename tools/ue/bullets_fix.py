"""Real bullets instead of the shooter template's foam darts: every weapon fires BP_ShooterProjectileBase, made fast
(400 m/s), straight (no gravity, no bounce), tiny and gone after 1.2 s. (The template's BP_ShooterProjectile_Bullet
overrides its mesh with a big yellow foam dart that bounced and lay on the road for 8 s.)
import bullets_fix as b; b.run()"""
import unreal

P = "/Game/Variant_Shooter/Blueprints/Pickups"


def run():
    base = unreal.load_asset(P + "/Projectiles/BP_ShooterProjectileBase")
    sub = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    for h in sub.k2_gather_subobject_data_for_blueprint(base):
        o = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(unreal.SubobjectDataBlueprintFunctionLibrary.get_data(h))
        if isinstance(o, unreal.ProjectileMovementComponent):
            for k, v in (("initial_speed", 40000.0), ("max_speed", 40000.0), ("should_bounce", False), ("projectile_gravity_scale", 0.0)):
                o.set_editor_property(k, v)
        elif isinstance(o, unreal.StaticMeshComponent):
            o.set_editor_property("relative_scale3d", unreal.Vector(0.04, 0.04, 0.04))
            o.set_editor_property("cast_shadow", False)
    unreal.get_default_object(base.generated_class()).set_editor_property("initial_life_span", 1.2)
    unreal.BlueprintEditorLibrary.compile_blueprint(base)
    unreal.EditorAssetLibrary.save_loaded_asset(base)
    out = {}
    for w in ("/BP_ShooterWeaponBase", "/Weapons/BP_ShooterWeapon_Pistol", "/Weapons/BP_ShooterWeapon_Rifle"):
        bp = unreal.load_asset(P + w)
        unreal.get_default_object(bp.generated_class()).set_editor_property("Bullet Class", base.generated_class())
        unreal.EditorAssetLibrary.save_loaded_asset(bp)
        out[w] = True
    return out
