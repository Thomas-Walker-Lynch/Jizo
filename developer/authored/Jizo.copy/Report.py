# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Report - what the session database says: the state of things now, how they
came to be, and how much smaller the sources are.

  state(db)                    the session, the storages, the variables, the
                               operations, the problems, the deletions, and
                               what is left in the scratch directory
  history(db [,name] [,count] [,declared])
                               the events of the session in order: storages
                               first seen, each operation, and with
                               declared, each variable declared; for each
                               operation, with what it appended, the problems
                               it met and what it deleted or restored; given a
                               variable's name, how that variable came to be,
                               the operations that made it and, in turn, those
                               that made their inputs
  reduction(db [,source])      for each source storage, or the one named, the
                               bytes the standing deletions freed, by the
                               record each is in, and the storage's use before
                               and now

Everything is read from the session database; nothing is changed. A storage
is looked at on disk only to say whether it is mounted and how full its file
system is.
"""

import os
from datetime import datetime

import Archive
import Place
import Variable
import Operation
from Database import now


def size__text(n):
  "a count of bytes, with its size in the largest unit it fills"
  if n is None: return "unknown"
  for unit ,size in (("TiB" ,1 << 40) ,("GiB" ,1 << 30) ,("MiB" ,1 << 20) ,("KiB" ,1 << 10)):
    if n >= size: return f"{n:,} bytes ({n / size:.1f} {unit})"
  return f"{n:,} bytes"

def second__between(started ,finished):
  if not started or not finished: return None
  form = "%Y-%m-%dT%H:%M:%SZ"
  return int((datetime.strptime(finished ,form) - datetime.strptime(started ,form)).total_seconds())

def duration__text(second):
  if second is None: return ""
  if second < 60: return f"{second}s"
  if second < 3600: return f"{second // 60}m{second % 60:02d}s"
  return f"{second // 3600}h{second % 3600 // 60:02d}m"

def heading(text):
  print(text)

def line(label ,text ,width=16):
  print(f"  {label:<{width}}  {text}")

def storage__accumulator(db):
  return db.value("SELECT storage FROM Jizo__session")

def is__test(db):
  return bool(db.value("SELECT is_test FROM Jizo__session"))

def is__mounted(name):
  try:
    return Place.is__mounted(Place.dirpa__storage(name))
  except Exception:
    return False


# --------------------------------------------------------------------------------
# deletions: the rows every report reads

SQL__DELETION = """
SELECT d.operation ,d.node ,d.kind ,d.length ,a.length__kept ,s.name AS storage ,v.name AS record ,o.function
  ,EXISTS(SELECT 1 FROM Jizo__deletion__restored r WHERE r.operation__deletion = d.operation AND r.node = d.node) AS is__restored
FROM Jizo__deletion d
JOIN Jizo__element e ON e.operation = d.operation AND e.node = d.node AND e.position = 0
JOIN Jizo__variable v ON v.id = e.variable
JOIN Jizo__operation o ON o.id = d.operation
JOIN Jizo__node n ON n.id = d.node JOIN Jizo__storage s ON s.id = n.storage
LEFT JOIN Jizo__deletion__archive a ON a.operation = d.operation AND a.node = d.node
"""

def freed__of(r):
  "the bytes a deletion freed: an archive's length less what was put in its place; None when not recorded"
  if r["kind"] == "directory": return 0
  if r["length"] is None: return None
  if r["kind"] == "archive": return r["length"] - (r["length__kept"] or 0)
  return r["length"]

def list__deletion(db):
  return db.rows(SQL__DELETION + " ORDER BY d.operation ,e.member")


# --------------------------------------------------------------------------------
# state

def state(db):
  accumulator = storage__accumulator(db)
  heading(f"Jizo, the state of things at {now()}")
  heading("session")
  line("accumulator" ,f"{accumulator}" + ("  (a test session, on the faux devices)" if is__test(db) else ""))
  dirpa = Place.dirpa__Jizo_data(Place.dirpa__storage(accumulator))
  fpa__database = dirpa / "session.sqlite3"
  if fpa__database.exists():
    line("database" ,f"{Place.text__display(fpa__database)}, {size__text(fpa__database.stat().st_size)}")
  line("standard" ,db.value("SELECT version FROM Jizo__standard"))

  heading("storages")
  for r in db.rows("SELECT name ,file_system__uuid ,first_seen ,last_seen FROM Jizo__storage ORDER BY id"):
    role = "accumulator" if r["name"] == accumulator else "source"
    line(r["name"] ,f"{role}, {'mounted' if is__mounted(r['name']) else 'not mounted'}; first seen {r['first_seen']},"
         f" last {r['last_seen']}" + (f"; uuid {r['file_system__uuid']}" if r["file_system__uuid"] else ""))

  heading("variables")
  count__declared = db.value("SELECT COUNT(*) FROM Jizo__variable")
  count__holding = db.value("SELECT COUNT(DISTINCT variable) FROM Jizo__element")
  line("declared" ,f"{count__declared}, {count__holding} of them holding members; Jizo.Variable.print() lists them")

  heading("operations")
  for r in db.rows("SELECT state ,COUNT(*) AS n FROM Jizo__operation GROUP BY state ORDER BY state"):
    line(r["state"] ,str(r["n"]))
  for id ,function ,name in Operation.list__running(db):
    line("left running" ,f"{Operation.describe(db ,id)}; carry it on with Jizo.Variable.resume({name!r})")

  heading("problems")
  count = db.value("SELECT COUNT(*) FROM Jizo__problem")
  line("recorded" ,str(count))
  for r in db.rows("SELECT o.function ,COUNT(*) AS n FROM Jizo__problem p JOIN Jizo__operation o ON o.id = p.operation"
                   " GROUP BY o.function ORDER BY n DESC LIMIT 10"):
    line("" ,f"{r['n']:>6}  by {r['function']}")

  heading("deletions")
  rows = list__deletion(db)
  standing = [r for r in rows if not r["is__restored"]]
  restored = [r for r in rows if r["is__restored"]]
  by_kind = {}
  for r in standing:
    count ,byte ,unknown = by_kind.get(r["kind"] ,(0 ,0 ,0))
    freed = freed__of(r)
    by_kind[r["kind"]] = (count + 1 ,byte + (freed or 0) ,unknown + (freed is None))
  line("standing" ,f"{len(standing)}, freeing {size__text(sum(b for _ ,b ,_ in by_kind.values()))}")
  for kind ,(count ,byte ,unknown) in sorted(by_kind.items()):
    line("" ,f"{count:>6}  {kind:<13} {size__text(byte)}" + (f"; {unknown} of unknown size" if unknown else ""))
  line("restored" ,str(len(restored)))
  line("" ,"Jizo.Report.reduction() says what each source lost; Jizo.Report.history() how")

  heading("scratch")
  dirpa__scratch = dirpa / "scratch"
  list__left = sorted(os.listdir(dirpa__scratch)) if dirpa__scratch.is_dir() else []
  if list__left:
    line("left" ,f"{len(list__left)} files an interrupted archive write left in {Place.text__display(dirpa__scratch)}:"
         " they can be deleted")
    for name in list__left[:10]:
      line("" ,name)
  else:
    line("left" ,"nothing")


# --------------------------------------------------------------------------------
# history

def operation__summary(db ,id ,list__deletion__all):
  "what the operation did: members appended to each output, problems met, deletions made, restores made"
  part = []
  for r in db.rows("SELECT v.name ,(SELECT COUNT(DISTINCT e.member) FROM Jizo__element e WHERE e.operation = u.operation"
                   " AND e.variable = u.variable) AS n FROM Jizo__operation__output u JOIN Jizo__variable v ON v.id = u.variable"
                   " WHERE u.operation = ? ORDER BY u.position" ,(id,)):
    part.append(f"{r['name']} +{r['n']}")
  count__problem = db.value("SELECT COUNT(*) FROM Jizo__problem WHERE operation = ?" ,(id,))
  if count__problem: part.append(f"{count__problem} problems")
  deleted = [r for r in list__deletion__all if r["operation"] == id]
  if deleted:
    byte = [freed__of(r) for r in deleted]
    part.append(f"deleted {len(deleted)}, {size__text(sum(b or 0 for b in byte))}"
                + (f", {sum(1 for r in deleted if r['is__restored'])} restored since" if any(r["is__restored"] for r in deleted) else ""))
  count__restored = db.value("SELECT COUNT(*) FROM Jizo__deletion__restored WHERE operation = ?" ,(id,))
  if count__restored: part.append(f"restored {count__restored}")
  return "; ".join(part)

def history(db ,name=None ,count=None ,declared=False):
  if name is not None:
    lineage(db ,name)
    return
  list__deletion__all = list__deletion(db)
  event = []
  for r in db.rows("SELECT name ,first_seen FROM Jizo__storage"):
    event.append((r["first_seen"] ,0 ,"storage" ,f"{r['name']} first seen"))
  for r in (db.rows("SELECT id ,name ,declared ,documentation FROM Jizo__variable") if declared else []):
    event.append((r["declared"] ,1 ,"declared" ,f"{r['name']}: {r['documentation']}"))
  for r in db.rows("SELECT id ,state ,started ,finished FROM Jizo__operation"):
    text = f"{Operation.describe(db ,r['id'])}"
    detail = operation__summary(db ,r["id"] ,list__deletion__all)
    time = duration__text(second__between(r["started"] ,r["finished"]))
    event.append((r["started"] ,2 ,r["state"] ,text + (f"  [{time}]" if time else "") + (f"\n{'':>40}{detail}" if detail else "")))
  event.sort(key=lambda e: (e[0] ,e[1]))
  if count is not None: event = event[-count:]
  heading(f"Jizo, the history of the session: {len(event)} events" + (f", the last {count}" if count is not None else ""))
  for time ,_ ,kind ,text in event:
    print(f"  {time}  {kind:<10}  {text}")

def lineage(db ,name):
  "how the variable name came to be: the operations that appended to it, and in turn those that made their inputs"
  set__declared = set(Variable.list__name(db))
  Variable.id__of(db ,name)
  heading(f"Jizo, how {name} came to be")
  list__deletion__all = list__deletion(db)
  seen = set()

  def variable__print(name ,depth):
    indent = "  " * depth
    r = db.row("SELECT id ,declared ,documentation FROM Jizo__variable WHERE name = ?" ,(name,))
    print(f"{indent}  {name}  (declared {r['declared']}): {r['documentation']}")
    if name in seen:
      print(f"{indent}    as above")
      return
    seen.add(name)
    list__operation = db.rows("SELECT o.id ,o.state ,o.started ,o.finished FROM Jizo__operation o JOIN Jizo__operation__output u"
                              " ON u.operation = o.id WHERE u.variable = ? ORDER BY o.id" ,(r["id"],))
    if not list__operation:
      print(f"{indent}    nothing has appended to it")
    for o in list__operation:
      time = duration__text(second__between(o["started"] ,o["finished"]))
      print(f"{indent}    made by {Operation.describe(db ,o['id'])}  {o['started']}, {o['state']}" + (f", {time}" if time else ""))
      detail = operation__summary(db ,o["id"] ,list__deletion__all)
      if detail: print(f"{indent}      {detail}")
      for argument in Operation.list__argument(db ,o["id"]):
        if isinstance(argument ,str) and argument in set__declared and argument != name and not is__output(db ,o["id"] ,argument):
          variable__print(argument ,depth + 2)

  variable__print(name ,0)

def is__output(db ,id ,name):
  return db.value("SELECT 1 FROM Jizo__operation__output u JOIN Jizo__variable v ON v.id = u.variable"
                  " WHERE u.operation = ? AND v.name = ?" ,(id ,name)) is not None


# --------------------------------------------------------------------------------
# reduction

def reduction(db ,source=None):
  accumulator = storage__accumulator(db)
  rows = list__deletion(db)
  list__source = sorted({r["storage"] for r in rows} - {accumulator})
  if source is not None:
    if source == accumulator:
      raise ValueError(f"{source} is the accumulator, on which Jizo deletes nothing")
    list__source = [source] if source in list__source else []
    if not list__source:
      print(f"nothing is deleted on {source}")
      return
  if not list__source:
    print("nothing is deleted on any source")
    return
  heading(f"Jizo, the reduction of the sources at {now()}")
  for name in list__source:
    mine = [r for r in rows if r["storage"] == name]
    standing = [r for r in mine if not r["is__restored"]]
    freed = sum(freed__of(r) or 0 for r in standing)
    unknown = sum(1 for r in standing if freed__of(r) is None)
    heading(f"{name}")
    by_record = {}
    for r in standing:
      entry = by_record.setdefault(r["record"] ,{"function": r["function"] ,"kind": set() ,"count": 0 ,"byte": 0 ,"unknown": 0})
      entry["kind"].add(r["kind"])
      entry["count"] += 1
      f = freed__of(r)
      if f is None: entry["unknown"] += 1
      else: entry["byte"] += f
    width = max([len(k) for k in by_record] + [6])
    for record ,entry in sorted(by_record.items() ,key=lambda e: -e[1]["byte"]):
      print(f"  {record:<{width}}  {entry['count']:>7}  {', '.join(sorted(entry['kind'])):<12}  {size__text(entry['byte'])}"
            + (f"; {entry['unknown']} of unknown size" if entry["unknown"] else ""))
    line("freed" ,f"{size__text(freed)}, by {len(standing)} deletions" + (f", {unknown} of them of unknown size" if unknown else "")
         ,width=width)
    restored = [r for r in mine if r["is__restored"]]
    if restored:
      line("restored" ,f"{len(restored)} deletions undone, {size__text(sum(freed__of(r) or 0 for r in restored))} given back"
           ,width=width)
    byte__listed ,count__listed = db.row(
      "SELECT COALESCE(SUM(m.length) ,0) ,COUNT(*) FROM Jizo__file_metadata m JOIN Jizo__node n ON n.id = m.node"
      " JOIN Jizo__storage s ON s.id = n.storage WHERE s.name = ? AND INSTR(n.path ,?) = 0" ,(name ,Archive.MARK__MEMBER))
    line("listed by ls" ,f"{count__listed:,} files, {size__text(byte__listed)}: those compared, outside the groups" ,width=width)
    if is__test(db):
      line("in use" ,"a test storage shares the tester's file system, so its use is not its own" ,width=width)
    elif is__mounted(name):
      st = os.statvfs(Place.dirpa__storage(name))
      used = (st.f_blocks - st.f_bfree) * st.f_frsize
      before = used + freed
      line("in use now" ,size__text(used) ,width=width)
      line("in use before" ,f"near {size__text(before)}; {100 * freed / before:.1f}% freed" if before else "nothing" ,width=width)
    else:
      line("in use" ,"not mounted now, so its file system's use is not known" ,width=width)
