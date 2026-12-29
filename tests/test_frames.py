"""Resuming, batches, the contact sheet, the video and the command line. Blender is replaced by a stand-in."""
import json
import sys
from pathlib import Path

import pytest
from PIL import Image

from timeshift import cli, frames, tools
from timeshift.plan import check_plan
from timeshift.sheet import make_sheet

FAKE = '''
import json, sys
from pathlib import Path
from PIL import Image
job = json.loads(Path(sys.argv[-1]).read_text())
log = Path(job["out"]) / "runs.txt"
with log.open("a") as f:
    f.write(json.dumps(job["frames"]) + "\\n")
stop = Path(job["out"]) / "stop_at"
for i in job["frames"]:
    if stop.exists() and i >= int(stop.read_text()):
        print("Error: out of memory"); sys.exit(1)
    Image.new("RGB", tuple(job["size"]), (i * 7 % 255, 90, 120)).save(Path(job["out"]) / f"f_{i:05d}.png")
    print(f"[stage] frame {i}")
'''


@pytest.fixture
def film(tmp_path, small, monkeypatch):
    small.update(seconds=1, size=[64, 64], eras=small["eras"][:2], changes=[{"start": 0.1, "seconds": 0.6, "object_seconds": 0.2}])
    (tmp_path / "plan.json").write_text(json.dumps(small))
    fake = tmp_path / "blender"
    fake.write_text(f"#!{sys.executable}\n{FAKE}")
    fake.chmod(0o755)
    monkeypatch.setenv("TIME_SHIFT_BLENDER", str(fake))
    monkeypatch.delenv("TIME_SHIFT_WRAP", raising=False)
    return tmp_path


def runs(film):
    return [json.loads(x) for x in (film / "work/plan/frames/runs.txt").read_text().splitlines()]


def test_png_size_sees_through_broken_files(tmp_path):
    good = tmp_path / "a.png"
    Image.new("RGB", (8, 6)).save(good)
    assert frames.png_size(good) == (8, 6)
    cut = tmp_path / "b.png"
    cut.write_bytes(good.read_bytes()[:-5])
    (tmp_path / "c.png").write_text("not a picture at all, really")
    assert frames.png_size(cut) is None and frames.png_size(tmp_path / "c.png") is None and frames.png_size(tmp_path / "no.png") is None


def test_batches_and_spread():
    assert frames.batches([1, 2, 5, 9, 10], 2) == [[1, 2], [5, 9], [10]]
    assert frames.spread(240, 5) == [0, 60, 120, 179, 239]
    assert frames.spread(100, 4, loop=True) == [0, 25, 50, 75]
    assert frames.spread(3, 12) == [0, 1, 2] and frames.spread(9, 1) == [4]
    with pytest.raises(ValueError):
        frames.batches([1], 0)


def test_fingerprint_follows_the_picture_not_the_threads(small):
    a = frames.fingerprint(check_plan(small))
    small["render"] = {"threads": 9}
    small["title"] = "Other"
    assert frames.fingerprint(check_plan(small)) == a
    small["seed"] = 8
    assert frames.fingerprint(check_plan(small)) != a


def test_clear_only_removes_frames(tmp_path):
    for n in ("f_00001.png", "part_00002.png", "f_final.png", "holiday.png", "notes.txt"):
        (tmp_path / n).write_text("x")
    assert frames.clear(tmp_path) == 2
    assert sorted(p.name for p in tmp_path.iterdir()) == ["f_final.png", "holiday.png", "notes.txt"]


def test_render_goes_in_batches_and_skips_what_is_done(film):
    assert cli.main(["render", str(film), "--batch", "10", "--batches", "1"]) == 0
    assert runs(film) == [list(range(10))]
    (film / "work/plan/frames/f_00004.png").write_bytes(b"\x89PNG broken")
    assert cli.main(["render", str(film), "--batch", "10"]) == 0
    assert runs(film)[1] == [4, *range(10, 19)] and runs(film)[2] == list(range(19, 24))
    assert cli.main(["render", str(film)]) == 0
    assert len(runs(film)) == 3


def test_a_crash_keeps_the_finished_frames(film, capsys):
    folder = film / "work/plan/frames"
    folder.mkdir(parents=True)
    (folder / "stop_at").write_text("7")
    assert cli.main(["render", str(film)]) == 1
    assert "out of memory" in capsys.readouterr().err
    (folder / "stop_at").unlink()
    assert cli.main(["render", str(film)]) == 0
    assert runs(film)[1][0] == 7


def test_a_changed_plan_is_not_mixed_in_silently(film, capsys):
    cli.main(["render", str(film), "--batches", "1"])
    plan = json.loads((film / "plan.json").read_text())
    plan["seed"] = 77
    (film / "plan.json").write_text(json.dumps(plan))
    assert cli.main(["render", str(film)]) == 1
    assert "--fresh" in capsys.readouterr().err
    assert cli.main(["render", str(film), "--fresh"]) == 0
    assert runs(film)[-3][0] == 0


def test_two_renders_cannot_share_a_folder(film, capsys):
    with cli.only_one(film / "work/plan"):
        assert cli.main(["render", str(film)]) == 1
    assert "another render" in capsys.readouterr().err


def test_preview_makes_a_labelled_sheet(film):
    assert cli.main(["preview", str(film), "--count", "6", "--columns", "3", "--width", "120"]) == 0
    with Image.open(film / "work/plan/preview.png") as im:
        assert im.size == (3 * 126 + 6, 2 * 146 + 6)
    assert cli.main(["preview", str(film), "--at", "0.5", "99", "--out", str(film / "x" / "s.png")]) == 0
    assert (film / "x" / "s.png").is_file()


def test_sketch_draws_the_shot_without_blender(film, monkeypatch):
    monkeypatch.setenv("TIME_SHIFT_BLENDER", "no-such-program")
    assert cli.main(["sketch", str(film), "--count", "3", "--width", "160"]) == 0
    pictures = [Image.open(p).convert("RGB") for p in sorted((film / "work/plan/sketch").glob("*.png"))]
    assert len(pictures) == 3
    assert all(len(im.getcolors(1 << 20)) > 60 for im in pictures)
    assert pictures[0].tobytes() != pictures[2].tobytes()


def test_sheet_needs_matching_labels(tmp_path):
    with pytest.raises(ValueError):
        make_sheet([], [], tmp_path / "s.png")


def test_still(film):
    assert cli.main(["still", str(film), "--at", "0.5", "--scale", "2", "--out", str(film / "s.png")]) == 0
    assert frames.png_size(film / "s.png") == (128, 128)


def test_video_needs_every_frame_then_plays(film, capsys):
    cli.main(["render", str(film), "--batches", "1"])
    assert cli.main(["video", str(film)]) == 1
    assert "14 of 24 frames are missing, the first is 10" in capsys.readouterr().err
    cli.main(["render", str(film)])
    out = film / "out.mp4"
    assert cli.main(["video", str(film), "--out", str(out)]) == 0
    import imageio_ffmpeg
    count, seconds = imageio_ffmpeg.count_frames_and_secs(str(out))
    assert count == 24 and seconds == pytest.approx(1, abs=0.05)


def test_the_camera_check_stops_a_render(film, capsys):
    plan = json.loads((film / "plan.json").read_text())
    plan["camera"]["points"][2] = [16, 29, 3]
    (film / "plan.json").write_text(json.dumps(plan))
    assert cli.main(["render", str(film)]) == 1
    assert "camera is inside lot" in capsys.readouterr().err
    assert not (film / "work/plan/frames/runs.txt").exists()
    assert cli.main(["render", str(film), "--careless"]) == 0


def test_check_and_new(tmp_path, capsys):
    assert cli.main(["new", str(tmp_path / "film")]) == 0
    assert cli.main(["new", str(tmp_path / "film")]) == 1
    assert cli.main(["check", str(tmp_path / "film")]) == 0
    assert "change 1:" in capsys.readouterr().out


def test_missing_blender_is_explained(film, monkeypatch, capsys):
    monkeypatch.setenv("TIME_SHIFT_BLENDER", str(film / "nowhere"))
    assert cli.main(["render", str(film)]) == 1
    assert "set TIME_SHIFT_BLENDER" in capsys.readouterr().err


def test_the_wrapper_goes_in_front_and_nothing_goes_through_a_shell(monkeypatch):
    monkeypatch.setenv("TIME_SHIFT_WRAP", "nice -n 10")
    seen = {}

    class Done:
        returncode = 0

    monkeypatch.setattr(tools.subprocess, "run", lambda cmd, **k: seen.update(cmd=cmd, k=k) or Done())
    tools.run_ffmpeg(["-i", "a; rm b"])
    assert seen["cmd"][:3] == ["nice", "-n", "10"] and "a; rm b" in seen["cmd"] and not seen["k"].get("shell")


def test_the_stage_never_asks_for_a_gpu():
    text = (Path(cli.ROOT) / "stage" / "run.py").read_text()
    assert 'r.engine = "CYCLES"' in text and 'c.device = "CPU"' in text and "EEVEE" not in text.upper().replace("NEVER EEVEE", "")
