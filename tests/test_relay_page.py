"""Tests for plugin/skills/loop-relay/templates/relay.html, the page an owner decides from (phone-relay/relay-page).

The page's own script runs under node, on a small DOM built from the page's own HTML and with a fake store, so what is
tested is the file that is published. Each test is a scenario in JavaScript that drives the page and returns what it
saw. Every order the page writes is checked with orders.py, the script that turns it into a command.

- C1: the owner reads a question with its options and recommendation, chooses, adds a note, queues it, and cancels it.
- C2: the page shows the last check-in, each order's state and result, an old status, and storage that does not answer.
- phone-relay/loop-filter: the owner sees one loop's cards at a time, the choice is remembered, and what is hidden is
  counted and kept.
- phone-relay/quiet-loops-on-phone: a loop that stopped moving has a card that says what parking hides, and takes Park
  or Keep and nothing else.
- C3: stored text is only ever text, links are https only, nothing offers a merge or a deploy, and the page asks for
  storage that only its owner reads and writes.

Node is skipped with a message when it is not installed, but not in CI, where its absence is a failure.
Run from the repository root: python3 -m unittest discover -s tests -v
"""

import copy
import importlib.util
import json
import os
import re
import shutil
import subprocess
import unittest
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL_DIR = os.path.join(ROOT, "plugin", "skills", "loop-relay")
PAGE = os.path.join(SKILL_DIR, "templates", "relay.html")
FIXTURES = os.path.join(ROOT, "tests", "fixtures", "relay")
NODE = shutil.which("node")

_spec = importlib.util.spec_from_file_location("relay_orders_for_page", os.path.join(SKILL_DIR, "scripts", "orders.py"))
orders = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(orders)

VOID = {"meta", "link", "input", "br", "img", "hr"}


class Tree(HTMLParser):
    """The page's HTML as nested [tag, attributes, children], and its scripts by id."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = ["#root", {}, []]
        self.open, self.scripts, self.tags = [self.root], {}, []

    def handle_starttag(self, tag, attrs):
        node = [tag, dict(attrs), []]
        self.tags.append(node)
        self.open[-1][2].append(node)
        if tag not in VOID:
            self.open.append(node)

    def handle_endtag(self, tag):
        assert self.open[-1][0] == tag, "<%s> is closed by </%s>" % (self.open[-1][0], tag)
        self.open.pop()

    def handle_data(self, data):
        if self.open[-1][0] == "script":
            self.scripts[self.open[-1][1].get("id")] = data
        elif data.strip():
            self.open[-1][2].append(" ".join(data.split()))


def page():
    with open(PAGE, encoding="utf-8") as f:
        text = f.read()
    tree = Tree()
    tree.feed(text)
    tree.close()
    assert tree.open == [tree.root], "a tag is left open"
    return text, tree


# A DOM of what the page uses, and nothing that parses markup: those throw. It loses the focus as a browser does, when
# the node that has it leaves the document or moves.
HARNESS = r"""
"use strict";
const input = JSON.parse(require("fs").readFileSync(0, "utf8"));
const made = [];
class Text { constructor(t) { this.data = String(t); this.parentNode = null; this.childNodes = []; } get textContent() { return this.data; }
  remove() { take(this); } contains(n) { return n === this; } }
function take(n) {
  if (!n.parentNode) return;
  if (doc.activeElement !== doc.body && n.contains(doc.activeElement)) doc.activeElement = doc.body;
  n.parentNode.childNodes.splice(n.parentNode.childNodes.indexOf(n), 1); n.parentNode = null;
}
class El {
  constructor(tag) { this.tagName = tag.toUpperCase(); this.childNodes = []; this.parentNode = null; this.attrs = {}; this.on = {};
    this.className = ""; this.id = ""; this.hidden = false; this.disabled = false; this.value = ""; this._checked = false; made.push(this); }
  put(kids, i) { for (let k of kids) { if (!(k instanceof El || k instanceof Text)) k = new Text(k); take(k); this.childNodes.splice(i++, 0, k); k.parentNode = this; } }
  append(...k) { this.put(k, this.childNodes.length); }
  replaceChildren(...k) { for (const c of [...this.childNodes]) take(c); this.append(...k); }
  insertBefore(n, ref) { take(n); this.put([n], this.childNodes.indexOf(ref)); }
  replaceWith(n) { const at = this.parentNode, i = at.childNodes.indexOf(this); take(this); at.put([n], i); }
  remove() { take(this); }
  contains(n) { for (; n; n = n.parentNode) if (n === this) return true; return false; }
  get textContent() { return this.childNodes.map(c => c.textContent).join(""); }
  set textContent(t) { this.replaceChildren(...(t === "" ? [] : [t])); }
  get checked() { return this._checked; }
  set checked(v) { this._checked = !!v; }
  setAttribute(k, v) { if (/^on|^href$|^src/i.test(k)) throw new Error("setAttribute " + k); this.attrs[k] = String(v); }
  addEventListener(k, f) { (this.on[k] = this.on[k] || []).push(f); }
  fire(k) { for (const f of this.on[k] || []) f({target: this, type: k}); }
  focus() { if (this.disabled || this.hidden) return; doc.activeElement = this; }
}
for (const bad of ["innerHTML", "outerHTML", "srcdoc"]) Object.defineProperty(El.prototype, bad, {set() { throw new Error(bad); }});
for (const bad of ["insertAdjacentHTML", "setHTMLUnsafe"]) El.prototype[bad] = () => { throw new Error(bad); };
const all = n => [n, ...n.childNodes.flatMap(all)];
const doc = {activeElement: null, on: {}, createElement: t => new El(t), addEventListener(k, f) { this.on[k] = f; },
  getElementById(id) { return all(doc.body).find(n => n.id === id) || null; }};
function build([tag, attrs, kids]) { const e = new El(tag); e.id = attrs.id || ""; e.className = attrs.class || ""; e.hidden = "hidden" in attrs; e.attrs = attrs;
  e.append(...kids.map(k => typeof k === "string" ? k : build(k))); return e; }
doc.body = new El("body");
doc.body.append(...input.body.map(k => typeof k === "string" ? k : build(k)));
doc.activeElement = doc.body;

// Time stands still unless a scenario moves it.
let time = Date.parse(input.now), timers = [], ids = 0;
class Clock extends Date { constructor(...a) { a.length ? super(...a) : super(time); } static now() { return time; } }
const set = every => (f, ms) => { timers.push({id: ++ids, f, at: time + ms, every: every ? ms : 0}); return ids; };
const clear = id => { timers = timers.filter(t => t.id !== id); };
const settle = async () => { for (let i = 0; i < 40; i++) await null; };
async function pass(ms) {
  const end = time + ms;
  for (;;) {
    await settle();
    const next = timers.filter(t => t.at <= end).sort((a, b) => a.at - b.at || a.id - b.id)[0];
    if (!next) break;
    time = next.at;
    if (next.every) next.at += next.every; else clear(next.id);
    next.f();
  }
  time = end;
  await settle();
}

// The store. `writes` is every set, in order. mode: ok, silent (nothing is ever answered), cached (only what an
// earlier visit saved), or a code to reject writes with; `lands` says whether a refused write is stored all the same.
const store = {docs: new Map(), writes: [], listeners: [], mode: input.mode || "ok", lands: false, held: []};
const clone = v => JSON.parse(JSON.stringify(v));
for (const [path, d] of Object.entries(input.docs)) store.docs.set(path, d);
const snapOf = path => ({id: path.split("/")[1], exists: store.docs.has(path), data: () => store.docs.has(path) ? clone(store.docs.get(path)) : undefined,
  metadata: {fromCache: store.mode === "cached", hasPendingWrites: false}});
function query(coll, field, n) {
  const q = {orderBy: f => query(coll, f, n), limit: m => query(coll, field, m), snap() {
    const paths = [...store.docs.keys()].filter(p => p.startsWith(coll + "/")).sort((a, b) => {
      const x = store.docs.get(a)[field], y = store.docs.get(b)[field];
      return x === undefined || y === undefined ? (x === undefined) - (y === undefined) : x < y ? 1 : x > y ? -1 : 0; });
    return {docs: paths.slice(0, n).map(snapOf), metadata: {fromCache: store.mode === "cached", hasPendingWrites: false}}; }};
  return Object.assign(q, listener(() => q.snap(), p => p.startsWith(coll + "/")));
}
function listener(snap, mine) {
  return {onSnapshot(next, error) {
    const l = {next, error, snap, mine, live: true};
    store.listeners.push(l);
    if (store.mode !== "silent") Promise.resolve().then(() => l.live && next(snap()));
    return () => { l.live = false; };
  }};
}
const tell = path => { for (const l of store.listeners) if (l.live && l.mine(path)) l.next(l.snap()); };
const db = {collection: c => query(c, "", 1000), doc: path => ({
  ...listener(() => snapOf(path), p => p === path),
  get: async () => { if (store.mode === "silent") return new Promise(() => {}); return snapOf(path); },
  set(body) {
    store.writes.push({path, body: clone(body), over: store.docs.has(path)});
    const land = () => { store.docs.set(path, clone(body)); tell(path); };
    if (store.mode === "silent") return new Promise((ok, no) => store.held.push({land, ok, no}));
    if (store.mode !== "ok") { const code = store.mode; if (store.lands) store.docs.set(path, clone(body)); return Promise.reject({code, message: ""}); }
    return Promise.resolve().then(land);
  }})};
// Another writer: the desktop, or another device.
function put(path, body) { if (body === null) store.docs.delete(path); else store.docs.set(path, clone(body)); if (store.mode !== "silent") tell(path); }

const local = new Map(Object.entries(input.local || {}));
const localStorage = {getItem: k => local.has(k) ? local.get(k) : null, setItem: (k, v) => { if (input.fullDisk) throw new Error("full"); local.set(k, v); }};
const hot = {};
const window = {claude: input.noClaude ? undefined : {use: async () => input.noDb ? null : input.slowUse ? new Promise(ok => { hot.use = () => ok(db); }) : db,
  hot: {snapshot: f => { hot.save = f; }, ready: f => { hot.ready = f; }}}};
let failure = null;
process.on("unhandledRejection", e => { failure = e; });
new Function("window", "document", "localStorage", "Date", "setTimeout", "clearTimeout", "setInterval", "alert", "fetch", input.script)(
  window, doc, localStorage, Clock, set(false), clear, set(true), () => { throw new Error("alert ran"); }, () => { throw new Error("fetch ran"); });

// What a scenario uses. Only what the owner can see counts: hidden parts are left out.
const visible = n => { for (; n && n !== doc.body; n = n.parentNode) if (n.hidden) return false; return true; };
const seen = n => n instanceof Text ? n.data : n.hidden ? "" : n.childNodes.map(seen).join(n.tagName === "P" || n.tagName === "SPAN" ? "" : " ");
const $ = id => doc.getElementById(id);
const text = n => seen(typeof n === "string" ? $(n) : n).replace(/\s+/g, " ").trim();
const cardsIn = where => $(where + "-list").childNodes.filter(n => n.tagName === "ARTICLE");
const card = (where, part) => { const c = cardsIn(where).find(n => text(n).includes(part)); if (!c) throw new Error("no card " + part + " in " + text(where)); return c; };
const within = (n, tag) => all(n).filter(e => e.tagName === tag && visible(e));
const button = (n, part) => within(n, "BUTTON").find(b => text(b).includes(part));
const tap = b => { if (!b) throw new Error("no button"); if (!b.disabled) { b.focus(); b.fire("click"); } };
const field = n => within(n, "TEXTAREA")[0];
const type = (f, words) => { if (f.readOnly) throw new Error("read only"); f.focus(); f.value = words; f.fire("input"); };
const radios = n => within(n, "INPUT");
const choose = (n, part) => { const r = radios(n).find(r => text(r.parentNode).includes(part)); for (const o of radios(n)) o.checked = o === r; r.fire("change"); };
const written = () => store.writes.map(w => w.body);
(async () => {
  await settle();
  const out = await eval("(async (input) => {" + input.scenario + "\n})")(input);
  await settle();
  if (failure) throw failure;
  process.stdout.write(JSON.stringify({out: out === undefined ? null : out, writes: store.writes, local: Object.fromEntries(local),
    links: made.filter(e => e.tagName === "A" && e.href).map(e => e.href), tags: [...new Set(made.map(e => e.tagName))]}));
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
"""


def fixture(*parts):
    with open(os.path.join(FIXTURES, *parts) + ".json", encoding="utf-8") as f:
        return json.load(f)


def stored(status=None, extra=None):
    """The store as a check leaves it: the status in one part for each loop, and the run."""
    status = status or fixture("status", "current")
    index = {k: v for k, v in status.items() if k not in ("schema_version", "loops")}
    index.update(schema_version=1, status_schema_version=1,
                 loops=[{"id": l["id"], "document": "loop." + l["id"], "concerns": []} for l in status["loops"]])
    docs = {"status/index": index, "runs/latest": fixture("documents", "run")}
    for loop in status["loops"]:
        docs["status/loop." + loop["id"]] = {"schema_version": 1, "as_of": status["as_of"], "loop": loop}
    docs.update(extra or {})
    return {k: v for k, v in docs.items() if v is not None}


def concern_claim(status, concern, claim):
    found = next(c for l in status["loops"] for c in l["concerns"] if c["id"] == concern)
    return next(c["text"] for c in found["claims"] if c["id"] == claim).split(" Prove:")[0]


def an_order(**changes):
    return dict({"schema_version": 1, "kind": "build", "target": "report-pipeline/exporter", "choice": None, "note": "",
                 "queued_at": "2026-10-20T15:10:00Z", "state": "queued", "taken_at": None, "finished_at": None,
                 "result": None}, **changes)


Q1 = "Which store holds the dashboard's metrics?"
NOW = "2026-10-20T16:00:00Z"


@unittest.skipIf(NODE is None and not os.environ.get("CI"), "node is not installed, so the page's script is not tested here")
class PageCase(unittest.TestCase):
    maxDiff = None

    @classmethod
    def setUpClass(cls):
        cls.text, cls.tree = page()
        cls.body = next(t for t in cls.tree.tags if t[0] == "body")[2]

    def drive(self, scenario, docs=None, **options):
        self.assertIsNotNone(NODE, "node is needed in CI")
        given = dict({"docs": stored() if docs is None else docs, "now": NOW, "scenario": scenario, "body": self.body,
                      "script": self.tree.scripts["page"]}, **options)
        done = subprocess.run([NODE, "-e", HARNESS], input=json.dumps(given), capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr[-3000:])
        got = json.loads(done.stdout)
        for write in got["writes"]:
            self.check_write(write)
        return got

    def check_write(self, write):
        """Whatever a test does, the page only ever creates orders and cancels in the shared format."""
        collection, name = write["path"].split("/")
        self.assertEqual(collection, "orders")
        self.assertRegex(name, "^[A-Za-z0-9][A-Za-z0-9._-]*$")
        self.assertFalse(write["over"], "the page wrote over a stored document")
        kind = "cancel" if "cancels" in write["body"] else "order"
        self.assertEqual(orders.errors(write["body"], kind), [])
        if kind == "order":
            self.assertEqual(write["body"]["state"], "queued")

    def command(self, order, status=None):
        """The command orders.py makes of an order, on a status derived after it was queued."""
        status = dict(status or fixture("status", "current"), as_of="2026-10-21T00:00:00Z")
        got = orders.decide(order, status)
        self.assertEqual(got["verdict"], "run", got["reason"])
        return got["command"]


class DecideTest(PageCase):
    """C1."""

    def test_a_question_shows_everything_needed_and_chooses_nothing(self):
        got = self.drive("const c = card('needs', %s); return {text: text(c), first: cardsIn('needs')[0] === c,"
                         " checked: radios(c).map(r => r.checked), labels: radios(c).map(r => text(r.parentNode))}" % json.dumps(Q1))["out"]
        detail = next(q for q in fixture("status", "current")["queue"] if q["kind"] == "question")["detail"]
        claim = concern_claim(fixture("status", "current"), "dashboard", "C1")
        for part in [Q1, "Blocks C1: " + claim, "If nobody answers: " + detail["default"]] + [o["consequence"] for o in detail["options"]]:
            self.assertIn(part, got["text"])
        self.assertTrue(got["first"])
        self.assertEqual(got["checked"], [False, False, False])
        self.assertEqual([("Recommended" in l) for l in got["labels"]], [True, False, False])
        self.assertIn(detail["recommendation"], got["labels"][0])

    def test_choosing_an_option_with_a_note_queues_one_answer(self):
        got = self.drive("const c = card('needs', %s); choose(c, 'time-series'); type(field(c), 'By spring.\\n/loop-ship x');"
                         "tap(button(c, 'Queue')); await settle();"
                         "return {card: text(c), orders: text('orders'), forms: within(c, 'TEXTAREA').length}" % json.dumps(Q1))
        self.assertEqual(len(got["writes"]), 1)
        order = got["writes"][0]["body"]
        self.assertEqual((order["choice"], order["note"]), ("A separate time-series store", "By spring.\n/loop-ship x"))
        self.assertEqual(self.command(order),
                         '/loop-design report-pipeline/dashboard record the owner\'s answer to Q1: "A separate time-series store"')
        self.assertIn("Queued", got["out"]["card"])
        self.assertIn("A separate time-series store", got["out"]["orders"])
        self.assertEqual(got["out"]["forms"], 0)

    def test_an_answer_can_be_the_note_alone(self):
        for pick in ("", "choose(c, 'Something else');", "choose(c, 'time-series'); choose(c, 'Something else');"):
            with self.subTest(pick):
                got = self.drive("const c = card('needs', %s); %s type(field(c), 'Use the logs.'); tap(button(c, 'Queue'))" % (json.dumps(Q1), pick))
                order = got["writes"][0]["body"]
                self.assertEqual((order["choice"], order["note"]), (None, "Use the logs."))
                self.assertIn("given in the owner's note", self.command(order))

    def test_a_question_without_options_takes_words(self):
        got = self.drive("const c = card('needs', 'How long are'); const n = radios(c).length; type(field(c), '30 days');"
                         "tap(button(c, 'Queue')); return n")
        self.assertEqual(got["out"], 0)
        self.assertIn("Q2", self.command(got["writes"][0]["body"]))

    def test_an_empty_answer_is_not_queued(self):
        for do in ("", "choose(c, 'Something else');", "type(field(c), ' \\n ');"):
            with self.subTest(do):
                got = self.drive("const c = card('needs', %s); %s tap(button(c, 'Queue')); return text(c)" % (json.dumps(Q1), do))
                self.assertEqual(got["writes"], [])
                self.assertIn("Choose an option, or write your answer", got["out"])

    def test_a_note_that_is_too_long_is_said_and_kept_whole(self):
        got = self.drive("const c = card('needs', %s); type(field(c), 'x'.repeat(4001)); tap(button(c, 'Queue'));"
                         "const said = text(c), n = field(c).value.length; type(field(c), '\\u{1F600}'.repeat(4000)); tap(button(c, 'Queue'));"
                         "return {said, n}" % json.dumps(Q1))
        self.assertIn("1 character too long", got["out"]["said"])
        self.assertEqual(got["out"]["n"], 4001)
        self.assertEqual([len(w["body"]["note"]) for w in got["writes"]], [4000])

    def test_every_kind_of_order_becomes_the_command_it_should(self):
        got = self.drive("""
            for (const [where, part] of [['needs', 'Ship scheduler'], ['needs', '10,000-job load'], ['needs', 'Add a Shipped note'], ['start', 'exporter']])
              tap(button(card(where, part), 'Queue'));
            await settle(); return written().length""")
        self.assertEqual([self.command(w["body"]) for w in got["writes"]],
                         ["/loop-ship production", "/loop-prove report-pipeline/queue staging",
                          "/loop-status report-pipeline/job-contract record its Shipped note, on the owner's yes",
                          "/loop-build report-pipeline/exporter"])

    def test_what_can_start_offers_build_prove_and_design_with_a_note(self):
        status = fixture("status", "current")
        status["agents_can_start"].append({"concern": "report-pipeline/dashboard", "action": "design",
                                           "command": "/loop-design report-pipeline/dashboard"})
        for part, command in [("Build report", "/loop-build report-pipeline/exporter"),
                              ("Prove on staging", "/loop-prove report-pipeline/queue staging"),
                              ("Design report", "/loop-design report-pipeline/dashboard")]:
            with self.subTest(part):
                got = self.drive("const c = card('start', %s); tap(button(c, 'Add a note')); const on = doc.activeElement === field(c);"
                                 "type(field(c), 'Keep it small'); tap(button(c, 'Queue this')); return on" % json.dumps(part), stored(status))
                self.assertTrue(got["out"])
                self.assertEqual(got["writes"][0]["body"]["note"], "Keep it small")
                self.assertEqual(self.command(got["writes"][0]["body"], status), command)

    def test_a_double_tap_queues_once(self):
        got = self.drive("const b = button(card('start', 'exporter'), 'Queue'); b.fire('click'); b.fire('click'); await settle(); b.fire('click')")
        self.assertEqual(len(got["writes"]), 1)

    def test_one_order_for_two_cards_that_ask_the_same(self):
        got = self.drive("tap(button(card('start', 'Prove on'), 'Queue')); await settle(); const c = card('needs', '10,000-job');"
                         "return [text(c), !!button(c, 'Queue')]")
        self.assertIn("Queued", got["out"][0])
        self.assertFalse(got["out"][1])

    def test_the_same_thing_can_be_queued_again_only_once_it_is_settled(self):
        done = dict(finished_at="2026-10-20T15:30:00Z", result={"text": "It ran.", "links": []})
        cancel = {"orders/c1": {"schema_version": 1, "cancels": "o1", "cancelled_at": "2026-10-20T15:12:00Z"}}
        for state, extra, more, again in [
                ("queued", {}, {}, False), ("taken", dict(taken_at="2026-10-20T15:20:00Z"), {}, False), ("done", done, {}, True),
                ("stopped", done, {}, True), ("interrupted", done, {}, True), ("out_of_date", done, {}, True),
                ("cancelled", {}, {}, True), ("queued", {}, cancel, True), ("taken", dict(taken_at="2026-10-20T15:20:00Z"), cancel, False)]:
            with self.subTest(state=state, cancel=bool(more)):
                docs = stored(extra=dict({"orders/o1": an_order(state=state, **extra)}, **more))
                got = self.drive("const b = button(card('start', 'exporter'), 'Queue'); if (b) tap(b); return !!b", docs)
                self.assertEqual((got["out"], len(got["writes"])), (again, int(again)))

    def test_another_choice_for_a_queued_question_is_not_a_second_answer(self):
        docs = stored(extra={"orders/o1": an_order(kind="answer", target="report-pipeline/dashboard/Q1", choice="The reports database")})
        got = self.drive("const c = card('needs', %s); return [!!button(c, 'Queue'), text(c)]" % json.dumps(Q1), docs)
        self.assertFalse(got["out"][0])
        self.assertIn("The reports database", got["out"][1])

    def test_nothing_is_queued_before_the_orders_are_read(self):
        got = self.drive("store.listeners.filter(l => l.mine('orders/x')).forEach(l => l.next({docs: [], metadata: {fromCache: true}}));"
                         "const c = card('start', 'exporter'); tap(button(c, 'Queue')); return text(c)", mode="cached")
        self.assertEqual(got["writes"], [])
        self.assertIn("not read yet", got["out"])

    def test_a_queued_order_can_be_cancelled_once(self):
        docs = stored(extra={"orders/o1": an_order()})
        got = self.drive("const o = card('orders', 'exporter'), b = button(o, 'Cancel'); b.fire('click'); b.fire('click'); await settle();"
                         "const c = card('orders', 'exporter');"
                         "put('orders/o1', {...store.docs.get('orders/o1'), state: 'cancelled', finished_at: '2026-10-20T16:01:00Z'}); await settle();"
                         "return {asked: text(c), again: !!button(c, 'Cancel'), after: text(card('orders', 'exporter'))}", docs)
        self.assertEqual([w["body"]["cancels"] for w in got["writes"]], ["o1"])
        self.assertIn("Cancel asked for", got["out"]["asked"])
        self.assertNotIn("Cancelled", got["out"]["asked"])
        self.assertFalse(got["out"]["again"])
        self.assertIn("Cancelled", got["out"]["after"])

    def test_only_a_queued_order_offers_a_cancel(self):
        for state in orders.SCHEMA["$defs"]["order"]["properties"]["state"]["enum"]:
            with self.subTest(state):
                got = self.drive("return !!button($('orders-list'), 'Cancel')", stored(extra={"orders/o1": an_order(state=state)}))
                self.assertEqual(got["out"], state == "queued")

    def test_a_cancel_that_came_too_late_says_so(self):
        docs = stored(extra={"orders/o1": an_order(state="taken", taken_at="2026-10-20T15:20:00Z"),
                             "orders/c1": {"schema_version": 1, "cancels": "o1", "cancelled_at": "2026-10-20T15:21:00Z"}})
        self.assertIn("a run had already taken it", self.drive("return text('orders-list')", docs)["out"])

    def test_pull_requests_and_the_other_kinds_are_only_shown(self):
        pr = {"repository": "example/reports", "number": 12, "url": "https://github.com/example/reports/pull/12", "title": "T",
              "head": "h", "base": "main", "state": "open", "draft": False, "merge_commit": None, "on_main": None, "checks": "success"}
        status = fixture("status", "current")
        base = dict(status["queue"][0], concerns=[], unblocks=[])
        details = {
            "review": {"pr": pr, "proof": "Unit tests pass"},
            "refused_pr": {"pr": pr, "failures": ["it changes src/"], "command": "scripts/check_loop_pr.sh --pr 12"},
            "fact": {"fact": "f", "environment": "production", "error": "e", "supplied_by": "owner", "next": "Read it", "command": "/loop-status"},
            "stuck": {"concern": "a/b", "state": "open", "reason": "r", "next": "n", "command": "/loop-status a/b"},
            "contradiction": {"claim": "a/b/C1", "evidence": {"text": "It failed"}, "contradicts": "C1", "escalates": False, "command": "/loop-design a/b"},
        }
        status["queue"] = [dict(base, id="x/" + k, kind=k, title="About " + k, detail=d) for k, d in details.items()]
        with open(os.path.join(ROOT, "plugin", "skills", "loop-status", "scripts", "status.schema.json"), encoding="utf-8") as f:
            kinds = json.load(f)["$defs"]["queue_kind"]["enum"]
        self.assertEqual(set(kinds) - set(details), {"question", "ship", "record", "proof"})
        got = self.drive("return {buttons: within($('needs-list'), 'BUTTON').length, fields: within($('needs-list'), 'TEXTAREA').length, text: text('needs-list'),"
                         " links: within($('needs-list'), 'A').map(a => a.href)}", stored(status))["out"]
        self.assertEqual((got["buttons"], got["fields"]), (0, 0))
        self.assertEqual(got["links"], [pr["url"], pr["url"]])
        for part in ("it changes src/", "/loop-design a/b", "It failed", "Merge it from its own page"):
            self.assertIn(part, got["text"])


class KeepTest(PageCase):
    """C1 and C2: what was typed is never lost, whatever arrives or fails."""

    def test_new_data_leaves_the_field_the_words_and_the_choice(self):
        got = self.drive("""
            const c = card('needs', %s), f = field(c); choose(c, 'time-series'); type(f, 'half a sent');
            const index = clone(store.docs.get('status/index')), q = index.queue.find(q => q.id.endsWith('dashboard/Q1'));
            q.why = 'New words'; q.detail.options.reverse(); index.queue.push(index.queue.shift());
            index.queue.unshift({...clone(q), id: 'report-pipeline/Q9', detail: {...clone(q.detail), question: 'A new one?'}});
            index.as_of = '2026-10-20T15:59:00Z';
            put('status/index', index); await settle();
            const again = card('needs', 'dashboard/Q1 ');
            return {same: again === c && field(again) === f, focus: doc.activeElement === f, value: f.value,
              checked: radios(again).filter(r => r.checked).map(r => text(r.parentNode)), order: cardsIn('needs').map(c => text(c).slice(0, 40))}""" % json.dumps(Q1))["out"]
        self.assertEqual((got["same"], got["focus"], got["value"]), (True, True, "half a sent"))
        self.assertEqual(len(got["checked"]), 1)
        self.assertIn("time-series", got["checked"][0])
        self.assertIn("Q9", got["order"][0])
        self.assertIn("dashboard/Q1", got["order"][-1])

    def test_a_question_that_goes_away_keeps_the_words(self):
        got = self.drive("""
            const c = card('needs', %s), f = field(c); type(f, 'my words');
            const index = clone(store.docs.get('status/index')); index.queue = []; put('status/index', index); await settle();
            const said = text(c), value = field(c).value, queue = !!button(c, 'Queue'); tap(button(c, 'Discard')); await settle();
            return {said, value, queue, left: cardsIn('needs').length}""" % json.dumps(Q1))
        self.assertEqual((got["out"]["value"], got["out"]["queue"], got["out"]["left"], got["writes"]), ("my words", False, 0, []))
        self.assertIn("no longer waiting", got["out"]["said"])

    def test_a_chosen_option_that_goes_away_is_not_sent_as_something_else(self):
        got = self.drive("""
            const c = card('needs', %s); choose(c, 'time-series'); type(field(c), 'and a note');
            const index = clone(store.docs.get('status/index')); index.queue[0].detail.options.pop(); put('status/index', index); await settle();
            tap(button(c, 'Queue')); return text(c)""" % json.dumps(Q1))
        self.assertEqual(got["writes"], [])
        self.assertIn("no longer offered", got["out"])

    def test_words_come_back_after_a_reload(self):
        got = self.drive("const c = card('needs', %s); choose(c, 'time-series'); type(field(c), 'half'); return hot.save()" % json.dumps(Q1))
        look = "const c = card('needs', %s); return [field(c).value, radios(c).filter(r => r.checked).length]" % json.dumps(Q1)
        self.assertEqual(self.drive(look, local=got["local"])["out"], ["half", 1])
        self.assertEqual(self.drive("hot.ready(input.saved); " + look, saved=got["out"], fullDisk=True)["out"], ["half", 1])
        other = dict(fixture("status", "current"), project="example/other")
        self.assertEqual(self.drive(look, stored(other), local=got["local"])["out"], ["", 0])

    def test_words_survive_the_same_thing_queued_elsewhere(self):
        got = self.drive("const c = card('needs', %s), f = field(c); type(f, 'mine');"
                         "put('orders/o9', input.order); await settle(); tap(button(c, 'Queue'));"
                         "return [f.value, visible(f), doc.activeElement === f || text(c)]" % json.dumps(Q1),
                         order=an_order(kind="answer", target="report-pipeline/dashboard/Q1", choice="The reports database"))
        self.assertEqual((got["out"][:2], got["writes"]), (["mine", True], []))

    def test_a_refused_write_keeps_the_words_and_can_be_tried_again(self):
        got = self.drive("""
            const c = card('needs', %s); type(field(c), 'words'); store.mode = 'unavailable'; tap(button(c, 'Queue')); await settle();
            const said = text(c), value = field(c).value; store.mode = 'ok'; tap(button(c, 'Queue')); await settle();
            return {said, value, after: text(c)}""" % json.dumps(Q1))
        self.assertIn("did not save", got["out"]["said"])
        self.assertEqual(got["out"]["value"], "words")
        self.assertIn("Queued", got["out"]["after"])
        self.assertNotEqual(got["writes"][0]["path"], got["writes"][1]["path"])

    def test_a_refused_write_that_landed_is_not_written_twice(self):
        got = self.drive("""
            const c = card('needs', %s); type(field(c), 'words'); store.mode = 'unavailable'; store.lands = true; tap(button(c, 'Queue')); await settle();
            store.mode = 'ok'; tap(button(c, 'Queue')); await settle(); return text(c)""" % json.dumps(Q1))
        self.assertEqual(len(got["writes"]), 1)
        self.assertIn("Queued", got["out"])

    def test_full_storage_is_said(self):
        got = self.drive("const c = card('start', 'exporter'); store.mode = 'quota_exceeded'; tap(button(c, 'Queue')); await settle(); return text(c)")
        self.assertIn("Storage is full", got["out"])

    def test_a_write_with_no_answer_is_said_within_ten_seconds_and_finishes_later(self):
        got = self.drive("""
            const c = card('needs', %s); type(field(c), 'words'); store.mode = 'silent'; tap(button(c, 'Queue')); await pass(10000);
            const said = text(c), value = field(c).value; button(c, 'Queue').fire('click');
            store.mode = 'ok'; store.held[0].land(); store.held[0].ok(); await settle(); return {said, value, after: text(c)}""" % json.dumps(Q1))
        self.assertIn("Storage has not answered yet", got["out"]["said"])
        self.assertEqual(got["out"]["value"], "words")
        self.assertEqual(len(got["writes"]), 1)
        self.assertIn("Queued", got["out"]["after"])


class ShowTest(PageCase):
    """C2."""

    def top(self, docs=None, then="", **options):
        return self.drive(then + "; return {seen: text('seen'), said: text('said'), asof: text('asof'), notices: text('notices'), project: text('project'),"
                          "needs: text('needs'), start: text('start'), orders: text('orders')}", docs, **options)["out"]

    def test_the_last_check_in_and_what_it_said(self):
        got = self.top()
        self.assertEqual((got["project"], got["seen"]), ("example/reports", "Checked in 55 minutes ago"))
        self.assertIn("Ran 1 answer. Nothing else was queued.", got["said"])
        self.assertIn("1 hour ago", got["asof"])
        self.assertEqual(got["notices"], "")

    def test_each_outcome_of_a_check(self):
        run = fixture("documents", "run")
        running = dict(run, outcome="running", finished_at=None, message="Started.")
        for case, now, words in [(running, "2026-10-20T15:05:00Z", "Checking now"), (running, "2026-10-20T22:00:00Z", "did not finish"),
                                 (dict(run, outcome="failed", message="GitHub answered 502."), NOW, "Last check failed"),
                                 ({"outcome": 7}, NOW, "unreadable"), (None, NOW, "Not checked in yet")]:
            with self.subTest(words):
                got = self.top(stored(extra={"runs/latest": case}), now=now)
                self.assertIn(words, got["seen"])
        self.assertIn("GitHub answered 502.", self.top(stored(extra={"runs/latest": dict(run, outcome="failed", message="GitHub answered 502.")}))["said"])

    def test_an_old_status_is_marked(self):
        self.assertEqual(self.top(now="2026-10-21T14:59:00Z")["notices"], "")
        self.assertIn("This status is old", self.top(now="2026-10-21T15:01:00Z")["notices"])
        self.assertIn("This status is old", self.top(then="await pass(24 * 3600000)")["notices"], "an open page notices too")

    def test_a_status_that_a_quiet_check_found_unchanged_is_not_old(self):
        """phone-relay/quiet-checks C3."""
        run = dict(fixture("documents", "run"), started_at="2026-10-23T09:59:00Z", finished_at="2026-10-23T10:00:00Z", status_as_of="2026-10-23T10:00:00Z")

        def top(now, **changes):
            return self.top(stored(extra={"runs/latest": dict(run, **changes)}), now=now)
        got = top("2026-10-23T10:05:00Z")
        self.assertEqual(got["notices"], "")
        self.assertIn("Found unchanged 5 minutes ago", got["asof"])
        self.assertIn("This status is old", top("2026-10-24T10:01:00Z")["notices"], "a day after the last quiet check")
        for changes in ({"outcome": "failed"}, {"outcome": "running", "finished_at": None}, {"status_as_of": None}, {"status_as_of": "soon"}):
            with self.subTest(changes):
                got = top("2026-10-23T10:05:00Z", **changes)
                self.assertIn("This status is old", got["notices"])
                self.assertNotIn("Found unchanged", got["asof"])
        self.assertNotIn("Found unchanged", self.top()["asof"], "a check that published the status itself")

    def test_each_state_and_result_of_an_order(self):
        result = {"text": "What came of it", "links": ["https://github.com/example/reports/pull/21"]}
        labels = {"queued": "Queued", "taken": "Taken", "done": "Done", "stopped": "Stopped", "interrupted": "Interrupted",
                  "out_of_date": "Out of date", "cancelled": "Cancelled"}
        self.assertEqual(set(labels), set(orders.SCHEMA["$defs"]["order"]["properties"]["state"]["enum"]))
        for state, label in labels.items():
            with self.subTest(state):
                docs = stored(extra={"orders/o1": an_order(state=state, note="My note", result=None if state in ("queued", "taken") else result)})
                got = self.drive("return [text(cardsIn('orders')[0]), within($('orders-list'), 'A').map(a => a.href)]", docs)["out"]
                self.assertTrue(got[0].startswith(label), got[0])
                self.assertIn("My note", got[0])
                if state not in ("queued", "taken"):
                    self.assertIn("What came of it", got[0])
                    self.assertEqual(got[1], result["links"])

    def test_a_result_that_arrives_is_shown(self):
        got = self.drive("put('orders/o1', {...store.docs.get('orders/o1'), state: 'done', finished_at: '2026-10-20T16:00:00Z', result: {text: 'All green', links: []}});"
                         "await settle(); return [text('orders-list'), text(card('start', 'exporter'))]", stored(extra={"orders/o1": an_order()}))["out"]
        self.assertIn("All green", got[0])
        self.assertIn("done", got[1])

    def test_waiting_orders_come_first_and_old_ones_on_demand(self):
        extra = {"orders/d%02d" % i: an_order(state="done", target="a/c%02d" % i, queued_at="2026-10-19T10:%02d:00Z" % i) for i in range(20)}
        extra["orders/old"] = an_order(target="a/waiting", queued_at="2026-10-01T10:00:00Z")
        got = self.drive("const n = cardsIn('orders').length, first = text(cardsIn('orders')[0]), second = text(cardsIn('orders')[1]); tap(button(doc.body, 'Show older'));"
                         "return [n, first, second, cardsIn('orders').length, !!button(doc.body, 'Show older')]", stored(extra=extra))["out"]
        self.assertEqual((got[0], got[3], got[4]), (16, 21, False))
        self.assertIn("a/waiting", got[1])
        self.assertIn("a/c19", got[2])

    def test_storage_that_never_answers_is_said_within_ten_seconds(self):
        for options in ({"mode": "silent"}, {"slowUse": True}):
            with self.subTest(options):
                self.assertNotIn("not answered", self.top(then="await pass(5000)", **options)["notices"])
                got = self.top(then="await pass(10000)", **options)
                self.assertIn("Storage has not answered yet", got["notices"])
                self.assertNotIn("Nothing needs you", got["needs"])
        got = self.top(then="await pass(10000); hot.use(); await settle()", slowUse=True)
        self.assertEqual((got["notices"], got["project"]), ("", "example/reports"))

    def test_an_earlier_visits_copy_is_marked_when_storage_does_not_confirm_it(self):
        got = self.top(then="await pass(10000)", mode="cached")
        self.assertIn("may be out of date", got["notices"])
        self.assertIn(Q1, got["needs"])

    def test_no_storage_is_said_at_once(self):
        for options in ({"noDb": True}, {"noClaude": True}):
            with self.subTest(options):
                self.assertIn("cannot reach its storage", self.top(**options)["notices"])

    def test_a_listener_that_dies_is_said_and_keeps_what_is_there(self):
        got = self.drive("const c = card('needs', %s); type(field(c), 'words'); store.listeners.forEach(l => l.error({code: 'revoked'})); await settle();"
                         "return [text('notices'), field(c).value]" % json.dumps(Q1))["out"]
        self.assertIn("Storage stopped answering (revoked)", got[0])
        self.assertEqual(got[1], "words")

    def test_an_empty_store_says_what_fills_it(self):
        got = self.top({})
        self.assertIn("The first check on the desktop fills this page", got["needs"])
        self.assertEqual(got["seen"], "Not checked in yet")

    def test_an_empty_queue_says_so_and_names_what_could_not_be_read(self):
        status = dict(fixture("status", "current"), queue=[], agents_can_start=[], missing=[{"fact": "pull requests", "error": "502"}])
        got = self.top(stored(status))
        self.assertIn("Nothing needs you.", got["needs"])
        self.assertIn("could not read 1 fact", got["needs"])
        self.assertIn("pull requests: 502", got["needs"])
        self.assertIn("Nothing can start now.", got["start"])

    def test_parts_of_two_publishes_are_told_apart(self):
        old = stored()["status/loop.report-pipeline"]
        next(c for c in old["loop"]["concerns"] if c["id"] == "exporter")["title"] = "An old title"
        old["as_of"] = "2026-10-20T10:00:00Z"
        for part in (old, None):
            with self.subTest(part is None):
                got = self.top(stored(extra={"status/loop.report-pipeline": part}))
                self.assertIn("has not finished updating", got["notices"])
                self.assertNotIn("An old title", got["start"])
        got = self.top(stored(extra={"status/loop.report-pipeline": old}),
                       "put('status/loop.report-pipeline', input.whole); await settle()", whole=stored()["status/loop.report-pipeline"])
        self.assertEqual(got["notices"], "")

    def test_concerns_stored_apart_give_their_titles(self):
        docs = stored()
        loop = docs["status/loop.report-pipeline"]
        docs["status/loop.report-pipeline.1"] = {"schema_version": 1, "as_of": loop["as_of"], "loop": "report-pipeline", "concerns": loop["loop"]["concerns"]}
        title = next(c["title"] for c in loop["loop"]["concerns"] if c["id"] == "exporter")
        docs["status/loop.report-pipeline"] = dict(loop, loop=dict(loop["loop"], concerns=[]))
        docs["status/index"]["loops"][0]["concerns"] = ["loop.report-pipeline.1"]
        self.assertIn(title, self.top(docs)["start"])

    def test_a_format_it_does_not_know_is_said(self):
        for change in ({"schema_version": 2}, {"status_schema_version": 2}, {"queue": None}, {"as_of": "soon"}):
            with self.subTest(change):
                docs = stored()
                docs["status/index"].update(change)
                self.assertIn("in a form this page cannot read", self.top(docs)["notices"])
        got = self.top(stored(extra={"orders/o1": an_order(schema_version=2), "orders/o2": {"kind": 3}}))
        self.assertIn("2 stored orders are in a form this page cannot read", got["orders"])


PICKED = "loop-relay-loop"


class FilterTest(PageCase):
    """phone-relay/loop-filter: one loop at a time, remembered, and nothing hidden without saying so."""

    LOOPS = """const pick = async name => { const s = $('loop'); if (!s.childNodes.some(o => o.value === name)) throw new Error('no loop ' + name);
          s.focus(); s.value = name; s.fire('change'); await settle(); };
        const ids = where => cardsIn(where).map(c => text(c.childNodes[0].childNodes[0]));
        const loops = () => $('loop').childNodes.map(o => [o.value, text(o)]);
        const look = () => ({needs: ids('needs'), start: ids('start'), n: [text('needs-n'), text('start-n')], more: [text('needs-more'), text('start-more')],
          empty: [text('needs-empty'), text('start-empty')], chosen: $('loop').value, loops: loops()});
        """

    def docs(self, **changes):
        """Two items and a step in alpha, one of each in beta, an item that spans both, and one that names no loop."""
        status = fixture("status", "current")
        ask = next(q for q in status["queue"] if q["kind"] == "question")

        def item(name, loop, *concerns, **more):
            detail = dict(ask["detail"], question="Question %s?" % name)
            return dict(ask, id=name, loop=loop, concerns=list(concerns), detail=detail, **more)
        status["queue"] = [item("alpha/one/Q1", "alpha", "alpha/one"), item("beta/two/Q1", "beta", "beta/two"),
                           {"id": "ship/both", "kind": "ship", "title": "Ship both", "why": "", "loop": None, "concerns": ["alpha/one", "beta/two"],
                            "unblocks": [], "waits_on": None, "visible_to": [], "gate": None, "detail": {"environment": "staging", "manual_steps": []}},
                           dict(status["queue"][0], id="fact/none", kind="fact", title="No loop", loop=None, concerns=[], detail={}),
                           item("alpha/one/Q2", "alpha", "alpha/one")]
        status["agents_can_start"] = [{"concern": "alpha/one", "action": "build", "command": "/loop-build alpha/one"},
                                      {"concern": "beta/two", "action": "design", "command": "/loop-design beta/two"},
                                      {"concern": "gamma/three", "action": "build", "command": "/loop-build gamma/three"}]
        status.update(changes)
        return stored(status, {"orders/o1": an_order(target="alpha/one"), "orders/o2": an_order(target="gamma/three", queued_at="2026-10-20T15:11:00Z")})

    def look(self, scenario="", docs=None, **options):
        return self.drive(self.LOOPS + scenario + "; return look()", self.docs() if docs is None else docs, **options)

    def test_every_card_is_shown_until_a_loop_is_chosen(self):
        got = self.look()["out"]
        self.assertEqual((len(got["needs"]), len(got["start"]), got["n"]), (5, 3, ["5", "3"]))
        self.assertEqual((got["more"], got["chosen"]), (["", ""], ""))
        self.assertEqual(got["loops"], [["", "All loops (8)"], ["alpha", "alpha (4)"], ["beta", "beta (3)"], ["gamma", "gamma (1)"]])

    def test_choosing_a_loop_leaves_its_cards_and_all_brings_them_back(self):
        got = self.look("const before = look(); await pick('alpha'); const alpha = look(), orders = cardsIn('orders').length;"
                        "await pick('beta'); const beta = look(); await pick(''); return {before, alpha, orders, beta, after: look()}")["out"]
        self.assertEqual([c.split()[-1] for c in got["alpha"]["needs"]], ["alpha/one/Q1", "ship/both", "fact/none", "alpha/one/Q2"])
        self.assertEqual([c.split()[-1] for c in got["alpha"]["start"]], ["alpha/one"])
        self.assertEqual(got["alpha"]["n"], ["4", "1"])
        self.assertEqual([c.split()[-1] for c in got["beta"]["needs"]], ["beta/two/Q1", "ship/both", "fact/none"])
        self.assertEqual([c.split()[-1] for c in got["beta"]["start"]], ["beta/two"])
        self.assertEqual(got["after"], got["before"])
        self.assertEqual(got["orders"], 2)

    def test_what_is_hidden_is_counted_and_one_tap_shows_it(self):
        got = self.look("await pick('alpha'); const hidden = look(); tap(button($('start'), 'Show all')); await settle();"
                        " return {hidden, after: look(), focus: doc.activeElement.id}")
        self.assertEqual(got["out"]["hidden"]["more"], ["1 more in 1 other loop Show all", "2 more in 2 other loops Show all"])
        self.assertEqual((got["out"]["after"]["chosen"], got["out"]["after"]["more"], len(got["out"]["after"]["needs"])), ("", ["", ""], 5))
        self.assertEqual(got["out"]["focus"], "start-h", "the section the owner was in is the one they stay in")
        self.assertEqual(self.look(docs=self.docs(), local=got["local"])["out"]["chosen"], "")

    def test_a_contradiction_in_a_hidden_loop_is_only_counted(self):
        status_docs = self.docs()
        status_docs["status/index"]["queue"].append(dict(status_docs["status/index"]["queue"][3], id="beta/two/C1", kind="contradiction", loop="beta",
                                                         concerns=["beta/two"], detail={"contradicts": "C1"}))
        got = self.look("await pick('alpha')", status_docs)["out"]
        self.assertFalse([c for c in got["needs"] if "beta/two/C1" in c])
        self.assertEqual(got["more"][0], "2 more in 1 other loop Show all")

    def test_the_choice_comes_back_after_a_reload_for_its_own_project(self):
        got = self.look("await pick('beta')")
        self.assertEqual(self.look(local=got["local"])["out"], got["out"])
        self.assertEqual(self.look(docs=self.docs(project="example/other"), local=got["local"])["out"]["chosen"], "")

    def test_the_choice_survives_a_new_version_of_the_page_with_nothing_kept(self):
        got = self.drive(self.LOOPS + "await pick('beta'); return hot.save()", self.docs(), fullDisk=True)["out"]
        self.assertEqual(self.look("hot.ready(input.saved); await settle()", fullDisk=True, saved=got)["out"]["chosen"], "beta")
        # Showing all is a choice too: an older one must not come back over it.
        kept = self.look("await pick('beta'); await pick('')")["local"]
        self.assertEqual(self.look("hot.ready(input.saved); await settle()", local=kept, saved=got)["out"]["chosen"], "")

    def test_a_loop_with_nothing_left_stays_chosen_and_says_so(self):
        got = self.look("""await pick('gamma'); const index = clone(store.docs.get('status/index'));
            index.agents_can_start.pop(); index.queue.splice(3, 1); put('status/index', index); await settle()""")["out"]
        self.assertEqual((got["needs"], got["start"], got["chosen"]), ([], [], "gamma"))
        self.assertIn(["gamma", "gamma (0)"], got["loops"])
        self.assertEqual(got["empty"], ["Nothing needs you in gamma.", "Nothing can start now in gamma."])
        self.assertEqual(got["more"], ["4 more in 2 other loops Show all", "2 more in 2 other loops Show all"])

    def test_words_on_a_hidden_card_are_kept_and_not_called_gone(self):
        got = self.look("""const c = card('needs', 'Question beta/two/Q1'); choose(c, 'time-series'); type(field(c), 'half a sent');
            await pick('alpha'); const said = text('needs'); const index = clone(store.docs.get('status/index')); index.queue.reverse();
            put('status/index', index); await settle(); await pick('beta');
            const again = card('needs', 'Question beta/two/Q1');
            return {said, same: again === c, value: field(again).value, checked: radios(again).filter(r => r.checked).length, now: text(again)}""")["out"]
        self.assertEqual((got["same"], got["value"], got["checked"]), (True, "half a sent", 1))
        self.assertNotIn("no longer waiting", got["said"] + got["now"])

    def test_words_whose_card_has_gone_are_shown_in_every_loop(self):
        got = self.look("""type(field(card('needs', 'Question beta/two/Q1')), 'my words'); await pick('alpha');
            const index = clone(store.docs.get('status/index')); index.queue.splice(1, 1); put('status/index', index); await settle();
            return text(card('needs', 'no longer waiting'))""")["out"]
        self.assertIn("beta/two/Q1", got)

    def test_an_order_being_saved_finishes_while_its_card_is_hidden(self):
        got = self.look("""const c = card('needs', 'Question beta/two/Q1'); type(field(c), 'words'); store.mode = 'silent'; tap(button(c, 'Queue')); await settle();
            await pick('alpha'); store.mode = 'ok'; store.held[0].land(); store.held[0].ok(); await pass(10);
            const focus = doc.activeElement === $('loop'); await pick('beta'); return {focus, said: text(card('needs', 'Question beta/two/Q1')), value: field(c) ? field(c).value : ''}""")
        self.assertEqual(len(got["writes"]), 1)
        self.assertTrue(got["out"]["focus"])
        self.assertIn("Queued", got["out"]["said"])
        self.assertEqual(got["out"]["value"], "")

    def test_the_picker_is_not_rebuilt_under_the_owners_finger(self):
        got = self.look("""await pick('alpha'); const first = $('loop').childNodes[1]; const index = clone(store.docs.get('status/index'));
            index.queue[0].why = 'new'; put('status/index', index); await settle(); return $('loop').childNodes[1] === first""")["out"]
        self.assertTrue(got)

    def test_a_remembered_choice_that_is_not_a_loop_name_is_ignored(self):
        for bad in ('{"example/reports": "<b>x</b>"}', '{"example/reports": 7}', "[1]", "nonsense", "null"):
            with self.subTest(bad):
                self.assertEqual(self.look(local={PICKED: bad})["out"]["chosen"], "")
        docs = self.docs()
        docs["status/index"]["queue"][1].update(loop="<b>x</b>", concerns=["../y", 7, None])
        got = self.look("await pick('alpha')", docs)["out"]
        self.assertTrue([c for c in got["needs"] if "beta/two/Q1" in c], "a card whose loop cannot be read is always shown")
        self.assertNotIn("<b>x</b>", json.dumps(got["loops"]))

    def test_there_is_no_picker_before_there_is_a_status(self):
        self.assertFalse(self.drive("return visible($('loop'))", {})["out"])


class QuietTest(PageCase):
    """phone-relay/quiet-loops-on-phone, C1: one card for each quiet loop, with Park and Keep as its only answers."""

    def docs(self, extra=None, **changes):
        docs = stored(fixture("status", "quiet"), extra)
        for loop, quiet in changes.items():
            if quiet is None:
                del docs["status/loop." + loop]["loop"]["quiet"]
            else:
                docs["status/loop." + loop]["loop"]["quiet"].update(quiet)
        return docs

    def test_one_card_for_each_quiet_loop_the_most_cards_first(self):
        got = self.drive("return {cards: cardsIn('quiet').map(text), first: all(doc.body).filter(e => e.tagName === 'SECTION' && visible(e)).map(e => e.id)}",
                         self.docs())["out"]
        self.assertEqual(len(got["cards"]), 2)
        self.assertEqual(got["first"], ["quiet", "needs", "start", "orders"])
        exports, search = got["cards"]
        for part in ("exports", "Reports leave as spreadsheets", "August", "15", "2026", "3 cards", "no steps"):
            self.assertIn(part, exports)
        claim = concern_claim(fixture("status", "quiet"), "old-part", "C1")
        self.assertIn("exports/old-part/C1: " + claim, exports)
        self.assertIn("report-pipeline/dashboard", exports)
        self.assertNotIn("closes", exports)
        for part in ("search", "September", "no cards", "1 step", "closes", "search/old-part/C1: " + claim, "search/G1: A report requested"):
            self.assertIn(part, search)
        self.assertNotIn("Prove:", search)
        self.assertNotIn("contradicted", search)

    def test_park_and_keep_are_the_only_answers_and_neither_is_chosen(self):
        got = self.drive("return cardsIn('quiet').map(c => radios(c).map(r => [text(within(r.parentNode, 'B')[0]), r.checked]))", self.docs())["out"]
        self.assertEqual(got, [[["Park", False], ["Keep", False]]] * 2)

    def test_each_answer_becomes_its_command(self):
        status = fixture("status", "quiet")
        for words, loop, command in (("Park", "exports", "/loop-design exports park"), ("Keep", "search", "/loop-design search keep")):
            with self.subTest(words):
                got = self.drive("const c = card('quiet', input.loop); choose(c, input.words); tap(button(c, 'Add a note')); type(field(c), 'Not this year');"
                                 "tap(button(c, 'Queue')); await settle(); return {card: text(c), orders: text('orders'), again: !!button(c, 'Queue')}",
                                 self.docs(), loop=loop, words=words)
                self.assertEqual(len(got["writes"]), 1)
                body = got["writes"][0]["body"]
                self.assertEqual((body["kind"], body["target"], body["choice"], body["note"]), ("quiet", loop, words.lower(), "Not this year"))
                self.assertEqual(self.command(body, status), command)
                self.assertIn(": %s." % words, got["out"]["card"])
                self.assertIn("%s %s" % (words, loop), got["out"]["orders"])
                self.assertFalse(got["out"]["again"])

    def test_words_alone_are_not_an_answer(self):
        got = self.drive("const c = card('quiet', 'exports'); tap(button(c, 'Add a note')); type(field(c), 'park it'); tap(button(c, 'Queue')); return text(c)",
                         self.docs())
        self.assertEqual(got["writes"], [])
        self.assertIn("Choose Park or Keep", got["out"])

    def test_a_loop_has_one_answer_at_a_time(self):
        waiting = an_order(kind="quiet", target="exports", choice="park")
        got = self.drive("const c = card('quiet', 'exports'); return {text: text(c), radios: radios(c).length}", self.docs({"orders/o1": waiting}))["out"]
        self.assertIn(": Park.", got["text"])
        self.assertIn("Cancel this order", got["text"])
        self.assertEqual(got["radios"], 0)

    def test_the_section_is_there_only_while_something_is_quiet(self):
        for docs in (stored(), self.docs(exports=None, search=None)):
            self.assertFalse(self.drive("return visible($('quiet'))", docs)["out"])
        got = self.drive("""put('status/loop.exports', {...clone(store.docs.get('status/loop.exports')), loop: {id: 'exports', concerns: []}}); await settle();
            return cardsIn('quiet').length""", self.docs())
        self.assertEqual(got["out"], 1)

    def test_a_loop_whose_claims_all_hold_says_so(self):
        got = self.drive("return text(card('quiet', 'search'))", self.docs(search={"unproven": []}))["out"]
        self.assertIn("closes", got)
        self.assertIn("Every claim and goal is proven", got)

    def test_the_filter_and_its_counts_apply(self):
        got = self.drive(FilterTest.LOOPS + "const all = loops(); await pick('search'); return {all, ids: ids('quiet'), more: text('quiet-more')}", self.docs())["out"]
        self.assertIn(["exports", "exports (1)"], got["all"])
        self.assertEqual(([i.split()[-1] for i in got["ids"]], got["more"]), (["search"], "1 more in 1 other loop Show all"))
        got = self.drive(FilterTest.LOOPS + "await pick('report-pipeline'); const n = cardsIn('quiet').length, said = text('quiet'); tap(button($('quiet'), 'Show all'));"
                         "await settle(); return {n, said, after: cardsIn('quiet').length, focus: doc.activeElement.id}", self.docs())["out"]
        self.assertEqual((got["n"], got["after"], got["focus"]), (0, 2, "quiet-h"))
        self.assertIn("No quiet loops in report-pipeline.", got["said"])

    def test_words_come_back_after_a_reload_and_are_never_called_gone_while_loading(self):
        kept = self.drive("const c = card('quiet', 'exports'); choose(c, 'Keep'); tap(button(c, 'Add a note')); type(field(c), 'half a sent')", self.docs())["local"]
        got = self.drive("const c = card('quiet', 'exports'); return {value: field(c).value, checked: radios(c).map(r => r.checked), text: text('quiet')}",
                         self.docs(), local=kept)["out"]
        self.assertEqual((got["value"], got["checked"]), ("half a sent", [False, True]))
        self.assertNotIn("no longer waiting", got["text"])
        # Storage has the index but has not given that loop's part yet.
        got = self.drive("""const index = clone(store.docs.get('status/index')); index.loops.find(l => l.id === 'exports').document = 'loop.late';
            store.mode = 'silent'; store.docs.set('status/index', index); for (const l of store.listeners) if (l.mine('status/index')) l.next(l.snap());
            await settle(); return {n: cardsIn('quiet').length, text: text('quiet')}""", self.docs(), local=kept)["out"]
        self.assertEqual(got["n"], 1)
        self.assertNotIn("no longer waiting", got["text"])
        got = self.drive("return text('quiet')", self.docs(exports=None, search=None), local=kept)["out"]
        self.assertIn("no longer waiting", got)

    def test_what_storage_holds_cannot_break_or_steer_the_card(self):
        evil = "<img src=x onerror=alert(1)>"
        for quiet in (7, "x", [], {}, {"since": evil, "cards": evil, "steps": -1, "closing": "no", "contradictions": evil, "needed_by": [7, evil], "unproven": None}):
            docs = self.docs()
            docs["status/loop.exports"]["loop"]["quiet"] = quiet
            with self.subTest(str(quiet)):
                got = self.drive("return {n: cardsIn('quiet').length, text: text('quiet')}", docs)
                self.assertNotIn("IMG", got["tags"])
                self.assertNotIn("closes", got["out"]["text"].split("search")[0])
        docs = self.docs()
        docs["status/loop.exports"]["loop"]["id"] = "exports park"
        got = self.drive("for (const c of cardsIn('quiet')) { const b = button(c, 'Queue'); if (b) { if (radios(c)[0]) choose(c, 'Park'); tap(b); } }", docs)
        self.assertEqual([w["body"]["target"] for w in got["writes"]], ["search"])


EVIL = ['<script>alert(1)</script>', '<img src=x onerror="alert(1)">', '" onclick="alert(1)', "</textarea></script><b>x</b>", "{{7*7}}${alert(1)}"]
BAD_LINKS = ["javascript:alert(1)", " javascript:alert(1)", "http://example.com/", "data:text/html,<script>alert(1)</script>", "//example.com", "https://",
             "https://user:pass@example.com/", "https://a b", 'https://example.com/"onclick=', "https://exa\nmple.com", "HTTPS:javascript", None, 7, {"a": 1}]


class HostileTest(PageCase):
    """C3."""

    def poison(self, value, word):
        """Every string in a document that a person could have written, replaced."""
        if isinstance(value, dict):
            keep = {"kind", "id", "as_of", "schema_version", "action", "concern", "document", "url", "target", "claim", "state", "loop", "concerns"}
            return {k: v if k in keep and not isinstance(v, (dict, list)) else self.poison(v, word) for k, v in value.items()}
        if isinstance(value, list):
            return [self.poison(v, word) for v in value]
        return word if isinstance(value, str) else value

    def test_stored_text_is_only_text(self):
        plain = set(self.drive("return 1", stored(extra={"orders/o1": an_order(state="done", result={"text": "x", "links": []})}))["tags"])
        for word in EVIL:
            with self.subTest(word):
                status = fixture("status", "current")
                status["queue"], status["project"] = self.poison(status["queue"], word), word
                status["missing"] = [{"fact": word, "error": word}]
                for loop in status["loops"]:
                    loop["concerns"] = self.poison(loop["concerns"], word)
                docs = stored(status, {"runs/latest": dict(fixture("documents", "run"), message=word),
                                       "orders/o1": an_order(state="done", kind="answer", target="a/Q1", choice=word, note=word, result={"text": word, "links": [word]})})
                got = self.drive("return [text(doc.body), made.flatMap(e => Object.keys(e)).filter(k => /^on./.test(k))]", docs)
                self.assertGreater(got["out"][0].count(" ".join(word.split())), 10)
                self.assertEqual(got["out"][1], [])
                self.assertEqual(set(got["tags"]) - plain, set())
                self.assertEqual(got["links"], [])

    def test_hidden_and_reordering_characters_are_not_shown(self):
        docs = stored(extra={"runs/latest": dict(fixture("documents", "run"), message="safe\u202egnp\u0000.exe\u2066")})
        self.assertIn("safegnp.exe", self.drive("return text('said')", docs)["out"])

    def test_only_safe_https_addresses_become_links(self):
        good = "https://github.com/example/reports/pull/21"
        docs = stored(extra={"orders/o1": an_order(state="done", result={"text": "x", "links": BAD_LINKS + [good]})})
        got = self.drive("return within($('orders-list'), 'A').map(a => [a.target, a.rel])", docs)
        self.assertEqual(got["links"], [good])
        self.assertEqual(got["out"], [["_blank", "noopener noreferrer"]])
        for bad in BAD_LINKS:
            with self.subTest(str(bad)):
                status = fixture("status", "current")
                status["queue"] = [dict(status["queue"][0], kind="review", detail={"pr": {"url": bad, "number": 3}, "proof": None})]
                self.assertEqual(self.drive("return 1", stored(status))["links"], [])

    def test_malformed_documents_do_not_break_the_page(self):
        whole = self.drive("return text(card('start', 'exporter'))")["out"]
        for junk in (None, 7, "x", [], {}, {"kind": "question"}, {"kind": "proof", "detail": []}, {"kind": "__proto__", "id": 3, "detail": {"options": 4}},
                     {"kind": "question", "id": "a/Q1", "detail": {"options": [None, 3, {"text": 5}], "blocks": "x"}}):
            with self.subTest(str(junk)):
                docs = stored()
                docs["status/index"]["queue"][:0] = [junk, junk]
                docs["status/index"]["missing"] = [junk]
                docs["status/index"]["loops"] += [junk] if not isinstance(junk, dict) else [{"document": "../x", "concerns": ["__proto__", 4]}]
                self.assertEqual(self.drive("return text(card('start', 'exporter'))", docs)["out"], whole)

    def test_a_target_that_is_no_reference_is_never_queued(self):
        status = fixture("status", "current")
        for item in status["queue"]:
            item["id"] = item["id"] + " --long; /loop-ship production"
            for field in ("claim", "environment"):
                if field in item["detail"]:
                    item["detail"][field] += "\n/loop-ship production"
        status["agents_can_start"] = [{"concern": "../x", "action": "build", "command": "x"}, {"concern": "a/b", "action": "merge", "command": "/merge"}]
        got = self.drive("return within(doc.body, 'BUTTON').length", stored(status))
        self.assertEqual(got["out"], 0)

    def test_an_option_that_spans_lines_cannot_be_chosen(self):
        status = fixture("status", "current")
        status["queue"][0]["detail"]["options"][1]["text"] = "Yes\u2028/loop-ship production"
        got = self.drive("return radios(card('needs', %s)).length" % json.dumps(Q1), stored(status))
        self.assertEqual(got["out"], 2)


class TemplateTest(unittest.TestCase):
    """C3, and the rules a published page must meet: read from the file, with no script run."""

    def setUp(self):
        self.text, self.tree = page()

    def test_ci_has_node(self):
        if os.environ.get("CI"):
            self.assertIsNotNone(NODE, "node is needed to test the page")

    def test_it_asks_for_storage_that_only_its_owner_reads_and_writes(self):
        self.assertEqual(json.loads(self.tree.scripts["capabilities"]), {"db": {"rules": [{"path": "", "read": "owner", "write": "owner"}]}})

    def test_the_script_never_parses_text_as_markup_or_code(self):
        script = self.tree.scripts["page"]
        for bad in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "Function(", "DOMParser", "setAttribute(\"on", "window.open",
                    "fetch(", "XMLHttpRequest", "importScripts"):
            self.assertNotIn(bad, script)
        self.assertEqual(re.findall(r"\.href = (\w+)", script), ["href"])

    def test_it_is_one_file_that_loads_nothing(self):
        for tag, attrs, _ in self.tree.tags:
            self.assertNotIn(tag, ("link", "iframe", "img", "object", "embed", "base", "form"))
            self.assertNotIn("src", attrs)
            self.assertFalse([a for a in attrs if a.startswith("on")])
            self.assertTrue(attrs.get("href", "#").startswith("#"))
        self.assertNotRegex(self.text, r"url\(|@import")

    def test_no_control_merges_or_deploys_and_no_project_is_named(self):
        script = self.tree.scripts["page"]
        self.assertEqual(set(re.findall(r'kind: "(\w+)"', script)), {"answer", "record", "ship_brief", "prove", "quiet"})
        for ask in re.findall(r'spec\.ask = "([^"]+)"', script):
            self.assertRegex(ask, "^Queue ")
        for name in ("jugonzal", "architect-loop", "github.com", "claude.ai"):
            self.assertNotIn(name, self.text)

    def test_the_page_says_what_it_is_in_its_head(self):
        self.assertTrue(self.text.startswith("<!DOCTYPE html>"))
        metas = {t[1].get("name"): t[1].get("content") for t in self.tree.tags if t[0] == "meta"}
        self.assertIn("width=device-width", metas["viewport"])
        self.assertLess(len(metas["claude:search"]), 600)
        self.assertLess(self.text.index("<title>"), self.text.index("claude:search"))


class LabelTest(PageCase):
    def test_every_field_has_a_label_and_ids_are_unique(self):
        got = self.drive("""
            const fields = all(doc.body).filter(e => ['TEXTAREA', 'INPUT', 'SELECT'].includes(e.tagName));
            const labelled = f => { for (let n = f; n; n = n.parentNode) if (n.tagName === 'LABEL') return n.textContent.trim().length > 3; return false; };
            const ids = all(doc.body).map(e => e.id).filter(Boolean);
            return {n: fields.length, bare: fields.filter(f => !labelled(f) || !f.id).length, twice: ids.length - new Set(ids).size,
              empty: all(doc.body).filter(e => e.tagName === 'BUTTON' && visible(e) && !text(e)).length}""")["out"]
        self.assertGreater(got["n"], 5)
        self.assertEqual((got["bare"], got["twice"], got["empty"]), (0, 0, 0))


if __name__ == "__main__":
    unittest.main()
