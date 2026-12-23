#!/usr/bin/env python3
"""Decide each change of an order's state, and print it as the one storage write that makes it.

Usage:
    python3 claim.py sweep ORDERS...
    python3 claim.py take --status STATUS.json ID ORDERS...
    python3 claim.py finish --take TAKE.json --version N --result RESULT.json done|stopped ORDERS...

ORDERS are the files that the storage tool's list of the orders collection was saved to, one for each page: one JSON
object on a line, with id, data and version. List them again right before each command.

sweep   prints {writes, queued, unwritable}: a write for each order taken more than 6 hours ago (interrupted) and for
        each queued order that the owner took back (cancelled); the id and kind of every other queued order, oldest
        first; and each document that is neither an order nor a cancel and still looks unfinished, with the reason.
take    prints {id, change, reason, write, prompt} for one queued order. change is the state it moves to: cancelled
        when a cancel names it, otherwise what orders.py decides on STATUS.json, which must be fresh. prompt is what
        orders.py printed, and only an order whose write to taken was accepted may be run with it.
finish  prints {id, change, reason, write} for an order this run took. TAKE.json is what take printed, N the version
        that storage answered to that write, and RESULT.json holds {"text": ..., "links": [...]}.

write is {"ops": [...]}, to send as it is with the storage tool, or null when there is nothing to write. This script
never writes to storage itself.

Exit status: 0 when it printed a write (sweep: always); 1 when there is nothing to write, and the reason says why;
2, printing nothing, when an input cannot be read; 3 when STATUS.json is not fresh, so derive it again.

The rules
---------
- CHANGES holds every change a run may make. Anything else is refused.
- Every write names the version just read, so storage refuses it if the order has changed since. Of two runs that
  take one order, one is accepted. The other leaves the order alone.
- An order holds no name of the run that took it. A run knows an order as its own by two things that only it has: the
  version its own write was answered with, and the taken_at it wrote, to the microsecond. finish asks for both.
- An order as it would be after the write must be valid, or nothing is printed to write.

Standard library only.
"""

import argparse
import datetime
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import orders  # noqa: E402  (beside this file)

# Every change a run may make, from each state. The other states are last ones.
CHANGES = {
    "queued": ("taken", "stopped", "out_of_date", "queued", "cancelled"),
    "taken": ("done", "stopped", "interrupted"),
}
LAST = ("done", "stopped", "interrupted", "out_of_date", "cancelled")

INTERRUPTED_AFTER = datetime.timedelta(hours=6)
# How old a status may be when an order is taken on it. An estimate: deriving one takes under a minute.
FRESH_FOR = datetime.timedelta(minutes=15)

# An id is put in a path and, by the run, in a command line, so it may hold nothing else.
ID = re.compile(orders.SCHEMA["$defs"]["cancel"]["properties"]["cancels"]["pattern"])


class Refused(Exception):
    """There is nothing to write, and this is why."""


class Stale(Exception):
    """The status is not fresh."""


def written(now):
    return now.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def when(text):
    """A stored time, or None when it is not one."""
    try:
        return orders.moment(text)
    except (TypeError, ValueError):
        return None


# --- What storage holds ----------------------------------------------------------------------------------------------

def read_rows(paths):
    """The documents of the orders collection by id. Raises ValueError when a file is not such a list."""
    rows = {}
    for path in paths:
        with open(path, encoding="utf-8") as f:
            for number, line in enumerate(f, 1):
                if not line.strip():
                    continue
                row = json.loads(line)
                if not (isinstance(row, dict) and isinstance(row.get("id"), str) and type(row.get("version")) is int):
                    raise ValueError("line %d of %s has no id and version" % (number, path))
                if row["id"] in rows:
                    raise ValueError("%s is listed twice" % orders.shown(row["id"]))
                rows[row["id"]] = {"id": row["id"], "version": row["version"], "data": row.get("data")}
    return rows


def is_cancel(row):
    return isinstance(row["data"], dict) and "cancels" in row["data"]


def cancelled(rows, order_id):
    """Whether any document takes this order back. A cancel's own id says nothing, so only its field counts."""
    return any(is_cancel(row) and row["data"]["cancels"] == order_id for row in rows.values())


def problems(row):
    out = [] if ID.fullmatch(row["id"]) else ["its id is not written as it must be"]
    return out + orders.errors(row["data"], "order")


# --- One change ------------------------------------------------------------------------------------------------------

def change(row, state, now, result):
    """The write that moves an order to a state, or None when it would change nothing. Raises Refused."""
    wrong = problems(row)
    if wrong:
        raise Refused("The document is not a valid order, so its state cannot be stored: %s." % "; ".join(wrong))
    order = row["data"]
    if state not in CHANGES.get(order["state"], ()):
        raise Refused("An order that is %s cannot become %s." % (order["state"], state))
    if state in LAST and result is None:
        raise Refused("An order that has ended must say what came of it.")
    fields = {"state": state, "result": result}
    if state == "taken":
        fields["taken_at"] = written(now)
    if state in LAST:
        fields["finished_at"] = written(now)
    after = dict(order, **fields)
    wrong = orders.errors(after, "order")
    if wrong:
        raise Refused("The change would leave an invalid order: %s." % "; ".join(wrong))
    if after == order:
        return None
    return {"ops": [{"op": "update", "path": "orders/" + row["id"], "ifVersion": row["version"], "data": fields}]}


def said(text):
    return {"text": text, "links": []}


def printed(row, state, now, reason, result):
    return {"id": row["id"], "change": state, "reason": reason, "write": change(row, state, now, result)}


def cancel(row, now):
    reason = "The owner took it back before a run took it."
    return printed(row, "cancelled", now, reason, said(reason))


# --- The three commands ----------------------------------------------------------------------------------------------

def sweep(rows, now):
    writes, queued, unwritable = [], [], []
    for row in rows.values():
        if is_cancel(row):
            continue
        order = row["data"]
        wrong = problems(row)
        if wrong:
            if not (isinstance(order, dict) and order.get("state") in LAST):
                unwritable.append({"id": orders.shown(row["id"]), "reason": "; ".join(wrong)})
        elif order["state"] == "taken":
            taken = when(order["taken_at"])
            if taken is None:
                unwritable.append({"id": orders.shown(row["id"]), "reason": "it is taken, but not since when"})
            elif now - taken > INTERRUPTED_AFTER:
                reason = ("Its run did not finish within 6 hours, so it may have stopped partway. It was not run "
                          "again. See what it left before you queue it again.")
                writes.append(printed(row, "interrupted", now, reason, said(reason)))
        elif order["state"] == "queued":
            if cancelled(rows, row["id"]):
                writes.append(cancel(row, now))
            else:
                queued.append(row)
    queued.sort(key=lambda row: (when(row["data"]["queued_at"]) or datetime.datetime.max, row["id"]))
    return {"writes": writes, "queued": [{"id": row["id"], "kind": row["data"]["kind"]} for row in queued],
            "unwritable": unwritable}


def check_fresh(status, rows, now):
    """Raise Stale when the status is old, or was derived before the last order that ran had ended: that order may
    have changed what this one rests on."""
    as_of = orders.Status(status).as_of
    if now - as_of > FRESH_FOR:
        raise Stale("The status was derived more than %d minutes ago." % (FRESH_FOR.total_seconds() // 60))
    for row in rows.values():
        order = row["data"]
        if is_cancel(row) or problems(row) or order["taken_at"] is None or order["state"] not in ("done", "stopped"):
            continue
        ended = when(order["finished_at"])
        if ended is not None and ended > as_of:
            raise Stale("The order %s ended after the status was derived." % row["id"])


def take(rows, order_id, status, now):
    row = rows.get(order_id)
    if row is None:
        raise Refused("There is no order with that id.")
    if is_cancel(row):
        raise Refused("This is a cancel, not an order.")
    if not problems(row) and row["data"]["state"] != "queued":
        raise Refused("The order is %s, not queued, so leave it alone." % row["data"]["state"])
    if cancelled(rows, order_id):
        return dict(cancel(row, now), prompt=None)
    check_fresh(status, rows, now)
    got = orders.decide(row["data"], status)
    if got["state"] is None:
        raise Refused(got["reason"])
    result = None if got["verdict"] == "run" else said(got["reason"])
    return dict(printed(row, got["state"], now, got["reason"], result), prompt=got["prompt"])


def finish(rows, taken, version, state, result, now):
    op = taken["write"]["ops"][0]
    if taken["change"] != "taken" or op["path"] != "orders/" + taken["id"]:
        raise Refused("What take printed was not a write to taken, so this run took nothing.")
    row = rows.get(taken["id"])
    if row is None:
        raise Refused("There is no order with that id.")
    if problems(row):
        change(row, state, now, result)  # says what is wrong
    if row["data"]["state"] != "taken":
        raise Refused("The order is %s now, not taken, so leave it alone." % row["data"]["state"])
    if row["version"] != version or row["data"]["taken_at"] != op["data"]["taken_at"]:
        raise Refused("Another run has taken this order, or changed it since, so leave it alone.")
    return printed(row, state, now, "This run took it.", result)


# --- The command line ------------------------------------------------------------------------------------------------

def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def run(args, now):
    rows = read_rows(args.orders)
    if args.command == "sweep":
        return sweep(rows, now)
    if args.command == "take":
        status = read_json(args.status)
        orders.Status(status)
        return take(rows, args.id, status, now)
    return finish(rows, read_json(args.take), args.version, args.state, read_json(args.result), now)


def main(argv):
    parser = argparse.ArgumentParser(prog="claim.py", description="Decide each change of an order's state.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("sweep")
    p = commands.add_parser("take")
    p.add_argument("--status", required=True)
    p.add_argument("id")
    p = commands.add_parser("finish")
    p.add_argument("--take", required=True)
    p.add_argument("--version", required=True, type=int)
    p.add_argument("--result", required=True)
    p.add_argument("state", choices=("done", "stopped"))
    for p in commands.choices.values():
        p.add_argument("orders", nargs="+")
    args = parser.parse_args(argv)
    now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    nothing = {"id": getattr(args, "id", None), "change": None, "write": None, "prompt": None}
    try:
        got = run(args, now)
    except (OSError, ValueError, KeyError, IndexError, TypeError) as e:
        sys.stderr.write("claim.py: an input cannot be read: %s: %s\n" % (type(e).__name__, e))
        return 2
    except (Refused, Stale) as e:
        got = dict(nothing, reason=str(e))
        print(json.dumps(got, indent=2, ensure_ascii=False))
        return 3 if isinstance(e, Stale) else 1
    print(json.dumps(got, indent=2, ensure_ascii=False))
    return 0 if args.command == "sweep" or got["write"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
