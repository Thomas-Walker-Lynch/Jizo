# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Reduce - the reductions of a retired storage, each of one kind,
['Archive' ,'Reduce'].

  clecate_represented_project(corpus ,retired [,suffix] [,preview])
      clecate the retired archive's git projects the corpus holds all of, each
      held by a corpus project that is still there and lies outside
      the trash and the caches; list the rest, for the administrator
  clecate_held_project(corpus ,retired [,suffix] [,preview])
      clecate the retired archive's furthered and related git projects whose commits a
      corpus project holds, their working tree differing, when the corpus
      holds each differing file by its content

A reduction is run as retired__reduce is: first with preview=True, the retired archive
mounted read-only, to find and preview, for the person to read; then
without, the retired archive mounted read-write, to clecate. It has steps of its own,
look and clecate, recorded in the session line by line as <name>:look and
<name>:clecate, so an interrupted call is carried on by calling it again as
before, and a finished one says so and does nothing more.

A reduction reads variables the look of retired__reduce makes, given the same
suffix: it can be run once the look has made them, before the look is done.
The look and clecate steps of retired__reduce call each reduction in its turn,
so one run alone first is found done there. What is learned reducing a drive
by hand becomes a reduction here, and a line of retired__reduce.
"""

import sys as _sys

import Shell
import Session
import Procedure as _Procedure
from Log import out__print as _out


class _ReduceError(Exception):
  pass

_reported = Shell.reported__make(Session.LIST__ERROR + (_ReduceError ,))


def _reduction__run(name ,corpus ,retired ,suffix ,preview):
  db = Session.db__required()
  if retired == corpus:
    raise _ReduceError(f"{retired} is the corpus, on which nothing is clecated")
  list__read ,list__line_look ,list__line_clecate = _Procedure.REDUCTION[name]
  list__missing = [n + suffix for n in list__read
                   if db.value("SELECT 1 FROM Jizo__variable WHERE name = ?" ,(n + suffix,)) is None]
  if list__missing:
    raise _ReduceError(f"{name} reads {', '.join(list__missing)}, which the look of retired__reduce makes: run"
                       f" Archive.Procedure.retired__reduce({corpus!r} ,{retired!r}"
                       + (f" ,suffix={suffix!r}" if suffix else "") + " ,preview=True) first, far enough to make them")
  namespace = _sys.modules["FI·Archive·Procedure"]._namespace()
  step__look ,step__clecate = f"{name}:look" ,f"{name}:clecate"
  lines__look = _Procedure.text__of(list__line_look ,corpus ,retired ,suffix)
  lines__clecate = _Procedure.text__of(list__line_clecate ,corpus ,retired ,suffix)
  state__look = _Procedure.step__state(db ,retired ,suffix ,step__look ,len(lines__look))
  state__clecate = _Procedure.step__state(db ,retired ,suffix ,step__clecate ,len(lines__clecate))
  how = f"Archive.Reduce.{name}({corpus!r} ,{retired!r}" + (f" ,suffix={suffix!r}" if suffix else "")

  if state__clecate == "done":
    _out(f"{name}  {retired}: done before")
    return
  if state__look != "done":
    if not preview and state__look == "part":
      raise _ReduceError(f"the look step of {name} was interrupted; carry it on with {how} ,preview=True)")
    if not preview and not _Procedure.is__read_only(retired):
      raise _ReduceError(f"nothing of {name} is looked at yet: run {how} ,preview=True) first, and read what it finds")
    _out(f"{name}  {retired}, by {corpus}: the look step")
    if not _Procedure.step__run(db ,retired ,suffix ,step__look ,lines__look ,namespace ,out=_out):
      raise _ReduceError(f"{name} stopped in its look step; call it again as before to carry it on")
  elif preview:
    _out(f"{name}  {retired}: the look step was done before")
  if preview:
    _out(f"{name}  previewed. With {retired} mounted read-write, {how}) clecates what it said")
    return
  if _Procedure.is__read_only(retired):
    raise _ReduceError(f"{retired} is mounted read-only; to clecate, mount it read-write, then run {how}) again")
  _out(f"{name}  {retired}, by {corpus}: the clecate step" + ("" if state__clecate == "none" else ", carried on"))
  if not _Procedure.step__run(db ,retired ,suffix ,step__clecate ,lines__clecate ,namespace ,out=_out):
    raise _ReduceError(f"{name} stopped in its clecate step; call it again as before to carry it on")


@_reported
def clecate_represented_project(corpus ,retired ,suffix="" ,preview=False):
  """Clecate the retired archive's git projects the corpus holds all of, each held by a corpus project still there and outside the trash and the caches; list the subsumed projects held only there, for the administrator. First with preview=True and the retired archive mounted read-only; then without, mounted read-write. Reads the subsumed list and the trash list the look of retired__reduce makes."""
  _reduction__run("clecate_represented_project" ,corpus ,retired ,suffix ,preview)

@_reported
def clecate_held_project(corpus ,retired ,suffix="" ,preview=False):
  """Clecate the retired archive's furthered and related git projects whose every commit a corpus project still there and outside the trash and the caches holds, and whose working tree differs from them, when the corpus holds each differing file, changed, untracked or ignored, by its content; the record keeps the repository, each tracked file missing, and each differing file with its representatives. First with preview=True; then without, the retired archive mounted read-write. Reads the furthered and related lists, the corpus's file metadata list and its trash list, which the look of retired__reduce makes."""
  _reduction__run("clecate_held_project" ,corpus ,retired ,suffix ,preview)
