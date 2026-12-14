"""Studio fx titles and labels reach FFmpeg through text FILES (drawtext textfile=), never inside the command's arguments: a hostile
title (quotes, colons, %{…} expansions, a newline) can't change the filter or read anything. Pure: the command is built, nothing runs."""
import pytest
from app import studio_fx as S

HOSTILE = "it's a: %{pts} \\ 'x' \n%{eif:1:d} drawtext=text=/etc/passwd"


def build(op, v):
    written = []
    def write_text(t):
        written.append(t); return f"/scratch/text-{len(written)}.txt"
    cmd = S.build_cmd(op, v, {"video": "/scratch/in.mp4", "write_text": write_text}, "/scratch/out.mp4")
    return cmd, written


def all_args(cmd):
    return "\n".join(cmd)


@pytest.mark.parametrize("op", ["lowerthird"])
def test_a_hostile_title_and_subtitle_are_only_in_their_files(op):
    cmd, written = build(op, {"height": 720, "from": 0, "seconds": 2, "title": HOSTILE, "subtitle": HOSTILE})
    assert HOSTILE not in all_args(cmd) and "pts" not in all_args(cmd) and "/etc/passwd" not in all_args(cmd)
    assert written == [HOSTILE, HOSTILE]                       # the files hold the exact text
    assert "textfile='/scratch/text-1.txt'" in all_args(cmd) and "expansion=none" in all_args(cmd)


def test_a_hostile_counter_label_is_only_in_its_file():
    cmd, written = build("counter", {"height": 720, "from": 0, "seconds": 2, "from_n": 0, "to_n": 1000, "label": HOSTILE})
    assert HOSTILE not in all_args(cmd) and "/etc/passwd" not in all_args(cmd)
    assert written == [HOSTILE]
    assert "%{eif" in all_args(cmd)                             # the number is still a counter (whole numbers, checked earlier)


def test_no_label_means_no_label_file():
    cmd, written = build("counter", {"height": 720, "from": 0, "seconds": 2, "from_n": 0, "to_n": 10})
    assert written == [] and "textfile" not in all_args(cmd)
