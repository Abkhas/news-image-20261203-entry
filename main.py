#!/usr/bin/env python3
"""Entrypoint for the n03 news-image entry.

The picture is drawn ahead of time by paint_n03.py and committed to this
repository as entry.png. This program does nothing but put that file where
the grader looks for it.

It deliberately uses only the standard library (os, shutil, sys): the
grading container has no third-party packages installed, and the program
never draws or re-renders anything, so it cannot fail on a missing
imaging library. It writes to MAKEFUN_OUTPUT_DIR when that is set and
falls back to /output otherwise.
"""

import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
IMAGE = "entry.png"


def main():
    target_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(target_dir, exist_ok=True)
    source = os.path.join(HERE, IMAGE)
    destination = os.path.join(target_dir, IMAGE)
    shutil.copyfile(source, destination)
    return 0


if __name__ == "__main__":
    sys.exit(main())
