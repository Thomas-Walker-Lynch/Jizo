# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Variable - the named variables of a session.

A variable is declared, with its printers and its documentation, before an
operation is given it; an operation refuses a variable that is not declared,
so everything in the session says what it is for, and can be printed. The
printers, one or more, say how its members are shown (see Printer); an
operation can look at them to decide whether it can work on the variable. A variable holds a list, and each member of
the list is itself a list, of nodes: in a file metadata list made by ls,
each member is one file; in a same length list, each member is an
corpus file followed by the retired files of its length.

An operation appends members to a variable. A member belongs to the
operation that appended it, and is part of the variable's value once that
operation is complete; an operation still running, or interrupted, has
appended nothing anyone reads. An operation refuses an input variable that
an operation is appending to, so it never works from a value half made.

A variable's name follows the RT naming rules: words joined by '-',
components by '_', such as list_file-metadata_retired.
"""

import re ,os

import Place
import Printer
from Database import now
from Log import silent

PATTERN__NAME = re.compile(r"[A-Za-z][A-Za-z0-9·_-]*")

# a variable's value: the elements appended by complete operations
SQL__VALUE = ("SELECT e.member ,e.position ,e.part ,e.node ,e.operation FROM Jizo__element e JOIN Jizo__operation o ON o.id = e.operation"
              " WHERE e.variable = ? AND o.state = 'complete'")


class VariableError(Exception):
  pass


# --------------------------------------------------------------------------------
# names

def name__problem(name):
  """Why name cannot be a variable's name, or None."""
  if not isinstance(name ,str) or not PATTERN__NAME.fullmatch(name):
    return (f"{name!r} is not a variable name: it begins with a letter, and holds letters, digits,"
            " '-' joining words and '_' joining components")
  return None

def id__of(db ,name):
  """The id of the variable named name; refused when it is not declared."""
  problem = name__problem(name)
  if problem: raise VariableError(problem)
  id = db.value("SELECT id FROM Jizo__variable WHERE name = ?" ,(name,))
  if id is None:
    raise VariableError(f"no variable is named {name}; declare it first, with declare({name!r} ,<documentation>)")
  return id

def name__of(db ,id):
  return db.value("SELECT name FROM Jizo__variable WHERE id = ?" ,(id,))

def list__name(db):
  return [r[0] for r in db.execute("SELECT name FROM Jizo__variable ORDER BY id")]


# --------------------------------------------------------------------------------
# declaring

def declare(db ,name ,printer ,documentation):
  """Declare the variable name, printed by printer, a printer's name or a list of names, saying what it holds. Returns its id."""
  problem = name__problem(name)
  if problem: raise VariableError(problem)
  list__printer = Printer.list__name(printer)
  if not isinstance(documentation ,str) or not documentation.strip():
    raise VariableError(f"declare {name} with its documentation: what it holds, and what it is for")
  if db.value("SELECT id FROM Jizo__variable WHERE name = ?" ,(name,)) is not None:
    raise VariableError(f"a variable named {name} is declared already")
  db.begin()
  id = db.execute("INSERT INTO Jizo__variable(name ,documentation ,declared) VALUES(? ,? ,?)"
                  ,(name ,documentation.strip() ,now())).lastrowid
  db.executemany("INSERT INTO Jizo__variable__printer(variable ,position ,printer) VALUES(? ,? ,?)"
                 ,[(id ,position ,p) for position ,p in enumerate(list__printer)])
  db.commit()
  return id

def list__printer(db ,id):
  """The printers the variable id was declared with, in order."""
  return [r[0] for r in db.execute("SELECT printer FROM Jizo__variable__printer WHERE variable = ? ORDER BY position" ,(id,))]


# --------------------------------------------------------------------------------
# a variable's value

def operation__running(db ,id):
  """The id of the operation appending to the variable id, or None."""
  return db.value("SELECT o.id FROM Jizo__operation o JOIN Jizo__operation__output u ON u.operation = o.id"
                  " WHERE u.variable = ? AND o.state = 'running'" ,(id,))

def input__check(db ,name):
  """The id of the variable name, given to an operation to read; refused while an operation appends to it."""
  id = id__of(db ,name)
  running = operation__running(db ,id)
  if running is not None:
    function = db.value("SELECT function FROM Jizo__operation WHERE id = ?" ,(running,))
    raise VariableError(f"{name} is being appended to by {function}, which is running or was interrupted;"
                        f" carry it on first, with Variable.resume({name!r})")
  return id

def count_of__member(db ,id):
  """
  The members in the value of the variable id. Each member has one node at
  position 0, so they are counted there, without the sort a count of
  distinct members needs, which on a list of millions takes minutes.
  """
  return db.value("SELECT COUNT(*) FROM Jizo__element e JOIN Jizo__operation o ON o.id = e.operation"
                  " WHERE e.variable = ? AND e.position = 0 AND o.state = 'complete'" ,(id,))

def list__node(db ,id):
  """Every node in the value of the variable id, once each."""
  return [r[0] for r in db.execute(f"SELECT DISTINCT node FROM ({SQL__VALUE})" ,(id,))]

def list__member__part(db ,id ,count=None):
  """
  The first count members of the variable id, all when count is None: each
  (the function of the operation that appended it ,its parts), a part a list of node ids.
  """
  list__found ,member__last = [] ,None
  for r in db.execute(f"SELECT v.member ,v.part ,v.node ,o.function FROM ({SQL__VALUE}) v"
                      " JOIN Jizo__operation o ON o.id = v.operation ORDER BY v.member ,v.position" ,(id,)):
    if r["member"] != member__last:
      if count is not None and len(list__found) == count: break
      list__found.append((r["function"] ,[]))
      member__last = r["member"]
    list__part = list__found[-1][1]
    while len(list__part) <= r["part"]: list__part.append([])
    list__part[r["part"]].append(r["node"])
  return list__found

def key__of(db ,id ,member):
  "the key of the member, or None when it has none"
  return db.value("SELECT key FROM Jizo__member WHERE variable = ? AND member = ?" ,(id ,member))

def list__member__key(db ,id):
  "key -> the nodes of that keyed member of the variable id, in order"
  found = {}
  for r in db.execute(f"SELECT k.key ,v.node FROM ({SQL__VALUE}) v JOIN Jizo__member k"
                      " ON k.variable = ? AND k.member = v.member ORDER BY v.member ,v.position" ,(id ,id)):
    found.setdefault(r["key"] ,[]).append(r["node"])
  return found

def list__member(db ,id ,count=None):
  """The first count members of the variable id, all when count is None: each a list of node ids."""
  list__found ,member__last = [] ,None
  for r in db.execute(f"SELECT member ,node FROM ({SQL__VALUE}) ORDER BY member ,position" ,(id,)):
    if r["member"] != member__last:
      if count is not None and len(list__found) == count: break
      list__found.append([])
      member__last = r["member"]
    list__found[-1].append(r["node"])
  return list__found


# --------------------------------------------------------------------------------
# printing

def state__of(db ,id):
  states = {r[0] for r in db.execute("SELECT o.state FROM Jizo__operation o JOIN Jizo__operation__output u"
                                      " ON u.operation = o.id WHERE u.variable = ?" ,(id,))}
  if "running" in states: return "running"
  return "complete" if states else "empty"

def print__all(db ,out=silent):
  """One line for each variable: its name, its members, its state, and its documentation."""
  rows = db.rows("SELECT id ,name ,documentation FROM Jizo__variable ORDER BY id")
  if not rows:
    out("no variable is declared; declare one with declare(<name> ,<documentation>)")
    return
  width = max(len(r["name"]) for r in rows)
  list__text__printer = [", ".join(list__printer(db ,r["id"])) for r in rows]
  width__printer = max(len("printer") ,*map(len ,list__text__printer))
  out(f"  {'name':<{width}}  {'members':>8}  {'state':<9}  {'printer':<{width__printer}}  documentation")
  for r ,text__printer in zip(rows ,list__text__printer):
    out(f"  {r['name']:<{width}}  {count_of__member(db ,r['id']):>8}  {state__of(db ,r['id']):<9}"
          f"  {text__printer:<{width__printer}}  {r['documentation']}")

def print__one(db ,name ,count ,describe ,printer=None ,out=silent):
  """
  Print the variable name: what it is, the operations that appended to it,
  and its first count members, by printer, or by its first printer when
  printer is None. A printer it was not declared with is refused.
  """
  id = id__of(db ,name)
  list__declared = list__printer(db ,id)
  if printer is None: printer = list__declared[0]
  elif printer not in list__declared:
    raise VariableError(f"{name} is declared with the printers {', '.join(list__declared)}, not {printer!r}")
  if printer not in Printer.MAP__PRINTER:
    raise VariableError(f"{name} is declared with the printer {printer!r}, which there is not now; the printers are the"
                        f" functions of Archive.Printer: {', '.join(Printer.MAP__PRINTER)}")
  member__print = Printer.MAP__PRINTER[printer][0]
  r = db.row("SELECT * FROM Jizo__variable WHERE id = ?" ,(id,))
  out(f"variable       {name}")
  out(f"documentation  {r['documentation']}")
  out(f"printer        {', '.join(list__declared)}" + (f"; printed by {printer}" if len(list__declared) > 1 else ""))
  out(f"declared       {r['declared']}")
  for o in db.rows("SELECT o.* FROM Jizo__operation o JOIN Jizo__operation__output u ON u.operation = o.id"
                   " WHERE u.variable = ? ORDER BY o.id" ,(id,)):
    out(f"operation      {describe(db ,o['id'])}  {o['state']}  started {o['started']}"
          + (f"  finished {o['finished']}" if o["finished"] else ""))
    for p in db.rows("SELECT * FROM Jizo__problem WHERE operation = ? ORDER BY id" ,(o["id"],)):
      out(f"  problem      {Place.path__display(db.value('SELECT name FROM Jizo__storage WHERE id = ?' ,(p['storage'],)) ,p['path'])}"
            f"  {p['text']}")
  total = count_of__member(db ,id)
  out(f"members        {total}" + (f", the first {count} shown" if count is not None and total > count else ""))
  list__number = [r[0] for r in db.execute(f"SELECT DISTINCT member FROM ({SQL__VALUE}) ORDER BY member"
                                            + (f" LIMIT {int(count)}" if count is not None else "") ,(id,))]
  for index ,(function ,list__part) in enumerate(list__member__part(db ,id ,count)):
    member__print(db ,index ,list__part ,function ,key__of(db ,id ,list__number[index]) ,out=out)


# --------------------------------------------------------------------------------
# clecating

def clecate(db ,name):
  """
  Clecate the variable name and its value. Refused while an operation appends
  to it, and while an operation of another variable was given it, since that
  record would then name a variable that is gone. An operation that appended
  to other variables too is kept, for them, with what it appended to them.
  """
  id = id__of(db ,name)
  if operation__running(db ,id) is not None:
    raise VariableError(f"an operation is appending to {name}; carry it on, or let it finish, first")
  list__user = [r[0] for r in db.execute(
    "SELECT DISTINCT v.name FROM Jizo__operation__argument a JOIN Jizo__operation__output u ON u.operation = a.operation"
    " JOIN Jizo__variable v ON v.id = u.variable WHERE a.value = ? AND u.operation NOT IN"
    " (SELECT operation FROM Jizo__operation__output WHERE variable = ?)" ,(os.fsencode(name) ,id))]
  if list__user:
    raise VariableError(f"{name} was given to the operations of {', '.join(list__user)}; clecate those first")
  count__unrestored = db.value(
    "SELECT COUNT(*) FROM Jizo__clecate d JOIN Jizo__element e ON e.operation = d.operation AND e.node = d.node"
    " AND e.position = 0 WHERE e.variable = ? AND d.kind NOT IN ('temporary' ,'distribution') AND NOT EXISTS (SELECT 1 FROM Jizo__clecate__restored r"
    " WHERE r.operation__clecate = d.operation AND r.node = d.node)" ,(id,))
  if count__unrestored:
    raise VariableError(f"{name} records {count__unrestored} clecates not restored; clecating it would lose what"
                        " undoing them needs")
  db.begin()
  list__operation = [r[0] for r in db.execute("SELECT operation FROM Jizo__operation__output WHERE variable = ?" ,(id,))]
  db.execute("DELETE FROM Jizo__element WHERE variable = ?" ,(id,))
  db.execute("DELETE FROM Jizo__operation__output WHERE variable = ?" ,(id,))
  for o in list__operation:
    if db.value("SELECT 1 FROM Jizo__operation__output WHERE operation = ?" ,(o,)) is not None: continue
    for table in ("Jizo__element" ,"Jizo__operation__argument" ,"Jizo__operation__progress" ,"Jizo__problem"):
      db.execute(f"DELETE FROM {table} WHERE operation = ?" ,(o,))
    db.execute("DELETE FROM Jizo__operation WHERE id = ?" ,(o,))
  db.execute("DELETE FROM Jizo__variable__printer WHERE variable = ?" ,(id,))
  db.execute("DELETE FROM Jizo__member WHERE variable = ?" ,(id,))
  db.execute("DELETE FROM Jizo__variable WHERE id = ?" ,(id,))
  db.commit()
