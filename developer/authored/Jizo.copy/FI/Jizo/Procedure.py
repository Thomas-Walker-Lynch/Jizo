# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Procedure - clearing a source storage of what the accumulator holds, in two
steps, ['Jizo' ,'Procedure'].

  look(accumulator ,source [,suffix])    with the source mounted read-only:
                                         everything found, the lists for
                                         the administrator printed, and
                                         every deletion previewed
  delete(accumulator ,source [,suffix] [,drop__distribution])
                                         with the source mounted
                                         read-write: the deletions, then
                                         the directories left empty
  text(step ,accumulator ,source [,suffix])
                                         the lines of 'look' or 'delete',
                                         printed, to read or to run one by
                                         one

accumulator and source are the storages' names, such as 'Eagle' and
'Raisinette'. suffix is added to every variable's name the procedure
declares, such as '_Raisinette', so one session holds the variables of
each source. drop__distribution lists the paths of the distributions look
listed that are not to be deleted. Each line is printed, then run, as if
typed at the prompt: an error of one is said, and the next is run.
"""

import sys as _sys
import types as _types

import Shell
import Session
import Procedure as _Procedure

_reported = Shell.reported__make(Session.LIST__ERROR)


def _namespace(drop__distribution=()):
  "the names the lines use: the operations, Jizo's tables, and drop__distribution"
  operation = _sys.modules["FI·Jizo·Operation"]
  namespace = {name: value for name ,value in vars(operation).items() if not name.startswith("_") and callable(value)}
  namespace["Jizo"] = _types.SimpleNamespace(**{name: _sys.modules[f"FI·Jizo·{name}"] for name in ("Operation" ,"Variable" ,"Printer")
                                                if f"FI·Jizo·{name}" in _sys.modules})
  namespace["drop__distribution"] = list(drop__distribution)
  return namespace

def _run(list__line ,namespace):
  for line in list__line:
    print(f"procedure> {line}" ,flush=True)
    exec(line ,namespace)

@_reported
def look(accumulator ,source ,suffix=""):
  """With the source mounted read-only: find everything the procedure acts on, print what is for the administrator, and preview each deletion."""
  _run(_Procedure.text__of(_Procedure.LIST__LINE_LOOK ,accumulator ,source ,suffix) ,_namespace())

@_reported
def delete(accumulator ,source ,suffix="" ,drop__distribution=()):
  """With the source mounted read-write, after look: make the deletions it previewed, leaving the distributions at or under the paths of drop__distribution, then the directories left empty."""
  _run(_Procedure.text__of(_Procedure.LIST__LINE_DELETE ,accumulator ,source ,suffix) ,_namespace(drop__distribution))

@_reported
def text(step ,accumulator ,source ,suffix=""):
  """Print the lines of the step 'look' or 'delete', for the storages and suffix given."""
  list__line = {"look": _Procedure.LIST__LINE_LOOK ,"delete": _Procedure.LIST__LINE_DELETE}.get(step)
  if list__line is None:
    raise ValueError("step is 'look' or 'delete'")
  for line in _Procedure.text__of(list__line ,accumulator ,source ,suffix):
    print(line)
