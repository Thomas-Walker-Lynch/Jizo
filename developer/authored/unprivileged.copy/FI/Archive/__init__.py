# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Archive - the archive tools, ['Archive'] in the shell's symbol table tree:
finding what of a retired storage the corpus already holds, and
reducing the retired archive by it. Jizo is the program behind them; its tables in
the session database are named Jizo__<name>.

  List       the functions that make lists: finding, sorting and classifying
             what the corpus and a retired archive hold
  Clecate    the functions that clecate on a retired archive, each recording
             what it clecates
  Record     the records of what was clecated: found by path, and undone one
             by one, or a variable's all at once
  Variable   declaring, printing, carrying on and clecating variables
  Printer    the printers a variable is declared with
  Storage    mounting and unmounting test storages; the corpus; the homes
  Table      printing Jizo's tables of the session database
  Report     the state of things, how they came to be, and how much smaller
             the retired archives are
  Procedure  reducing a retired archive: retired__reduce, and its steps, look
             and clecate
  Reduce     the reductions, each of one kind, that retired__reduce is made
             of: clecate_represented_project, clecate_held_project

Everything is kept in the session database, in variables given by name: an
operation is given variables by name, and paths, and appends to its output
variable; it returns nothing.
"""

import os as _os
import sys as _sys

# Jizo's work modules are in the directory above FI, and those it shares with
# the privileged commands in the privileged directory beside that
_dirpa__work = _os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.realpath(__file__))))
for _dirpa in (_dirpa__work ,_os.path.join(_os.path.dirname(_dirpa__work) ,"privileged")):
  if _dirpa not in _sys.path: _sys.path.append(_dirpa)

import Session as _Session


def init(connection):
  """Called by the shell when the session opens: check Jizo's tables, and sight the corpus."""
  _Session.init(connection)
