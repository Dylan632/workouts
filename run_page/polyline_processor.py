import math
import os
from typing import List, Tuple

import polyline
from haversine import haversine

POLYLINE_SIMPLIFY_METERS = float(os.getenv("POLYLINE_SIMPLIFY_METERS", "3.0"))

try:
    IGNORE_POLYLINE = (
        polyline.decode(os.getenv("IGNORE_POLYLINE"))
        if os.getenv("IGNORE_POLYLINE")
        else []
    )
except Exception:
    print("IGNORE_POLYLINE is not a valid polyline")
    exit(1)

try:
    IGNORE_RANGE = int(os.getenv("IGNORE_RANGE", "0")) / 1000
    IGNORE_START_END_RANGE = int(os.getenv("IGNORE_START_END_RANGE", "0")) / 1000
except ValueError:
    print("IGNORE_RANGE or IGNORE_START_END_RANGE is not a number")
    exit(1)


def point_distance_in_range(
    point: Tuple[float], center_point: Tuple[float], distance: int
) -> bool:
    return haversine(point, center_point) < distance


def point_in_list_points_range(
    point: Tuple[float], points: List[Tuple[float]], distance: int
) -> bool:
    return any([point_distance_in_range(point, p, distance) for p in points])


def range_hiding(
    polyline: List[Tuple[float]], points: List[Tuple[float]], distance: int
) -> List[Tuple[float]]:
    return [
        point
        for point in polyline
        if not point_in_list_points_range(point, points, distance)
    ]


def start_end_hiding(polyline: List[Tuple[float]], distance: int) -> List[Tuple[float]]:
    start_index, end_index = 0, len(polyline) - 1

    starting_distance = 0
    for i in range(1, len(polyline)):
        starting_distance += haversine(polyline[i], polyline[i - 1])
        if starting_distance > distance:
            start_index = i
            break

    ending_distance = 0
    for i in range(len(polyline) - 2, -1, -1):
        ending_distance += haversine(polyline[i], polyline[i + 1])
        if ending_distance > distance:
            end_index = i
            break

    if start_index >= end_index:
        return []

    return polyline[start_index : end_index + 1]


def _perp_dist_m(
    pt: Tuple[float, float], a: Tuple[float, float], b: Tuple[float, float]
) -> float:
    cos_lat = math.cos(math.radians(a[0]))
    ax, ay = a[1] * cos_lat * 111320.0, a[0] * 111320.0
    bx, by = b[1] * cos_lat * 111320.0, b[0] * 111320.0
    px, py = pt[1] * cos_lat * 111320.0, pt[0] * 111320.0
    dx, dy = bx - ax, by - ay
    if dx == 0.0 and dy == 0.0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def simplify_points(
    points: List[Tuple[float, float]], tolerance_m: float
) -> List[Tuple[float, float]]:
    if tolerance_m <= 0 or len(points) <= 2:
        return points
    keep = [False] * len(points)
    keep[0] = True
    keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        start, end = stack.pop()
        if end - start <= 1:
            continue
        max_dist = -1.0
        split_idx = start
        a, b = points[start], points[end]
        for i in range(start + 1, end):
            dist = _perp_dist_m(points[i], a, b)
            if dist > max_dist:
                max_dist = dist
                split_idx = i
        if max_dist > tolerance_m:
            keep[split_idx] = True
            stack.append((start, split_idx))
            stack.append((split_idx, end))
    return [points[i] for i in range(len(points)) if keep[i]]


def filter_out(polyline_str):
    if not polyline_str:
        return
    pl = polyline.decode(polyline_str)
    if not pl:
        return polyline_str

    new_pl = start_end_hiding(pl, IGNORE_START_END_RANGE)
    new_pl = range_hiding(new_pl, IGNORE_POLYLINE, IGNORE_RANGE)
    new_pl = simplify_points(new_pl, POLYLINE_SIMPLIFY_METERS)

    if not new_pl:
        return
    return polyline.encode(new_pl)
