# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Operation - the record of each operation called, and appending its members.

An operation is a function the person calls with variables, by name, and
paths, and that appends members to its output variable, the last argument.
Each call is recorded in Jizo__operation, with its arguments in order in
Jizo__operation__argument, before any work is done. The members it appends
are tagged with it, and are part of the variable's value once it is
complete. So an interrupted operation has appended nothing anyone reads, and
everything needed to carry it on is in the session: resume finds the
operation running on a variable, and runs it again from its record.

An operation's work is in a module of its own, Operation·<name>.py, which
gives make, to record and run a call, and run, to carry one on.

  ls                       Operation·ls          list a tree: each file, with its metadata
  ls_<descriptor>_special  Operation·Special     the files a storage's format keeps that are not archive data
  make__list__same_length  Operation·SameLength  each accumulator file, with the source files of its length
"""

import os

import Variable
from Database import now


class OperationError(Exception):
  pass


def start(db ,function ,id__variable ,list__argument):
  """
  Record a call of function appending to the variable id__variable, given
  list__argument, each a variable's name or a path. Returns its id. The
  caller commits.
  """
  running = Variable.operation__running(db ,id__variable)
  if running is not None:
    name = Variable.name__of(db ,id__variable)
    raise OperationError(f"an operation is appending to {name} already; carry it on first, with Variable.resume({name!r})")
  id = db.execute("INSERT INTO Jizo__operation(function ,variable ,state ,started) VALUES(? ,? ,'running' ,?)"
                  ,(function ,id__variable ,now())).lastrowid
  for position ,value in enumerate(list__argument):
    db.execute("INSERT INTO Jizo__operation__argument(operation ,position ,value) VALUES(? ,? ,?)"
               ,(id ,position ,value if isinstance(value ,bytes) else os.fsencode(value)))
  return id

def complete(db ,id):
  db.execute("UPDATE Jizo__operation SET state = 'complete' ,finished = ? WHERE id = ?" ,(now() ,id))
  db.execute("DELETE FROM Jizo__operation__progress WHERE operation = ?" ,(id,))

def list__argument(db ,id):
  """The arguments of the operation id, as text: bytes that are not UTF-8 are kept as surrogate escapes."""
  return [os.fsdecode(r[0]) for r in db.execute(
    "SELECT value FROM Jizo__operation__argument WHERE operation = ? ORDER BY position" ,(id,))]

def describe(db ,id):
  """The call, as the person would write it."""
  function = db.value("SELECT function FROM Jizo__operation WHERE id = ?" ,(id,))
  text = " ,".join(f'"{a}"' for a in list__argument(db ,id))
  return f"{function}({text})".encode("utf-8" ,"surrogateescape").decode("utf-8" ,"backslashreplace")

def member__next(db ,id__variable):
  """The member number the next member appended to the variable takes."""
  last = db.value("SELECT MAX(member) FROM Jizo__element WHERE variable = ?" ,(id__variable,))
  return 0 if last is None else last + 1

def member__append(db ,id__variable ,member ,list__node ,id):
  db.executemany("INSERT INTO Jizo__element(variable ,member ,position ,node ,operation) VALUES(? ,? ,? ,? ,?)"
                 ,[(id__variable ,member ,position ,node ,id) for position ,node in enumerate(list__node)])

def problem__record(db ,id ,storage ,path ,text):
  db.execute("INSERT OR IGNORE INTO Jizo__problem(operation ,storage ,path ,text ,seen) VALUES(? ,? ,? ,? ,?)"
             ,(id ,storage ,path ,text ,now()))


# --------------------------------------------------------------------------------
# carrying an interrupted operation on

def module__of(function):
  import importlib
  name = {"ls": "Operation·ls" ,"make__list__same_length": "Operation·SameLength"}.get(function)
  if name is None and function.startswith("ls_") and function.endswith("_special"): name = "Operation·Special"
  if name is None: raise OperationError(f"no operation is named {function}")
  return importlib.import_module(name)

def list__running(db):
  """(operation id ,function ,variable name) for each operation left running."""
  return [(r["id"] ,r["function"] ,r["name"]) for r in db.execute(
    "SELECT o.id ,o.function ,v.name FROM Jizo__operation o JOIN Jizo__variable v ON v.id = o.variable"
    " WHERE o.state = 'running' ORDER BY o.id")]

def resume(db ,name__variable):
  """Carry on the operation left running on the variable name__variable."""
  id__variable = Variable.id__of(db ,name__variable)
  id = Variable.operation__running(db ,id__variable)
  if id is None:
    print(f"no operation is running on {name__variable}; nothing to carry on")
    return
  function = db.value("SELECT function FROM Jizo__operation WHERE id = ?" ,(id,))
  module__of(function).run(db ,id)
