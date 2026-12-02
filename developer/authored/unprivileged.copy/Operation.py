# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Operation - the record of each operation called, and appending its members.

An operation is a function the person calls with variables, by name, and
paths, and that appends members to its output variables, one or more, the
last of its arguments. Each call is recorded in Jizo__operation, with its
arguments in order in Jizo__operation__argument and its outputs in
Jizo__operation__output, before any work is done. The members it appends
are tagged with it, and are part of a variable's value once it is complete.
So an interrupted operation has appended nothing anyone reads, and
everything needed to carry it on is in the session: resume finds the
operation running on a variable, and runs it again from its record.

An operation's work is in a module of its own, Operation·<name>.py, which
gives make, to record and run a call, and run, to carry one on.

  ls                       Operation·ls          list a tree: each file, with its metadata
  ls_<descriptor>_special  Operation·Special     the files a storage's format keeps that are not archive data
  make__list__same_length  Operation·SameLength  each corpus file, with the retired files of its length
  make__class__length      Operation·Class       equivalence classes of corpus and retired files, by length
  make__class__sha256      Operation·Class       the same, split by the content's SHA-256 digest
  make__class__exclude     Operation·Class       the same, with the nodes of other lists, such as git projects, taken out
  ls_group                 Operation·Group       the groups under a tree, by type: git, hg, makefile
  make__list__group        Operation·Group       one type's groups, as a list
  ls_git_project           Operation·Git         the git projects under a tree
  make__list__git_relation Operation·Git         the retired projects subsumed by, related to, or new to the corpus's
  make__list__git_represented Operation·Git        sort subsumed projects: held by a project outside the trash and caches, or not
  git_project__clecate      Operation·Git         clecate the projects of a subsumed list
  file__clecate             Operation·Clecate      clecate the retired files of digest classes, the corpus holding their content
  directory__clecate_empty  Operation·Clecate      remove the directories the clecates left empty
  restore                 Operation·Restore     undo clecates, from their records and the corpus
  make__class__prefix      Operation·Prefix      retired files whose content starts a corpus file of their name: older versions
  ls_temporary             Operation·Temporary   the caches, lock files and object files under a tree
  temporary__clecate        Operation·Temporary   clecate them, for good
  ls_archive               Operation·Archive     look into zip and tar files: their members, as files
  archive__thin            Operation·Archive     clecate archives the corpus holds all of; write again without what it holds
  make__class__archive_expansion Operation·Expansion  an archive and its expansion on the retired archive: which is redundant
  ls_distribution          Operation·Distribution  releases, release archives and public clones under a tree
  make__list__drop         Operation·Distribution  a list without the members at or under given paths: confirming a list
  distribution__clecate     Operation·Distribution  clecate the distributions confirmed, for good
"""

import os

import Variable
from Database import now
from Log import silent


class OperationError(Exception):
  pass


def start(db ,function ,output ,list__argument):
  """
  Record a call of function appending to output, a variable's id or a list
  of them, given list__argument, each a variable's name or a path. Returns
  its id. The caller commits.
  """
  list__output = [output] if isinstance(output ,int) else list(output)
  if len(set(list__output)) != len(list__output):
    raise OperationError(f"{function} is given the same output variable twice")
  for id__variable in list__output:
    running = Variable.operation__running(db ,id__variable)
    if running is not None:
      name = Variable.name__of(db ,id__variable)
      raise OperationError(f"an operation is appending to {name} already; carry it on first, with Variable.resume({name!r})")
  id = db.execute("INSERT INTO Jizo__operation(function ,state ,started) VALUES(? ,'running' ,?)"
                  ,(function ,now())).lastrowid
  db.executemany("INSERT INTO Jizo__operation__output(operation ,position ,variable) VALUES(? ,? ,?)"
                 ,[(id ,position ,v) for position ,v in enumerate(list__output)])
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

def member__append_part(db ,id__variable ,member ,list__part ,id):
  "append a member in parts: list__part is a list of lists of nodes, part 0 first"
  row ,position = [] ,0
  for part ,list__node in enumerate(list__part):
    for node in list__node:
      row.append((id__variable ,member ,position ,part ,node ,id))
      position += 1
  db.executemany("INSERT INTO Jizo__element(variable ,member ,position ,part ,node ,operation) VALUES(? ,? ,? ,? ,? ,?)" ,row)

def problem__record(db ,id ,storage ,path ,text):
  db.execute("INSERT OR IGNORE INTO Jizo__problem(operation ,storage ,path ,text ,seen) VALUES(? ,? ,? ,? ,?)"
             ,(id ,storage ,path ,text ,now()))


# --------------------------------------------------------------------------------
# carrying an interrupted operation on

def module__of(function):
  import importlib
  name = {"ls": "Operation·ls" ,"make__list__same_length": "Operation·SameLength"
          ,"ls_git_project": "Operation·Git" ,"make__list__git_relation": "Operation·Git"
          ,"git_project__clecate": "Operation·Git" ,"make__list__git_represented": "Operation·Git"
          ,"ls_git_difference": "Operation·GitHeld" ,"git_project__clecate_held": "Operation·GitHeld"
          ,"make__class__length": "Operation·Class" ,"make__class__sha256": "Operation·Class"
          ,"make__class__exclude": "Operation·Class"
          ,"ls_group": "Operation·Group" ,"make__list__group": "Operation·Group"
          ,"file__clecate": "Operation·Clecate" ,"directory__clecate_empty": "Operation·Clecate"
          ,"restore": "Operation·Restore" ,"make__class__prefix": "Operation·Prefix"
          ,"ls_temporary": "Operation·Temporary" ,"temporary__clecate": "Operation·Temporary"
          ,"ls_archive": "Operation·Archive" ,"archive__thin": "Operation·Archive"
          ,"make__class__archive_expansion": "Operation·Expansion" ,"ls_distribution": "Operation·Distribution"
          ,"make__list__drop": "Operation·Distribution" ,"distribution__clecate": "Operation·Distribution"}.get(function)
  if name is None and function.startswith("ls_") and function.endswith("_special"): name = "Operation·Special"
  if name is None: raise OperationError(f"no operation is named {function}")
  return importlib.import_module(name)

def list__running(db):
  """(operation id ,function ,variable name) for each output variable of each operation left running."""
  return [(r["id"] ,r["function"] ,r["name"]) for r in db.execute(
    "SELECT o.id ,o.function ,v.name FROM Jizo__operation o JOIN Jizo__operation__output u ON u.operation = o.id"
    " JOIN Jizo__variable v ON v.id = u.variable WHERE o.state = 'running' ORDER BY o.id ,u.position")]

def resume(db ,name__variable ,out=silent):
  """Carry on the operation left running on the variable name__variable, its log going to out."""
  id__variable = Variable.id__of(db ,name__variable)
  id = Variable.operation__running(db ,id__variable)
  if id is None:
    out(f"no operation is running on {name__variable}; nothing to carry on")
    return
  function = db.value("SELECT function FROM Jizo__operation WHERE id = ?" ,(id,))
  module__of(function).run(db ,id ,out=out)
