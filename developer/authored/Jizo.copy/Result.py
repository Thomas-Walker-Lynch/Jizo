# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Result - results in the session database, by name, and the functions that
report on them and clean them away.

A result is a set of nodes made by an FI function. The administrator gives
it a name, unique in the session, and a documentation string saying what it
is for; FI functions are given results by name. Its kind says which function
made it, and a table of its own, Jizo__result__<kind>, holds what the
function was given. A result is 'running' while its function works, and
stays so when the function is interrupted; resume carries it on. It is
'complete' when done.

A result's name is the only handle on it. Nothing kept at the prompt is
needed to find a result again: after an interruption, print the result
table, Jizo__result, and resume the result by its name.
"""

import Place
from Database import now


class ResultError(Exception):
  pass


def name__problem(name):
  """Why name cannot be a result's name, or None."""
  if not isinstance(name ,str) or not name:
    return f"{name!r} is not a result name: give a non-empty string, such as 'Eagle_homes'"
  if any(c.isspace() for c in name):
    return f"{name!r} is not a result name: a result name has no spaces"
  return None

def id__of(db ,name):
  """The id of the result named name."""
  problem = name__problem(name)
  if problem: raise ResultError(problem)
  id = db.value("SELECT id FROM Jizo__result WHERE name = ?" ,(name,))
  if id is None:
    raise ResultError(f"there is no result named {name!r}; the result table, Jizo__result, lists them")
  return id

def name__of(db ,id):
  return db.value("SELECT name FROM Jizo__result WHERE id = ?" ,(id,))

def make(db ,kind ,name ,documentation):
  """Begin a result of kind; the caller adds its row to Jizo__result__<kind> in the same transaction."""
  problem = name__problem(name)
  if problem: raise ResultError(problem)
  if db.value("SELECT id FROM Jizo__result WHERE name = ?" ,(name,)) is not None:
    raise ResultError(f"a result named {name!r} exists; give another name, or clean that result first")
  if not isinstance(documentation ,str) or not documentation.strip():
    raise ResultError("give a documentation string saying what this result is for")
  return db.execute("INSERT INTO Jizo__result(name ,kind ,documentation ,state ,made) VALUES(? ,? ,? ,'running' ,?)"
                    ,(name ,kind ,documentation.strip() ,now())).lastrowid

def complete(db ,id):
  db.execute("UPDATE Jizo__result SET state = 'complete' ,finished = ? WHERE id = ?" ,(now() ,id))

def problem__record(db ,id ,storage ,path ,text):
  db.execute("INSERT OR IGNORE INTO Jizo__problem(result ,storage ,path ,text ,seen) VALUES(? ,? ,? ,? ,?)"
             ,(id ,storage ,path ,text ,now()))


# --------------------------------------------------------------------------------
# describing results

def count_of__node(db ,id):
  return db.value("SELECT COUNT(*) FROM Jizo__result__node WHERE result = ?" ,(id,))

def count_of__problem(db ,id):
  return db.value("SELECT COUNT(*) FROM Jizo__problem WHERE result = ?" ,(id,))

def what(db ,id):
  """What the function that made the result was given, in a few words."""
  r = db.row("SELECT kind FROM Jizo__result WHERE id = ?" ,(id,))
  if r["kind"] == "walk":
    w = db.row("SELECT w.* ,s.name FROM Jizo__result__walk w JOIN Jizo__storage s ON s.id = w.storage WHERE w.result = ?" ,(id,))
    characterization = w["characterization"]
    if w["characterization__result"] is not None: characterization += f" {name__of(db ,w['characterization__result'])}"
    return f"{characterization} of {Place.path__display(w['name'] ,w['tree'])}"
  if r["kind"] == "redundant":
    d = db.row("SELECT * FROM Jizo__result__redundant WHERE result = ?" ,(id,))
    return f"source {name__of(db ,d['source'])} in accumulator {name__of(db ,d['accumulator'])}"
  return ""

def list__running(db):
  """The names of the results left running: interrupted, to be resumed."""
  return [r[0] for r in db.rows("SELECT name FROM Jizo__result WHERE state = 'running' ORDER BY id")]

def running__print(db):
  running = list__running(db)
  if running:
    print("running results were interrupted; carry them on with " + ", ".join(f"resume({name!r})" for name in running))

def show(db ,result ,count=20):
  """Print a result's record, its first count nodes, and its first count problems."""
  id = id__of(db ,result)
  r = db.row("SELECT * FROM Jizo__result WHERE id = ?" ,(id,))
  print(f"result         {r['name']}")
  print(f"documentation  {r['documentation']}")
  print(f"kind           {r['kind']}: {what(db ,id)}")
  print(f"state          {r['state']}")
  print(f"made           {r['made']}")
  if r["finished"]: print(f"finished       {r['finished']}")
  print(f"nodes          {count_of__node(db ,id)}")
  if r["kind"] == "redundant":
    print(f"empty files    {db.value('SELECT COUNT(*) FROM Jizo__redundant d JOIN Jizo__length l ON l.node = d.node WHERE d.result = ? AND l.value = 0' ,(id,))}")
    rows = db.rows("SELECT sn.name AS storage ,n.path ,sw.name AS witness_storage ,w.path AS witness_path ,l.value AS length"
                   " FROM Jizo__redundant d JOIN Jizo__node n ON n.id = d.node JOIN Jizo__storage sn ON sn.id = n.storage"
                   " JOIN Jizo__node w ON w.id = d.witness JOIN Jizo__storage sw ON sw.id = w.storage"
                   " LEFT JOIN Jizo__length l ON l.node = d.node"
                   " WHERE d.result = ? ORDER BY sn.name ,n.path LIMIT ?" ,(id ,count))
    for x in rows:
      print(f"  {x['length']:>14}  {Place.path__display(x['storage'] ,x['path'])}")
      print(f"  {'is in':>14}  {Place.path__display(x['witness_storage'] ,x['witness_path'])}")
  else:
    rows = db.rows("SELECT s.name ,n.path ,l.value AS length FROM Jizo__result__node rn JOIN Jizo__node n ON n.id = rn.node"
                   " JOIN Jizo__storage s ON s.id = n.storage LEFT JOIN Jizo__length l ON l.node = n.id"
                   " WHERE rn.result = ? ORDER BY s.name ,n.path LIMIT ?" ,(id ,count))
    for x in rows:
      length = "" if x["length"] is None else x["length"]
      print(f"  {length:>14}  {Place.path__display(x['name'] ,x['path'])}")
  problems = db.rows("SELECT p.* ,s.name FROM Jizo__problem p JOIN Jizo__storage s ON s.id = p.storage WHERE p.result = ? ORDER BY p.id LIMIT ?"
                     ,(id ,count))
  if problems:
    print(f"problems       {count_of__problem(db ,id)}")
    for p in problems:
      print(f"  {Place.path__display(p['name'] ,p['path'])}  ({p['text']})")

def list__path(db ,result):
  """The system path text of each node of a result, in order."""
  id = id__of(db ,result)
  return [Place.path__system(x["name"] ,x["path"]) for x in db.rows(
    "SELECT s.name ,n.path FROM Jizo__result__node rn JOIN Jizo__node n ON n.id = rn.node JOIN Jizo__storage s ON s.id = n.storage"
    " WHERE rn.result = ? ORDER BY s.name ,n.path" ,(id,))]


# --------------------------------------------------------------------------------
# cleaning results away

def list__dependent(db ,id):
  """The names of the results made from result id, which must be cleaned first."""
  return [name__of(db ,r[0]) for r in db.rows(
    "SELECT result FROM Jizo__result__walk WHERE characterization__result = ?"
    " UNION SELECT result FROM Jizo__result__redundant WHERE source = ? OR accumulator = ?"
    " ORDER BY 1" ,(id ,id ,id))]

def clean(db ,result):
  """
  Delete a result from the database: its record, its nodes' membership in it,
  its progress and its problems. Then delete each node no result holds any
  longer, with its metadata. A result other results were made from is kept,
  and they are named, to be cleaned first.
  """
  id = id__of(db ,result)
  dependent = list__dependent(db ,id)
  if dependent:
    raise ResultError(f"results {', '.join(dependent)} were made from result {result}; clean them first")
  count = count_of__node(db ,id)
  db.begin()
  try:
    for table in ("redundant" ,"result__node" ,"walk__progress" ,"problem"):
      db.execute(f"DELETE FROM Jizo__{table} WHERE result = ?" ,(id,))
    for table in ("result__walk" ,"result__redundant"):
      db.execute(f"DELETE FROM Jizo__{table} WHERE result = ?" ,(id,))
    db.execute("DELETE FROM Jizo__result WHERE id = ?" ,(id,))
    orphan = ("SELECT id FROM Jizo__node WHERE id NOT IN (SELECT node FROM Jizo__result__node)"
              " AND id NOT IN (SELECT witness FROM Jizo__redundant)")
    for table in db.table__metadata_type.values():
      db.execute(f"DELETE FROM Jizo__{table} WHERE node IN ({orphan})")
    count_of__orphan = db.execute(f"DELETE FROM Jizo__node WHERE id IN ({orphan})").rowcount
    db.commit()
  except BaseException:
    db.rollback()
    raise
  print(f"clean result {result}")
  print(f"  {'deleted':<16}result {result}, which held {count} nodes")
  print(f"  {'deleted':<16}{count_of__orphan} nodes no result holds, with their metadata")
