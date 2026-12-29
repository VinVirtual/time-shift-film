"""Runs inside Blender, in the background. Started by the time-shift-film command.

  blender --background --factory-startup -Y --python stage/run.py -- job.json

The job file says which plan, which frames, what size and where to put them.
Always Cycles on the CPU.
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
import zlib
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]

import surroundings  # noqa: E402
from materials import add_finish, eaten_copy, material  # noqa: E402
from nodes import set_globals  # noqa: E402
from timeshift import weather  # noqa: E402
from timeshift.looks import sun_direction  # noqa: E402
from timeshift.plan import load_plan  # noqa: E402
from timeshift.shot import Shot  # noqa: E402


class Stage:
    def __init__(self, plan_path: str):
        self.plan_folder = Path(plan_path).resolve().parent
        self.shot = Shot(load_plan(plan_path))
        for collection in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras):
            for item in list(collection):
                collection.remove(item)
        self.scene = bpy.context.scene
        self.link = self.scene.collection.objects.link
        self.meshes: dict = {}
        self.centres: dict = {}
        self.parts: dict[str, list] = {}
        self.shown: dict[str, tuple] = {}
        self._build()

    # -- building --------------------------------------------------------------
    def _mesh(self, key: str, eras: tuple[int, ...]):
        overrides = self.shot.plan["eras"][eras[0]]["materials"]
        source = self.shot.world.meshes[key]
        own = {n: overrides[n] for n in set(source.mats) if n in overrides}
        full = f"{key}@{eras[0]}" if own else key
        if full in self.meshes:
            return self.meshes[full]
        mesh = self._from_file(key) if key.startswith("blend|") else None
        if mesh is None:
            mesh = bpy.data.meshes.new(full)
            mesh.from_pydata(source.verts, [], source.faces)
            names = list(dict.fromkeys(source.mats))
            for n in names:
                mesh.materials.append(material(n, own.get(n), tag=f"@{eras[0]}" if n in own else ""))
            index = {n: i for i, n in enumerate(names)}
            mesh.polygons.foreach_set("material_index", [index[m] for m in source.mats])
            mesh.polygons.foreach_set("use_smooth", source.smooth)
        self.meshes[full] = mesh
        lo, hi = source.bounds()
        self.centres[mesh.name] = Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, 0.0))
        return mesh

    def _from_file(self, key: str):
        """The user's own object, taken from a .blend file next to the plan."""
        _, file, name = key.split("|", 2)
        path = str(self.plan_folder / file)
        with bpy.data.libraries.load(path, link=False) as (there, here):
            if name not in there.objects:
                raise SystemExit(f"no object called {name!r} in {file}. It has: {', '.join(list(there.objects)[:20])}")
            here.objects = [name]
        found = here.objects[0]
        if found.type != "MESH":
            raise SystemExit(f"{name!r} in {file} is not a mesh object")
        mesh = found.data.copy()
        bpy.data.objects.remove(found)
        for m in mesh.materials:
            if m and m.node_tree and "ts finish" not in m:
                add_finish(m, False)
                m["ts finish"] = True
        return mesh

    def _eaten_mesh(self, mesh):
        name = mesh.name + " eaten"
        if name not in self.meshes:
            copy = mesh.copy()
            for i, m in enumerate(copy.materials):
                if m:
                    copy.materials[i] = eaten_copy(m)
            self.meshes[name] = copy
        return self.meshes[name]

    def _build(self) -> None:
        shot, scene = self.shot, self.scene
        for thing in shot.world.things:
            objs = []
            for part in thing.parts:
                obj = bpy.data.objects.new(f"{thing.key}/{part.name}", self._mesh(part.mesh, thing.eras))
                obj.pass_index = zlib.crc32(thing.key.encode()) % 1000
                obj.color = (*thing.tint, 1.0)
                obj.hide_render = True
                self.link(obj)
                objs.append((obj, obj.data))
            self.parts[thing.key] = objs
        plan = shot.plan
        ground = surroundings.ground_material([e["ground"] for e in plan["eras"]], len(shot.changes), [c.object_seconds for c in shot.changes])
        for i, area in enumerate(shot.world.grounds):
            surroundings.grid(f"ground {i}", area, shot, ground)
        if shot.world.water:
            area = shot.world.water
            area.step = 50.0
            surroundings.grid("water", area, None, surroundings.water_material())
        if shot.world.walls:
            mesh = bpy.data.meshes.new("quay walls")
            source = shot.world.walls
            mesh.from_pydata(source.verts, [], source.faces)
            names = list(dict.fromkeys(source.mats))
            for n in names:
                mesh.materials.append(material(n))
            mesh.polygons.foreach_set("material_index", [names.index(m) for m in source.mats])
            self.link(bpy.data.objects.new("quay walls", mesh))
        surroundings.make_sky(scene)
        self.sun = surroundings.make_sun(scene)
        self.weather = {}
        for kind in weather.KINDS:
            if any(look[kind] > 0 for look in shot.looks):
                mesh = bpy.data.meshes.new(kind)
                mesh.materials.append(surroundings.weather_material(kind))
                obj = bpy.data.objects.new(kind, mesh)
                self.link(obj)
                self.weather[kind] = obj
        cam = bpy.data.cameras.new("camera")
        cam.lens, cam.clip_start, cam.clip_end = plan["camera"]["lens"], 0.05, 2000.0
        self.camera = bpy.data.objects.new("camera", cam)
        self.link(self.camera)
        scene.camera = self.camera

    # -- one moment --------------------------------------------------------------
    @staticmethod
    def _camera_matrix(position, target) -> Matrix:
        aim = Vector(target) - Vector(position)
        return Matrix.Translation(position) @ aim.to_track_quat("-Z", "Y").to_matrix().to_4x4()

    def _part_matrix(self, state, pose, obj) -> Matrix:
        s = state.thing.scale
        foot = Matrix.Translation(state.at) @ Matrix.Rotation(state.turn, 4, "Z")
        middle = self.centres.get(obj.data.name.removesuffix(" eaten"), Vector((0, 0, 0)))
        around = Matrix.Translation(middle) @ Matrix.Diagonal((pose.shrink, pose.shrink, 1.0, 1.0)) @ Matrix.Translation(-middle)
        size = Matrix.Diagonal((s * pose.scale, s * pose.scale, s * pose.scale * pose.squash, 1.0))
        return foot @ Matrix.Translation((0, 0, -pose.drop)) @ size @ Matrix.Rotation(pose.tilt, 4, "X") @ around

    def _key(self, obj, frame: int, matrices: list[Matrix]) -> None:
        """Give an object its place just before, at and just after this frame, for motion blur."""
        obj.animation_data_clear()
        obj.rotation_mode = "QUATERNION"
        last = None
        for step, m in zip((-1, 0, 1), matrices):
            place, turn, size = m.decompose()
            if last is not None:
                turn.make_compatible(last)
            last = turn
            obj.location, obj.rotation_quaternion, obj.scale = place, turn, size
            for path in ("location", "rotation_quaternion"):
                obj.keyframe_insert(path, frame=frame + step)

    def set_frame(self, frame: int, blur: bool) -> None:
        shot, scene = self.shot, self.scene
        t = shot.time_of(frame)
        state = shot.state(t)
        around = [shot.time_of(frame + d) for d in (-1, 0, 1)]
        if shot.loop:
            around = [x % shot.seconds for x in around]
        self.camera.animation_data_clear()
        for thing_state in state["things"]:
            thing = thing_state.thing
            moving = thing.mover is not None
            for i, ((obj, whole), pose) in enumerate(zip(self.parts[thing.key], thing_state.poses)):
                obj.hide_render = not pose.visible
                if not pose.visible:
                    continue
                want = self._eaten_mesh(whole) if pose.dissolve > 0 else whole
                if obj.data != want:
                    obj.data = want
                if obj.color[3] != 1.0 - pose.dissolve:
                    obj.color = (*thing.tint, 1.0 - pose.dissolve)
                if moving and blur:
                    states = [shot.thing_state(thing, x) for x in around]
                    self._key(obj, frame, [self._part_matrix(s, pose, obj) for s in states])
                else:
                    now = self._part_matrix(thing_state, pose, obj)
                    if self.shown.get(obj.name) != tuple(now[r][c] for r in range(3) for c in range(4)):
                        obj.matrix_world = now
                        self.shown[obj.name] = tuple(now[r][c] for r in range(3) for c in range(4))
        if blur:
            self._key(self.camera, frame, [self._camera_matrix(*shot.camera(x)) for x in around])
        else:
            self.camera.matrix_world = self._camera_matrix(state["camera"], state["target"])
        self._set_look(state, t)
        scene.frame_set(frame)

    def _set_look(self, state: dict, t: float) -> None:
        look = state["look"]
        sun = sun_direction(look)
        a, b = state["ripple"]
        set_globals({**look, "time": t, "haze": -math.log(max(1e-4, 1.0 - look["haze"])) / 100.0, "ripple_a": a, "ripple_b": b, "sun_dir": sun})
        self.sun.matrix_world = Vector(sun).to_track_quat("Z", "Y").to_matrix().to_4x4()
        self.sun.data.energy = look["sun_strength"]
        self.sun.data.angle = math.radians(look["sun_size"])
        self.sun.data.color = look["sun_color"]
        self.scene.view_settings.exposure = look["exposure"]
        for kind, obj in self.weather.items():
            _, _, _, half_length, half_width = weather.KINDS[kind]
            found = weather.pieces(kind, look[kind], state["camera"], t, self.shot.seconds if self.shot.loop else None)
            surroundings.weather_mesh(obj.data, kind, found, half_length, half_width)
            obj.hide_render = not found


def set_render(scene, job: dict) -> None:
    r, c = scene.render, scene.cycles
    r.engine = "CYCLES"
    c.device = "CPU"
    r.threads_mode, r.threads = "FIXED", job["threads"]
    r.resolution_x, r.resolution_y = job["size"]
    r.resolution_percentage = 100
    r.fps = job["fps"]
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.color_depth = "8"
    r.use_persistent_data = True
    r.use_motion_blur = job["motion_blur"] > 0
    r.motion_blur_shutter = max(0.01, job["motion_blur"])
    c.samples = job["samples"]
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.03
    c.use_denoising = job["denoise"]
    if job["denoise"]:
        c.denoiser = "OPENIMAGEDENOISE"
        c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
        c.denoising_use_gpu = False
    c.max_bounces = job["bounces"]
    c.diffuse_bounces = min(2, job["bounces"])
    c.glossy_bounces = min(3, job["bounces"])
    c.transmission_bounces = 2
    c.transparent_max_bounces = 32
    c.volume_bounces = 0
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_indirect = 3.0
    c.sample_clamp_direct = 12.0
    c.blur_glossy = 0.6
    c.seed = 7
    scene.view_settings.view_transform = "AgX"
    for look in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try:
            scene.view_settings.look = look
            break
        except TypeError:
            continue


def main() -> None:
    job = json.loads(Path(sys.argv[sys.argv.index("--") + 1]).read_text(encoding="utf-8"))
    began = time.time()
    stage = Stage(job["plan"])
    set_render(stage.scene, job)
    out = Path(job["out"])
    print(f"[stage] built in {time.time() - began:.1f} s", flush=True)
    if job.get("save_scene"):
        stage.set_frame(job["frames"][0], False)
        bpy.ops.wm.save_as_mainfile(filepath=job["save_scene"])
        return
    for frame in job["frames"]:
        began = time.time()
        stage.set_frame(frame, job["motion_blur"] > 0)
        name = f"f_{frame:05d}.png"
        part = out / f"part_{frame:05d}.png"
        stage.scene.render.filepath = str(part)
        bpy.ops.render.render(write_still=True)
        os.replace(part, out / name)                       # a frame appears only when it is complete
        print(f"[stage] frame {frame} {time.time() - began:.1f} s", flush=True)


main()
