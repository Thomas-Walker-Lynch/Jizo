# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Report - what the session database says: the state of things now, how they
came to be, and how much smaller the retired archives are.

  state(db)                    the session, the storages, the variables, the
                               operations, the problems, the clecates, and
                               what is left in the scratchpad
  history(db [,name] [,count] [,declared])
                               the events of the session in order: storages
                               first seen, each operation, and with
                               declared, each variable declared; for each
                               operation, with what it appended, the problems
                               it met and what it clecated or restored; given a
                               variable's name, how that variable came to be,
                               the operations that made it and, in turn, those
                               that made their inputs
  reduction(db [,retired])      for each retired storage, or the one named, the
                               bytes the standing clecates freed, by the
                               record each is in, and the storage's use before
                               and now

Everything is read from the session database; nothing is changed. A storage
is looked at on disk only to say whether it is mounted and how full its file
system is.
"""

import os
from pathlib import Path
from datetime import datetime

import ArchiveFile
import Place
import Variable
import Operation
from Database import now

import importlib
_archive = importlib.import_module("Operation·Archive")
from Log import silent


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

def heading(text ,out=silent):
  out(text)

def line(label ,text ,width=16 ,out=silent):
  out(f"  {label:<{width}}  {text}")

def storage__corpus(db):
  return db.value("SELECT storage FROM Jizo__session")

def is__test(db):
  return bool(db.value("SELECT is_test FROM Jizo__session"))

def is__mounted(name):
  try:
    return Place.is__mounted(Place.dirpa__storage(name))
  except Exception:
    return False


# --------------------------------------------------------------------------------
# clecates: the rows every report reads

SQL__DELETION = """
SELECT d.operation ,d.node ,d.kind ,d.length ,a.length__kept ,s.name AS storage ,v.name AS record ,o.function
  ,EXISTS(SELECT 1 FROM Jizo__clecate__restored r WHERE r.operation__clecate = d.operation AND r.node = d.node) AS is__restored
FROM Jizo__clecate d
JOIN Jizo__element e ON e.operation = d.operation AND e.node = d.node AND e.position = 0
JOIN Jizo__variable v ON v.id = e.variable
JOIN Jizo__operation o ON o.id = d.operation
JOIN Jizo__node n ON n.id = d.node JOIN Jizo__storage s ON s.id = n.storage
LEFT JOIN Jizo__clecate__archive a ON a.operation = d.operation AND a.node = d.node
"""

def freed__of(r):
  "the bytes a clecate freed: an archive's length less what was put in its place; None when not recorded"
  if r["kind"] == "directory": return 0
  if r["length"] is None: return None
  if r["kind"] == "archive": return r["length"] - (r["length__kept"] or 0)
  return r["length"]

def list__clecate(db):
  return db.rows(SQL__DELETION + " ORDER BY d.operation ,e.member")


# --------------------------------------------------------------------------------
# state

def state(db ,out=silent):
  corpus = storage__corpus(db)
  heading(f"Jizo, the state of things at {now()}" ,out=out)
  heading("session" ,out=out)
  line("corpus" ,f"{corpus}" + ("  (a test session, on the faux devices)" if is__test(db) else "") ,out=out)
  # the database's own file: the session is on the corpus, or on the machine's own disk
  fpa__database = Path(next(r[2] for r in db.rows("PRAGMA database_list") if r[1] == "main"))
  if fpa__database.exists():
    line("database" ,f"{Place.text__display(fpa__database)}, {size__text(fpa__database.stat().st_size)}" ,out=out)
  line("standard" ,db.value("SELECT version FROM Jizo__standard") ,out=out)

  heading("storages" ,out=out)
  for r in db.rows("SELECT name ,file_system__uuid ,first_seen ,last_seen FROM Jizo__storage ORDER BY id"):
    role = "corpus" if r["name"] == corpus else "retired"
    line(r["name"] ,f"{role}, {'mounted' if is__mounted(r['name']) else 'not mounted'}; first seen {r['first_seen']},"
         f" last {r['last_seen']}" + (f"; uuid {r['file_system__uuid']}" if r["file_system__uuid"] else "") ,out=out)

  heading("variables" ,out=out)
  count__declared = db.value("SELECT COUNT(*) FROM Jizo__variable")
  # one lookup by the key for each variable: a count of the distinct variables would read every element
  count__holding = db.value("SELECT COUNT(*) FROM Jizo__variable v WHERE EXISTS(SELECT 1 FROM Jizo__element e WHERE e.variable = v.id)")
  line("declared" ,f"{count__declared}, {count__holding} of them holding members; Archive.Variable.print() lists them" ,out=out)

  heading("operations" ,out=out)
  rows = db.rows("SELECT state ,COUNT(*) AS n FROM Jizo__operation GROUP BY state ORDER BY state")
  if not rows: line("" ,"none yet" ,out=out)
  for r in rows:
    line(r["state"] ,str(r["n"]) ,out=out)
  for id ,function ,name in Operation.list__running(db):
    line("left running" ,f"{Operation.describe(db ,id)}; carry it on with Archive.Variable.resume({name!r})" ,out=out)

  heading("problems" ,out=out)
  count = db.value("SELECT COUNT(*) FROM Jizo__problem")
  line("recorded" ,str(count) ,out=out)
  for r in db.rows("SELECT o.function ,COUNT(*) AS n FROM Jizo__problem p JOIN Jizo__operation o ON o.id = p.operation"
                   " GROUP BY o.function ORDER BY n DESC LIMIT 10"):
    line("" ,f"{r['n']:>6}  by {r['function']}" ,out=out)

  heading("clecates" ,out=out)
  rows = list__clecate(db)
  standing = [r for r in rows if not r["is__restored"]]
  restored = [r for r in rows if r["is__restored"]]
  by_kind = {}
  for r in standing:
    count ,byte ,unknown = by_kind.get(r["kind"] ,(0 ,0 ,0))
    freed = freed__of(r)
    by_kind[r["kind"]] = (count + 1 ,byte + (freed or 0) ,unknown + (freed is None))
  line("standing" ,f"{len(standing)}, freeing {size__text(sum(b for _ ,b ,_ in by_kind.values()))}" ,out=out)
  for kind ,(count ,byte ,unknown) in sorted(by_kind.items()):
    line("" ,f"{count:>6}  {kind:<13} {size__text(byte)}" + (f"; {unknown} of unknown size" if unknown else "") ,out=out)
  line("restored" ,str(len(restored)) ,out=out)
  line("" ,"Archive.Report.reduction() says what each retired archive lost; Archive.Report.history() how" ,out=out)

  heading("scratchpad" ,out=out)
  # the default scratchpad, and where archives were written before it had a place of its own
  dirpa__default = Place.absolute(_archive.LOCATION__SCRATCHPAD)
  if not dirpa__default.is_dir():
    # made on the first archive written again; the room it will have is that of the nearest directory above it
    dirpa__above = dirpa__default.parent
    while not dirpa__above.is_dir() and dirpa__above != dirpa__above.parent: dirpa__above = dirpa__above.parent
    st = os.statvfs(dirpa__above)
    line("at" ,f"{Place.text__display(dirpa__default)}, not made yet: it is made when an archive is first written"
         f" again; {size__text(st.f_bavail * st.f_frsize)} free there" ,out=out)
  for dirpa__scratch in (dirpa__default ,fpa__database.parent / "scratch"):
    if not dirpa__scratch.is_dir(): continue
    st = os.statvfs(dirpa__scratch)
    line("at" ,f"{Place.text__display(dirpa__scratch)}, {size__text(st.f_bavail * st.f_frsize)} free" ,out=out)
    list__left = sorted(os.listdir(dirpa__scratch))
    if list__left:
      line("left" ,f"{len(list__left)} files an interrupted archive write left: they can be clecated" ,out=out)
      for name in list__left[:10]:
        line("" ,name ,out=out)
    else:
      line("left" ,"nothing" ,out=out)


# --------------------------------------------------------------------------------
# history

def operation__summary(db ,id ,list__clecate__all):
  "what the operation did: members appended to each output, problems met, clecates made, restores made"
  part = []
  for r in db.rows("SELECT v.name ,(SELECT COUNT(*) FROM Jizo__element e WHERE e.operation = u.operation"
                   " AND e.variable = u.variable AND e.position = 0) AS n FROM Jizo__operation__output u"
                   " JOIN Jizo__variable v ON v.id = u.variable WHERE u.operation = ? ORDER BY u.position" ,(id,)):
    part.append(f"{r['name']} +{r['n']}")
  count__problem = db.value("SELECT COUNT(*) FROM Jizo__problem WHERE operation = ?" ,(id,))
  if count__problem: part.append(f"{count__problem} problems")
  clecated = [r for r in list__clecate__all if r["operation"] == id]
  if clecated:
    byte = [freed__of(r) for r in clecated]
    part.append(f"clecated {len(clecated)}, {size__text(sum(b or 0 for b in byte))}"
                + (f", {sum(1 for r in clecated if r['is__restored'])} restored since" if any(r["is__restored"] for r in clecated) else ""))
  count__restored = db.value("SELECT COUNT(*) FROM Jizo__clecate__restored WHERE operation = ?" ,(id,))
  if count__restored: part.append(f"restored {count__restored}")
  return "; ".join(part)

def history(db ,name=None ,count=None ,declared=False ,out=silent):
  if name is not None:
    lineage(db ,name ,out=out)
    return
  list__clecate__all = list__clecate(db)
  event = []
  for r in db.rows("SELECT name ,first_seen FROM Jizo__storage"):
    event.append((r["first_seen"] ,0 ,"storage" ,f"{r['name']} first seen"))
  for r in (db.rows("SELECT id ,name ,declared ,documentation FROM Jizo__variable") if declared else []):
    event.append((r["declared"] ,1 ,"declared" ,f"{r['name']}: {r['documentation']}"))
  for r in db.rows("SELECT id ,state ,started ,finished FROM Jizo__operation"):
    event.append((r["started"] ,2 ,r["state"] ,r))
  event.sort(key=lambda e: (e[0] ,e[1]))
  if count is not None: event = event[-count:]
  # each operation described once it is shown: what an operation did is counted, and a long list takes a while
  for index ,(time ,order ,kind ,r) in enumerate(event):
    if order != 2: continue
    text = f"{Operation.describe(db ,r['id'])}"
    detail = operation__summary(db ,r["id"] ,list__clecate__all)
    duration = duration__text(second__between(r["started"] ,r["finished"]))
    event[index] = (time ,order ,kind ,text + (f"  [{duration}]" if duration else "") + (f"\n{'':>40}{detail}" if detail else ""))
  heading(f"Jizo, the history of the session: {len(event)} events" + (f", the last {count}" if count is not None else "") ,out=out)
  for time ,_ ,kind ,text in event:
    out(f"  {time}  {kind:<10}  {text}")

def lineage(db ,name ,out=silent):
  "how the variable name came to be: the operations that appended to it, and in turn those that made their inputs"
  set__declared = set(Variable.list__name(db))
  Variable.id__of(db ,name)
  heading(f"Jizo, how {name} came to be" ,out=out)
  list__clecate__all = list__clecate(db)
  seen = set()

  def variable__print(name ,depth):
    indent = "  " * depth
    r = db.row("SELECT id ,declared ,documentation FROM Jizo__variable WHERE name = ?" ,(name,))
    out(f"{indent}  {name}  (declared {r['declared']}): {r['documentation']}")
    if name in seen:
      out(f"{indent}    as above")
      return
    seen.add(name)
    list__operation = db.rows("SELECT o.id ,o.state ,o.started ,o.finished FROM Jizo__operation o JOIN Jizo__operation__output u"
                              " ON u.operation = o.id WHERE u.variable = ? ORDER BY o.id" ,(r["id"],))
    if not list__operation:
      out(f"{indent}    nothing has appended to it")
    for o in list__operation:
      time = duration__text(second__between(o["started"] ,o["finished"]))
      out(f"{indent}    made by {Operation.describe(db ,o['id'])}  {o['started']}, {o['state']}" + (f", {time}" if time else ""))
      detail = operation__summary(db ,o["id"] ,list__clecate__all)
      if detail: out(f"{indent}      {detail}")
      for argument in Operation.list__argument(db ,o["id"]):
        if isinstance(argument ,str) and argument in set__declared and argument != name and not is__output(db ,o["id"] ,argument):
          variable__print(argument ,depth + 2)

  variable__print(name ,0)

def is__output(db ,id ,name):
  return db.value("SELECT 1 FROM Jizo__operation__output u JOIN Jizo__variable v ON v.id = u.variable"
                  " WHERE u.operation = ? AND v.name = ?" ,(id ,name)) is not None


# --------------------------------------------------------------------------------
# reduction

def reduction(db ,retired=None ,out=silent):
  corpus = storage__corpus(db)
  rows = list__clecate(db)
  list__retired = sorted({r["storage"] for r in rows} - {corpus})
  if retired is not None:
    if retired == corpus:
      raise ValueError(f"{retired} is the corpus, on which Jizo clecates nothing")
    list__retired = [retired] if retired in list__retired else []
    if not list__retired:
      out(f"nothing is clecated on {retired}")
      return
  if not list__retired:
    out("nothing is clecated on any retired")
    return
  heading(f"Jizo, the reduction of the retired archives at {now()}" ,out=out)
  for name in list__retired:
    mine = [r for r in rows if r["storage"] == name]
    standing = [r for r in mine if not r["is__restored"]]
    freed = sum(freed__of(r) or 0 for r in standing)
    unknown = sum(1 for r in standing if freed__of(r) is None)
    heading(f"{name}" ,out=out)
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
      out(f"  {record:<{width}}  {entry['count']:>7}  {', '.join(sorted(entry['kind'])):<12}  {size__text(entry['byte'])}"
            + (f"; {entry['unknown']} of unknown size" if entry["unknown"] else ""))
    line("freed" ,f"{size__text(freed)}, by {len(standing)} clecates" + (f", {unknown} of them of unknown size" if unknown else "")
         ,width=width ,out=out)
    restored = [r for r in mine if r["is__restored"]]
    if restored:
      line("restored" ,f"{len(restored)} clecates undone, {size__text(sum(freed__of(r) or 0 for r in restored))} given back"
           ,width=width ,out=out)
    byte__listed ,count__listed = db.row(
      "SELECT COALESCE(SUM(m.length) ,0) ,COUNT(*) FROM Jizo__file_metadata m JOIN Jizo__node n ON n.id = m.node"
      " JOIN Jizo__storage s ON s.id = n.storage WHERE s.name = ? AND INSTR(n.path ,?) = 0" ,(name ,ArchiveFile.MARK__MEMBER))
    line("listed by ls" ,f"{count__listed:,} files, {size__text(byte__listed)}: those compared, outside the groups" ,width=width ,out=out)
    if is__test(db):
      line("in use" ,"a test storage shares the tester's file system, so its use is not its own" ,width=width ,out=out)
    elif is__mounted(name):
      st = os.statvfs(Place.dirpa__storage(name))
      used = (st.f_blocks - st.f_bfree) * st.f_frsize
      before = used + freed
      line("in use now" ,size__text(used) ,width=width ,out=out)
      line("in use before" ,f"near {size__text(before)}; {100 * freed / before:.1f}% freed" if before else "nothing" ,width=width ,out=out)
    else:
      line("in use" ,"not mounted now, so its file system's use is not known" ,width=width ,out=out)
