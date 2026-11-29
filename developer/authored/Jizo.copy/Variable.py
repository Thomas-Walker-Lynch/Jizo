# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Variable - the named variables of a session.

A variable is declared, with its documentation, before an operation is given
it; an operation refuses a variable that is not declared, so everything in
the session says what it is for. A variable holds a list, and each member of
the list is itself a list, of nodes: in a file metadata list made by ls,
each member is one file; in a same length list, each member is an
accumulator file followed by the source files of its length.

An operation appends members to a variable. A member belongs to the
operation that appended it, and is part of the variable's value once that
operation is complete; an operation still running, or interrupted, has
appended nothing anyone reads. An operation refuses an input variable that
an operation is appending to, so it never works from a value half made.

A variable's name follows the RT naming rules: words joined by '-',
components by '_', such as list_file-metadata_source.
"""

import re ,os
from datetime import datetime ,timezone

import Place
from Database import now

PATTERN__NAME = re.compile(r"[A-Za-z][A-Za-z0-9·_-]*")

# a variable's value: the elements appended by complete operations
SQL__VALUE = ("SELECT e.member ,e.position ,e.node FROM Jizo__element e JOIN Jizo__operation o ON o.id = e.operation"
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

def declare(db ,name ,documentation):
  """Declare the variable name, saying what it holds. Returns its id."""
  problem = name__problem(name)
  if problem: raise VariableError(problem)
  if not isinstance(documentation ,str) or not documentation.strip():
    raise VariableError(f"declare {name} with its documentation: what it holds, and what it is for")
  if db.value("SELECT id FROM Jizo__variable WHERE name = ?" ,(name,)) is not None:
    raise VariableError(f"a variable named {name} is declared already")
  db.begin()
  id = db.execute("INSERT INTO Jizo__variable(name ,documentation ,declared) VALUES(? ,? ,?)"
                  ,(name ,documentation.strip() ,now())).lastrowid
  db.commit()
  return id


# --------------------------------------------------------------------------------
# a variable's value

def operation__running(db ,id):
  """The id of the operation appending to the variable id, or None."""
  return db.value("SELECT id FROM Jizo__operation WHERE variable = ? AND state = 'running'" ,(id,))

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
  return db.value(f"SELECT COUNT(DISTINCT member) FROM ({SQL__VALUE})" ,(id,))

def list__node(db ,id):
  """Every node in the value of the variable id, once each."""
  return [r[0] for r in db.execute(f"SELECT DISTINCT node FROM ({SQL__VALUE})" ,(id,))]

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

def node__text(db ,node):
  """A node as ls -l shows a file: its length, its modification time, and its path."""
  r = db.row("SELECT s.name ,n.path ,m.length ,m.modified FROM Jizo__node n JOIN Jizo__storage s ON s.id = n.storage"
             " LEFT JOIN Jizo__file_metadata m ON m.node = n.id WHERE n.id = ?" ,(node,))
  path = Place.path__display(r["name"] ,r["path"])
  if r["length"] is None: return f"{'':>12}  {'':20}  {path}"
  modified = datetime.fromtimestamp(r["modified"] / 1e9 ,timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
  return f"{r['length']:>12}  {modified}  {path}"

def state__of(db ,id):
  states = {r[0] for r in db.execute("SELECT state FROM Jizo__operation WHERE variable = ?" ,(id,))}
  if "running" in states: return "running"
  return "complete" if states else "empty"

def print__all(db):
  """One line for each variable: its name, its members, its state, and its documentation."""
  rows = db.rows("SELECT id ,name ,documentation FROM Jizo__variable ORDER BY id")
  if not rows:
    print("no variable is declared; declare one with declare(<name> ,<documentation>)")
    return
  width = max(len(r["name"]) for r in rows)
  print(f"  {'name':<{width}}  {'members':>8}  {'state':<9}  documentation")
  for r in rows:
    print(f"  {r['name']:<{width}}  {count_of__member(db ,r['id']):>8}  {state__of(db ,r['id']):<9}  {r['documentation']}")

def print__one(db ,name ,count ,describe):
  """Print the variable name: what it is, the operations that appended to it, and its first count members."""
  id = id__of(db ,name)
  r = db.row("SELECT * FROM Jizo__variable WHERE id = ?" ,(id,))
  print(f"variable       {name}")
  print(f"documentation  {r['documentation']}")
  print(f"declared       {r['declared']}")
  for o in db.rows("SELECT * FROM Jizo__operation WHERE variable = ? ORDER BY id" ,(id,)):
    print(f"operation      {describe(db ,o['id'])}  {o['state']}  started {o['started']}"
          + (f"  finished {o['finished']}" if o["finished"] else ""))
    for p in db.rows("SELECT * FROM Jizo__problem WHERE operation = ? ORDER BY id" ,(o["id"],)):
      print(f"  problem      {Place.path__display(db.value('SELECT name FROM Jizo__storage WHERE id = ?' ,(p['storage'],)) ,p['path'])}"
            f"  {p['text']}")
  total = count_of__member(db ,id)
  print(f"members        {total}" + (f", the first {count} shown" if count is not None and total > count else ""))
  for index ,member in enumerate(list__member(db ,id ,count)):
    for position ,node in enumerate(member):
      print(f"  {('[' + str(index) + ']') if position == 0 else '':>8}  {node__text(db ,node)}")


# --------------------------------------------------------------------------------
# deleting

def delete(db ,name):
  """
  Delete the variable name and its value. Refused while an operation appends
  to it, and while an operation of another variable was given it, since that
  record would then name a variable that is gone.
  """
  id = id__of(db ,name)
  if operation__running(db ,id) is not None:
    raise VariableError(f"an operation is appending to {name}; carry it on, or let it finish, first")
  list__user = [r[0] for r in db.execute(
    "SELECT DISTINCT v.name FROM Jizo__operation__argument a JOIN Jizo__operation o ON o.id = a.operation"
    " JOIN Jizo__variable v ON v.id = o.variable WHERE a.value = ? AND o.variable != ?" ,(os.fsencode(name) ,id))]
  if list__user:
    raise VariableError(f"{name} was given to the operations of {', '.join(list__user)}; delete those first")
  db.begin()
  list__operation = [r[0] for r in db.execute("SELECT id FROM Jizo__operation WHERE variable = ?" ,(id,))]
  for o in list__operation:
    for table in ("Jizo__element" ,"Jizo__operation__argument" ,"Jizo__operation__progress" ,"Jizo__problem"):
      db.execute(f"DELETE FROM {table} WHERE operation = ?" ,(o,))
  db.execute("DELETE FROM Jizo__operation WHERE variable = ?" ,(id,))
  db.execute("DELETE FROM Jizo__variable WHERE id = ?" ,(id,))
  db.commit()
