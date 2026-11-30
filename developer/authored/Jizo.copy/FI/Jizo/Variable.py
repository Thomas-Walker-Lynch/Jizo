# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Variable - reading and keeping the variables, ['Jizo' ,'Variable'].

A variable holds a list, each member a list of nodes. Its value is what the
complete operations appended to it. Call these through the table, as
Variable.print(): print and list would hide Python's own if the table were
put in scope.
"""

import Shell
import Session
import Variable as _Variable
import Operation as _Operation

_reported = Shell.reported__make(Session.LIST__ERROR)


@_reported
def print(name=None ,count=20 ,printer=None):
  """With no name, one line for each variable; given a name, the variable in depth, with its first count members, all when count is None, by its first printer or the one of its printers named."""
  db = Session.db__required()
  if name is None: _Variable.print__all(db)
  else: _Variable.print__one(db ,name ,count ,_Operation.describe ,printer)

@_reported
def list():
  """The names of the declared variables."""
  return _Variable.list__name(Session.db__required())

@_reported
def running():
  """The names of the variables an interrupted operation was appending to."""
  return [name for _ ,_ ,name in _Operation.list__running(Session.db__required())]

@_reported
def resume(name):
  """Carry on the operation that was appending to the variable name when it was interrupted."""
  _Operation.resume(Session.db__required() ,name)

@_reported
def delete(name):
  """Delete the variable name, and its value."""
  _Variable.delete(Session.db__required() ,name)
