# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Jizo - an archive management utility: the files of a source that are
already in the accumulator. ['Jizo'] in the shell's symbol table tree.

  Operation  declare, and the functions that append to variables: ls, make__list__same_length,
             ls_git_project, make__list__git_relation
  Variable   printing, carrying on and deleting variables
  Printer    the printers a variable is declared with
  Storage    mounting and unmounting test storages; the accumulator; the homes
  Table      printing Jizo's tables of the session database
  Report     the state of things, how they came to be, and how much smaller the sources are
  Procedure  the procedure for a source: look, then delete

Everything is kept in the session database, in variables given by name: an
operation is given variables by name, and paths, and appends to its output
variable; it returns nothing.
"""

import os as _os
import sys as _sys

# Jizo's work modules are in the directory above FI
_dirpa__work = _os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.realpath(__file__))))
if _dirpa__work not in _sys.path: _sys.path.append(_dirpa__work)

import Session as _Session


def init(connection):
  """Called by the shell when the session opens: check Jizo's tables, and sight the accumulator."""
  _Session.init(connection)
