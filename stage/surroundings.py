"""Ground, water, sky, sun and weather."""

from __future__ import annotations

import math

import bpy

from materials import add_finish
from nodes import Tree, use_globals


# -- the ground: one surface that knows when each spot changes ------------------
def _cobble(t: Tree, spot, band, g):
    cells = t.voronoi(spot, 5.6)
    edge = t.voronoi(spot, 5.6, "DISTANCE_TO_EDGE")[0]
    tone = t.palette(t.split(cells["Color"])[0], [(0.15, 0.135, 0.12), (0.105, 0.10, 0.098), (0.19, 0.165, 0.135), (0.13, 0.105, 0.085)])
    stone = t.mix(t.ramp(edge, 0.015, 0.07), (0.03, 0.026, 0.02), tone)
    flags, gap = t.bricks(spot, (0.25, 0.235, 0.205), (0.20, 0.19, 0.17), (0.05, 0.045, 0.04), 0.9, 0.62, 0.014)
    walk = t.under(band, 1.9)
    height = t.mix(walk, t.ramp(edge, 0.0, 0.16), t.sub(1.0, gap))
    return t.mix(walk, stone, flags), 0.78, height


def _asphalt(t: Tree, spot, band, g):
    speck = t.noise(spot, 38.0, 2.0)
    patch = t.ramp(t.noise(spot, 0.35, 4.0), 0.35, 0.7, 0.8, 1.25)
    road = t.mix(1.0, (0.052, 0.053, 0.056), t.join(patch, patch, patch), "MULTIPLY")
    xyz = t.split(spot)
    dash = t.mul(t.under(t.math("ABSOLUTE", t.sub(band, 4.55)), 0.06), t.under(t.math("FRACT", t.mul(xyz[1], 0.25)), 0.5))
    road = t.mix(t.mul(dash, 0.85), road, (0.62, 0.62, 0.60))
    slabs, gap = t.bricks(spot, (0.34, 0.33, 0.31), (0.29, 0.285, 0.27), (0.12, 0.115, 0.11), 0.8, 0.4, 0.01)
    walk = t.under(band, 2.7)
    kerb = t.under(t.math("ABSOLUTE", t.sub(band, 2.7)), 0.09)
    col = t.mix(kerb, t.mix(walk, road, slabs), (0.46, 0.45, 0.43))
    return col, 0.82, t.mix(walk, speck, t.sub(1.0, gap))


def _garden(t: Tree, spot, band, g):
    blade = t.noise(spot, 16.0, 4.0, 0.75)
    patch = t.noise(spot, 0.5, 3.0)
    grass = t.mix(t.ramp(blade, 0.3, 0.7), (0.065, 0.115, 0.022), (0.17, 0.26, 0.06))
    grass = t.mix(t.ramp(patch, 0.45, 0.75, 0.0, 0.6), grass, (0.16, 0.18, 0.055))
    pavers, gap = t.bricks(spot, (0.48, 0.41, 0.31), (0.40, 0.34, 0.26), (0.10, 0.12, 0.05), 0.5, 0.25, 0.02)
    wander = t.add(band, t.mul(t.sub(t.noise(spot, 0.09, 1.0), 0.5), 3.2))
    ring = t.math("PINGPONG", t.sub(wander, 3.05), 4.6)    # a path along the houses, and again further out
    path = t.under(ring, 1.5)
    return t.mix(path, grass, pavers), 0.85, t.mix(path, t.mul(blade, 2.5), t.sub(1.0, gap))


def _paving(t: Tree, spot, band, g):
    col, gap = t.bricks(spot, (0.36, 0.33, 0.29), (0.29, 0.27, 0.24), (0.07, 0.065, 0.06), 1.2, 0.6, 0.012)
    return col, 0.7, t.sub(1.0, gap)


GROUNDS = {"cobble": _cobble, "asphalt": _asphalt, "garden": _garden, "paving": _paving}


def ground_material(kinds: list[str], changes: int, object_seconds: list[float]):
    mat = bpy.data.materials.new("ts ground")
    if mat.node_tree is None:
        mat.use_nodes = True
    mat.node_tree.nodes.clear()
    t = Tree(mat.node_tree)
    g = use_globals(t)
    spot = t.node("ShaderNodeTexCoord").outputs["Object"]
    band = t.node("ShaderNodeAttribute", attribute_name="band").outputs["Fac"]
    made = {k: GROUNDS[k](t, spot, band, g) for k in dict.fromkeys(kinds)}
    colour, rough, height = made[kinds[0]]
    rag = t.add(t.mul(t.ramp(t.noise(spot, 0.9, 4.0, 0.65), 0.25, 0.75, soft=False), 0.7), t.mul(t.white(t.vec("SNAP", spot, (0.24, 0.24, 1.0))), 0.3))
    glow = 0.0
    for i in range(changes):                               # every spot is finished within its own window
        start = t.node("ShaderNodeAttribute", attribute_name=f"start{i}").outputs["Fac"]
        p = t.math("DIVIDE", t.sub(g["time"], start), object_seconds[i])
        late = t.mul(rag, 0.88)
        k = t.ramp(p, late, t.add(late, 0.1))
        near = t.mul(t.ramp(p, t.sub(late, 0.05), late), t.sub(1.0, t.ramp(p, late, t.add(late, 0.12))))
        colour2, rough2, height2 = made[kinds[(i + 1) % len(kinds)]]
        colour, height = t.mix(k, colour, colour2), t.mix(k, height, height2)
        rough = t.add(rough, t.mul(k, t.sub(rough2, rough)))
        glow = t.add(glow, near)
    puddle = t.mul(g["wet"], t.ramp(t.noise(spot, 0.45, 3.0), 0.42, 0.62, 0.35, 1.0))
    colour = t.mix(t.mul(puddle, 0.45), colour, t.mix(1.0, colour, (0.35, 0.35, 0.35), "MULTIPLY"))
    rough = t.sub(rough, t.mul(puddle, 0.62))
    normal = t.bump(height, 0.55, 0.025)
    shader = t.shiny(colour, rough, normal=normal, glow=(1.0, 0.70, 0.36), glow_strength=t.mul(glow, 0.9), specular=0.4)
    mat.node_tree.links.new(shader, t.node("ShaderNodeOutputMaterial").inputs["Surface"])
    add_finish(mat, False)
    mat.cycles.emission_sampling = "NONE"
    return mat


def water_material():
    mat = bpy.data.materials.new("ts water")
    if mat.node_tree is None:
        mat.use_nodes = True
    mat.node_tree.nodes.clear()
    t = Tree(mat.node_tree)
    g = use_globals(t)
    spot = t.node("ShaderNodeTexCoord").outputs["Object"]
    drift = t.vec("ADD", spot, t.join(t.mul(g["ripple_b"], 0.4), g["ripple_a"], 0.0))
    long = t.noise(t.vec("MULTIPLY", drift, (0.55, 1.0, 1.0)), 0.8, 2.0, 0.5, w=t.mul(g["ripple_a"], 0.9))
    small = t.noise(drift, 4.2, 3.0, 0.55, w=t.mul(g["ripple_a"], 2.2))
    calm = t.ramp(t.noise(spot, 0.12, 2.0), 0.35, 0.65, 0.25, 1.0)
    normal = t.bump(t.add(t.mul(long, 1.0), t.mul(t.mul(small, 0.2), calm)), 0.38, 0.12)
    shader = t.shiny(g["water_color"], 0.035, normal=normal, ior=1.333)
    mat.node_tree.links.new(shader, t.node("ShaderNodeOutputMaterial").inputs["Surface"])
    add_finish(mat, False)
    return mat


def grid(name: str, area, shot=None, material=None):
    """A flat grid. With a shot, each corner carries its own start time for every change."""
    nx = max(1, math.ceil((area.x1 - area.x0) / area.step))
    ny = max(1, math.ceil((area.y1 - area.y0) / area.step))
    verts = [(area.x0 + (area.x1 - area.x0) * i / nx, area.y0 + (area.y1 - area.y0) * j / ny, area.z)
             for j in range(ny + 1) for i in range(nx + 1)]
    faces = [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i) for j in range(ny) for i in range(nx)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    if shot:
        layers = {"band": [shot.world.band(x, y) for x, y, _ in verts]}
        for i, change in enumerate(shot.changes):
            layers[f"start{i}"] = [change.start_time(x, y) for x, y, _ in verts]
        for key, values in layers.items():
            mesh.attributes.new(key, "FLOAT", "POINT").data.foreach_set("value", values)
    if material:
        mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


# -- the sky -------------------------------------------------------------------
def make_sky(scene) -> None:
    world = bpy.data.worlds.new("ts sky")
    scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    world.node_tree.nodes.clear()
    t = Tree(world.node_tree)
    g = use_globals(t)
    ray = t.vec("NORMALIZE", t.node("ShaderNodeTexCoord").outputs["Generated"])
    up = t.split(ray)[2]
    high = t.math("MAXIMUM", up, 0.0)
    base = t.mix(t.math("POWER", high, 0.55), g["sky_horizon"], g["sky_zenith"])
    toward = t.math("MAXIMUM", t.vec("DOT_PRODUCT", ray, g["sun_dir"]), 0.0)
    flat = t.vec("SCALE", ray, scale=t.math("DIVIDE", 1.0, t.add(high, 0.16)))
    flat = t.vec("ADD", t.vec("MULTIPLY", flat, (1.0, 0.75, 0.0)), t.join(t.mul(g["ripple_a"], 0.035), t.mul(g["ripple_b"], 0.035), 3.7))
    puff = t.noise(flat, 1.25, 7.0, 0.56)
    cover = t.sub(0.72, t.mul(g["cloud"], 0.44))
    dense = t.ramp(puff, cover, t.add(cover, 0.17))
    under = t.ramp(t.noise(t.vec("ADD", flat, (0.07, 0.10, 0.0)), 1.25, 4.0, 0.56), cover, t.add(cover, 0.30), 1.0, 0.62)
    cloud = t.mix(1.0, g["cloud_color"], t.join(under, under, t.math("POWER", under, 0.8)), "MULTIPLY")
    cloud = t.mix(t.mul(t.math("POWER", toward, 6.0), 0.5), cloud, g["sun_color"], "ADD")
    sky = t.mix(t.mul(dense, t.ramp(up, 0.015, 0.16)), base, cloud)
    clear = t.sub(1.0, t.mul(g["cloud"], 0.65))
    halo = t.add(t.mul(t.math("POWER", toward, 7.0), 0.42), t.add(t.mul(t.math("POWER", toward, 90.0), 0.9), t.mul(t.math("POWER", toward, 2500.0), 9.0)))
    halo = t.mul(halo, clear)
    sky = t.mix(1.0, sky, t.mix(1.0, g["sun_color"], t.join(halo, halo, halo), "MULTIPLY"), "ADD")
    low = t.mul(t.math("EXPONENT", t.mul(high, -9.0)), t.math("MINIMUM", 1.0, t.mul(g["haze"], 130.0)))
    air = t.mix(t.mul(t.math("POWER", toward, 5.0), 0.55), g["haze_color"], g["sun_color"])
    sky = t.mix(low, sky, air)
    back = t.shader("ShaderNodeBackground", Color=sky, Strength=g["sky_strength"])
    world.node_tree.links.new(back, t.node("ShaderNodeOutputWorld").inputs["Surface"])
    world.cycles.sampling_method = "MANUAL"
    world.cycles.sample_map_resolution = 128


def make_sun(scene):
    light = bpy.data.lights.new("ts sun", "SUN")
    obj = bpy.data.objects.new("ts sun", light)
    scene.collection.objects.link(obj)
    return obj


# -- weather -------------------------------------------------------------------
def weather_material(kind: str):
    mat = bpy.data.materials.new(f"ts {kind}")
    if mat.node_tree is None:
        mat.use_nodes = True
    mat.node_tree.nodes.clear()
    t = Tree(mat.node_tree)
    if kind == "petals":
        shader = t.blend(0.4, t.shiny((0.80, 0.52, 0.42), 0.7, glow=(1.0, 0.62, 0.5), glow_strength=0.45), t.shader("ShaderNodeBsdfTranslucent", Color=(0.95, 0.66, 0.5)))
    elif kind == "snow":
        shader = t.shiny((0.85, 0.87, 0.9), 0.8, glow=(0.9, 0.93, 1.0), glow_strength=0.75)
    else:
        shader = t.blend(0.35, t.shader("ShaderNodeBsdfTransparent"), t.shiny((0.7, 0.75, 0.8), 0.2))
    mat.node_tree.links.new(shader, t.node("ShaderNodeOutputMaterial").inputs["Surface"])
    mat.cycles.emission_sampling = "NONE"
    return mat


def weather_mesh(mesh, kind: str, pieces, half_length: float, half_width: float) -> None:
    verts, faces = [], []
    for x, y, z, turn, size in pieces:
        if size < 0.02:
            continue
        a, b = half_length * size, half_width * size
        c, s = math.cos(turn), math.sin(turn)
        n = len(verts)
        if kind == "rain":
            verts += [(x - b * c, y - b * s, z - a), (x + b * c, y + b * s, z - a), (x + b * c, y + b * s, z + a), (x - b * c, y - b * s, z + a)]
        else:
            t = 0.6 * math.sin(turn * 1.7)
            verts += [(x - a * c, y - a * s, z - a * t), (x + b * s, y - b * c, z), (x + a * c, y + a * s, z + a * t), (x - b * s, y + b * c, z)]
        faces.append((n, n + 1, n + 2, n + 3))
    mats = [m for m in mesh.materials]
    mesh.clear_geometry()
    mesh.from_pydata(verts, [], faces)
    if not mesh.materials:
        for m in mats:
            mesh.materials.append(m)
    mesh.update()
