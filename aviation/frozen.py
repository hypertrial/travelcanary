"""Acquire the launch study without discovery or a moving calendar."""

from . import sources
from .archive import REGISTRY, months


def acquire(store):
    window = months("2026-10", 36)
    if (
        sorted(REGISTRY) != window
        or store.setting("end", window[-1]) != window[-1]
        or int(store.setting("count", "36")) != len(window)
    ):
        raise ValueError("Use a separate frozen study directory and the original release registry")
    failures = []
    for month in window:
        targets = {"report": [REGISTRY[month]]}
        if month >= "2025-11":
            targets["flights"] = sources.flight_urls(month)
        for kind, urls in targets.items():
            previous = store.editions(month, kind)
            if previous:
                store.original(previous[0]["sha"])
                continue
            result = store.acquire(month, kind, urls)
            print(month, kind, result, flush=True)
            if result != "available":
                failures.append(f"{month} {kind}")
    if failures:
        raise ValueError("Missing frozen inputs. Retry frozen after checking status: " + ", ".join(failures))
