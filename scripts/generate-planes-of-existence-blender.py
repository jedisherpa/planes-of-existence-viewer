import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector


OUTPUT_NAME = "planes-of-existence"
RANDOM_SEED = 12


def rgba(hex_value, alpha=1.0):
    hex_value = hex_value.lstrip("#")
    return (
        int(hex_value[0:2], 16) / 255.0,
        int(hex_value[2:4], 16) / 255.0,
        int(hex_value[4:6], 16) / 255.0,
        alpha,
    )


def set_input(node, names, value):
    for name in names:
        socket = node.inputs.get(name)
        if socket is not None:
            socket.default_value = value
            return


def vector(value):
    return value if isinstance(value, Vector) else Vector(value)


def lerp(start, end, factor):
    return start + (end - start) * factor


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)

    for datablocks in (
        bpy.data.meshes,
        bpy.data.curves,
        bpy.data.metaballs,
        bpy.data.cameras,
        bpy.data.lights,
        bpy.data.materials,
        bpy.data.images,
    ):
        for datablock in list(datablocks):
            if datablock.users == 0:
                datablocks.remove(datablock)

    for collection in list(bpy.data.collections):
        if collection.users == 0:
            bpy.data.collections.remove(collection)


def configure_scene():
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    available_engines = {item.identifier for item in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items}
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in available_engines else "BLENDER_EEVEE"
    scene.render.film_transparent = False
    scene.render.resolution_x = 1440
    scene.render.resolution_y = 2200
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"

    world = bpy.data.worlds["World"]
    world.use_nodes = True
    background = world.node_tree.nodes["Background"]
    background.inputs[0].default_value = rgba("070b1d", 1.0)
    background.inputs[1].default_value = 0.18


def move_to_collection(obj, collection):
    for existing in list(obj.users_collection):
        existing.objects.unlink(obj)
    collection.objects.link(obj)


def finalize_object(obj, name, collection, parent=None, material=None, smooth=True):
    obj.name = name
    if getattr(obj, "data", None) is not None and getattr(obj.data, "name", None):
        obj.data.name = f"{name}Mesh"

    move_to_collection(obj, collection)

    if parent is not None:
        obj.parent = parent
        obj.matrix_parent_inverse = parent.matrix_world.inverted()

    if material is not None and getattr(obj, "data", None) is not None and hasattr(obj.data, "materials"):
        obj.data.materials.clear()
        obj.data.materials.append(material)

    if smooth and getattr(obj, "data", None) is not None and hasattr(obj.data, "polygons"):
        for polygon in obj.data.polygons:
            polygon.use_smooth = True

    return obj


def apply_modifier(obj, modifier_name):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=modifier_name)


def create_collection(name, parent=None):
    collection = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(collection)
    else:
        parent.children.link(collection)
    return collection


def create_empty(name, collection, location=(0.0, 0.0, 0.0), parent=None, display_type="PLAIN_AXES", size=0.5):
    empty = bpy.data.objects.new(name, None)
    empty.location = vector(location)
    empty.empty_display_type = display_type
    empty.empty_display_size = size
    collection.objects.link(empty)
    if parent is not None:
        empty.parent = parent
        empty.matrix_parent_inverse = parent.matrix_world.inverted()
    return empty


def create_material(name, color_hex, metallic=0.0, roughness=0.4, alpha=1.0, transmission=0.0, ior=1.45, emission_hex=None, emission_strength=0.0):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    material.blend_method = "BLEND" if alpha < 1.0 or transmission > 0.0 else "OPAQUE"
    if hasattr(material, "shadow_method"):
        material.shadow_method = "HASHED" if alpha < 1.0 or transmission > 0.0 else "OPAQUE"

    principled = material.node_tree.nodes["Principled BSDF"]
    set_input(principled, ["Base Color"], rgba(color_hex, alpha))
    set_input(principled, ["Alpha"], alpha)
    set_input(principled, ["Metallic"], metallic)
    set_input(principled, ["Roughness"], roughness)
    set_input(principled, ["IOR"], ior)
    set_input(principled, ["Transmission Weight", "Transmission"], transmission)
    set_input(principled, ["Specular IOR Level", "Specular"], 0.58)
    set_input(principled, ["Coat Weight", "Clearcoat"], 0.18)

    if emission_hex:
        set_input(principled, ["Emission Color", "Emission"], rgba(emission_hex, 1.0))
        set_input(principled, ["Emission Strength"], emission_strength)

    return material


def make_materials():
    return {
        "gold": create_material("Gold", "d7a43a", metallic=0.96, roughness=0.24),
        "aged_gold": create_material("AgedGold", "a06f20", metallic=0.92, roughness=0.34),
        "deep_gold": create_material("DeepGold", "8b6320", metallic=0.92, roughness=0.42),
        "gold_glow": create_material("GoldGlow", "f1c96e", metallic=0.55, roughness=0.16, emission_hex="ffd97e", emission_strength=2.2),
        "white_glow": create_material("WhiteGlow", "f3f7ff", roughness=0.1, emission_hex="fffde3", emission_strength=4.2),
        "violet_glow": create_material("VioletGlow", "6f37d8", roughness=0.2, emission_hex="b98eff", emission_strength=1.6),
        "violet_core": create_material("VioletCore", "2d1f6a", roughness=0.22, emission_hex="854dff", emission_strength=1.2),
        "violet_band": create_material("VioletBand", "5e2ec2", roughness=0.18, alpha=0.4, transmission=0.2, emission_hex="b27fff", emission_strength=0.82),
        "violet_glass": create_material("VioletGlass", "8b52ff", roughness=0.12, alpha=0.22, transmission=0.74, emission_hex="ba92ff", emission_strength=0.45),
        "violet_mist": create_material("VioletMist", "d9c2ff", roughness=0.1, alpha=0.12, transmission=0.32, emission_hex="a67eff", emission_strength=0.24),
        "stair_glow": create_material("StairGlow", "f1cb74", metallic=0.74, roughness=0.1, emission_hex="ffe38f", emission_strength=3.1),
        "causal_glass": create_material("CausalGlass", "dceeff", roughness=0.03, alpha=0.08, transmission=0.98, ior=1.2, emission_hex="dceeff", emission_strength=0.1),
        "causal_line": create_material("CausalLine", "edf5ff", roughness=0.08, emission_hex="f6fdff", emission_strength=2.8),
        "causal_veil": create_material("CausalVeil", "e6f2ff", roughness=0.04, alpha=0.05, transmission=0.5, emission_hex="eef7ff", emission_strength=0.08),
        "warm_glass": create_material("WarmGlass", "f3d9ae", roughness=0.1, alpha=0.14, transmission=0.78, emission_hex="ffe3a3", emission_strength=0.12),
        "crystal": create_material("Crystal", "d8c3ff", roughness=0.12, alpha=0.36, transmission=0.86, ior=1.52, emission_hex="e8d6ff", emission_strength=0.45),
        "terrain": create_material("Terrain", "674420", roughness=0.95),
        "terrain_peak": create_material("TerrainPeak", "9e6d32", roughness=0.9),
        "terrain_haze": create_material("TerrainHaze", "f0c16b", roughness=0.22, alpha=0.5, transmission=0.08, emission_hex="ffcc72", emission_strength=2.0),
        "forest": create_material("Forest", "263322", roughness=0.98),
        "trunk": create_material("Trunk", "473019", roughness=0.98),
        "temple_stone": create_material("TempleStone", "6d5340", roughness=0.9),
        "window_glow": create_material("WindowGlow", "f7c66a", roughness=0.18, emission_hex="ffd274", emission_strength=3.4),
        "river": create_material("River", "53adff", roughness=0.18, alpha=0.82, transmission=0.25, emission_hex="8cc7ff", emission_strength=0.8),
        "sun": create_material("Sun", "ffb13b", roughness=0.08, emission_hex="ffb13b", emission_strength=8.0),
        "apex_ray": create_material("ApexRay", "fff7d3", roughness=0.04, emission_hex="fff9de", emission_strength=5.2),
        "shadow_robe": create_material("ShadowRobe", "120f16", roughness=0.84),
        "void": create_material("VoidDisc", "07070a", roughness=0.08),
    }


def add_uv_sphere(name, collection, location, radius, material=None, parent=None, segments=48, rings=24, smooth=True):
    bpy.ops.mesh.primitive_uv_sphere_add(
        radius=radius,
        location=vector(location),
        segments=segments,
        ring_count=rings,
    )
    return finalize_object(bpy.context.active_object, name, collection, parent=parent, material=material, smooth=smooth)


def add_ico_sphere(name, collection, location, radius, material=None, parent=None, subdivisions=3, smooth=True):
    bpy.ops.mesh.primitive_ico_sphere_add(
        radius=radius,
        location=vector(location),
        subdivisions=subdivisions,
    )
    return finalize_object(bpy.context.active_object, name, collection, parent=parent, material=material, smooth=smooth)


def add_cube(name, collection, location, scale, material=None, parent=None, rotation=(0.0, 0.0, 0.0), smooth=True):
    bpy.ops.mesh.primitive_cube_add(location=vector(location), rotation=rotation)
    obj = bpy.context.active_object
    obj.scale = scale
    return finalize_object(obj, name, collection, parent=parent, material=material, smooth=smooth)


def add_cylinder(name, collection, location, radius, depth, material=None, parent=None, rotation=(0.0, 0.0, 0.0), vertices=32, smooth=True):
    bpy.ops.mesh.primitive_cylinder_add(
        radius=radius,
        depth=depth,
        location=vector(location),
        rotation=rotation,
        vertices=vertices,
    )
    return finalize_object(bpy.context.active_object, name, collection, parent=parent, material=material, smooth=smooth)


def add_cone(name, collection, location, radius, depth, material=None, parent=None, rotation=(0.0, 0.0, 0.0), vertices=32, smooth=True):
    bpy.ops.mesh.primitive_cone_add(
        radius1=radius,
        radius2=0.0,
        depth=depth,
        location=vector(location),
        rotation=rotation,
        vertices=vertices,
    )
    return finalize_object(bpy.context.active_object, name, collection, parent=parent, material=material, smooth=smooth)


def add_torus(name, collection, location, major_radius, minor_radius, material=None, parent=None, rotation=(0.0, 0.0, 0.0), smooth=True):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major_radius,
        minor_radius=minor_radius,
        location=vector(location),
        rotation=rotation,
        major_segments=72,
        minor_segments=20,
    )
    return finalize_object(bpy.context.active_object, name, collection, parent=parent, material=material, smooth=smooth)


def add_plane(name, collection, location, size, material=None, parent=None, rotation=(0.0, 0.0, 0.0), smooth=True):
    bpy.ops.mesh.primitive_plane_add(size=size, location=vector(location), rotation=rotation)
    return finalize_object(bpy.context.active_object, name, collection, parent=parent, material=material, smooth=smooth)


def add_disc(name, collection, location, radius, material=None, parent=None, rotation=(math.pi / 2, 0.0, 0.0), vertices=48, depth=0.06):
    return add_cylinder(
        name,
        collection,
        location,
        radius=radius,
        depth=depth,
        material=material,
        parent=parent,
        rotation=rotation,
        vertices=vertices,
    )


def duplicate_object(obj, name, collection, material=None, parent=None):
    duplicate = obj.copy()
    duplicate.data = obj.data.copy()
    collection.objects.link(duplicate)
    duplicate.location = obj.location.copy()
    duplicate.rotation_euler = obj.rotation_euler.copy()
    duplicate.scale = obj.scale.copy()
    return finalize_object(duplicate, name, collection, parent=parent, material=material, smooth=True)


def create_cylinder_between(name, collection, start, end, radius, material=None, parent=None, vertices=16):
    start = vector(start)
    end = vector(end)
    direction = end - start
    length = direction.length
    if length == 0:
        return None

    midpoint = start + direction * 0.5
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=length, location=midpoint, vertices=vertices)
    obj = bpy.context.active_object
    obj.rotation_euler = direction.to_track_quat("Z", "Y").to_euler()
    return finalize_object(obj, name, collection, parent=parent, material=material, smooth=True)


def trim_sphere(obj, keep_top_half=True):
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)

    cut = []
    for vert in bm.verts:
        if keep_top_half and vert.co.z < 0.0:
            cut.append(vert)
        elif not keep_top_half and vert.co.z > 0.0:
            cut.append(vert)

    bmesh.ops.delete(bm, geom=cut, context="VERTS")
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def create_terrain(name, collection, location, radius, material, peak_material, parent=None):
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=60, y_subdivisions=60, size=radius, location=vector(location))
    obj = bpy.context.active_object
    mesh = obj.data

    bm = bmesh.new()
    bm.from_mesh(mesh)
    for vert in bm.verts:
        x = vert.co.x
        y = vert.co.y
        distance = math.sqrt((x / radius) ** 2 + (y / radius) ** 2)
        ridge = math.sin(x * 1.8) * 0.18 + math.cos(y * 1.25) * 0.12
        mountain_bias = max(0.0, distance - 0.42) * 1.8
        river_cut = math.exp(-((x + y * 0.65) ** 2) * 0.45) * 0.42
        vert.co.z = ridge + mountain_bias - river_cut - distance * 0.22

    bm.to_mesh(mesh)
    bm.free()

    obj.scale = (1.05, 1.05, 1.0)
    finalized = finalize_object(obj, name, collection, parent=parent, material=material, smooth=True)

    if finalized.data.materials:
        finalized.data.materials.append(peak_material)
        color_layer = finalized.data.color_attributes.new(name="terrain_mask", type="BYTE_COLOR", domain="POINT")
        for index, vertex in enumerate(finalized.data.vertices):
            strength = max(0.0, min(1.0, (vertex.co.z + 0.15) * 0.65))
            color_layer.data[index].color = (strength, strength, strength, 1.0)

    return finalized


def add_simple_gear(name, collection, location, radius, depth, teeth, material=None, parent=None):
    core = add_cylinder(f"{name}Core", collection, location, radius=radius, depth=depth, material=material, parent=parent, vertices=48)
    tooth_radius = radius + 0.16
    for index in range(teeth):
        angle = index * (math.tau / teeth)
        tooth_location = vector(location) + Vector((math.cos(angle) * tooth_radius, math.sin(angle) * tooth_radius, 0.0))
        tooth = add_cube(
            f"{name}Tooth{index + 1}",
            collection,
            tooth_location,
            scale=(0.12, 0.18, depth * 0.38),
            rotation=(0.0, 0.0, angle),
            material=material,
            parent=parent,
            smooth=False,
        )
        tooth.parent = parent or core
    return core


def add_house(name, collection, location, width, depth, height, materials, parent=None):
    body = add_cube(
        f"{name}Body",
        collection,
        location,
        scale=(width * 0.5, depth * 0.5, height * 0.5),
        material=materials["temple_stone"],
        parent=parent,
        smooth=False,
    )
    roof = add_cone(
        f"{name}Roof",
        collection,
        vector(location) + Vector((0.0, 0.0, height * 0.62)),
        radius=max(width, depth) * 0.64,
        depth=height * 0.8,
        vertices=4,
        material=materials["deep_gold"],
        parent=parent,
        rotation=(0.0, 0.0, math.pi / 4),
        smooth=False,
    )
    roof.scale.y *= depth / max(width, depth)
    add_uv_sphere(
        f"{name}WindowGlow",
        collection,
        vector(location) + Vector((0.0, -depth * 0.38, height * 0.08)),
        radius=min(width, depth) * 0.18,
        material=materials["window_glow"],
        parent=parent,
        segments=12,
        rings=8,
    )
    return body


def add_tree(name, collection, location, height, materials, parent=None):
    trunk = add_cylinder(
        f"{name}Trunk",
        collection,
        vector(location) + Vector((0.0, 0.0, height * 0.16)),
        radius=height * 0.05,
        depth=height * 0.32,
        material=materials["trunk"],
        parent=parent,
        vertices=12,
        smooth=False,
    )
    canopy = add_cone(
        f"{name}Canopy",
        collection,
        vector(location) + Vector((0.0, 0.0, height * 0.52)),
        radius=height * 0.22,
        depth=height * 0.72,
        material=materials["forest"],
        parent=parent,
        vertices=6,
    )
    canopy.scale.x *= 0.88
    canopy.scale.y *= 0.88
    return trunk


def add_river_path(name_prefix, collection, points, radius, material, parent=None):
    for index in range(len(points) - 1):
        create_cylinder_between(
            f"{name_prefix}Segment{index + 1}",
            collection,
            points[index],
            points[index + 1],
            radius=radius * lerp(0.82, 1.08, index / max(1, len(points) - 2)),
            material=material,
            parent=parent,
            vertices=18,
        )
    for index, point in enumerate(points):
        add_disc(
            f"{name_prefix}Pool{index + 1}",
            collection,
            point,
            radius=radius * lerp(1.0, 1.25, index / max(1, len(points) - 1)),
            material=material,
            parent=parent,
        )


def flower_centers(ring_radius, circle_radius):
    centers = [Vector((0.0, 0.0, 0.0))]
    for index in range(6):
        angle = index * (math.tau / 6.0)
        centers.append(
            Vector((math.cos(angle) * (ring_radius + circle_radius * 0.08), 0.0, math.sin(angle) * (ring_radius + circle_radius * 0.08)))
        )
    return centers


def build_gross_plane(collection, parent, materials):
    gross = create_empty("GrossPlane", collection, location=(0.0, 0.0, 0.0), parent=parent, display_type="SPHERE", size=0.8)

    add_torus(
        "GrossBaseRing",
        collection,
        (0.0, 0.0, -0.2),
        major_radius=5.45,
        minor_radius=0.7,
        material=materials["aged_gold"],
        parent=gross,
        rotation=(math.pi / 2, 0.0, 0.0),
    )
    add_torus(
        "GrossOuterBaseLip",
        collection,
        (0.0, 0.0, -0.34),
        major_radius=6.0,
        minor_radius=0.16,
        material=materials["deep_gold"],
        parent=gross,
        rotation=(math.pi / 2, 0.0, 0.0),
    )
    add_torus(
        "GrossInnerBaseRing",
        collection,
        (0.0, 0.0, -0.08),
        major_radius=4.48,
        minor_radius=0.16,
        material=materials["gold"],
        parent=gross,
        rotation=(math.pi / 2, 0.0, 0.0),
    )
    add_torus(
        "GrossOrbitalRing",
        collection,
        (0.0, 0.0, 2.2),
        major_radius=4.75,
        minor_radius=0.08,
        material=materials["gold_glow"],
        parent=gross,
        rotation=(math.pi / 2, 0.0, 0.0),
    )
    add_disc(
        "GrossLandscapePlate",
        collection,
        (0.0, 0.0, 0.26),
        radius=4.38,
        material=materials["deep_gold"],
        parent=gross,
    )

    for index, offset in enumerate(((-2.8, -1.6, -0.78), (2.4, -0.8, -0.82), (-1.0, 2.4, -0.86), (2.9, 1.9, -0.76), (0.1, -3.28, -0.62), (-3.5, 0.2, -0.7))):
        add_simple_gear(
            f"GrossGear{index + 1}",
            collection,
            offset,
            radius=(0.62 if index % 2 == 0 else 0.48) + (0.16 if index >= 4 else 0.0),
            depth=0.3 if index < 4 else 0.36,
            teeth=(14 if index % 2 == 0 else 12) + (2 if index >= 4 else 0),
            material=materials["gold"] if index < 4 else materials["aged_gold"],
            parent=gross,
        )

    for index in range(8):
        angle = index * (math.tau / 8.0)
        create_cylinder_between(
            f"GrossBaseSpoke{index + 1}",
            collection,
            Vector((math.cos(angle) * 4.58, math.sin(angle) * 4.58, -0.08)),
            Vector((math.cos(angle) * 5.66, math.sin(angle) * 5.66, -0.22)),
            radius=0.065,
            material=materials["gold"],
            parent=gross,
        )

    shell = add_ico_sphere("GrossDomeGlass", collection, (0.0, 0.0, 2.05), radius=4.7, material=materials["warm_glass"], parent=gross, subdivisions=3)
    trim_sphere(shell, keep_top_half=True)
    frame = duplicate_object(shell, "GrossDomeFrame", collection, material=materials["gold"], parent=gross)
    wireframe = frame.modifiers.new(name="Wireframe", type="WIREFRAME")
    wireframe.thickness = 0.05
    wireframe.use_replace = True
    apply_modifier(frame, wireframe.name)

    add_uv_sphere(
        "GrossAtmosphereGlow",
        collection,
        (0.0, 0.25, 1.85),
        radius=4.1,
        material=materials["terrain_haze"],
        parent=gross,
        segments=40,
        rings=20,
    )
    add_uv_sphere(
        "GrossSkyBloom",
        collection,
        (0.0, 0.6, 2.15),
        radius=3.46,
        material=materials["terrain_haze"],
        parent=gross,
        segments=32,
        rings=18,
    )

    create_terrain(
        "GrossTerrain",
        collection,
        (0.0, 0.0, 0.8),
        radius=3.7,
        material=materials["terrain"],
        peak_material=materials["terrain_peak"],
        parent=gross,
    )
    mountain_specs = [
        ((-2.55, 1.4, 1.5), 0.92, 2.55),
        ((-1.05, 2.15, 1.35), 0.76, 2.2),
        ((1.2, 2.3, 1.2), 0.84, 2.35),
        ((2.7, 1.35, 1.45), 0.98, 2.7),
    ]
    for index, (location, radius, depth) in enumerate(mountain_specs):
        peak = add_cone(
            f"GrossPeak{index + 1}",
            collection,
            location,
            radius=radius,
            depth=depth,
            material=materials["terrain_peak"],
            parent=gross,
            rotation=(0.0, 0.0, random.uniform(-0.2, 0.2)),
            vertices=7,
        )
        peak.scale.x *= 1.08
        peak.scale.y *= 0.84

    river_points = [
        Vector((0.0, 3.05, 0.96)),
        Vector((-0.1, 2.3, 0.84)),
        Vector((0.32, 1.2, 0.74)),
        Vector((0.12, 0.15, 0.6)),
        Vector((0.46, -1.25, 0.52)),
        Vector((0.18, -2.45, 0.44)),
        Vector((0.0, -3.32, 0.38)),
    ]
    add_river_path("GrossRiver", collection, river_points, radius=0.18, material=materials["river"], parent=gross)

    add_plane(
        "RiverBand",
        collection,
        (0.24, -1.4, 0.42),
        size=1.7,
        rotation=(1.34, 0.1, -0.34),
        material=materials["river"],
        parent=gross,
    )
    add_cylinder(
        "GrossHorizonGlow",
        collection,
        (0.0, 3.0, 1.22),
        radius=1.78,
        depth=0.08,
        material=materials["terrain_haze"],
        parent=gross,
        rotation=(math.pi / 2, 0.0, 0.0),
        vertices=48,
    )
    add_uv_sphere("GrossSun", collection, (0.0, 3.22, 1.18), radius=0.76, material=materials["sun"], parent=gross, segments=32, rings=16)
    add_torus(
        "GrossSunHalo",
        collection,
        (0.0, 3.22, 1.18),
        major_radius=1.38,
        minor_radius=0.06,
        material=materials["sun"],
        parent=gross,
        rotation=(math.pi / 2, 0.0, 0.0),
    )

    house_specs = [
        ((-2.35, -1.9, 0.72), 0.34, 0.28, 0.42),
        ((-1.9, -2.25, 0.64), 0.26, 0.22, 0.32),
        ((2.18, -1.55, 0.74), 0.32, 0.26, 0.4),
    ]
    for index, (location, width, depth, height) in enumerate(house_specs):
        add_house(f"GrossHouse{index + 1}", collection, location, width, depth, height, materials, parent=gross)

    for index, position in enumerate(((-2.85, -0.85, 0.62), (-2.42, -1.1, 0.58), (-1.75, -1.55, 0.56), (2.62, -0.92, 0.64), (2.24, -1.22, 0.6), (1.72, -1.72, 0.58))):
        add_tree(f"GrossTree{index + 1}", collection, position, height=0.42 + (index % 2) * 0.08, materials=materials, parent=gross)

    add_simple_gear("GrossRiverMechanism", collection, (0.0, -3.38, 0.48), radius=1.18, depth=0.28, teeth=18, material=materials["gold"], parent=gross)
    add_disc(
        "GrossRiverMechanismInner",
        collection,
        (0.0, -3.38, 0.48),
        radius=0.62,
        material=materials["deep_gold"],
        parent=gross,
    )

    for index in range(6):
        angle = index * (math.tau / 6.0)
        pillar_location = Vector((math.cos(angle) * 5.1, math.sin(angle) * 5.1, -0.18))
        add_cylinder(
            f"GrossSupport{index + 1}",
            collection,
            pillar_location,
            radius=0.1,
            depth=0.82,
            material=materials["gold"],
            parent=gross,
        )

    return gross


def build_subtle_plane(collection, parent, materials):
    subtle = create_empty("SubtlePlane", collection, location=(0.0, 0.0, 10.4), parent=parent, display_type="SPHERE", size=0.8)

    add_uv_sphere("SubtleCore", collection, (0.0, 0.0, 10.4), radius=2.48, material=materials["violet_core"], parent=subtle, segments=48, rings=24)
    add_uv_sphere("SubtlePulse", collection, (0.0, 0.0, 10.4), radius=1.34, material=materials["white_glow"], parent=subtle, segments=36, rings=18)
    add_uv_sphere("SubtleMist", collection, (0.0, 0.0, 10.4), radius=3.18, material=materials["violet_mist"], parent=subtle, segments=42, rings=22)
    add_uv_sphere("SubtleShell", collection, (0.0, 0.0, 10.4), radius=3.62, material=materials["violet_glass"], parent=subtle, segments=48, rings=24)
    add_torus(
        "SubtleOrbitalRing",
        collection,
        (0.0, 0.0, 10.4),
        major_radius=4.15,
        minor_radius=0.08,
        material=materials["gold_glow"],
        parent=subtle,
        rotation=(math.pi / 2, 0.0, 0.0),
    )

    for index, radius in enumerate((0.92, 1.42, 1.96, 2.46)):
        add_torus(
            f"SubtleEnergyRing{index + 1}",
            collection,
            (0.0, -0.08 if index % 2 == 0 else 0.1, 10.34 + (index - 1.5) * 0.26),
            major_radius=radius,
            minor_radius=0.035 if index != 1 else 0.045,
            material=materials["gold_glow"] if index == 1 else materials["violet_band"],
            parent=subtle,
            rotation=(math.pi / 2, 0.14 * index, index * 0.38),
        )

    add_torus(
        "SubtleHaloVertical",
        collection,
        (0.0, 0.0, 10.4),
        major_radius=2.55,
        minor_radius=0.04,
        material=materials["white_glow"],
        parent=subtle,
        rotation=(0.42, 0.14, 0.26),
    )
    for index, (location, radius, rotation) in enumerate(
        (
            ((0.0, -0.18, 10.48), 1.18, (1.02, 0.0, 0.08)),
            ((0.0, -0.12, 10.55), 1.82, (0.92, 0.22, 0.46)),
            ((0.0, -0.18, 10.28), 2.46, (0.8, -0.18, -0.32)),
        )
    ):
        add_torus(
            f"SubtleVortexBand{index + 1}",
            collection,
            location,
            major_radius=radius,
            minor_radius=0.07 if index == 0 else 0.05,
            material=materials["violet_glow"],
            parent=subtle,
            rotation=rotation,
        )

    add_cylinder(
        "SubtleAxisBeam",
        collection,
        (0.0, -0.12, 10.45),
        radius=0.08,
        depth=3.9,
        material=materials["white_glow"],
        parent=subtle,
    )

    crystal_positions = [
        (2.46, -2.08, 10.08),
        (2.96, -2.42, 10.86),
        (1.86, -1.84, 9.52),
        (-2.28, 1.82, 10.84),
        (-1.36, 2.18, 9.72),
    ]
    for index, location in enumerate(crystal_positions):
        crystal = add_cone(
            f"CrystalShard{index + 1}",
            collection,
            location,
            radius=0.42 + index * 0.03 if index < 3 else 0.28 + index * 0.02,
            depth=2.4 + (index % 2) * 0.6 if index < 3 else 1.52 + (index % 2) * 0.36,
            vertices=6,
            material=materials["crystal"],
            parent=subtle,
            rotation=(random.uniform(0.3, 1.2), random.uniform(-0.8, 0.8), random.uniform(0.0, math.tau)),
        )
        crystal.scale.x *= 0.68 if index < 3 else 0.82
        crystal.scale.y *= 0.88

    for index, position in enumerate(((-0.8, -0.22, 10.2), (0.78, -0.2, 10.62), (-0.4, 0.12, 10.95))):
        add_uv_sphere(
            f"SubtleInnerSpark{index + 1}",
            collection,
            position,
            radius=0.16 + index * 0.05,
            material=materials["white_glow"],
            parent=subtle,
            segments=18,
            rings=10,
        )

    return subtle


def circle_points(radius, count, z, phase=0.0):
    points = []
    for index in range(count):
        angle = phase + index * (math.tau / count)
        points.append(Vector((math.cos(angle) * radius, math.sin(angle) * radius, z)))
    return points


def build_causal_plane(collection, parent, materials):
    causal = create_empty("CausalPlane", collection, location=(0.0, 0.0, 18.6), parent=parent, display_type="SPHERE", size=0.8)

    add_uv_sphere("CausalShell", collection, (0.0, 0.0, 18.6), radius=5.52, material=materials["causal_glass"], parent=causal, segments=48, rings=24)
    add_uv_sphere("CausalInnerAura", collection, (0.0, 0.0, 18.6), radius=4.82, material=materials["causal_veil"], parent=causal, segments=42, rings=20)
    add_torus(
        "CausalOrbitalRing",
        collection,
        (0.0, 0.0, 18.6),
        major_radius=5.58,
        minor_radius=0.08,
        material=materials["gold_glow"],
        parent=causal,
        rotation=(math.pi / 2, 0.0, 0.0),
    )
    flower_radius = 1.18
    flower_ring = 1.18
    flower_layer = []
    for index, center in enumerate(flower_centers(flower_ring, flower_radius)):
        world_center = center + Vector((0.0, -0.06, 18.85))
        flower_layer.append(world_center)
        add_torus(
            f"CausalFlowerRing{index + 1}",
            collection,
            world_center,
            major_radius=flower_radius,
            minor_radius=0.016,
            material=materials["causal_line"],
            parent=causal,
            rotation=(math.pi / 2, 0.0, 0.0),
        )

    for index in range(6):
        create_cylinder_between(
            f"CausalPetalLink{index + 1}",
            collection,
            flower_layer[0],
            flower_layer[index + 1],
            radius=0.012,
            material=materials["causal_line"],
            parent=causal,
        )

    add_torus(
        "CausalGeometryOuter",
        collection,
        (0.0, 0.02, 18.85),
        major_radius=2.72,
        minor_radius=0.022,
        material=materials["causal_line"],
        parent=causal,
        rotation=(math.pi / 2, 0.0, 0.0),
    )
    add_torus(
        "CausalGeometryInner",
        collection,
        (0.0, 0.0, 18.85),
        major_radius=1.34,
        minor_radius=0.018,
        material=materials["causal_line"],
        parent=causal,
        rotation=(math.pi / 2, 0.0, 0.0),
    )
    add_torus(
        "CausalGeometryVertical",
        collection,
        (0.0, 0.0, 18.85),
        major_radius=2.12,
        minor_radius=0.018,
        material=materials["causal_line"],
        parent=causal,
        rotation=(0.32, 0.0, 0.0),
    )

    veil_points = [
        Vector((-2.8, 0.0, 16.2)),
        Vector((0.0, 0.0, 22.4)),
        Vector((2.8, 0.0, 16.2)),
    ]
    for index in range(2):
        create_cylinder_between(
            f"CausalAscendingLine{index + 1}",
            collection,
            veil_points[index],
            veil_points[index + 1],
            radius=0.014,
            material=materials["causal_line"],
            parent=causal,
        )

    return causal


def build_apex(collection, parent, materials):
    apex = create_empty("ApexCouncil12", collection, location=(0.2, 0.0, 28.6), parent=parent, display_type="CUBE", size=0.8)

    add_cylinder(
        "EclipseDisc",
        collection,
        (0.2, 0.0, 28.6),
        radius=1.48,
        depth=0.16,
        material=materials["void"],
        parent=apex,
        rotation=(math.pi / 2, 0.0, 0.0),
        vertices=72,
    )
    add_torus(
        "EclipseCorona",
        collection,
        (0.2, 0.0, 28.6),
        major_radius=2.28,
        minor_radius=0.16,
        material=materials["white_glow"],
        parent=apex,
        rotation=(math.pi / 2, 0.0, 0.0),
    )
    add_torus(
        "EclipseInnerCorona",
        collection,
        (0.2, 0.0, 28.6),
        major_radius=1.88,
        minor_radius=0.07,
        material=materials["gold_glow"],
        parent=apex,
        rotation=(math.pi / 2, 0.0, 0.0),
    )
    add_torus(
        "EclipseOuterHalo",
        collection,
        (0.2, 0.0, 28.6),
        major_radius=2.92,
        minor_radius=0.04,
        material=materials["gold_glow"],
        parent=apex,
        rotation=(0.34, 0.0, 0.0),
    )
    for index in range(14):
        angle = index * (math.tau / 14.0)
        inner = Vector((math.cos(angle) * 1.94 + 0.2, 0.0, math.sin(angle) * 1.94 + 28.6))
        outer = Vector((math.cos(angle) * lerp(2.86, 3.62, (index % 3) / 2.0) + 0.2, 0.0, math.sin(angle) * lerp(2.86, 3.62, (index % 3) / 2.0) + 28.6))
        create_cylinder_between(
            f"EclipseRay{index + 1}",
            collection,
            inner,
            outer,
            radius=0.028 if index % 2 == 0 else 0.018,
            material=materials["apex_ray"],
            parent=apex,
        )

    corners = [
        Vector((-2.4, 0.0, 26.0)),
        Vector((2.8, 0.0, 26.0)),
        Vector((2.8, 0.0, 31.2)),
        Vector((-2.4, 0.0, 31.2)),
    ]
    for index in range(4):
        create_cylinder_between(
            f"ApexFrame{index + 1}",
            collection,
            corners[index],
            corners[(index + 1) % 4],
            radius=0.038,
            material=materials["causal_line"],
            parent=apex,
        )
    rotated_corners = [
        Vector((0.2, 0.0, 25.68)),
        Vector((3.12, 0.0, 28.6)),
        Vector((0.2, 0.0, 31.52)),
        Vector((-2.72, 0.0, 28.6)),
    ]
    for index in range(4):
        create_cylinder_between(
            f"ApexDiamondFrame{index + 1}",
            collection,
            rotated_corners[index],
            rotated_corners[(index + 1) % 4],
            radius=0.026,
            material=materials["apex_ray"],
            parent=apex,
        )

    centers = [
        Vector((0.2, 0.0, 28.6)),
        Vector((0.2, 0.0, 30.7)),
        Vector((0.2, 0.0, 26.5)),
        Vector((-1.6, 0.0, 28.6)),
        Vector((2.0, 0.0, 28.6)),
        Vector((-1.08, 0.0, 29.88)),
        Vector((1.48, 0.0, 29.88)),
        Vector((-1.08, 0.0, 27.32)),
        Vector((1.48, 0.0, 27.32)),
    ]
    radii = [1.06, 1.02, 1.02, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0]
    for index, center in enumerate(centers):
        add_torus(
            f"ApexMetatronRing{index + 1}",
            collection,
            center,
            major_radius=radii[index],
            minor_radius=0.022,
            material=materials["causal_line"],
            parent=apex,
            rotation=(math.pi / 2, 0.0, 0.0),
        )

    for index in range(1, len(centers)):
        create_cylinder_between(
            f"ApexLink{index}",
            collection,
            centers[0],
            centers[index],
            radius=0.017,
            material=materials["causal_line"],
            parent=apex,
        )

    return apex


def build_staircase(collection, parent, materials):
    staircase = create_empty("GoldenStaircase", collection, location=(0.0, -0.25, 0.0), parent=parent, display_type="SINGLE_ARROW", size=0.8)

    anchors = [
        Vector((0.15, -0.42, 0.96)),
        Vector((2.36, -0.82, 5.4)),
        Vector((3.72, -0.72, 8.2)),
        Vector((2.8, -0.64, 11.45)),
        Vector((3.62, -0.58, 15.4)),
        Vector((2.54, -0.34, 20.35)),
        Vector((1.36, -0.24, 24.1)),
        Vector((0.52, -0.14, 28.92)),
    ]

    def stair_pose(progress):
        progress = max(0.0, min(1.0, progress))
        segment_count = len(anchors) - 1
        scaled = progress * segment_count
        segment = min(segment_count - 1, int(math.floor(scaled)))
        local_t = scaled - segment
        start = anchors[segment]
        end = anchors[segment + 1]
        base = start.lerp(end, local_t)
        direction = (end - start).normalized()
        side = Vector((-direction.y, direction.x, 0.0))
        wave = math.sin(progress * math.tau * 4.0) * 0.12
        landing = math.exp(-((progress - 0.31) / 0.05) ** 2) + math.exp(-((progress - 0.58) / 0.05) ** 2) + math.exp(-((progress - 0.82) / 0.045) ** 2)
        point = base + side * wave + Vector((0.0, 0.0, landing * 0.06))
        return point, direction

    step_count = 46
    stair_points = []
    for index in range(step_count):
        progress = index / (step_count - 1)
        point, direction = stair_pose(progress)
        angle = math.atan2(direction.y, direction.x)
        stair_points.append(point)
        add_cube(
            f"StairStep{index + 1}",
            collection,
            point,
            scale=(0.42 + math.exp(-((progress - 0.31) / 0.05) ** 2) * 0.16, 0.22, 0.08),
            material=materials["stair_glow"],
            parent=staircase,
            rotation=(0.18, 0.0, angle * 0.42),
            smooth=False,
        )

    for index, progress in enumerate((0.16, 0.39, 0.66, 0.87)):
        point, direction = stair_pose(progress)

        body = add_cone(
            f"RobedFigureBody{index + 1}",
            collection,
            point + Vector((0.0, 0.0, 0.18)),
            radius=0.22,
            depth=0.72,
            vertices=8,
            material=materials["shadow_robe"],
            parent=staircase,
            rotation=(0.0, 0.0, math.atan2(direction.y, direction.x) + math.pi / 2),
        )
        body.scale.x *= 0.8
        body.scale.y *= 0.8
        add_uv_sphere(
            f"RobedFigureHead{index + 1}",
            collection,
            point + Vector((0.0, 0.0, 0.6)),
            radius=0.11,
            material=materials["shadow_robe"],
            parent=staircase,
            segments=16,
            rings=8,
        )

    for index in range(len(stair_points) - 1):
        create_cylinder_between(
            f"StairLightSpine{index + 1}",
            collection,
            stair_points[index] + Vector((0.0, 0.0, 0.06)),
            stair_points[index + 1] + Vector((0.0, 0.0, 0.06)),
            radius=0.026,
            material=materials["white_glow"],
            parent=staircase,
            vertices=10,
        )

    return staircase


def build_orrery(collection, parent, materials):
    orrery = create_empty("OrreryMechanism", collection, location=(-9.5, -0.26, 12.6), parent=parent, display_type="ARROWS", size=0.8)

    add_simple_gear("OrreryCoreGear", collection, (-9.5, -0.26, 12.6), radius=1.08, depth=0.22, teeth=18, material=materials["gold"], parent=orrery)
    add_uv_sphere("OrreryCore", collection, (-9.5, -0.26, 12.6), radius=0.24, material=materials["white_glow"], parent=orrery, segments=20, rings=10)
    add_simple_gear("OrrerySideGear", collection, (-11.18, -1.44, 10.72), radius=0.54, depth=0.18, teeth=12, material=materials["aged_gold"], parent=orrery)
    add_simple_gear("OrreryLowerGear", collection, (-12.36, -2.84, 8.92), radius=0.82, depth=0.22, teeth=16, material=materials["deep_gold"], parent=orrery)

    ring_specs = [
        ((-9.5, -0.26, 12.6), 3.82, 0.08, (0.0, math.pi / 2.55, 0.0)),
        ((-9.5, -0.26, 12.6), 2.78, 0.06, (math.pi / 2.0, 0.0, 0.34)),
        ((-9.5, -0.26, 12.6), 2.06, 0.05, (0.9, 0.4, 1.0)),
        ((-9.5, -0.26, 12.6), 3.26, 0.03, (0.62, -0.4, 0.3)),
        ((-10.85, -1.58, 9.84), 2.36, 0.04, (0.3, 0.84, 0.12)),
    ]
    for index, (location, major_radius, minor_radius, rotation) in enumerate(ring_specs):
        add_torus(
            f"OrreryRing{index + 1}",
            collection,
            location,
            major_radius=major_radius,
            minor_radius=minor_radius,
            material=materials["gold_glow"] if index in (0, 4) else materials["gold"],
            parent=orrery,
            rotation=rotation,
        )

    satellite_positions = [
        Vector((-5.55, -0.3, 12.94)),
        Vector((-9.36, -0.16, 16.26)),
        Vector((-11.56, 1.12, 11.44)),
        Vector((-12.38, -2.18, 9.42)),
        Vector((-13.26, -3.34, 8.04)),
    ]
    for index, position in enumerate(satellite_positions):
        create_cylinder_between(
            f"OrreryArm{index + 1}",
            collection,
            (-9.5, -0.26, 12.6),
            position,
            radius=0.03,
            material=materials["gold"],
            parent=orrery,
        )
        add_uv_sphere(
            f"OrrerySatellite{index + 1}",
            collection,
            position,
            radius=0.16 + index * 0.04,
            material=materials["white_glow"] if index in (1, 4) else materials["gold_glow"],
            parent=orrery,
            segments=18,
            rings=10,
        )

    create_cylinder_between(
        "OrrerySupportArm",
        collection,
        (-12.36, -2.84, 8.92),
        (-10.92, -1.4, 10.4),
        radius=0.08,
        material=materials["deep_gold"],
        parent=orrery,
    )
    add_uv_sphere("OrreryBeacon", collection, (-13.78, -3.9, 7.38), radius=0.22, material=materials["apex_ray"], parent=orrery, segments=16, rings=10)
    create_cylinder_between(
        "OrreryBeaconArm",
        collection,
        (-12.8, -3.16, 8.24),
        (-13.78, -3.9, 7.38),
        radius=0.03,
        material=materials["gold_glow"],
        parent=orrery,
    )

    return orrery


def build_connective_arcs(collection, parent, materials):
    arcs = create_empty("CosmicArcs", collection, location=(0.0, 0.0, 12.0), parent=parent, display_type="CIRCLE", size=0.8)
    specs = [
        ((-1.65, 0.0, 12.72), 8.7, 0.024, (math.pi / 2, 0.18, 0.52)),
        ((1.0, 0.0, 16.1), 10.36, 0.019, (math.pi / 2, -0.24, -0.35)),
        ((0.4, 0.0, 18.4), 13.2, 0.016, (0.72, 0.24, 0.0)),
    ]
    for index, (location, major_radius, minor_radius, rotation) in enumerate(specs):
        add_torus(
            f"CosmicArc{index + 1}",
            collection,
            location,
            major_radius=major_radius,
            minor_radius=minor_radius,
            material=materials["gold"],
            parent=arcs,
            rotation=rotation,
        )
    return arcs


def create_camera(name, location, target, lens=65.0):
    camera_data = bpy.data.cameras.new(f"{name}Data")
    camera_data.lens = lens
    camera = bpy.data.objects.new(name, camera_data)
    camera.location = vector(location)
    bpy.context.scene.collection.objects.link(camera)
    direction = vector(target) - camera.location
    camera.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return camera


def create_area_light(name, location, rotation, energy, size, color_hex):
    light_data = bpy.data.lights.new(name=name, type="AREA")
    light_data.energy = energy
    light_data.shape = "RECTANGLE"
    light_data.size = size
    light_data.size_y = size * 0.7
    light_data.color = rgba(color_hex, 1.0)[:3]
    light = bpy.data.objects.new(name, light_data)
    light.location = vector(location)
    light.rotation_euler = rotation
    bpy.context.scene.collection.objects.link(light)
    return light


def create_point_light(name, location, energy, color_hex):
    light_data = bpy.data.lights.new(name=name, type="POINT")
    light_data.energy = energy
    light_data.color = rgba(color_hex, 1.0)[:3]
    light = bpy.data.objects.new(name, light_data)
    light.location = vector(location)
    bpy.context.scene.collection.objects.link(light)
    return light


def build_scene(root_collection, materials):
    root = create_empty("PlanesOfExistenceRoot", root_collection, location=(0.0, 0.0, 0.0), display_type="PLAIN_AXES", size=1.0)
    build_gross_plane(root_collection, root, materials)
    build_subtle_plane(root_collection, root, materials)
    build_causal_plane(root_collection, root, materials)
    build_apex(root_collection, root, materials)
    build_staircase(root_collection, root, materials)
    build_orrery(root_collection, root, materials)
    build_connective_arcs(root_collection, root, materials)
    return root


def main():
    argv = sys.argv
    args = argv[argv.index("--") + 1 :] if "--" in argv else []

    project_root = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
    output_glb = args[0] if len(args) > 0 else os.path.join(project_root, "public", "models", f"{OUTPUT_NAME}.glb")
    output_blend = args[1] if len(args) > 1 else os.path.join(project_root, "blender", f"{OUTPUT_NAME}.blend")

    os.makedirs(os.path.dirname(output_glb), exist_ok=True)
    os.makedirs(os.path.dirname(output_blend), exist_ok=True)

    random.seed(RANDOM_SEED)
    clear_scene()
    configure_scene()

    materials = make_materials()
    scene_collection = create_collection("PlanesOfExistence")
    build_scene(scene_collection, materials)

    create_area_light("PlanesKey", (0.0, -22.0, 18.0), (math.radians(58.0), 0.0, 0.0), 6800, 18.0, "ffe1ab")
    create_area_light("PlanesTop", (0.0, 0.0, 34.0), (math.radians(180.0), 0.0, 0.0), 5400, 16.0, "fff7d9")
    create_point_light("PlanesSubtleGlow", (0.0, -5.0, 11.0), 2000, "a87fff")
    create_point_light("PlanesSunGlow", (0.0, 4.2, 1.8), 1400, "ff9a3a")

    camera = create_camera("PlanesCamera", (0.0, -40.0, 18.0), (0.0, 0.0, 15.0), lens=70.0)
    bpy.context.scene.camera = camera

    bpy.ops.wm.save_as_mainfile(filepath=output_blend)
    bpy.ops.export_scene.gltf(
        filepath=output_glb,
        export_format="GLB",
        export_cameras=True,
        export_yup=True,
        export_apply=True,
        export_lights=True,
    )

    print(f"Wrote {output_blend}")
    print(f"Wrote {output_glb}")

    if not bpy.app.background:
        bpy.ops.wm.quit_blender()


if __name__ == "__main__":
    main()
