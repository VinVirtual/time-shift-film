"""The time-shift-film command."""

from __future__ import annotations

import argparse
import fcntl
import json
import shutil
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from . import __version__, frames, tools
from .clearance import check_camera, describe
from .plan import PlanError, load_plan
from .sheet import make_sheet
from .shot import Shot

ROOT = Path(__file__).resolve().parent.parent


def plan_file(path: str) -> Path:
    p = Path(path)
    return (p / "plan.json" if p.is_dir() else p).resolve()


def work_folder(plan_path: Path) -> Path:
    return plan_path.parent / "work" / plan_path.stem


@contextmanager
def only_one(folder: Path):
    """Two renders in one folder would undo each other."""
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / ".lock").open("w") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as err:
            raise tools.ToolError(f"another render is already working in {folder}") from err
        yield


def open_shot(path: Path, careless: bool = False) -> Shot:
    """Loads the plan and checks the camera. Stops on a problem unless careless."""
    shot = Shot(load_plan(path))
    hits = describe(shot, check_camera(shot))
    if hits and not careless:
        raise PlanError(hits)
    for line in hits:
        print(f"warning: {line}")
    return shot


def render_frames(plan_path: Path, shot: Shot, folder: Path, wanted: list[int], size: list[int], samples: int, batch: int,
                  blur: float, threads: int | None, limit: int | None = None) -> list[int]:
    """Render what is missing. Returns the frames that are still missing at the end."""
    todo = frames.missing(folder, wanted, tuple(size))
    have = len(wanted) - len(todo)
    if have:
        print(f"{have} of {len(wanted)} frames are already there")
    for i, group in enumerate(frames.batches(todo, batch)):
        if limit is not None and i >= limit:
            break
        print(f"frames {group[0]} to {group[-1]} ({len(group)})", flush=True)
        plan = shot.plan
        job = {"plan": str(plan_path), "frames": group, "size": size, "samples": samples, "fps": plan["fps"], "motion_blur": blur,
               "threads": threads or plan["render"]["threads"], "denoise": plan["render"]["denoise"], "bounces": plan["render"]["bounces"],
               "out": str(folder)}
        job_file = folder / "job.json"
        job_file.write_text(json.dumps(job), encoding="utf-8")
        tools.run_blender(job_file)
        if len(frames.missing(folder, group, tuple(size))) == len(group):
            raise tools.ToolError("Blender finished but wrote no frames")
    return frames.missing(folder, wanted, tuple(size))


def cmd_check(a: argparse.Namespace) -> int:
    path = plan_file(a.plan)
    shot = open_shot(path)
    plan = shot.plan
    print(f"ok: {plan['frames']} frames, {plan['seconds']:g} s at {plan['fps']} fps, {plan['size'][0]}x{plan['size'][1]}")
    print(f"camera: {shot.path.length:.1f} m, {shot.path.length / plan['seconds']:.1f} m/s on average, "
          f"never closer than {plan['camera']['clearance']:g} m to anything")
    names = [e["name"] for e in plan["eras"]]
    for i, c in enumerate(shot.changes):
        speed = "" if c.shape == "sequence" else f", {c.speed:.0f} m/s"
        print(f"change {i + 1}: {names[i]} to {names[(i + 1) % len(names)]}, {c.shape}, {c.start:.2f} s to {c.end:.2f} s{speed}")
    kinds: dict[str, int] = {}
    for t in shot.world.things:
        kinds[t.kind] = kinds.get(t.kind, 0) + 1
    print("objects: " + ", ".join(f"{n} {k}" for k, n in sorted(kinds.items())))
    return 0


def cmd_sketch(a: argparse.Namespace) -> int:
    from .sketch import sketch

    path = plan_file(a.plan)
    shot = open_shot(path, careless=True)                  # the picture helps to fix the camera, so only warn
    plan = shot.plan
    folder = work_folder(path) / "sketch"
    folder.mkdir(parents=True, exist_ok=True)
    wanted = moments(plan, a.at, a.count)
    size = small_size(plan, a.width)
    for i in wanted:
        sketch(shot, shot.time_of(i), *size).save(folder / frames.frame_name(i))
    write_sheet(shot, folder, wanted, Path(a.out) if a.out else work_folder(path) / "sketch.png", a.columns)
    return 0


def moments(plan: dict[str, Any], at: list[float] | None, count: int) -> list[int]:
    if at:
        return sorted({min(plan["frames"] - 1, max(0, round(s * plan["fps"]))) for s in at})
    return frames.spread(plan["frames"], count, plan["loop"])


def small_size(plan: dict[str, Any], width: int) -> list[int]:
    width = max(2, width - width % 2)
    return [width, max(2, round(width * plan["size"][1] / plan["size"][0] / 2) * 2)]


def write_sheet(shot: Shot, folder: Path, wanted: list[int], out: Path, columns: int) -> None:
    make_sheet([folder / frames.frame_name(i) for i in wanted],
               [f"{i}   {shot.time_of(i):.2f} s   {shot.era_label(shot.time_of(i))}" for i in wanted], out, columns)
    print(f"wrote {out}")


def cmd_preview(a: argparse.Namespace) -> int:
    path = plan_file(a.plan)
    shot = open_shot(path, a.careless)
    plan = shot.plan
    size = small_size(plan, a.width)
    folder = work_folder(path) / "preview"
    stamp = frames.fingerprint(plan, size=size, samples=a.samples)
    wanted = moments(plan, a.at, a.count)
    with only_one(work_folder(path)):
        if frames.read_stamp(folder) != stamp:
            frames.clear(folder)
            frames.write_stamp(folder, stamp)
        left = render_frames(path, shot, folder, wanted, size, a.samples, len(wanted), 0.0, a.threads)
    if left:
        raise tools.ToolError(f"frames {left} did not render")
    write_sheet(shot, folder, wanted, Path(a.out) if a.out else work_folder(path) / "preview.png", a.columns)
    return 0


def cmd_still(a: argparse.Namespace) -> int:
    path = plan_file(a.plan)
    shot = open_shot(path, a.careless)
    plan = shot.plan
    frame = min(plan["frames"] - 1, max(0, round(a.at * plan["fps"])))
    size = [s * a.scale for s in plan["size"]]
    folder = work_folder(path) / "still"
    with only_one(work_folder(path)):
        frames.clear(folder)
        folder.mkdir(parents=True, exist_ok=True)
        render_frames(path, shot, folder, [frame], size, a.samples or plan["render"]["samples"] * 2, 1, plan["render"]["motion_blur"], a.threads)
        out = Path(a.out) if a.out else work_folder(path) / f"still-{frame:05d}.png"
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(folder / frames.frame_name(frame), out)
    print(f"wrote {out}")
    return 0


def cmd_render(a: argparse.Namespace) -> int:
    path = plan_file(a.plan)
    shot = open_shot(path, a.careless)
    plan = shot.plan
    folder = work_folder(path) / "frames"
    stamp = frames.fingerprint(plan)
    with only_one(work_folder(path)):
        old = frames.read_stamp(folder)
        there = len(list(folder.glob("f_*.png"))) if folder.is_dir() else 0
        if old and old != stamp and there and not (a.fresh or a.keep):
            raise tools.ToolError(f"the plan has changed since the {there} frames in {folder} were rendered. "
                                  "Use --fresh to start again, or --keep to go on and mix old and new frames")
        if a.fresh:
            print(f"removed {frames.clear(folder)} old frames")
        frames.write_stamp(folder, stamp)
        left = render_frames(path, shot, folder, list(range(plan["frames"])), plan["size"], plan["render"]["samples"], a.batch,
                             plan["render"]["motion_blur"], a.threads, a.batches)
    if left:
        print(f"{len(left)} frames still to do. Run the same command again to go on")
        return 0 if a.batches is not None else 1
    print("all frames are done")
    return 0


def cmd_video(a: argparse.Namespace) -> int:
    path = plan_file(a.plan)
    plan = load_plan(path)
    folder = work_folder(path) / "frames"
    left = frames.missing(folder, range(plan["frames"]), tuple(plan["size"]))
    if left:
        raise tools.ToolError(f"{len(left)} of {plan['frames']} frames are missing, the first is {left[0]}. Run render first")
    if frames.read_stamp(folder) != frames.fingerprint(plan):
        print("warning: the plan has changed since these frames were rendered")
    out = Path(a.out) if a.out else work_folder(path) / f"{path.parent.name}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    if a.repeat > 1 and not plan["loop"]:
        print("warning: this plan is not a loop, so the join will jump")
    tools.run_ffmpeg(tools.video_args(folder, plan["fps"], out, a.crf, a.repeat))
    print(f"wrote {out}")
    if a.webp:
        tools.run_ffmpeg(tools.moving_picture_args(out, Path(a.webp), a.webp_width, a.webp_fps))
        print(f"wrote {a.webp}")
    return 0


def cmd_new(a: argparse.Namespace) -> int:
    folder = Path(a.folder)
    target = folder / "plan.json"
    if target.exists():
        raise tools.ToolError(f"{target} already exists")
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / "examples" / a.like / "plan.json", target)
    print(f"wrote {target}. Next: time-shift-film check {folder}")
    return 0


def cmd_test(a: argparse.Namespace) -> int:
    import subprocess
    return subprocess.call([sys.executable, "-m", "pytest", "-q", str(ROOT / "tests"), *a.rest], cwd=ROOT)


def positive(text: str) -> int:
    n = int(text)
    if n < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return n


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="time-shift-film", description="One continuous shot in which a place changes era.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="command", required=True)

    def command(name: str, run: Any, text: str, plan: bool = True) -> argparse.ArgumentParser:
        s = sub.add_parser(name, help=text, description=text)
        s.set_defaults(run=run)
        if plan:
            s.add_argument("plan", help="a plan.json, or the folder it is in")
        return s

    s = command("new", cmd_new, "copy an example plan to start from", False)
    s.add_argument("folder")
    s.add_argument("--like", choices=sorted(d.name for d in (ROOT / "examples").glob("*") if (d / "plan.json").is_file()) or ["canal"], default="canal")
    command("check", cmd_check, "check the plan and the camera, without Blender")
    s0 = command("sketch", cmd_sketch, "a contact sheet of quick drawings, without Blender")
    s = command("preview", cmd_preview, "a contact sheet of small rendered frames")
    for x in (s0, s):
        x.add_argument("--count", type=positive, default=12)
        x.add_argument("--at", type=float, nargs="+", metavar="SECONDS", help="these moments instead of an even spread")
        x.add_argument("--width", type=positive, default=320)
        x.add_argument("--columns", type=positive, default=4)
        x.add_argument("--out")
    s.add_argument("--samples", type=positive, default=8)
    s2 = command("still", cmd_still, "one good frame")
    s2.add_argument("--at", type=float, required=True, metavar="SECONDS")
    s2.add_argument("--scale", type=positive, default=1, help="times the size in the plan")
    s2.add_argument("--samples", type=positive)
    s2.add_argument("--out")
    s3 = command("render", cmd_render, "render the frames that are missing, in batches")
    s3.add_argument("--batch", type=positive, default=10, help="frames for each Blender run")
    s3.add_argument("--batches", type=positive, help="stop after this many runs")
    s3.add_argument("--fresh", action="store_true", help="remove the old frames first")
    s3.add_argument("--keep", action="store_true", help="go on although the plan has changed")
    for x in (s, s2, s3):
        x.add_argument("--threads", type=positive, help="CPU threads (default: from the plan)")
        x.add_argument("--careless", action="store_true", help="only warn when the camera is too close to something")
    s = command("video", cmd_video, "join the frames into an MP4")
    s.add_argument("--out")
    s.add_argument("--crf", type=int, choices=range(0, 52), metavar="0-51", default=18, help="lower is better and larger")
    s.add_argument("--repeat", type=positive, default=1, help="play a loop this many times")
    s.add_argument("--webp", help="also write a small moving picture here")
    s.add_argument("--webp-width", type=positive, default=640)
    s.add_argument("--webp-fps", type=positive, default=12)
    s = command("test", cmd_test, "run the unit tests", False)
    s.add_argument("rest", nargs=argparse.REMAINDER)
    return p


def main(argv: list[str] | None = None) -> int:
    a = parser().parse_args(argv)
    try:
        return a.run(a)
    except PlanError as err:
        print(f"The plan has {len(err.problems)} problem{'s' if len(err.problems) > 1 else ''}:", file=sys.stderr)
        for line in err.problems:
            print(f"  - {line}", file=sys.stderr)
        return 1
    except tools.ToolError as err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("stopped. Finished frames are kept", file=sys.stderr)
        return 130
