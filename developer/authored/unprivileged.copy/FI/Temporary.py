# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Temporary - functions made for one job in one session, ['Temporary'], to be
thrown away once the job is done. They are loaded with the Archive module:

  Jizo <session> FI Archive FI Temporary

A function here reads the session as the Archive module does; one that
proves useful past its job moves to a namespace of its own.

  problem_count()   the session's problems counted by kind
  procedure_line([step] [,retired])
                    the procedure's record of each line run: where it
                    stands, when it started and finished, and the last
                    operation before it
"""

import os as _os
import sys as _sys

# Jizo's work modules are in the directory above FI, and those it shares with
# the privileged commands in the privileged directory beside that
_dirpa__work = _os.path.dirname(_os.path.dirname(_os.path.realpath(__file__)))
for _dirpa in (_dirpa__work ,_os.path.join(_os.path.dirname(_dirpa__work) ,"privileged")):
  if _dirpa not in _sys.path: _sys.path.append(_dirpa)

import Shell as _Shell
import Session as _Session
from Log import out__print as _out

_reported = _Shell.reported__make(_Session.LIST__ERROR)


def _kind__of(text):
  "the kind of a problem, by its text"
  if text == "it has no commits": return "no commits"
  marker = "its commits are held, but its working tree has "
  if marker in text:
    rest = text.split(marker ,1)[1]
    return "held, working tree: " + " ".join(k for k in ("changed" ,"untracked" ,"ignored") if f"{k} file" in rest)
  if "each commits the other lacks" in text: return "diverged"
  if "nested in it" in text: return "holds a project not subsumed"
  return "other: " + text[:70]

def _problem__count(db):
  "[(kind ,count)] of the session's problems, most first"
  count = {}
  for r in db.rows("SELECT text FROM Jizo__problem"):
    kind = _kind__of(r["text"])
    count[kind] = count.get(kind ,0) + 1
  return sorted(count.items() ,key=lambda kc: (-kc[1] ,kc[0]))

@_reported
def problem_count():
  """Print the session's problems counted by kind: the git projects' relation reasons, and the rest by the start of their text."""
  found = _problem__count(_Session.db__required())
  width = max([len("kind")] + [len(k) for k ,_ in found])
  _out(f"  {'kind'.ljust(width)}  count")
  for kind ,count in found:
    _out(f"  {kind.ljust(width)}  {count:5}")
  _out(f"  {'total'.ljust(width)}  {sum(c for _ ,c in found):5}")

def _procedure__line(db ,step=None ,retired=None):
  "the procedure's records of the lines it ran, those of step and retired when given, in the order they were started"
  sql = ("SELECT retired ,suffix ,step ,position ,text ,operation__before ,started ,finished FROM Jizo__procedure__line"
         " WHERE (? IS NULL OR step = ?) AND (? IS NULL OR retired = ?) ORDER BY retired ,suffix ,step ,started")
  return db.rows(sql ,(step ,step ,retired ,retired))

@_reported
def procedure_line(step=None ,retired=None):
  """Print the procedure's record of each line it ran, of the step and the retired archive when given: the step, the line's place when it last ran, when it started, when it finished or 'unfinished', the last operation's id before it, and its text."""
  for r in _procedure__line(_Session.db__required() ,step ,retired):
    _out(f"  {r['retired']}{r['suffix']}  {r['step']:<34}  {r['position'] + 1:>3}  {r['started']}  {r['finished'] or 'unfinished':<20}"
         f"  {r['operation__before']:>5}  {r['text'][:110]}")
