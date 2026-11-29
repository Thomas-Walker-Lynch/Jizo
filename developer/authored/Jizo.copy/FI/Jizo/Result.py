# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Result - the structured redundant file list, and working with results by
name, ['Jizo' ,'Result'].
"""

import Shell
import Redundant
import Result
import Session
import Walk

_reported = Shell.reported__make(Session.LIST__ERROR)


@_reported
def redundant(name ,source ,accumulator ,documentation):
  """Make the result name: the nodes of the result source whose content, by sha256, is in the result accumulator."""
  Redundant.redundant__make(Session.db__required() ,name ,source ,accumulator ,documentation)
  return name

@_reported
def resume(name):
  """Carry on the interrupted result name."""
  db = Session.db__required()
  id = Result.id__of(db ,name)
  r = db.row("SELECT kind ,state FROM Jizo__result WHERE id = ?" ,(id,))
  if r["state"] == "complete":
    print(f"result {name} is complete; nothing to resume")
  elif r["kind"] == "walk":
    Walk.walk__run(db ,id)
  elif r["kind"] == "redundant":
    Redundant.redundant__run(db ,id)
  return name

@_reported
def running():
  """The names of the results left running: interrupted, to be resumed."""
  return Result.list__running(Session.db__required())

@_reported
def show(name ,count=20):
  """Print the result name in depth: what made it, its first count nodes, and its problems."""
  Result.show(Session.db__required() ,name ,count)

@_reported
def paths(name):
  """The path of each node of the result name, as a list."""
  return Result.list__path(Session.db__required() ,name)

@_reported
def clean(name):
  """Delete the result name, and the nodes no other result holds."""
  Result.clean(Session.db__required() ,name)
