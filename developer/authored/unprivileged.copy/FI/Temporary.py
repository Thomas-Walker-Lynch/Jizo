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
  project_state([suffix] [,show])
                    each project on the retired archive, git, hg and
                    makefile, counted by where it stands: clecated, or
                    left and why; show lists those of a state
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
import Place as _Place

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


# the states a project on the retired archive can be in, in the order they are printed
LIST__STATE = [
  "clecated: subsumed, every commit and file on the corpus"
  ,"clecated: held, its commits on the corpus, its differing files there too"
  ,"clecated: other"
  ,"left: subsumed, but not clecated"
  ,"left: held, differing files not on the corpus"
  ,"left: held, a project nested in it not clecated"
  ,"left: held, other"
  ,"left: furthered, commits the corpus lacks"
  ,"left: related, diverged from the corpus"
  ,"left: unrepresented, not on the corpus but in its trash or caches, or not at all"
  ,"left: unsorted, refused when sorted"
  ,"left: hg repository, not sorted by Jizo"
  ,"left: makefile group, not sorted by Jizo"
]

def _set__node(db ,name):
  "the nodes at position 0 of the variable's members, an empty set when it is not declared"
  id = db.value("SELECT id FROM Jizo__variable WHERE name = ?" ,(name,))
  if id is None: return set()
  return {r["node"] for r in db.rows("SELECT DISTINCT e.node FROM Jizo__element e JOIN Jizo__operation o ON o.id = e.operation"
                                     " WHERE e.variable = ? AND e.position = 0 AND o.state = 'complete'" ,(id,))}

def _project__state(db ,suffix):
  """
  [(state ,path for a person ,reason or '')] for each project on the retired
  archive: each git project of list_git-project_retired<suffix>, and each hg
  repository and makefile group, by the lists the look and the reductions made,
  the clecates standing, and the last problem recorded at its path.
  """
  def node__set(name): return _set__node(db ,name + suffix)
  set__clecated = {r["node"] for r in db.rows(
    "SELECT c.node FROM Jizo__clecate c WHERE c.kind IN ('git' ,'git-bare') AND NOT EXISTS (SELECT 1 FROM"
    " Jizo__clecate__restored r WHERE r.operation__clecate = c.operation AND r.node = c.node)")}
  set__subsumed = node__set("list_git-project_subsumed")
  set__furthered = node__set("list_git-project_furthered")
  set__related = node__set("list_git-project_related")
  set__unrepresented = node__set("list_git-project_unrepresented")
  set__held = node__set("list_git-project_held")
  list__node = [(n ,"git") for n in sorted(node__set("list_git-project_retired"))]
  list__node += [(n ,"hg") for n in sorted(node__set("list_hg_retired"))]
  list__node += [(n ,"makefile") for n in sorted(node__set("list_makefile_retired"))]
  found = []
  for node ,kind in list__node:
    r = db.row("SELECT s.name ,n.storage ,n.path FROM Jizo__node n JOIN Jizo__storage s ON s.id = n.storage WHERE n.id = ?" ,(node,))
    problem = db.row("SELECT text FROM Jizo__problem WHERE storage = ? AND path = ? ORDER BY id DESC LIMIT 1" ,(r["storage"] ,r["path"]))
    reason = problem["text"] if problem else ""
    if kind == "hg": state = LIST__STATE[11]
    elif kind == "makefile": state = LIST__STATE[12]
    elif node in set__clecated:
      state = LIST__STATE[0] if node in set__subsumed else LIST__STATE[1] if node in set__held else LIST__STATE[2]
      reason = ""
    elif node in set__held:
      state = (LIST__STATE[4] if "differing file" in reason and "not on the corpus" in reason
               else LIST__STATE[5] if "nested in it" in reason else LIST__STATE[6])
    elif node in set__unrepresented: state = LIST__STATE[9]
    elif node in set__subsumed: state = LIST__STATE[3]
    elif node in set__furthered: state = LIST__STATE[7]
    elif node in set__related: state = LIST__STATE[8]
    else: state = LIST__STATE[10]
    found.append((state ,_Place.path__display(r["name"] ,bytes(r["path"])) ,reason))
  return found

@_reported
def project_state(suffix="_Raisinette" ,show=None):
  """Count each project on the retired archive, git, hg and makefile, by where it stands: clecated, and how, or left, and why, by the lists the look made with suffix; show, a state's text or a part of it, such as 'left' or 'held', lists those projects with the reason recorded for each."""
  found = _project__state(_Session.db__required() ,suffix)
  count = {}
  for state ,_ ,_ in found: count[state] = count.get(state ,0) + 1
  for state in LIST__STATE:
    if state in count: _out(f"  {count[state]:6}  {state}")
  _out(f"  {len(found):6}  projects in all")
  if show is not None:
    for state ,path ,reason in found:
      if show in state:
        _out(f"  {state.split(',')[0]:<26} {path}" + (f"  ({reason})" if reason else ""))
