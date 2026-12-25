#!/usr/bin/env python3
"""Prepare what a relay check stores: when it checked in, and the project's status in documents small enough to store.

Usage, from the project's folder (or with --repo DIR). First, to see whether there is anything to do at all:
    python3 publish.py quiet --runs FILE... --status FILE... (--orders FILE... | --no-orders)
Then, unless it was quiet, in this order:
    python3 publish.py start     VERSIONS                       the check-in; prints the id of the run
    python3 publish.py status    --run ID VERSIONS              derive the status and split it into files
    python3 publish.py published --run ID                       after those files are stored: what to delete
    python3 publish.py end       --run ID VERSIONS [--message TEXT] [--failed TEXT]
                                                                the check's end
    python3 publish.py compare   --run ID --stored FILE...      does storage hold the status last derived?

VERSIONS says what storage holds now, since a write to an existing document must name its version:
    --stored FILE...     what db_list saved with as_file, every page of it: the collection runs for start and end,
                         status for status and compare
    --none-stored        the collection is empty
    --version PATH=N     start and end only: a version read another way

quiet takes what db_list saved of each collection. It prints quiet: true with the one call that checks in, when no order
waits, no other check is under way and storage holds the status derived now, but for its time. Otherwise it prints
quiet: false with why, and has changed nothing.

It prints one JSON object. `calls` holds the calls to make, in order: each names the tool and its files or ops, which
are paths, ids and versions, never the status itself. Nothing is stored by this script.

It exits 0 when it did its work, 1 when compare found a difference, and 2 with a sentence on standard error when it
could not. A failure of `status` is remembered, and `end` puts it in the check-in.

The files go in loop-relay/ID/ under the repository's git directory, so the checkout stays clean. The documents are
those of relay.schema.json: status/index, one loop.<loop> for each loop, and loop.<loop>.1, .2 and so on for the
concerns of a loop too large for one document. The index comes last, so it never names a part that is not stored.
"""

import argparse
import datetime
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LOOP_STATUS = os.path.join(os.path.dirname(os.path.dirname(HERE)), "loop-status", "scripts", "loop_status.py")


def beside(name):
    spec = importlib.util.spec_from_file_location("loop_relay_" + name, os.path.join(HERE, name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


orders = beside("orders")

STORE_LIMIT = 256 * 1024        # what storage takes for one document, in bytes
LIMIT = STORE_LIMIT - 16 * 1024  # what this script writes at most, in case storage counts a little differently
CALL_FILES, CALL_BYTES = 50, 900 * 1024  # one call takes 50 files and 960 KiB of documents
STATUS_TIMEOUT = 540            # seconds; under the ten minutes a command may take
KEEP_RUNS, KEEP_FOLDERS = 20, 5
RUN_ID = re.compile(r"[0-9]{8}T[0-9]{6}Z(-[0-9]+)?")
DOCUMENT_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
STATUS_FIELDS = ("schema_version", "project", "as_of", "main", "environments", "loops", "queue", "agents_can_start",
                 "drift", "missing")


class Problem(Exception):
    """Why the work could not be done, in a sentence the owner can read."""


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# --- Splitting and joining -----------------------------------------------------------------------------------------

def encoded(value):
    """A document as it is written and measured: UTF-8 without white space between its parts."""
    try:
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
    except ValueError as e:
        raise Problem("The status holds text that cannot be stored: %s." % e)


def fits(value):
    return len(encoded(value)) <= LIMIT


def too_large(what, value):
    return Problem("%s takes %d bytes, more than the %d that one stored document may take here." % (
        what, len(encoded(value)), LIMIT))


def split(status):
    """The stored documents of a status document, as [(id, name in the schema, document)], the index last."""
    if not isinstance(status, dict) or status.get("schema_version") != orders.STATUS_SCHEMA_VERSION:
        raise Problem("loop-status printed no status document of schema_version %d." % orders.STATUS_SCHEMA_VERSION)
    if set(status) != set(STATUS_FIELDS):
        raise Problem("The status document's fields are not the ones the relay knows: %s." % ", ".join(
            sorted(set(status) ^ set(STATUS_FIELDS))))
    as_of = status["as_of"]
    docs, listed = [], []
    for loop in status["loops"]:
        name = "loop." + loop["id"]
        whole = {"schema_version": 1, "as_of": as_of, "loop": loop}
        parts = []
        if not fits(whole):
            whole = {"schema_version": 1, "as_of": as_of, "loop": dict(loop, concerns=[])}
            if not fits(whole):
                raise too_large("The loop %s without its concerns" % loop["id"], whole)
            parts = [{"schema_version": 1, "as_of": as_of, "loop": loop["id"], "concerns": some}
                     for some in chunks(loop, as_of)]
        ids = ["%s.%d" % (name, i + 1) for i in range(len(parts))]
        docs += [(i, "status_concerns", part) for i, part in zip(ids, parts)] + [(name, "status_loop", whole)]
        listed.append({"id": loop["id"], "document": name, "concerns": ids})
    index = {"schema_version": 1, "status_schema_version": status["schema_version"]}
    index.update((field, status[field]) for field in STATUS_FIELDS if field not in ("schema_version", "loops"))
    index["loops"] = listed
    if not fits(index):
        raise too_large("The status without its loops (its queue, drift and other lists)", index)
    docs.append(("index", "status_index", index))

    names = [name for name, _, _ in docs]
    if len(set(names)) != len(names):
        raise Problem("Two loops would be stored under one name: %s." % ", ".join(
            sorted({n for n in names if names.count(n) > 1})))
    for name, kind, doc in docs:
        wrong = orders.errors(doc, kind)
        if wrong:
            raise Problem("%s does not match the relay's format: %s." % (name, "; ".join(wrong[:3])))
    if encoded(join({name: doc for name, _, doc in docs})) != encoded({f: status[f] for f in STATUS_FIELDS}):
        raise Problem("The parts do not join back into the status document.")
    return docs


def chunks(loop, as_of):
    """The loop's concerns in order, in as few lists as fit."""
    room = LIMIT - len(encoded({"schema_version": 1, "as_of": as_of, "loop": loop["id"], "concerns": []}))
    out, used = [], 0
    for concern in loop["concerns"]:
        size = len(encoded(concern))
        if size > room:
            raise too_large("The concern %s/%s alone" % (loop["id"], concern["id"]), concern)
        if not out or used + 1 + size > room:
            out.append([])
            used = -1
        out[-1].append(concern)
        used += 1 + size
    return out


def join(docs):
    """The status document that the documents {id: document} were split from."""
    def part(name):
        if name not in docs:
            raise Problem("The part %s is missing." % name)
        if docs[name]["as_of"] != docs["index"]["as_of"]:
            raise Problem("The part %s is from another publish than the index." % name)
        return docs[name]

    if "index" not in docs:
        raise Problem("The index is missing.")
    index = docs["index"]
    loops = []
    for entry in index["loops"]:
        loop = part(entry["document"])["loop"]
        if entry["concerns"]:
            loop = dict(loop, concerns=[c for name in entry["concerns"] for c in part(name)["concerns"]])
        loops.append(loop)
    return {field: loops if field == "loops" else
            index["status_schema_version" if field == "schema_version" else field] for field in STATUS_FIELDS}


# --- What storage holds --------------------------------------------------------------------------------------------

def listing(text):
    """({id: {version, data}}, whether there is another page) from what db_list saved. The tool's description gives
    its fields but not the file's layout, so one JSON value and one value on each line are both read."""
    try:
        values = [json.loads(text)]
    except ValueError:
        values = []
        for line in text.splitlines():
            if line.lstrip().startswith(("{", "[")):
                try:
                    values.append(json.loads(line))
                except ValueError:
                    raise Problem("The list of stored documents cannot be read: a line of it is not JSON.")
    docs, more, counts = {}, False, []

    def take(value, inside=False):
        nonlocal more
        if isinstance(value, list):
            for item in value:
                take(item, True)
        elif isinstance(value, dict) and isinstance(value.get("version"), int) and "id" in value:
            name = str(value["id"]).split("/")[-1]
            if not DOCUMENT_ID.fullmatch(name) or isinstance(value["version"], bool) or value["version"] < 1:
                raise Problem("The list of stored documents cannot be read: an entry has no proper id and version.")
            docs[name] = {"version": value["version"], "data": value.get("data")}
        elif isinstance(value, dict) and not inside:
            more = more or bool(value.get("nextCursor"))
            if isinstance(value.get("count"), int):
                counts.append(value["count"])
            for item in value.values():
                if isinstance(item, list):
                    take(item)
        else:
            raise Problem("The list of stored documents cannot be read: an entry has no id and version.")

    for value in values:
        take(value)
    if not docs and 0 not in counts:
        raise Problem("The list of stored documents cannot be read: it holds neither documents nor a count of 0.")
    if not more and sum(counts) > len(docs):
        raise Problem("The list of stored documents cannot be read: it counts %d and holds %d." % (
            sum(counts), len(docs)))
    return docs, more


def listed(paths):
    """What storage holds in a collection, {id: {version, data}}, from every page of its list."""
    docs, last = {}, 0
    for path in paths:
        try:
            with open(path, encoding="utf-8") as f:
                page, more = listing(f.read())
        except (OSError, UnicodeDecodeError) as e:
            raise Problem("The list of stored documents cannot be read: %s." % e)
        docs.update(page)
        last += not more
    if paths and not last:
        raise Problem("The list of stored documents has another page: list it too, and give every file.")
    return docs


def stored(args, collection):
    """What storage holds in a collection, {id: {version, data}}, as the options say."""
    docs = listed(args.stored or [])
    for given in getattr(args, "version", None) or []:
        m = re.fullmatch(re.escape(collection) + r"/([A-Za-z0-9][A-Za-z0-9._-]*)=([1-9][0-9]*)", given)
        if not m:
            raise Problem("--version must look like %s/<id>=<number>." % collection)
        docs[m.group(1)] = {"version": int(m.group(2)), "data": docs.get(m.group(1), {}).get("data")}
    return docs


def write(collection, name, path, held):
    out = {"op": "set", "path": "%s/%s" % (collection, name), "file_path": path}
    if name in held:
        out["ifVersion"] = held[name]["version"]
    return out


def deletes(collection, names, held):
    ops = [{"op": "delete", "path": "%s/%s" % (collection, n), "ifVersion": held[n]["version"]} for n in names]
    return [{"tool": "db_write", "ops": ops[i:i + CALL_FILES]} for i in range(0, len(ops), CALL_FILES)]


def batches(files):
    """[(write, size)] as calls, in order, each within what one call takes."""
    calls, size = [], 0
    for entry, bytes_ in files:
        if not calls or len(calls[-1]["files"]) == CALL_FILES or size + bytes_ > CALL_BYTES:
            calls.append({"tool": "db_write_files", "files": []})
            size = 0
        calls[-1]["files"].append(entry)
        size += bytes_
    return calls


# --- A run's folder ------------------------------------------------------------------------------------------------

def git(repo, *args):
    try:
        done = subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True)
    except OSError as e:
        raise Problem("git cannot be run: %s." % e)
    if done.returncode:
        raise Problem("%s is not a checkout of a git repository." % repo)
    return done.stdout.rstrip("\n")


def save(path, value):
    data = value if isinstance(value, bytes) else encoded(value)
    with open(path + ".new", "wb") as f:
        f.write(data)
    os.replace(path + ".new", path)
    return len(data)


class Run:
    def __init__(self, folder, state):
        self.folder, self.state = folder, state
        self.id = os.path.basename(folder)

    @staticmethod
    def home(repo):
        return os.path.normpath(os.path.join(os.path.abspath(repo), git(repo, "rev-parse", "--git-path",
                                                                        "loop-relay")))

    @classmethod
    def new(cls, repo):
        home, started = cls.home(repo), now()
        os.makedirs(home, mode=0o700, exist_ok=True)
        stamp = re.sub("[-:]", "", started)
        n = 1 + sum(name.startswith(stamp) for name in os.listdir(home))
        while True:
            folder = os.path.join(home, stamp + ("-%d" % n if n > 1 else ""))
            try:
                os.mkdir(folder, 0o700)
                break
            except FileExistsError:
                n += 1
        for old in sorted(n for n in os.listdir(home) if RUN_ID.fullmatch(n))[:-KEEP_FOLDERS]:
            shutil.rmtree(os.path.join(home, old), ignore_errors=True)
        run = cls(folder, {"started_at": started, "published_as_of": None, "publishes": 0, "attempt": None})
        run.keep()
        return run

    @classmethod
    def open(cls, repo, name):
        folder = os.path.join(cls.home(repo), name)
        try:
            if not RUN_ID.fullmatch(name):
                raise ValueError
            with open(os.path.join(folder, "run.json"), encoding="utf-8") as f:
                return cls(folder, json.load(f))
        except (OSError, ValueError):
            raise Problem("There is no run %s here." % orders.shown(name))

    def keep(self):
        save(os.path.join(self.folder, "run.json"), self.state)

    def check_in(self, held, outcome, message, alone=False):
        """The calls that store this run as the latest and in the history. alone: this is its only check-in, so the
        latest one in `held` is of a check before it."""
        doc = {"schema_version": 1, "started_at": self.state["started_at"],
               "finished_at": None if outcome == "running" else now(),
               "status_as_of": self.state["published_as_of"], "outcome": outcome, "message": message[:2000]}
        wrong = orders.errors(doc, "run")
        if wrong:
            raise Problem("The check-in does not match the relay's format: %s." % "; ".join(wrong))
        path = os.path.join(self.folder, "check-in.json")
        size = save(path, doc)
        names = [self.id, "latest"]
        latest = held.get("latest", {}).get("data")
        if outcome != "running" and not alone and isinstance(latest, dict) and latest.get("started_at") != doc["started_at"]:
            names.remove("latest")  # another check started since, and the page shows that one
        return batches([(write("runs", n, path, held), size) for n in names])


# --- The commands --------------------------------------------------------------------------------------------------

def start(args):
    held = stored(args, "runs")
    run = Run.new(args.repo)
    return {"run": run.id, "calls": run.check_in(held, "running", "The desktop is checking now.")}


def quiet(args):
    """Whether there is nothing to do, and then the check-in that says so. What is cheap to tell comes first."""
    def go_on(because):
        return {"quiet": False, "because": because}

    claim = beside("claim")
    rows = {name: dict(doc, id=name) for name, doc in listed(args.orders or []).items()}
    swept = claim.sweep(rows, datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None))
    waiting = len(swept["queued"]) + len(swept["writes"]) + len(swept["unwritable"])
    if waiting:
        return go_on("orders that need this check: %d." % waiting)
    if any(isinstance(r["data"], dict) and r["data"].get("state") == "taken" for r in rows.values()):
        return go_on("an order is being worked on.")
    runs = listed(args.runs)
    latest = runs.get("latest", {}).get("data")
    if not isinstance(latest, dict) or latest.get("outcome") != "done":
        return go_on("the last check did not end well, is still under way, or is not there.")
    held = listed(args.status)
    text = derive(args.repo)
    try:
        doc = json.loads(text.decode("utf-8"))
        split(doc)
    except (ValueError, KeyError, TypeError) as e:
        raise Problem("The status document has not the shape the relay knows: %s." % e)
    changed = differences(held, doc, timed=False)
    if changed:
        return go_on("the stored status is not the one derived now: %s." % "; ".join(changed))
    run = Run.new(args.repo)
    run.state["published_as_of"] = doc["as_of"]
    run.keep()
    return {"quiet": True, "run": run.id, "calls": run.check_in(
        runs, "done", "Nothing was queued and nothing had changed, so the page was left as it was.", alone=True)}


def derive(repo):
    """What `loop_status.py --json` printed, as bytes."""
    if not os.path.isfile(LOOP_STATUS):
        raise Problem("The skill loop-status is not installed beside loop-relay.")
    root = git(repo, "rev-parse", "--show-toplevel")
    try:
        done = subprocess.run([sys.executable, LOOP_STATUS, "--json", "--repo", root], cwd=root,
                              stdin=subprocess.DEVNULL, capture_output=True, timeout=STATUS_TIMEOUT)
    except subprocess.TimeoutExpired:
        raise Problem("loop_status.py did not finish in %d minutes." % (STATUS_TIMEOUT // 60))
    if done.returncode:
        said = done.stderr.decode("utf-8", "replace").strip().splitlines() or ["it said nothing"]
        raise Problem("loop_status.py failed (exit %d): %s" % (done.returncode, said[-1][:500]))
    return done.stdout


def status(args):
    run = Run.open(args.repo, args.run)
    run.state["publishes"] += 1
    run.state["attempt"] = {"state": "failed", "error": "It stopped before it was derived."}
    run.keep()
    try:
        held = stored(args, "status")
        text = derive(args.repo)
        try:
            doc = json.loads(text.decode("utf-8"))
        except ValueError:
            raise Problem("loop_status.py printed something other than JSON.")
        try:
            docs = split(doc)
        except (KeyError, TypeError) as e:
            raise Problem("The status document has not the shape the relay knows: %s." % e)
        folder = os.path.join(run.folder, "publish-%d" % run.state["publishes"])
        os.mkdir(folder, 0o700)
        whole = os.path.join(folder, "status.json")
        save(whole, text)
        files = []
        for i, (name, _, part) in enumerate(docs):
            path = os.path.join(folder, "%03d.json" % (i + 1))  # numbered: a loop's name may differ only in case
            files.append((write("status", name, path, held), save(path, part)))
        gone = sorted(set(held) - {name for name, _, _ in docs})
        run.state["attempt"] = {"state": "prepared", "as_of": doc["as_of"], "status": whole,
                                "deletes": deletes("status", gone, held)}
    except (Problem, OSError) as e:
        run.state["attempt"]["error"] = str(e)
        run.keep()
        raise
    run.keep()
    return {"run": run.id, "as_of": doc["as_of"], "status": whole, "calls": batches(files)}


def published(args):
    run = Run.open(args.repo, args.run)
    attempt = run.state["attempt"]
    if not attempt or attempt["state"] == "failed":
        raise Problem("This run has prepared no status to publish.")
    attempt["state"] = "published"
    run.state["published_as_of"] = attempt["as_of"]
    run.keep()
    return {"run": run.id, "as_of": attempt["as_of"], "calls": attempt["deletes"]}


def end(args):
    run = Run.open(args.repo, args.run)
    held = stored(args, "runs")
    attempt = run.state["attempt"]
    why = [args.failed.strip()] if args.failed and args.failed.strip() else []
    if not attempt:
        why.append("The status was not derived.")
    elif attempt["state"] == "failed":
        why.append("The status could not be derived or split, so the last one stays. " + attempt["error"])
    elif attempt["state"] == "prepared":
        why.append("The status was derived but not all of it was stored.")
    message = " ".join(why + ([args.message.strip()] if args.message and args.message.strip() else []))
    calls = run.check_in(held, "failed" if why else "done", message or "Published the status. Nothing else to do.")
    history = sorted((n for n in set(held) | {run.id} if RUN_ID.fullmatch(n)), reverse=True)
    return {"run": run.id, "outcome": "failed" if why else "done",
            "calls": calls + deletes("runs", [n for n in history[KEEP_RUNS:] if n != run.id], held)}


def differences(held, want, timed=True):
    """How the status in storage differs from `want`, in words that hold none of either. timed: its as_of counts."""
    try:
        for name, doc in held.items():
            if not isinstance(doc["data"], dict):
                raise Problem("The list does not hold the text of %s." % name)
        got = join({name: doc["data"] for name, doc in held.items()})
        # Storage may order an object's fields its own way, so the order does not count.
        out = [f for f in STATUS_FIELDS if (timed or f != "as_of")
               and json.dumps(got[f], sort_keys=True) != json.dumps(want[f], sort_keys=True)]
        named = {"index"} | {n for e in held["index"]["data"]["loops"] for n in [e["document"]] + e["concerns"]}
        return out + ["%s is stored and the index does not name it" % n for n in sorted(set(held) - named)]
    except Problem as e:
        return [str(e)]
    except (KeyError, TypeError) as e:
        return ["A stored document has not the shape it was written with: %s" % e]


def compare(args):
    run = Run.open(args.repo, args.run)
    attempt = run.state["attempt"]
    if not attempt or "status" not in attempt:
        raise Problem("This run has derived no status to compare with.")
    with open(attempt["status"], encoding="utf-8") as f:
        want = json.load(f)
    held = stored(args, "status")
    found = differences(held, want)
    return {"run": run.id, "as_of": attempt["as_of"], "same": not found, "documents": len(held),
            "differences": found}


COMMANDS = {"quiet": quiet, "start": start, "status": status, "published": published, "end": end, "compare": compare}


def main(argv=None):
    parser = argparse.ArgumentParser(prog="publish.py", description="Prepare what a relay check stores.")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in COMMANDS:
        sub = commands.add_parser(name)
        sub.add_argument("--repo", default=".", help="the project's checkout (default: .)")
        if name == "quiet":
            sub.add_argument("--runs", nargs="+", metavar="FILE", required=True, help="what db_list saved of runs")
            sub.add_argument("--status", nargs="+", metavar="FILE", required=True, help="and of status")
            group = sub.add_mutually_exclusive_group(required=True)
            group.add_argument("--orders", nargs="+", metavar="FILE", help="and of orders")
            group.add_argument("--no-orders", action="store_true", help="the collection orders is empty")
            continue
        if name != "start":
            sub.add_argument("--run", required=True, help="the id that start printed")
        if name != "published":
            sub.add_argument("--stored", nargs="+", metavar="FILE", help="what db_list saved, every page")
        if name in ("start", "status", "end"):
            sub.add_argument("--none-stored", action="store_true", help="the collection is empty")
        if name in ("start", "end"):
            sub.add_argument("--version", action="append", metavar="PATH=N", help="a version read another way")
        if name == "end":
            sub.add_argument("--message", help="what became of the orders, in a sentence")
            sub.add_argument("--failed", help="why the check could not do its work")
    args = parser.parse_args(argv)
    if args.command not in ("published", "quiet"):
        given = [bool(args.stored or getattr(args, "version", None)), getattr(args, "none_stored", False)]
        if sum(given) != 1:
            parser.error("say what storage holds: --stored, --none-stored%s" % (
                " or --version" if args.command in ("start", "end") else ""))
    try:
        got = COMMANDS[args.command](args)
    except (Problem, OSError) as e:
        sys.stderr.write("publish.py: %s\n" % e)
        return 2
    print(json.dumps(got, indent=1))
    return 0 if got.get("same", True) else 1


if __name__ == "__main__":
    sys.exit(main())
