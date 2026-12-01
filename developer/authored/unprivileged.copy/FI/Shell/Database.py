# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Database - the session database, ['Shell' ,'Database']. A program's tables
are named <program>__<table>; a table is named by that name or by the list
of its components, ['Archive' ,'result'].
"""

import Shell
import Shell·Session as SS

_reported = Shell.reported
_TABLE__COUNT = SS.TABLE__COUNT


def _table__name(table):
  if isinstance(table ,str): return table
  return "__".join(table)

@_reported
def list():
  """The names of the tables of the session database."""
  return SS.list__table(Shell.session.connection)

@_reported
def print(table ,count=_TABLE__COUNT):
  """Print a table of the session database, its first count rows, all when count is None."""
  SS.table__print(Shell.session.connection ,_table__name(table) ,count)
