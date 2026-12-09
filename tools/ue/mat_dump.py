import bpy, sys
f = sys.argv[sys.argv.index("--") + 1]
bpy.ops.import_scene.gltf(filepath=f)
for o in bpy.data.objects:
    if o.type != "MESH": continue
    for m in o.data.materials:
        imgs = []
        if m and m.use_nodes:
            for n in m.node_tree.nodes:
                if n.type == "TEX_IMAGE" and n.image:
                    links = [l.to_socket.name + "@" + l.to_node.name for out in n.outputs for l in out.links]
                    imgs.append((n.image.name, n.image.size[:], links))
        print("MAT", o.name, len(o.data.vertices), m.name if m else None, getattr(m, "surface_render_method", ""), imgs)
