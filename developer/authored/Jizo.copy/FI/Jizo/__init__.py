# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Jizo - an archive management utility: the files of a source that are
already in the accumulator. ['Jizo'] in the shell's symbol table tree.

  Storage   mounting and unmounting storages; the accumulator; the homes
  Walk      walking a tree, and the characterizing functions
  Result    the redundant file list, and working with results by name
  Table     printing Jizo's tables of the session database

Results are given by name: walk, redundant and the rest take the name of
the result they make or work on, and keep everything in the session
database, so an interrupted result is carried on with resume(<name>).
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
