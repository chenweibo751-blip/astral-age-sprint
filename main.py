#!/usr/bin/env python3
"""Hand in the keyframe sheet of ASTRAL AGE (video.mp4, made by make_video.py)."""
import os
import shutil


def sheet_path():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "keyframes.jpg")


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "entry.png")
    shutil.copyfile(sheet_path(), out)
    os.chmod(out, 0o644)
    print(out)


if __name__ == "__main__":
    main()
