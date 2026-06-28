from __future__ import annotations

import math
from typing import Any, Iterable, List, Sequence, Tuple

try:
    from shapely.geometry import LineString
except ImportError:
    LineString = None


Point = Tuple[float, float]
TrajectoryLike = Any


def add(a: Point, b: Point) -> Point:
    return (a[0] + b[0], a[1] + b[1])


def sub(a: Point, b: Point) -> Point:
    return (a[0] - b[0], a[1] - b[1])


def mul(a: Point, scalar: float) -> Point:
    return (a[0] * scalar, a[1] * scalar)


def norm(a: Point) -> float:
    return math.hypot(a[0], a[1])


def unit(a: Point) -> Point:
    length = norm(a)
    if length == 0:
        return (0.0, 0.0)
    return (a[0] / length, a[1] / length)


def distance(a: Point, b: Point) -> float:
    return norm(sub(a, b))


def to_points(traj: TrajectoryLike) -> List[Point]:
    """
    Accept common trajectory inputs such as:
    - list/tuple of (x, y)
    - numpy-like arrays with shape (n, 2)
    - shapely LineString
    """
    if LineString is not None and isinstance(traj, LineString):
        return [(float(x), float(y)) for x, y in traj.coords]

    if hasattr(traj, "coords"):
        return [(float(x), float(y)) for x, y in traj.coords]

    return [(float(p[0]), float(p[1])) for p in traj]


def to_linestring(points: Sequence[Point]) -> Any:
    if LineString is None:
        raise ImportError("shapely is not installed, cannot build LineString output.")
    return LineString(points)


def angle_between(a: Point, b: Point) -> float:
    ua = unit(a)
    ub = unit(b)
    dot = max(-1.0, min(1.0, ua[0] * ub[0] + ua[1] * ub[1]))
    return math.degrees(math.acos(dot))


def estimate_direction(points: Sequence[Point], at_end: bool, window: int = 5) -> Point:
    """
    Use a small local segment to estimate the direction near a trajectory endpoint.
    This is more stable than using only the last single segment.
    """
    if len(points) < 2:
        raise ValueError("At least two points are required to estimate direction.")

    size = min(window, len(points))
    segment = points[-size:] if at_end else points[:size]
    direction = sub(segment[-1], segment[0])

    if norm(direction) == 0:
        for i in range(1, len(segment)):
            delta = sub(segment[i], segment[i - 1])
            if norm(delta) > 0:
                direction = delta
                break

    return unit(direction)


def cubic_bezier(p0: Point, p1: Point, p2: Point, p3: Point, samples: int = 30) -> List[Point]:
    if samples < 2:
        raise ValueError("samples must be >= 2")

    curve = []
    for i in range(samples):
        t = i / (samples - 1)
        one_minus_t = 1.0 - t
        x = (
            one_minus_t ** 3 * p0[0]
            + 3 * one_minus_t ** 2 * t * p1[0]
            + 3 * one_minus_t * t ** 2 * p2[0]
            + t ** 3 * p3[0]
        )
        y = (
            one_minus_t ** 3 * p0[1]
            + 3 * one_minus_t ** 2 * t * p1[1]
            + 3 * one_minus_t * t ** 2 * p2[1]
            + t ** 3 * p3[1]
        )
        curve.append((x, y))
    return curve


def segment_direction(points: Sequence[Point], idx: int) -> Point:
    if len(points) < 2:
        return (0.0, 0.0)
    if idx <= 0:
        return unit(sub(points[1], points[0]))
    if idx >= len(points) - 1:
        return unit(sub(points[-1], points[-2]))
    return unit(sub(points[idx + 1], points[idx - 1]))


def find_overlap_window(
    traj1: Sequence[Point],
    traj2: Sequence[Point],
    dist_thresh: float = 0.8,
    angle_thresh: float = 20.0,
    min_pairs: int = 2,
    search_tail: int = 8,
    search_head: int = 8,
) -> Tuple[int | None, int | None]:
    """
    Find a small overlap between the tail of traj1 and the head of traj2.
    Returns the first overlapping index in traj1 tail and the last overlapping
    index in traj2 head.
    """
    if len(traj1) < 2 or len(traj2) < 2:
        return None, None

    start_i = max(0, len(traj1) - search_tail)
    end_j = min(len(traj2), search_head)
    matches: List[Tuple[int, int]] = []

    for i in range(start_i, len(traj1)):
        dir1 = segment_direction(traj1, i)
        for j in range(0, end_j):
            dir2 = segment_direction(traj2, j)
            if distance(traj1[i], traj2[j]) <= dist_thresh and angle_between(dir1, dir2) <= angle_thresh:
                matches.append((i, j))

    if len(matches) < min_pairs:
        return None, None

    i_start = min(i for i, _ in matches)
    j_end = max(j for _, j in matches)
    return i_start, j_end


def smooth_connect_traj(
    traj1: TrajectoryLike,
    traj2: TrajectoryLike,
    trim1: int = 3,
    trim2: int = 3,
    direction_window: int = 5,
    samples: int = 30,
    tension: float = 0.35,
    return_linestring: bool = False,
) -> List[Point]:
    """
    Connect two trajectories with a smooth cubic Bezier transition.

    Steps:
    1. Trim a few noisy points near the stitching area.
    2. Estimate endpoint directions from local neighborhoods.
    3. Build a cubic Bezier bridge using endpoint positions and directions.
    4. Merge the first trajectory, bridge, and second trajectory.
    """
    points1 = to_points(traj1)
    points2 = to_points(traj2)

    if len(points1) < max(trim1 + 2, 2):
        raise ValueError("traj1 is too short for the requested trim.")
    if len(points2) < max(trim2 + 2, 2):
        raise ValueError("traj2 is too short for the requested trim.")

    kept1 = list(points1[:-trim1]) if trim1 > 0 else list(points1)
    kept2 = list(points2[trim2:]) if trim2 > 0 else list(points2)

    if len(kept1) < 2 or len(kept2) < 2:
        raise ValueError("Not enough points remain after trimming.")

    start = kept1[-1]
    end = kept2[0]

    dir1 = estimate_direction(kept1, at_end=True, window=direction_window)
    dir2 = estimate_direction(kept2, at_end=False, window=direction_window)

    gap = distance(start, end)
    handle_len = max(gap * tension, 0.5)

    control1 = add(start, mul(dir1, handle_len))
    control2 = sub(end, mul(dir2, handle_len))

    bridge = cubic_bezier(start, control1, control2, end, samples=samples)

    merged = kept1[:-1] + bridge + kept2[1:]
    if return_linestring:
        return to_linestring(merged)
    return merged


def merge_overlapping_traj(
    traj1: TrajectoryLike,
    traj2: TrajectoryLike,
    overlap_dist_thresh: float = 0.8,
    overlap_angle_thresh: float = 20.0,
    overlap_min_pairs: int = 2,
    smooth_gap_thresh: float = 3.5,
    trim1: int = 2,
    trim2: int = 2,
    direction_window: int = 5,
    samples: int = 30,
    tension: float = 0.35,
    return_linestring: bool = False,
) -> List[Point]:
    """
    Merge two trajectories when there may be a small overlapping region near
    the joint and a small endpoint misalignment.
    """
    points1 = to_points(traj1)
    points2 = to_points(traj2)

    i_start, j_end = find_overlap_window(
        points1,
        points2,
        dist_thresh=overlap_dist_thresh,
        angle_thresh=overlap_angle_thresh,
        min_pairs=overlap_min_pairs,
    )

    if i_start is not None and j_end is not None:
        stitched1 = list(points1[: i_start + 1])
        stitched2 = list(points2[j_end:])
    else:
        stitched1 = list(points1)
        stitched2 = list(points2)

    gap = distance(stitched1[-1], stitched2[0])
    if gap <= smooth_gap_thresh:
        return smooth_connect_traj(
            stitched1,
            stitched2,
            trim1=min(trim1, max(0, len(stitched1) - 2)),
            trim2=min(trim2, max(0, len(stitched2) - 2)),
            direction_window=direction_window,
            samples=samples,
            tension=tension,
            return_linestring=return_linestring,
        )

    merged = stitched1 + stitched2
    if return_linestring:
        return to_linestring(merged)
    return merged


def sample_data() -> Tuple[List[Point], List[Point]]:
    """
    Two trajectories that should connect, but direct endpoint linking would
    produce an awkward zig-zag around the joint.
    """
    traj1 = [
        (0.0, 0.0),
        (1.0, 0.2),
        (2.0, 0.6),
        (3.0, 1.0),
        (4.0, 1.5),
        (5.0, 2.1),
        (6.0, 2.8),
        (7.0, 3.4),
    ]
    traj2 = [
        (8.3, 5.0),
        (9.2, 5.4),
        (10.2, 5.7),
        (11.2, 5.9),
        (12.2, 6.0),
        (13.2, 6.1),
    ]
    return traj1, traj2


def sample_overlap_data() -> Tuple[List[Point], List[Point]]:
    """
    Two mostly aligned trajectories with a small overlap and a slight offset.
    Direct stitching around the overlap can create a local zig-zag.
    """
    traj1 = [
        (0.0, 0.0),
        (1.0, 0.1),
        (2.0, 0.3),
        (3.0, 0.5),
        (4.0, 0.7),
        (5.0, 0.9),
        (6.0, 1.1),
        (7.0, 1.3),
        (8.0, 1.5),
    ]
    traj2 = [
        (7.2, 1.8),
        (8.1, 1.9),
        (9.0, 2.0),
        (10.0, 2.1),
        (11.0, 2.2),
        (12.0, 2.3),
    ]
    return traj1, traj2


def print_points(title: str, points: Iterable[Point], limit: int = 8) -> None:
    print(title)
    for idx, point in enumerate(points):
        if idx >= limit:
            print("...")
            break
        print(f"  {idx:02d}: ({point[0]:.3f}, {point[1]:.3f})")


def maybe_plot(
    traj1: Sequence[Point],
    traj2: Sequence[Point],
    merged: Sequence[Point],
    save_path: str = "trajectory_smooth_connect_demo.png",
) -> None:
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        print("\nmatplotlib not installed, skipping plot.")
        return

    x1, y1 = zip(*traj1)
    x2, y2 = zip(*traj2)
    xm, ym = zip(*merged)

    plt.figure(figsize=(8, 5))
    plt.plot(x1, y1, "o-", label="traj1")
    plt.plot(x2, y2, "o-", label="traj2")
    plt.plot(
        [traj1[-1][0], traj2[0][0]],
        [traj1[-1][1], traj2[0][1]],
        "r--",
        label="direct link",
    )
    plt.plot(xm, ym, "g-", linewidth=2.5, label="smooth merged")
    plt.axis("equal")
    plt.legend()
    plt.title("Smooth trajectory connection with cubic Bezier")
    plt.tight_layout()
    plt.savefig(save_path, dpi=150)
    plt.close()
    print(f"\nplot saved to: {save_path}")


def main() -> None:
    traj1, traj2 = sample_overlap_data()
    merged = merge_overlapping_traj(
        traj1,
        traj2,
        overlap_dist_thresh=0.9,
        overlap_angle_thresh=15.0,
        overlap_min_pairs=2,
        trim1=1,
        trim2=1,
        direction_window=4,
        samples=25,
        tension=0.4,
    )

    print_points("traj1:", traj1)
    print_points("\ntraj2:", traj2)
    print_points("\nmerged:", merged, limit=12)
    maybe_plot(traj1, traj2, merged)

    if LineString is not None:
        line1 = LineString(traj1)
        line2 = LineString(traj2)
        merged_line = merge_overlapping_traj(
            line1,
            line2,
            overlap_dist_thresh=0.9,
            overlap_angle_thresh=15.0,
            overlap_min_pairs=2,
            trim1=1,
            trim2=1,
            direction_window=4,
            samples=25,
            tension=0.4,
            return_linestring=True,
        )
        print(f"\nmerged LineString length: {merged_line.length:.3f}")


if __name__ == "__main__":
    main()
