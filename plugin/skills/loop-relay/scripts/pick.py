#!/usr/bin/env python3
"""Say which queued order a check takes next, and which builds it leaves for a later one.

Usage:
    python3 pick.py --status STATUS.json [--tried ID]... ORDERS...

ORDERS are the files that the storage tool's list of the orders collection was saved to, as for claim.py: list them
again right before each use. STATUS.json is what loop-status's `loop_status.py --json` printed. Name with --tried
every order this check has already tried to take, whatever came of it.

It prints one JSON object:

    next     {id, kind} of the order to take now with claim.py, or null when this check takes no more
    builds   how many builds this check has started
    writes   once next is null: a write for each build left over, which stays queued and says why. Send each as it
             is with the storage tool

The rules
---------
- Parking or keeping a quiet loop goes first, because an answer moves its loop, which is then not quiet any more. Then
  answers, since they can unblock the rest. Then records, proofs, ship briefs and designs, then builds. The
  oldest of a kind goes first.
- One check starts at most 3 builds. One that was refused, was out of date or must wait was never started.
- Two builds of one check never change the same path. The later one waits for the next check.
- An order is tried once in a check, so one that must wait never holds up the rest.

It only reads, and it decides nothing about an order but its turn: claim.py still says whether it can be taken. It
exits 0, or 2, printing nothing, when an input cannot be read. Standard library only.
"""

import argparse
import datetime
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import claim  # noqa: E402  (beside this file)
orders = claim.orders

LOOP_STATUS = os.path.join(os.path.dirname(os.path.dirname(HERE)), "loop-status", "scripts", "loop_status.py")
_spec = importlib.util.spec_from_file_location("loop_relay_loop_status", LOOP_STATUS)
loop_status = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(loop_status)

KINDS = ("quiet", "answer", "record", "prove", "ship_brief", "design", "build")
MOST_BUILDS = 3


def touches(status, target):
    """What a concern's contract says it changes. Nothing for one the status does not have, which take refuses."""
    concern = status.concerns.get(target)
    return concern["contract"]["touches"] if concern else []


def shared(status, target, started):
    """The first path that a build would change and a started one changes too, or None."""
    for other in started:
        if other == target:
            return target
        for a in touches(status, other):
            for b in touches(status, target):
                hit = loop_status.paths_overlap(a, b)
                if hit:
                    return hit
    return None


def pick(rows, status_doc, tried, now):
    status = orders.Status(status_doc)
    # An order has a taken_at only once a run has taken it, so this counts the builds that were really started.
    started = [rows[i]["data"]["target"] for i in tried if i in rows and not claim.problems(rows[i])
               and rows[i]["data"]["kind"] == "build" and rows[i]["data"]["taken_at"] is not None]
    queued = [q for q in claim.sweep(rows, now)["queued"] if q["id"] not in tried]
    queued.sort(key=lambda q: KINDS.index(q["kind"]))  # a stable sort, so the oldest of a kind stays first
    left = []
    for q in queued:
        if q["kind"] == "build":
            if len(started) >= MOST_BUILDS:
                left.append((q["id"], "One check starts at most %d builds, and this one has. This build stays queued "
                                      "for the next check." % MOST_BUILDS))
                continue
            hit = shared(status, rows[q["id"]]["data"]["target"], started)
            if hit:
                left.append((q["id"], "A build that this check started changes %s too. This build stays queued for "
                                      "the next check." % hit))
                continue
        return {"next": q, "builds": len(started), "writes": []}
    writes = [claim.change(rows[i], "queued", now, claim.said(reason)) for i, reason in left]
    return {"next": None, "builds": len(started), "writes": [w for w in writes if w]}


def main(argv):
    parser = argparse.ArgumentParser(prog="pick.py", description="Say which queued order a check takes next.")
    parser.add_argument("--status", required=True)
    parser.add_argument("--tried", action="append", default=[], metavar="ID")
    parser.add_argument("orders", nargs="+")
    args = parser.parse_args(argv)
    now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    try:
        got = pick(claim.read_rows(args.orders), claim.read_json(args.status), args.tried, now)
    except (OSError, ValueError, KeyError, IndexError, TypeError) as e:
        sys.stderr.write("pick.py: an input cannot be read: %s: %s\n" % (type(e).__name__, e))
        return 2
    print(json.dumps(got, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
