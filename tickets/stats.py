"""Overview (statistics): what the help desk did over a period. Plain numbers for the page (tickets/overview.html),
which draws them itself: no chart library.

Periods: the last 30 or 90 days (counted by week), the last 12 months, or everything (by month).
"""
from collections import Counter
from datetime import date, datetime, time, timedelta
from statistics import median

from django.contrib.auth import get_user_model
from django.db.models import Count, Q, Sum
from django.utils import formats, timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from inventory.models import KINDS

from .models import CATEGORIES, FINAL_STATUSES, STATUSES, Ticket, WorkLogEntry

PERIODS = [("30d", gettext_lazy("30 days")), ("90d", gettext_lazy("90 days")), ("12m", gettext_lazy("12 months")),
           ("all", gettext_lazy("All"))]
DAYS = {"30d": 30, "90d": 90, "12m": 365}
TOP = 8  # longer lists end in "Other"


def _start(period, now):
    if period in DAYS:
        return now - timedelta(days=DAYS[period])
    first = Ticket.objects.order_by("opened_at").values_list("opened_at", flat=True).first()
    return first or now


def _buckets(period, start, now):
    """[(first day, last day, label)] covering start → now: weeks for a short period, months otherwise."""
    today = timezone.localtime(now).date()
    day = timezone.localtime(start).date()
    out = []
    if period in ("30d", "90d"):
        day -= timedelta(days=day.weekday())  # from Monday
        while day <= today:
            end = day + timedelta(days=6)
            out.append((day, end, formats.date_format(day, "j M")))
            day = end + timedelta(days=1)
    else:
        day = day.replace(day=1)
        while day <= today:
            nxt = (day.replace(day=28) + timedelta(days=4)).replace(day=1)
            out.append((day, nxt - timedelta(days=1), formats.date_format(day, "M Y")))
            day = nxt
    return out


def _local_day(dt):
    return timezone.localtime(dt).date()


def _bars(counter, labels, empty_label, top=TOP):
    """[{"label", "n", "pct"}] largest first; past `top`, the rest is "Other"."""
    rows = [(labels.get(k, k) if k else empty_label, n) for k, n in counter.most_common()]
    if len(rows) > top:
        rest = sum(n for _l, n in rows[top - 1:])
        rows = rows[:top - 1] + [(_("The rest"), rest)]
    biggest = max((n for _l, n in rows), default=0)
    return [{"label": str(label), "n": n, "pct": round(100 * n / biggest, 1) if biggest else 0} for label, n in rows]


def _donut(rows, r=42, width=14):
    """The breakdown as a ring: the three largest in the theme's chart colours, the rest in grey. Geometry for
    circles drawn with stroke-dasharray (a 2-unit gap of background between slices)."""
    total = sum(x["n"] for x in rows)
    if not total:
        return {"slices": [], "total": 0}
    top = sorted(rows, key=lambda x: -x["n"])
    parts = top[:3]
    rest = sum(x["n"] for x in top[3:])
    if rest:
        parts = parts + [{"label": _("The rest"), "n": rest, "rest": True}]
    circ = 2 * 3.14159265 * r
    gap = 2 if len(parts) > 1 else 0
    slices, offset = [], 0
    for i, p in enumerate(parts):
        length = circ * p["n"] / total
        slices.append({"label": p["label"], "n": p["n"], "pct": round(100 * p["n"] / total),
                       "tone": "rest" if p.get("rest") else f"s-{i + 1}",
                       "dash": f"{max(0.0, length - gap):.2f} {circ:.2f}", "offset": f"{-offset:.2f}"})
        offset += length
    return {"slices": slices, "total": total, "r": r, "width": width}


def _heatmap(opened, week_start="mon"):
    """Tickets opened by weekday and hour: 7 rows × 24 columns, with a level 0-5 for the shade."""
    from django.utils.dates import WEEKDAYS_ABBR

    grid = [[0] * 24 for _d in range(7)]
    for d in opened.values_list("opened_at", flat=True):
        local = timezone.localtime(d)
        grid[local.weekday()][local.hour] += 1
    order = [6, 0, 1, 2, 3, 4, 5] if week_start == "sun" else list(range(7))
    peak = max([1] + [max(r) for r in grid])
    rows = []
    for wd in order:
        cells = [{"h": h, "n": n, "level": 0 if not n else min(5, 1 + int(4 * n / peak))} for h, n in enumerate(grid[wd])]
        rows.append({"day": str(WEEKDAYS_ABBR[wd]), "cells": cells})
    return {"rows": rows, "peak": peak, "hours": list(range(24))}


def _duration(hours):
    if hours is None:
        return "—"
    if hours < 1:
        return _("%(n)s min") % {"n": max(1, round(hours * 60))}
    if hours < 48:
        return _("%(n)s h") % {"n": formats.number_format(round(hours, 1), 1 if hours < 10 else 0)}
    return _("%(n)s days") % {"n": formats.number_format(round(hours / 24, 1), 1)}


def overview(period="12m", week_start="mon"):
    if period not in dict(PERIODS):
        period = "12m"
    now = timezone.now()
    start = _start(period, now)
    tickets = Ticket.objects.all()
    opened = tickets.filter(opened_at__gte=start)
    closed = tickets.filter(status__in=FINAL_STATUSES, closed_at__gte=start)

    hours = [(t.closed_at - t.opened_at).total_seconds() / 3600 for t in closed.only("opened_at", "closed_at")
             if t.closed_at and t.opened_at and t.closed_at >= t.opened_at]
    n_closed = closed.count()
    solved = closed.filter(status="solved").count()
    minutes = WorkLogEntry.objects.filter(is_event=False, created_at__gte=start).aggregate(m=Sum("minutes"))["m"] or 0

    # Opened and closed, week by week or month by month.
    buckets = _buckets(period, start, now)
    opened_days = Counter(_local_day(d) for d in opened.values_list("opened_at", flat=True))
    closed_days = Counter(_local_day(d) for d in closed.values_list("closed_at", flat=True) if d)
    series = []
    for first, last, label in buckets:
        series.append({"label": label,
                       "opened": sum(n for d, n in opened_days.items() if first <= d <= last),
                       "closed": sum(n for d, n in closed_days.items() if first <= d <= last)})

    statuses = dict(STATUSES)
    by_result = Counter(closed.values_list("status", flat=True))
    users = get_user_model().objects.filter(is_active=True)
    people = []
    for u in users:
        row = {"name": u.name,
               "open": tickets.open().filter(assignee=u).count(),
               "closed": closed.filter(Q(closed_by=u) | Q(closed_by=None, assignee=u)).count(),
               "minutes": WorkLogEntry.objects.filter(is_event=False, author=u, created_at__gte=start).aggregate(m=Sum("minutes"))["m"] or 0}
        if row["open"] or row["closed"] or row["minutes"]:
            row["hours"] = formats.number_format(round(row["minutes"] / 60, 1), 1)
            people.append(row)
    people.sort(key=lambda r: (-r["closed"], -r["open"], r["name"]))

    oldest = []
    for t in tickets.open().order_by("opened_at")[:8]:
        oldest.append({"t": t, "days": (now - t.opened_at).days})

    breakdowns = {
        "by_category": _bars(Counter(opened.values_list("category", flat=True)), {k: str(v) for k, v in CATEGORIES}, _("Other")),
        "by_department": _bars(Counter((d or "").strip() for d in opened.values_list("req_department", flat=True)), {}, _("No department")),
        "by_kind": _bars(Counter(opened.values_list("eq_kind", flat=True)), {k: str(v) for k, v in KINDS}, _("No device")),
        "by_result": _bars(by_result, {k: str(v) for k, v in statuses.items()}, "—", top=len(STATUSES)),
    }
    return {
        **breakdowns, **{k.replace("by_", "donut_"): _donut(v) for k, v in breakdowns.items()},
        "period": period, "periods": PERIODS, "start": start, "has_data": opened.exists() or n_closed > 0,
        "kpis": {
            "open_now": tickets.open().count(),
            "opened": opened.count(),
            "closed": n_closed,
            "median": _duration(median(hours) if hours else None),
            "solved_pct": round(100 * solved / n_closed) if n_closed else None,
            "hours": formats.number_format(round(minutes / 60, 1), 1),
        },
        "series": series,
        "people": people,
        "heatmap": _heatmap(opened, week_start),
        "oldest": oldest,
    }


def line_chart(series, width=720, height=230):
    """Geometry for the opened / closed lines (SVG in the template): points, gridlines, labels, hover columns."""
    left, right, top, bottom = 34, 118, 12, 30
    n = len(series)
    peak = max([1] + [max(s["opened"], s["closed"]) for s in series])
    step_y = next(s for s in (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 10**9) if peak / s <= 5)
    top_y = step_y * -(-peak // step_y)
    plot_w, plot_h = width - left - right, height - top - bottom
    x = lambda i: left + (plot_w * (i + 0.5) / n if n else 0)
    y = lambda v: top + plot_h - plot_h * v / top_y
    every = max(1, -(-n // 8))  # at most about 8 labels under the axis
    cols = []
    for i, s in enumerate(series):
        bar_w = max(2.0, min(18.0, (plot_w / n - 6) / 2)) if n else 0
        cols.append({**s, "x": round(x(i), 1), "y_opened": round(y(s["opened"]), 1), "y_closed": round(y(s["closed"]), 1),
                     "bar_w": round(bar_w, 1), "bar1_x": round(x(i) - bar_w - 1, 1), "bar2_x": round(x(i) + 1, 1),
                     "h_opened": round(plot_h * s["opened"] / top_y, 1), "h_closed": round(plot_h * s["closed"] / top_y, 1),
                     "hit_x": round(left + plot_w * i / n, 1), "hit_w": round(plot_w / n, 1),
                     "show_label": (n - 1 - i) % every == 0})  # counted back from the newest: it always has its label
    def column(x0, w, h):
        """A column with its top corners rounded (4 units), standing on the baseline."""
        if h <= 0:
            return ""
        base, top_ = top + plot_h, top + plot_h - h
        r = min(4.0, w / 2, h)
        return (f"M{x0:.1f},{base:.1f} V{top_ + r:.1f} Q{x0:.1f},{top_:.1f} {x0 + r:.1f},{top_:.1f} "
                f"H{x0 + w - r:.1f} Q{x0 + w:.1f},{top_:.1f} {x0 + w:.1f},{top_ + r:.1f} V{base:.1f} Z")

    for c in cols:
        c["col_opened"] = column(c["bar1_x"], c["bar_w"], c["h_opened"])
        c["col_closed"] = column(c["bar2_x"], c["bar_w"], c["h_closed"])
    grid = [{"v": v, "y": round(y(v), 1)} for v in range(0, top_y + 1, step_y)]
    points = lambda key: " ".join(f"{c['x']},{c['y_' + key]}" for c in cols)
    last = cols[-1] if cols else None
    # The end labels, kept apart when the lines end close together.
    end_opened, end_closed = (last["y_opened"], last["y_closed"]) if last else (0, 0)
    if abs(end_opened - end_closed) < 14:
        mid = (end_opened + end_closed) / 2
        end_opened, end_closed = (mid - 7, mid + 7) if series[-1]["opened"] >= series[-1]["closed"] else (mid + 7, mid - 7)
    base = round(top + plot_h, 1)
    area = lambda key: (f"{cols[0]['x']},{base} " + points(key) + f" {cols[-1]['x']},{base}") if cols else ""
    return {"width": width, "height": height, "left": left, "plot_right": width - right, "base_y": top + plot_h,
            "opened_area": area("opened"), "closed_area": area("closed"),
            "cols": cols, "grid": grid, "opened_points": points("opened"), "closed_points": points("closed"),
            "end_x": round(last["x"] + 10, 1) if last else 0, "end_opened": round(end_opened + 4, 1),
            "end_closed": round(end_closed + 4, 1), "label_y": height - 8}
