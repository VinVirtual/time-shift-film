"""Outside programs: Blender and ffmpeg."""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
from pathlib import Path


class ToolError(RuntimeError):
    pass


def wrap() -> list[str]:
    """TIME_SHIFT_WRAP goes in front of every heavy command, for example "nice -n 10"."""
    return shlex.split(os.environ.get("TIME_SHIFT_WRAP", ""))


def blender() -> str:
    name = os.environ.get("TIME_SHIFT_BLENDER", "blender")
    if not shutil.which(name):
        raise ToolError(f"Blender not found ({name}). Install it, or set TIME_SHIFT_BLENDER to its path")
    return name


def ffmpeg() -> str:
    try:
        import imageio_ffmpeg
    except ImportError as err:
        raise ToolError("imageio-ffmpeg is missing. Run check_env.sh for the fix") from err
    return imageio_ffmpeg.get_ffmpeg_exe()


def run_blender(job_file: Path) -> None:
    script = Path(__file__).resolve().parent.parent / "stage" / "run.py"
    command = [*wrap(), blender(), "--background", "--factory-startup", "-Y", "--python-exit-code", "1",
               "--python", str(script), "--", str(job_file)]
    tail: list[str] = []
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace") as proc:
        for line in proc.stdout:
            if line.startswith("[stage]"):
                print("  " + line[8:].rstrip(), flush=True)
            tail = [*tail[-24:], line.rstrip()]
    if proc.returncode:
        raise ToolError(f"Blender stopped with code {proc.returncode}. Its last lines:\n" + "\n".join(tail))


def run_ffmpeg(args: list[str]) -> None:
    done = subprocess.run([*wrap(), ffmpeg(), "-hide_banner", "-loglevel", "error", "-y", "-threads", "2", *args],
                          capture_output=True, text=True, errors="replace")
    if done.returncode:
        raise ToolError("ffmpeg failed:\n" + done.stderr.strip()[-1500:])


def video_args(folder: Path, fps: int, out: Path, crf: int = 18, repeat: int = 1) -> list[str]:
    """repeat plays a loop several times over."""
    turns = ["-stream_loop", str(repeat - 1)] if repeat > 1 else []
    return [*turns, "-framerate", str(fps), "-start_number", "0", "-i", str(folder / "f_%05d.png"),
            "-c:v", "libx264", "-preset", "slow", "-crf", str(crf), "-pix_fmt", "yuv420p", "-threads", "2",
            "-movflags", "+faststart", str(out)]


def moving_picture_args(video: Path, out: Path, width: int, fps: int) -> list[str]:
    """A small animated WebP for a README."""
    return ["-i", str(video), "-vf", f"fps={fps},scale={width}:-2:flags=lanczos", "-c:v", "libwebp_anim", "-loop", "0",
            "-quality", "62", "-compression_level", "5", "-an", str(out)]
