"""How a transient run saves its results: every N steps, or a number of frames. One number gives the other from the number of steps.

A run of S steps that saves F frames (the first at time 0 and the last at the end time) saves every S / (F - 1) steps."""
from __future__ import annotations

FRAMES_MIN, FRAMES_MAX = 2, 50000                   # (the limits of the setting "Frames to save")


def every_from_frames(steps: float, frames: int) -> int:
    """Save results every this many steps (at least 1) to get `frames` frames in a run of `steps` steps."""
    return max(1, round(float(steps) / max(int(frames) - 1, 1)))


def frames_from_every(steps: float, every: float) -> int:
    """The frames that saving every `every` steps gives in a run of `steps` steps, inside the limits of the setting."""
    n = round(float(steps) / max(float(every), 1.0)) + 1
    return max(FRAMES_MIN, min(FRAMES_MAX, n))
