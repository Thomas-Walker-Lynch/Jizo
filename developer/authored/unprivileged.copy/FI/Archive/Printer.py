# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Printer - the printers, ['Archive' ,'Printer']: each prints a variable its own
way. A variable is declared with the names of the printers that can show
it, and is printed only by those; Variable.print uses the first.
SymbolTable.print_tree(['Archive' ,'Printer']) lists them.
"""

import Shell
import Session
from Log import out__print as _out
import Variable as _Variable
import Operation as _Operation

_reported = Shell.reported__make(Session.LIST__ERROR)


def _print(name ,count ,printer):
  _Variable.print__one(Session.db__required() ,name ,count ,_Operation.describe ,printer ,out=_out)

@_reported
def ls_l(name ,count=20):
  """Print the variable name as ls -l shows files: each node's length, modification time and path; the rest of a member indented."""
  _print(name ,count ,"ls_l")

@_reported
def path(name ,count=20):
  """Print the variable name as paths, with a / after a directory."""
  _print(name ,count ,"path")

@_reported
def equivalence_class(name ,count=20):
  """Print the variable name as equivalence classes: each class's key, its length or digest, then the corpus's nodes and the retired archive's."""
  _print(name ,count ,"equivalence_class")
