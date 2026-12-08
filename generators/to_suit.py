"""Resolving the parts marked "top": "to suit" against the model's ceilings, without Blender.

The Blender builder passes `cast_up(x, y, z)`: the height of the first surface straight above (x, y, z), or None when
there is none. Everything here is plain arithmetic on rows, so it is tested outside Blender (tests/run_tests.py).
"""
import math

SAMPLE_STEP = 0.200     # closer than the narrowest beam (250), so a beam between two samples cannot be missed
INSET = 0.005           # samples stay inside a part's footprint, off its edges
START_BELOW = 0.500     # rays start this far under the door line, so a ceiling at or below the line is found, not passed
SAME_HEIGHT = 0.005     # the measured ceiling and the assumed one agree within this


def samples(b):
    """Points over a box's footprint, no further apart than SAMPLE_STEP."""
    def along(a0, a1):
        a0, a1 = a0 + INSET, a1 - INSET
        if a1 <= a0: return [(a0 + a1) / 2]
        n = max(1, math.ceil((a1 - a0) / SAMPLE_STEP))
        return [a0 + (a1 - a0) * i / n for i in range(n + 1)]
    return [(x, y) for x in along(b[0], b[3]) for y in along(b[1], b[4])]


def lowest_ceiling(b, cast_up):
    """The lowest surface above a part's footprint, and how many samples found nothing above them."""
    hits = [cast_up(x, y, b[5] - START_BELOW) for x, y in samples(b)]
    found = [z for z in hits if z is not None]
    return (min(found) if found else None), len(hits) - len(found)


def resolve(rows, cast_up, assumed_ceiling=None):
    """Rows with each to-suit top raised to the ceiling above it, and a report line for every run that needs a look.
    Heights in the report are model z in mm, so first-floor door lines read 6 112, not 2 800.

    assumed_ceiling: {run: z} from the model assumptions, compared with what the geometry gives."""
    mm = lambda v: round(v * 1000)
    out, report = [], []
    for r in rows:
        r = dict(r, b=list(r['b']))
        out.append(r)
        if r.get('top') != 'to suit': continue
        run, door_line = r['run'], r['b'][5]
        low, missed = lowest_ceiling(r['b'], cast_up)
        if missed:
            report.append(f"{run}: no ceiling found above {missed} points of {r['o']}; it is left at the door line"); continue
        if low <= door_line + 1e-6:
            report.append(f"{run}: the model's ceiling (z {mm(low)}) is at or below the door line (z {mm(door_line)}) above {r['o']}; nothing is built above the doors")
            continue
        r['b'][5] = low
        if 'min_clear_above' in r and low - door_line < r['min_clear_above'] - 1e-6:
            report.append(f"{run}: {mm(low - door_line)} clear above the door line (z {mm(door_line)}), needs at least {mm(r['min_clear_above'])}")
        assumed = (assumed_ceiling or {}).get(run)
        if assumed is not None and abs(low - assumed) > SAME_HEIGHT:
            report.append(f"{run}: the model's ceiling above {r['o']} is at z {mm(low)}, the assumptions file says z {mm(assumed)}")
    return out, sorted(set(report))
