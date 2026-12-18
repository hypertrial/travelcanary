"""Return a public reason code without exposing worker logs or source URLs."""

import sys

from .archive import Store


def reason(store, started):
    if store.setting("unsupported"):
        return "unsupported"
    failed = {
        (kind, result)
        for kind, result in store.db.execute(
            "SELECT kind,result FROM attempts WHERE checked>=? AND result!='available'", (started,)
        )
    }
    if ("report", "HTTP 403") in failed:
        return "dot-denied"
    return "bts-unavailable" if any(k == "flights" for k, _ in failed) else "incomplete"


if __name__ == "__main__":
    with Store() as state:
        print(reason(state, sys.argv[1]))
