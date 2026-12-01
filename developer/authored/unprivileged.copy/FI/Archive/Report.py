# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Report - what the session says, ['Archive' ,'Report']: the state of things,
how they came to be, and how much smaller the retired archives are. Each reads the
session database, and changes nothing.
"""

import Shell
import Session
from Log import out__print as _out
import Report as _Report

_reported = Shell.reported__make(Session.LIST__ERROR)


@_reported
def state():
  """The state of things now: the session, the storages, the variables, the operations, those left running with how to carry them on, the problems, the clecates standing and restored, and the scratchpad, with what an interrupted archive write left in it."""
  _Report.state(Session.db__required() ,out=_out)

@_reported
def history(name=None ,count=None ,declared=False):
  """How things came to be. With no name, the session's events in order: storages first seen, each operation, with what it appended, the problems it met, and what it clecated or restored, and with declared=True each variable declared; the last count of them, or all. Given a variable's name, the operations that made it, and in turn those that made their inputs."""
  _Report.history(Session.db__required() ,name ,count ,declared ,out=_out)

@_reported
def reduction(retired=None):
  """For each retired storage, or the one named, the bytes the standing clecates freed, by the record each is in, and the storage's use before and now."""
  _Report.reduction(Session.db__required() ,retired ,out=_out)
