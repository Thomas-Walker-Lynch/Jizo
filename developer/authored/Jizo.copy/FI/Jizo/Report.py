# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Report - what the session says, ['Jizo' ,'Report']: the state of things,
how they came to be, and how much smaller the sources are. Each reads the
session database, and changes nothing.
"""

import Shell
import Session
import Report as _Report

_reported = Shell.reported__make(Session.LIST__ERROR)


@_reported
def state():
  """The state of things now: the session, the storages, the variables, the operations, those left running with how to carry them on, the problems, the deletions standing and restored, and what is left in the scratch directory."""
  _Report.state(Session.db__required())

@_reported
def history(name=None ,count=None ,declared=False):
  """How things came to be. With no name, the session's events in order: storages first seen, each operation, with what it appended, the problems it met, and what it deleted or restored, and with declared=True each variable declared; the last count of them, or all. Given a variable's name, the operations that made it, and in turn those that made their inputs."""
  _Report.history(Session.db__required() ,name ,count ,declared)

@_reported
def reduction(source=None):
  """For each source storage, or the one named, the bytes the standing deletions freed, by the record each is in, and the storage's use before and now."""
  _Report.reduction(Session.db__required() ,source)
