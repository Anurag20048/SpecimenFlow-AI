from math import dist


def route(stops):
    """Keep every booked time window in chronological order; optimize ties."""
    groups = {}
    for visit in stops:
        groups.setdefault(visit["start"], []).append(visit)

    def length(visits):
        points = [(0, 0), *((visit["x"], visit["y"]) for visit in visits), (0, 0)]
        return sum(dist(left, right) for left, right in zip(points, points[1:]))

    baseline = [visit for start in sorted(groups) for visit in groups[start]]
    optimized = []
    position = (0, 0)
    for start in sorted(groups):
        available = groups[start].copy()
        while available:
            choice = min(available, key=lambda visit: (dist(position, (visit["x"], visit["y"])), visit["id"]))
            available.remove(choice)
            optimized.append(choice)
            position = choice["x"], choice["y"]
    before, after = length(baseline), length(optimized)
    if after > before:
        optimized, after = baseline, before
    return {"stops": optimized, "baseline": round(before, 2), "distance": round(after, 2),
            "units": "synthetic grid units"}
