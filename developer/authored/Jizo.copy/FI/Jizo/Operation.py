# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Operation - the functions that change the variables, ['Jizo' ,'Operation'].

Each is given variables by name, and paths, and appends to its output
variable, the last argument; it returns nothing. A variable is declared
before an operation is given it. An operation that is interrupted has
appended nothing anyone reads; Variable.resume(<name>) carries it on.
"""

import Shell
import Session
import Variable as _Variable
import importlib as _importlib

_reported = Shell.reported__make(Session.LIST__ERROR)
_ls = _importlib.import_module("Operation·ls")
_same_length = _importlib.import_module("Operation·SameLength")
_special = _importlib.import_module("Operation·Special")


@_reported
def declare(name ,documentation):
  """Declare the variable name, saying what it holds and what it is for."""
  _Variable.declare(Session.db__required() ,name ,documentation)

@_reported
def ls(tree ,name ,exclude=None):
  """Append to the variable name a member for each regular file under tree, such as '/mnt/Jizo/Raisinette', with its metadata; leaving out the nodes of the variable exclude."""
  _ls.make(Session.db__required() ,tree ,name ,exclude)

@_reported
def ls_Jizo_special(root ,name):
  """Append to the variable name Jizo's own data on the storage at root, to give ls as exclude."""
  _special.make(Session.db__required() ,"ls_Jizo_special" ,root ,name)

@_reported
def ls_AccountTree_special(root ,name):
  """Append to the variable name what Account-Tree keeps in home/Account-Tree, other than the homes, on the storage at root, to give ls as exclude."""
  _special.make(Session.db__required() ,"ls_AccountTree_special" ,root ,name)

@_reported
def make__list__same_length(field ,accumulator ,source ,name):
  """Append to the variable name, for each file of accumulator with a source file of the same field, 'length', a member: that file, then the source files."""
  _same_length.make(Session.db__required() ,field ,accumulator ,source ,name)
