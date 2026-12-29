"""A thin layer over Blender's shader nodes, so materials read like formulas."""

from __future__ import annotations

import bpy


class Tree:
    def __init__(self, tree):
        self.tree = tree
        self.n = 0

    def node(self, kind: str, **props):
        node = self.tree.nodes.new(kind)
        node.location = (self.n * 40 % 4000, -(self.n // 100) * 300)
        self.n += 1
        for k, v in props.items():
            setattr(node, k, v)
        return node

    def put(self, socket, value) -> None:
        if value is None:
            return
        if hasattr(value, "is_output"):
            self.tree.links.new(value, socket)
        elif isinstance(value, (tuple, list)) and hasattr(socket.default_value, "__len__"):
            size = len(socket.default_value)
            socket.default_value = (tuple(value) + (1.0,) * 4)[:size]
        elif hasattr(socket.default_value, "__len__"):
            size = len(socket.default_value)
            socket.default_value = ((value,) * 3 + (1.0,))[:size]
        else:
            socket.default_value = value

    # -- maths -----------------------------------------------------------------
    def math(self, op: str, a, b=None, c=None, clamp: bool = False):
        node = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            if v is not None:
                self.put(node.inputs[i], v)
        return node.outputs[0]

    def add(self, a, b): return self.math("ADD", a, b)
    def sub(self, a, b): return self.math("SUBTRACT", a, b)
    def mul(self, a, b): return self.math("MULTIPLY", a, b)
    def over(self, a, b): return self.math("GREATER_THAN", a, b)
    def under(self, a, b): return self.math("LESS_THAN", a, b)

    def ramp(self, value, lo, hi, a=0.0, b=1.0, soft: bool = True):
        node = self.node("ShaderNodeMapRange", clamp=True)
        node.interpolation_type = "SMOOTHSTEP" if soft else "LINEAR"
        for i, v in enumerate((value, lo, hi, a, b)):
            self.put(node.inputs[i], v)
        return node.outputs[0]

    def vec(self, op: str, a, b=None, scale=None):
        node = self.node("ShaderNodeVectorMath", operation=op)
        self.put(node.inputs[0], a)
        if b is not None:
            self.put(node.inputs[1], b)
        if scale is not None:
            self.put(node.inputs["Scale"], scale)
        return node.outputs["Value"] if op in ("DOT_PRODUCT", "LENGTH", "DISTANCE") else node.outputs["Vector"]

    def split(self, v):
        node = self.node("ShaderNodeSeparateXYZ")
        self.put(node.inputs[0], v)
        return node.outputs

    def join(self, x=0.0, y=0.0, z=0.0):
        node = self.node("ShaderNodeCombineXYZ")
        for i, v in enumerate((x, y, z)):
            self.put(node.inputs[i], v)
        return node.outputs[0]

    def mix(self, fac, a, b, how: str = "MIX"):
        """Mix two colours."""
        node = self.node("ShaderNodeMix", data_type="RGBA", blend_type=how, clamp_factor=True)
        for s in node.inputs:
            if s.identifier == "Factor_Float":
                self.put(s, fac)
            elif s.identifier == "A_Color":
                self.put(s, a)
            elif s.identifier == "B_Color":
                self.put(s, b)
        return next(s for s in node.outputs if s.identifier == "Result_Color")

    def palette(self, value, colours, stepped: bool = True):
        """Pick a colour from a list by a value in 0..1."""
        node = self.node("ShaderNodeValToRGB")
        ramp = node.color_ramp
        ramp.interpolation = "CONSTANT" if stepped else "LINEAR"
        n = len(colours)
        while len(ramp.elements) < n:
            ramp.elements.new(0.5)
        for i, c in enumerate(colours):
            ramp.elements[i].position = i / n if stepped else i / max(1, n - 1)
        for i, c in enumerate(colours):
            ramp.elements[i].color = (*c, 1.0)
        self.put(node.inputs[0], value)
        return node.outputs[0]

    # -- textures --------------------------------------------------------------
    def noise(self, vector, scale, detail=2.0, rough=0.5, w=None, colour: bool = False):
        node = self.node("ShaderNodeTexNoise", noise_dimensions="4D" if w is not None else "3D")
        self.put(node.inputs["Vector"], vector)
        self.put(node.inputs["Scale"], scale)
        self.put(node.inputs["Detail"], detail)
        self.put(node.inputs["Roughness"], rough)
        if w is not None:
            self.put(node.inputs["W"], w)
        return node.outputs["Color" if colour else 0]

    def white(self, vector):
        node = self.node("ShaderNodeTexWhiteNoise", noise_dimensions="3D")
        self.put(node.inputs["Vector"], vector)
        return node.outputs["Value"]

    def bricks(self, vector, a, b, mortar, width, height, gap, offset=0.5):
        node = self.node("ShaderNodeTexBrick", offset=offset)
        for name, v in (("Vector", vector), ("Color1", a), ("Color2", b), ("Mortar", mortar), ("Scale", 1.0), ("Mortar Size", gap),
                        ("Mortar Smooth", 0.15), ("Brick Width", width), ("Row Height", height)):
            self.put(node.inputs[name], v)
        return node.outputs["Color"], node.outputs["Factor"] if "Factor" in node.outputs else node.outputs[1]

    def voronoi(self, vector, scale, feature="F1"):
        node = self.node("ShaderNodeTexVoronoi", feature=feature)
        self.put(node.inputs["Vector"], vector)
        self.put(node.inputs["Scale"], scale)
        return node.outputs

    def bump(self, height, strength=0.3, distance=0.02, normal=None):
        node = self.node("ShaderNodeBump")
        for name, v in (("Height", height), ("Strength", strength), ("Distance", distance), ("Normal", normal)):
            if v is not None:
                self.put(node.inputs[name], v)
        return node.outputs[0]

    # -- shaders ---------------------------------------------------------------
    def shiny(self, color, rough=0.5, metallic=0.0, normal=None, glow=None, glow_strength=0.0, ior=1.45, specular=0.5):
        node = self.node("ShaderNodeBsdfPrincipled")
        for name, v in (("Base Color", color), ("Roughness", rough), ("Metallic", metallic), ("Normal", normal), ("IOR", ior),
                        ("Emission Color", glow), ("Emission Strength", glow_strength), ("Specular IOR Level", specular)):
            if v is not None:
                self.put(node.inputs[name], v)
        return node.outputs[0]

    def shader(self, kind: str, **inputs):
        node = self.node(kind)
        for k, v in inputs.items():
            self.put(node.inputs[k], v)
        return node.outputs[0]

    def blend(self, fac, a, b):
        node = self.node("ShaderNodeMixShader")
        self.put(node.inputs[0], fac)
        self.tree.links.new(a, node.inputs[1])
        self.tree.links.new(b, node.inputs[2])
        return node.outputs[0]


# -- one group holds every value that changes from frame to frame --------------
GLOBALS = "TimeShift Globals"
VALUES = ("time", "haze", "wet", "lamps", "windows", "ripple_a", "ripple_b", "cloud", "sky_strength")
COLOURS = ("haze_color", "sun_color", "sky_zenith", "sky_horizon", "cloud_color", "water_color", "sun_dir")


def globals_group():
    group = bpy.data.node_groups.get(GLOBALS)
    if group:
        return group
    group = bpy.data.node_groups.new(GLOBALS, "ShaderNodeTree")
    t = Tree(group)
    out = t.node("NodeGroupOutput")
    for name in VALUES:
        group.interface.new_socket(name, in_out="OUTPUT", socket_type="NodeSocketFloat")
        node = t.node("ShaderNodeValue", name=name)
        group.links.new(node.outputs[0], out.inputs[name])
    for name in COLOURS:
        group.interface.new_socket(name, in_out="OUTPUT", socket_type="NodeSocketVector" if name == "sun_dir" else "NodeSocketColor")
        node = t.node("ShaderNodeCombineXYZ" if name == "sun_dir" else "ShaderNodeRGB", name=name)
        group.links.new(node.outputs[0], out.inputs[name])
    return group


def set_globals(values: dict) -> None:
    nodes = globals_group().nodes
    for name in VALUES:
        nodes[name].outputs[0].default_value = values[name]
    for name in COLOURS:
        if name == "sun_dir":
            for i in range(3):
                nodes[name].inputs[i].default_value = values[name][i]
        else:
            nodes[name].outputs[0].default_value = (*values[name], 1.0)


def use_globals(t: Tree):
    node = t.node("ShaderNodeGroup")
    node.node_tree = globals_group()
    return node.outputs
