# Publish the status

How a check records that it ran, and copies the project's status to the owner's page. [publish.py](../scripts/publish.py)
does the work: it derives the status, splits it into files, and prints the calls to make. You handle paths, ids and
versions only.

- **Never open, print or type out the status**: not `status.json`, not a part, not a list of stored documents. It is
  large, and a copy that passed through you is no longer exactly what was derived.
- Run the commands from the project's folder. `<slug>` is the owner's page, as the task gives it. Give `status` a
  timeout of ten minutes.
- Make the printed `calls` in order, one at a time, with exactly their `files` or `ops`. `db_write_files`, `db_write`,
  `db_list` and `db_get` are the artifact tools; if they are not loaded, search your tools for their names. After a call
  with many files, wait 2 seconds before the next.
- If a permission check or a tool refuses something, do not work around it. Go to step 4 with `--failed`.

A check gets here only after the look in `SKILL.md`, which ends a check that has nothing to do. That one stores its
check-in alone, and its `status_as_of` says when the stored status was last found to be right.

## 1. Check in, before anything else

1. `db_list` the collection `runs` with `as_file: true` and `limit: 1000`. It answers with a file's path. If the answer
   has a `nextCursor`, list again with it as `cursor` until there is none, and pass every file.
2. Run this, with `--none-stored` instead of `--stored` if the tool says there are 0 documents:

   ```text
   python3 <skill>/scripts/publish.py start --stored <file>
   ```

3. Make its `calls`. Keep the `run` it prints: every later command takes it.

The check now shows on the page, even if everything after this fails.

If the script cannot read the list, `db_get` the document `runs/latest` and pass its version as
`--version runs/latest=<version>`, or `--none-stored` if it does not exist. If `db_write_files` refuses the check-in's
file, read that one file and store it with `db_write` at the same paths and versions: it is a few words about this
check and holds nothing of the status. Do this for a check-in only, never for the status.

## 2. Publish

1. `db_list` the collection `status` in the same way, always with `as_file: true`, so its text goes to a file.
2. Run this, or with `--none-stored`:

   ```text
   python3 <skill>/scripts/publish.py status --run <run> --stored <file>
   ```

   - **Exit 0:** it prints `status`, the path of the whole document, which `orders.py --status` takes, and the `calls`.
   - **Exit 2:** the status could not be derived, or a part of it is too large to store. Store nothing and delete
     nothing: the last status stays on the page. Go to step 4, which puts the reason in the check-in by itself.

3. Make its `calls`. The index is in the last one. If one is refused because a document has changed since you listed it,
   another check wrote meanwhile: do step 2 again from the start, once. If it is refused again, go to step 4.
4. Only when every call succeeded, run this and make its `calls`, which delete what the new status no longer has:

   ```text
   python3 <skill>/scripts/publish.py published --run <run>
   ```

   A part that could not be deleted is harmless, because the index does not name it. The next check deletes it.

## 3. After the orders

If any order was taken, do step 2 again in full, with a new list, so the page shows what the orders changed. If none
was, the page is already right.

Without a status derived in this check, change no order: they stay queued for the next one.

## 4. End the check

List `runs` again as in step 1, then run this and make its `calls`:

```text
python3 <skill>/scripts/publish.py end --run <run> --stored <file> --message "Ran 1 answer. Nothing else was queued."
```

Always do this, also when nothing was queued and when something failed. The outcome is `failed` when the last status of
this check was not published. Add `--failed "<why>"` when something else stopped the check. Write both texts in your own
plain words, and never paste an order's text into the command. If the script could not read the list in step 1, pass
`--version runs/latest=<version> --version runs/<run>=<version>` with the versions from `db_get`.

It also deletes the oldest check-ins, and keeps the last 20. Quiet checks delete none, so there may be
more until the next whole check.

## What storage holds

| Document | Holds |
| --- | --- |
| `status/index` | everything but the loops, and the documents each loop is stored in |
| `status/loop.<loop>` | one loop |
| `status/loop.<loop>.<n>` | some concerns of a loop too large for one document |
| `runs/latest`, `runs/<run>` | the latest check, and the one with that id |

A stored document may take 256 KiB. The script writes at most 240 KiB, and stops with a reason instead of writing more.
A loop over that is split between its concerns. The index, and a single concern, cannot be split.

**A publish that is half done.** Usually one call holds every part, and a call stores all of them or none. A larger
status takes several, and a reader may see parts of two publishes between them, or after a check that died there. Every
part carries its publish's `as_of`, so a reader compares each part's with the index's: when they differ, or a part the
index names is missing, it is not one status, and the reader says so and waits rather than joining them. The next check
that publishes puts it right.

**To check a publish**, list `status` with `as_file: true` and run
`python3 <skill>/scripts/publish.py compare --run <run> --stored <file>`. It joins the stored parts and says whether they
are the status that was derived, without showing either.

The files are in `loop-relay/` under the repository's git directory, so the checkout stays clean. The last 5 runs are
kept there, and it is safe to delete.
