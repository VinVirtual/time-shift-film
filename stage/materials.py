"""Every surface, made from nodes. No image files."""

from __future__ import annotations

import bpy

from nodes import Tree, use_globals

FINISH = "TimeShift Finish"


def finish_group(eaten: bool):
    """Air between the camera and the surface and, for objects on their way in or out, the ragged edge."""
    name = FINISH + (" Eaten" if eaten else "")
    group = bpy.data.node_groups.get(name)
    if group:
        return group
    group = bpy.data.node_groups.new(name, "ShaderNodeTree")
    group.interface.new_socket("Shader", in_out="INPUT", socket_type="NodeSocketShader")
    group.interface.new_socket("Shader", in_out="OUTPUT", socket_type="NodeSocketShader")
    t = Tree(group)
    inside = t.node("NodeGroupInput").outputs[0]
    g = use_globals(t)
    view = t.node("ShaderNodeCameraData").outputs["View Distance"]
    lost = t.sub(1.0, t.math("EXPONENT", t.mul(view, t.mul(g["haze"], -1.0))))
    path = t.node("ShaderNodeLightPath").outputs
    seen = t.math("MAXIMUM", path["Is Camera Ray"], path["Is Glossy Ray"])
    facing = t.math("MAXIMUM", 0.0, t.mul(t.vec("DOT_PRODUCT", t.node("ShaderNodeNewGeometry").outputs["Incoming"], g["sun_dir"]), -1.0))
    air = t.mix(t.mul(t.math("POWER", facing, 5.0), 0.55), g["haze_color"], g["sun_color"])
    shader = t.blend(t.mul(lost, seen), inside, t.shader("ShaderNodeEmission", Color=air, Strength=0.9))
    if eaten:
        here = t.node("ShaderNodeObjectInfo").outputs["Alpha"]   # 1 whole, 0 gone
        spot = t.node("ShaderNodeTexCoord").outputs["Object"]
        snapped = t.vec("SNAP", spot, (0.24, 0.24, 0.13))
        level = t.add(t.mul(t.ramp(t.noise(snapped, 0.55, 3.0, 0.55), 0.24, 0.76, soft=False), 0.76), t.mul(t.white(snapped), 0.22))
        level = t.add(level, 0.01)
        gone = t.sub(1.0, here)
        edge = t.mul(t.under(level, t.add(gone, 0.014)), t.over(gone, 0.0))
        shader = t.blend(edge, shader, t.shader("ShaderNodeEmission", Color=(1.0, 0.55, 0.24), Strength=0.4))
        shader = t.blend(t.over(gone, level), shader, t.shader("ShaderNodeBsdfTransparent"))
    group.links.new(shader, t.node("NodeGroupOutput").inputs[0])
    return group


def add_finish(material, eaten: bool) -> None:
    """Put the finish between a material's surface and its output. Works on a user's materials too."""
    tree = material.node_tree
    out = next((n for n in tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
    if out is None or not out.inputs["Surface"].is_linked:
        return
    source = out.inputs["Surface"].links[0].from_socket
    node = tree.nodes.new("ShaderNodeGroup")
    node.node_tree = finish_group(eaten)
    tree.links.new(source, node.inputs[0])
    tree.links.new(node.outputs[0], out.inputs["Surface"])


class Paint:
    """Shared inputs for one material."""

    def __init__(self, t: Tree, override: dict):
        self.t = t
        self.g = use_globals(t)
        coord = t.node("ShaderNodeTexCoord")
        self.spot = coord.outputs["Object"]
        xyz = t.split(self.spot)
        self.x, self.y, self.z = xyz[0], xyz[1], xyz[2]
        self.flat = t.join(t.add(self.x, self.y), self.z, 0.0)     # works for front and side walls
        info = t.node("ShaderNodeObjectInfo")
        self.tint = info.outputs["Color"]
        pick = t.mul(info.outputs["Object Index"], 0.001)
        self.pick = pick
        self.pick2 = t.math("FRACT", t.mul(pick, 7.31))
        self.color = override.get("color")
        self.rough = override.get("roughness")

    def worn(self, colour, amount=0.35, scale=0.7):
        """Stains and a dirty foot."""
        t = self.t
        n = t.ramp(t.noise(t.vec("MULTIPLY", self.spot, (1.0, 1.0, 0.35)), scale, 4.0, 0.6), 0.3, 0.75, 1.0 - amount, 1.08)
        foot = t.ramp(self.z, 0.0, 1.3, 1.0 - amount * 0.8, 1.0)
        return t.mix(1.0, colour, t.join(t.mul(n, foot), t.mul(n, foot), t.mul(n, foot)), "MULTIPLY")

    def damp(self, rough, low=0.18):
        """Rain on upward and near-ground surfaces."""
        return self.t.sub(rough, self.t.mul(self.g["wet"], rough - low if not hasattr(rough, "is_output") else 0.3))


def _brick(p: Paint):
    t = p.t
    a = p.color or t.palette(p.pick, [(0.20, 0.062, 0.036), (0.13, 0.045, 0.03), (0.27, 0.115, 0.06), (0.085, 0.05, 0.04), (0.24, 0.085, 0.045), (0.32, 0.19, 0.105)])
    b = t.mix(1.0, a, (0.62, 0.58, 0.56), "MULTIPLY")
    col, gap = t.bricks(p.flat, a, b, (0.30, 0.27, 0.23), 0.24, 0.078, 0.007)
    col = t.mix(t.ramp(t.noise(p.spot, 2.2, 3.0), 0.35, 0.8, 0.0, 0.35), col, t.mix(1.0, col, (0.45, 0.42, 0.42), "MULTIPLY"))
    return t.shiny(p.worn(col, 0.45), p.damp(0.86, 0.6), normal=t.bump(t.mul(gap, -1.0), 0.5, 0.012))


def _plaster(colours, rough=0.9, amount=0.22, grain=9.0):
    def make(p: Paint):
        t = p.t
        a = p.color or t.palette(p.pick, colours)
        return t.shiny(p.worn(a, amount, 0.5), p.rough or rough, normal=t.bump(t.noise(p.spot, grain, 3.0), 0.12, 0.02))
    return make


def _concrete(p: Paint):
    t = p.t
    col = p.color or (0.30, 0.295, 0.285)
    _, gap = t.bricks(p.flat, (1, 1, 1), (1, 1, 1), (0, 0, 0), 2.6, 1.5, 0.012, 0.0)
    return t.shiny(p.worn(col, 0.35), p.rough or 0.75, normal=t.bump(t.mul(gap, -1.0), 0.5, 0.02))


def _panel(p: Paint):
    t = p.t
    base = p.color or t.palette(p.pick, [(0.09, 0.10, 0.11), (0.42, 0.36, 0.29), (0.20, 0.09, 0.05), (0.33, 0.36, 0.36)])
    col, gap = t.bricks(p.flat, base, t.mix(1.0, base, (0.86, 0.86, 0.88), "MULTIPLY"), (0.02, 0.02, 0.02), 1.25, 3.05, 0.012, 0.0)
    return t.shiny(col, p.rough or 0.38, normal=t.bump(t.mul(gap, -1.0), 0.6, 0.02))


def _stone(colour, joints=None, rough=0.8):
    def make(p: Paint):
        t = p.t
        a = p.color or colour
        speck = t.ramp(t.noise(p.spot, 5.0, 5.0, 0.65), 0.3, 0.7, 0.72, 1.12)
        col = t.mix(1.0, a, t.join(speck, speck, speck), "MULTIPLY")
        normal = None
        if joints:
            col2, gap = t.bricks(p.flat, col, t.mix(1.0, col, (0.72, 0.71, 0.68), "MULTIPLY"), (0.07, 0.065, 0.055), *joints, 0.018)
            moss = t.mul(t.ramp(t.noise(p.spot, 0.8, 4.0), 0.45, 0.7), t.ramp(p.z, 0.2, -1.4))
            col = t.mix(t.mul(moss, 0.75), col2, (0.035, 0.055, 0.018))
            normal = t.bump(t.add(t.mul(gap, -1.0), t.mul(speck, 0.4)), 0.7, 0.03)
        return t.shiny(col, p.damp(p.rough or rough, 0.3), normal=normal or t.bump(speck, 0.25, 0.02))
    return make


def _timber(colour, rough=0.6):
    def make(p: Paint):
        t = p.t
        grain = t.noise(t.vec("MULTIPLY", p.spot, (1.6, 7.0, 26.0)), 1.0, 4.0, 0.6)
        col = t.mix(t.ramp(grain, 0.3, 0.7), p.color or colour, t.mix(1.0, p.color or colour, (0.58, 0.50, 0.42), "MULTIPLY"))
        shade = t.ramp(p.pick2, 0.0, 1.0, 0.8, 1.12)
        return t.shiny(t.mix(1.0, col, t.join(shade, shade, shade), "MULTIPLY"), p.rough or rough, normal=t.bump(grain, 0.15, 0.01))
    return make


def _tiles(colours, w=0.26, h=0.2):
    def make(p: Paint):
        t = p.t
        a = p.color or t.palette(p.pick2, colours)
        v = t.join(p.x, t.add(p.y, p.z), 0.0)
        col, gap = t.bricks(v, a, t.mix(1.0, a, (0.6, 0.6, 0.64), "MULTIPLY"), (0.02, 0.015, 0.012), w, h, 0.014)
        col = t.mix(t.ramp(t.noise(p.spot, 1.2, 4.0), 0.5, 0.8, 0.0, 0.5), col, (0.05, 0.06, 0.03))
        return t.shiny(col, p.damp(p.rough or 0.75, 0.3), normal=t.bump(t.mul(gap, -1.0), 0.8, 0.03))
    return make


def _paint(colour, rough=0.45, metallic=0.0):
    def make(p: Paint):
        return p.t.shiny(p.color or (p.tint if colour == "tint" else colour), p.rough if p.rough is not None else rough, metallic)
    return make


def _leaf(greens):
    def make(p: Paint):
        t = p.t
        island = t.node("ShaderNodeNewGeometry").outputs["Random Per Island"]
        base = p.color or t.palette(p.pick, greens)
        shade = t.ramp(island, 0.0, 1.0, 0.45, 1.5, False)
        col = t.mix(1.0, base, t.join(t.mul(shade, 1.08), shade, t.mul(shade, 0.8)), "MULTIPLY")
        light = t.mix(1.0, col, (1.7, 1.9, 0.8), "MULTIPLY")
        return t.blend(0.36, t.shiny(col, 0.55, specular=0.3), t.shader("ShaderNodeBsdfTranslucent", Color=light))
    return make


def _flower(p: Paint):
    t = p.t
    island = t.node("ShaderNodeNewGeometry").outputs["Random Per Island"]
    return t.shiny(p.color or t.palette(island, [(0.75, 0.30, 0.35), (0.85, 0.62, 0.16), (0.80, 0.78, 0.70), (0.42, 0.22, 0.55), (0.80, 0.25, 0.10)]), 0.6)


def _cloth(colours):
    def make(p: Paint):
        return p.t.shiny(p.color or p.t.palette(p.pick, colours), 0.9, specular=0.2)
    return make


def _glass(clear):
    def make(p: Paint):
        t = p.t
        wavy = t.bump(t.noise(p.spot, 0.9, 1.0), 0.05, 0.05)
        fresnel = t.node("ShaderNodeFresnel")
        fresnel.inputs["IOR"].default_value = 1.5
        fac = t.math("ADD", t.mul(fresnel.outputs[0], 1.2), 0.03 if clear else 0.12, clamp=True)
        through = t.shader("ShaderNodeBsdfTransparent", Color=(0.86, 0.92, 0.90) if clear else (0.50, 0.55, 0.55))
        return t.blend(fac, through, t.shader("ShaderNodeBsdfGlossy", Color=(0.92, 0.95, 0.97), Roughness=0.02, Normal=wavy))
    return make


def _room(lit):
    def make(p: Paint):
        t = p.t
        if not lit:
            return t.shiny((0.035, 0.032, 0.03), 0.9)
        n = t.ramp(t.noise(p.spot, 1.7, 2.0), 0.2, 0.8, 0.75, 1.1)
        return t.shiny((0.25, 0.19, 0.12), 0.9, glow=(1.0, 0.62, 0.28), glow_strength=t.mul(t.mul(n, p.g["windows"]), 2.2))
    return make


def _lamp(p: Paint):
    return p.t.shiny((0.8, 0.78, 0.7), 0.3, glow=(1.0, 0.68, 0.34), glow_strength=p.t.mul(p.g["lamps"], 9.0))


def _solar(p: Paint):
    t = p.t
    col, _ = t.bricks(t.join(p.x, p.y, 0), (0.012, 0.022, 0.055), (0.016, 0.028, 0.065), (0.12, 0.14, 0.16), 0.32, 0.32, 0.008, 0.0)
    return t.shiny(col, 0.16)


def _soft(colour, grain=6.0):
    def make(p: Paint):
        t = p.t
        n = t.noise(p.spot, grain, 5.0, 0.7)
        s = t.ramp(n, 0.3, 0.7, 0.5, 1.35)
        return t.shiny(t.mix(1.0, p.color or colour, t.join(s, s, s), "MULTIPLY"), 0.95, normal=t.bump(n, 0.6, 0.06), specular=0.15)
    return make


def _copper(p: Paint):
    t = p.t
    n = t.ramp(t.noise(t.vec("MULTIPLY", p.spot, (1.0, 1.0, 0.3)), 0.9, 4.0), 0.3, 0.7)
    return t.shiny(p.color or t.mix(n, (0.045, 0.135, 0.105), (0.10, 0.23, 0.18)), 0.65)


def _pool(p: Paint):
    t = p.t
    wave = t.noise(t.vec("ADD", p.spot, t.join(p.g["ripple_a"], p.g["ripple_b"], 0)), 5.0, 2.0)
    return t.shiny((0.02, 0.05, 0.05), 0.03, normal=t.bump(wave, 0.3, 0.03), ior=1.33)


def _rotor(p: Paint):
    return p.t.blend(0.22, p.t.shader("ShaderNodeBsdfTransparent"), p.t.shiny((0.3, 0.3, 0.3), 0.5))


RECIPES = {
    "brick": _brick,
    "limewash": _plaster([(0.62, 0.58, 0.49), (0.55, 0.47, 0.34), (0.50, 0.53, 0.50), (0.60, 0.44, 0.34)], 0.92, 0.4),
    "plaster": _plaster([(0.70, 0.68, 0.63), (0.62, 0.50, 0.34), (0.46, 0.52, 0.55), (0.66, 0.42, 0.30), (0.74, 0.73, 0.71), (0.42, 0.46, 0.40)]),
    "concrete": _concrete, "panel": _panel,
    "stone": _stone((0.42, 0.39, 0.33)), "stonework": _stone((0.26, 0.24, 0.20), (0.95, 0.42)), "cobble": _stone((0.17, 0.155, 0.14), (0.24, 0.15)),
    "timber": _timber((0.42, 0.25, 0.125)), "timber_dark": _timber((0.075, 0.045, 0.028), 0.7), "hull": _timber((0.045, 0.03, 0.022), 0.45), "bark": _timber((0.085, 0.06, 0.042), 0.95),
    "tile": _tiles([(0.27, 0.085, 0.045), (0.19, 0.07, 0.045), (0.31, 0.12, 0.06)]), "slate": _tiles([(0.07, 0.075, 0.09), (0.095, 0.095, 0.10)], 0.3, 0.22),
    "frame": _paint((0.62, 0.60, 0.54), 0.5), "white": _paint((0.74, 0.75, 0.74), 0.35), "metal": _paint((0.42, 0.43, 0.44), 0.42, 0.6),
    "metal_dark": _paint((0.022, 0.024, 0.026), 0.45), "red": _paint((0.5, 0.01, 0.008), 0.3), "rubber": _paint((0.012, 0.012, 0.013), 0.8),
    "tint": _paint("tint", 0.34), "bronze": _paint((0.45, 0.28, 0.11), 0.4, 0.9), "terracotta": _paint((0.36, 0.13, 0.065), 0.85),
    "skin": _cloth([(0.45, 0.27, 0.19), (0.28, 0.15, 0.09), (0.16, 0.085, 0.05), (0.55, 0.36, 0.27)]),
    "canvas": _paint((0.52, 0.45, 0.34), 0.95), "curtain": _paint((0.58, 0.54, 0.47), 0.95),
    "cloth": _cloth([(0.05, 0.055, 0.08), (0.16, 0.09, 0.06), (0.10, 0.12, 0.10), (0.24, 0.20, 0.16), (0.30, 0.10, 0.07), (0.06, 0.13, 0.19), (0.42, 0.36, 0.26)]),
    "cloth_dark": _cloth([(0.02, 0.02, 0.025), (0.05, 0.035, 0.028), (0.03, 0.04, 0.06)]),
    "leaf": _leaf([(0.11, 0.21, 0.035), (0.15, 0.25, 0.045), (0.085, 0.175, 0.045), (0.19, 0.27, 0.06)]),
    "leaf_autumn": _leaf([(0.24, 0.12, 0.022), (0.30, 0.085, 0.02), (0.16, 0.13, 0.03), (0.32, 0.17, 0.03)]),
    "flower": _flower, "glass": _glass(False), "glass_clear": _glass(True), "room": _room(False), "room_lit": _room(True), "lamp": _lamp,
    "solar": _solar, "grass": _soft((0.12, 0.20, 0.045), 5.0), "soil": _soft((0.05, 0.035, 0.022)), "gravel": _soft((0.22, 0.21, 0.19), 12.0),
    "copper": _copper, "pool": _pool, "rotor": _rotor,
}


def material(name: str, override: dict | None = None, eaten: bool = False, tag: str = ""):
    full = f"ts {name}{tag}{' eaten' if eaten else ''}"
    mat = bpy.data.materials.get(full)
    if mat:
        return mat
    mat = bpy.data.materials.new(full)
    if mat.node_tree is None:
        mat.use_nodes = True
    mat.node_tree.nodes.clear()
    t = Tree(mat.node_tree)
    shader = RECIPES[name](Paint(t, override or {}))
    out = t.node("ShaderNodeOutputMaterial")
    mat.node_tree.links.new(shader, out.inputs["Surface"])
    add_finish(mat, eaten)
    if name in ("room_lit", "lamp"):
        mat.cycles.emission_sampling = "NONE"              # seen, but not hunted for: keeps few samples clean
    return mat


def eaten_copy(mat):
    """The dissolving version of any material."""
    name = mat.name + " eaten"
    found = bpy.data.materials.get(name)
    if found:
        return found
    copy = mat.copy()
    copy.name = name
    for node in copy.node_tree.nodes:
        if node.type == "GROUP" and node.node_tree and node.node_tree.name == FINISH:
            node.node_tree = finish_group(True)
    copy.cycles.emission_sampling = "NONE"
    return copy
