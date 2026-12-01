# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Procedure - reducing a retired storage by what the corpus holds,
['Archive' ,'Procedure'].

  retired__reduce(corpus ,retired [,suffix] [,drop__distribution] [,scratchpad] [,preview])
                                         the whole of it: look, then, once the
                                         person has read what look found,
                                         clecate, then the reduction report
  look(corpus ,retired [,suffix])    the first step, alone
  clecate(corpus ,retired [,suffix] [,drop__distribution])
                                         the second step, alone
  text(step ,corpus ,retired [,suffix])
                                         the lines of 'look' or 'clecate',
                                         printed, to read or to run one by one

corpus and retired are the storages' names, such as 'Eagle' and
'Raisinette'. suffix is added to every variable's name the procedure
declares, such as '_Raisinette', so one session holds the variables of
each retired. drop__distribution lists the paths of the distributions look
listed that are not to be clecated. Each line is printed, then run, as if
typed at the prompt. An error, or an interrupt, stops the step at that line,
and says so. Each line is recorded in the session as it finishes, so calling
the step again as before passes over the finished lines, carries on an
operation left running, and goes on from there.
"""

import sys as _sys
import types as _types

import Shell
import Session
import Procedure as _Procedure
import Report as _Report
from Log import out__print as _out

_reported = Shell.reported__make(Session.LIST__ERROR)


class _ProcedureError(Exception):
  pass

_reported__procedure = Shell.reported__make(Session.LIST__ERROR + (_ProcedureError ,))


def _namespace(drop__distribution=()):
  """
  The names the lines use: the List and Clecate functions, declare, and the reductions, as the work
  under the tree's functions, so an error is raised and the step stops at it;
  the Archive tables; and drop__distribution.
  """
  namespace = {}
  for module in ("List" ,"Clecate"):
    namespace.update({name: getattr(value ,"__wrapped__" ,value) for name ,value in vars(_sys.modules[f"FI·Archive·{module}"]).items()
                      if not name.startswith("_") and callable(value)})
  declare = _sys.modules["FI·Archive·Variable"].declare
  namespace["declare"] = getattr(declare ,"__wrapped__" ,declare)
  namespace["Archive"] = _types.SimpleNamespace(**{name: _sys.modules[f"FI·Archive·{name}"]
                                                   for name in ("List" ,"Clecate" ,"Record" ,"Variable" ,"Printer" ,"Report")
                                                   if f"FI·Archive·{name}" in _sys.modules})
  namespace["drop__distribution"] = list(drop__distribution)
  # the reductions, which keep steps of their own
  reduce = _sys.modules.get("FI·Archive·Reduce")
  if reduce is not None:
    for name in _Procedure.REDUCTION:
      namespace[name] = getattr(getattr(reduce ,name) ,"__wrapped__" ,getattr(reduce ,name))
  return namespace

def _lines(step ,corpus ,retired ,suffix ,scratchpad=None):
  return _Procedure.text__of({"look": _Procedure.LIST__LINE_LOOK ,"clecate": _Procedure.LIST__LINE_CLECATE}[step]
                             ,corpus ,retired ,suffix ,scratchpad)

def _step(step ,corpus ,retired ,suffix ,scratchpad ,drop__distribution=()):
  "run the step, carrying it on from where it stopped; True when it is finished"
  return _Procedure.step__run(Session.db__required() ,retired ,suffix ,step
                              ,_lines(step ,corpus ,retired ,suffix ,scratchpad) ,_namespace(drop__distribution) ,out=_out)

def _state(step ,corpus ,retired ,suffix):
  return _Procedure.step__state(Session.db__required() ,retired ,suffix ,step ,len(_lines(step ,corpus ,retired ,suffix)))

@_reported
def look(corpus ,retired ,suffix="" ,scratchpad=None):
  """With the retired archive mounted read-only: find everything the procedure acts on, print what is for the administrator, and preview each clecate. Called again after an interruption, it carries on from where it stopped."""
  _step("look" ,corpus ,retired ,suffix ,scratchpad)

@_reported
def clecate(corpus ,retired ,suffix="" ,drop__distribution=() ,scratchpad=None):
  """With the retired archive mounted read-write, after look: make the clecates it previewed, leaving the distributions at or under the paths of drop__distribution, then the directories left empty. Called again after an interruption, it carries on from where it stopped."""
  _step("clecate" ,corpus ,retired ,suffix ,scratchpad ,drop__distribution)

@_reported
def text(step ,corpus ,retired ,suffix="" ,scratchpad=None):
  """Print the lines of the step 'look' or 'clecate', for the storages and suffix given."""
  if step not in ("look" ,"clecate"):
    raise ValueError("step is 'look' or 'clecate'")
  for line in _lines(step ,corpus ,retired ,suffix ,scratchpad):
    _out(line)

@_reported__procedure
def retired__reduce(corpus ,retired ,suffix="" ,drop__distribution=() ,scratchpad=None ,preview=False):
  """Reduce the retired archive by what the corpus holds. With preview=True, the retired archive mounted read-only: look, finding all of it and previewing each clecate, for the person to read. Then, the retired archive mounted read-write: clecate what look found, leaving the distributions under drop__distribution, and report the reduction. An archive is written again in scratchpad, a directory on another disk than the retired archive, by default /var/tmp/Jizo_scratchpad. look is run once: a later call uses its lists, so what is clecated is what was read. Interrupted, either step is carried on from where it stopped by calling it again as before."""
  db = Session.db__required()
  if retired == corpus:
    raise _ProcedureError(f"{retired} is the corpus, on which nothing is clecated")
  how = f"Archive.Procedure.retired__reduce({corpus!r} ,{retired!r}" + (f" ,suffix={suffix!r}" if suffix else "")
  state__look ,state__clecate = _state("look" ,corpus ,retired ,suffix) ,_state("clecate" ,corpus ,retired ,suffix)
  if state__clecate == "done":
    raise _ProcedureError(f"{retired} is reduced already, under the suffix {suffix!r}; Archive.Report.reduction({retired!r})"
                          " says by how much")
  if state__look != "done":
    if not preview and state__look == "part":
      raise _ProcedureError(f"the look step was interrupted; carry it on with {how} ,preview=True), and read what it finds")
    if not preview and not _Procedure.is__read_only(retired):
      raise _ProcedureError(f"nothing is looked at yet: run {how} ,preview=True) first, with {retired} mounted read-only, and"
                            " read what it finds")
    _out(f"retired__reduce  {retired}, by {corpus}: the look step")
    if not _step("look" ,corpus ,retired ,suffix ,scratchpad): return
  else:
    _out(f"retired__reduce  {retired}, by {corpus}: the look step was done before; its lists are used")
  if preview:
    _out(f"retired__reduce  previewed. Read what look found; then, with {retired} mounted read-write, run {how})"
         + ", with drop__distribution=[...] for each distribution not to be clecated")
    return
  if _Procedure.is__read_only(retired):
    raise _ProcedureError(f"{retired} is mounted read-only; to clecate, mount it read-write, then run {how}) again")
  _out(f"retired__reduce  {retired}, by {corpus}: the clecate step" + ("" if state__clecate == "none" else ", carried on"))
  if not _step("clecate" ,corpus ,retired ,suffix ,scratchpad ,drop__distribution): return
  _Report.reduction(db ,retired ,out=_out)
