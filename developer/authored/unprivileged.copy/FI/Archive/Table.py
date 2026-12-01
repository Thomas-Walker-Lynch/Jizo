# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Table - Jizo's tables of the session database, ['Archive' ,'Table'], named
with or without their Jizo__ prefix: Table.print('variable') prints
Jizo__variable. A
path shows as text, its bytes that are not UTF-8 as \\xNN; a sha256 in hex.
"""

import Shell
import Shell·Session
import Database
import Session

_reported = Shell.reported__make(Session.LIST__ERROR + (Shell·Session.SessionError ,))
_TABLE__COUNT = 50


@_reported
def print(table ,count=_TABLE__COUNT):
  """Print Jizo's table, such as 'variable' or 'Jizo__variable', its first count rows, all when count is None."""
  name = table if table.startswith("Jizo__") else "Jizo__" + table
  Shell·Session.table__print(Session.db__required().connection ,name ,count ,Database.cell__text)

@_reported
def list():
  """The names of Jizo's tables, without the Jizo__ prefix."""
  return [n[len("Jizo__"):] for n in Database.list__table(Session.db__required().connection) if n.startswith("Jizo__")]
