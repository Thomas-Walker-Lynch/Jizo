# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Clecate - the functions that clecate on the retired archive: clean up, where
there is anything to clean up, and deallocate, freeing its space,
['Archive' ,'Clecate'].

Each is given a list a List function made, and the variable each clecate is
recorded in, before it is made: the record and the corpus representative
make it undone, with Archive.Record.undo or Archive.Record.restore. With
preview=True each says what it would do, and does nothing. Nothing is ever
clecated on the corpus.
"""

import Shell
import Session
from Log import out__print as _out
import Variable as _Variable
import importlib as _importlib

_reported = Shell.reported__make(Session.LIST__ERROR)
_ls = _importlib.import_module("Operation·ls")
_same_length = _importlib.import_module("Operation·SameLength")
_special = _importlib.import_module("Operation·Special")
_git = _importlib.import_module("Operation·Git")
_held = _importlib.import_module("Operation·GitHeld")
_class = _importlib.import_module("Operation·Class")
_group = _importlib.import_module("Operation·Group")
_clecate = _importlib.import_module("Operation·Clecate")
_restore = _importlib.import_module("Operation·Restore")
_prefix = _importlib.import_module("Operation·Prefix")
_temporary = _importlib.import_module("Operation·Temporary")
_archive = _importlib.import_module("Operation·Archive")
_expansion = _importlib.import_module("Operation·Expansion")
_distribution = _importlib.import_module("Operation·Distribution")


@_reported
def git_project__clecate(projects ,clecated ,preview=False):
  """Clecate the project each member of projects begins with, such as the subsumed list make__list__git_relation made, recording each in clecated; preview=True says what would be clecated."""
  _git.clecate__make(Session.db__required() ,projects ,clecated ,preview ,out=_out)

@_reported
def git_project__clecate_held(held ,classes ,clecated ,preview=False):
  """Clecate each project of held, as ls_git_difference made it, whose every differing file is in a class of classes, as make__class__sha256 and make__class__exclude make them, with a corpus file of its content: recorded in clecated, the project with the corpus projects holding its commits, each differing file with its representatives. preview=True says what would be clecated."""
  _held.clecate__make(Session.db__required() ,held ,classes ,clecated ,preview ,out=_out)

@_reported
def file__clecate(classes ,clecated ,preview=False):
  """Clecate each retired file of each class of classes, as make__class__sha256 makes them, recording each in clecated with the corpus file holding its content; preview=True says what would be clecated."""
  _clecate.file__make(Session.db__required() ,classes ,clecated ,preview ,out=_out)

@_reported
def directory__clecate_empty(clecated ,name ,preview=False):
  """Remove each directory the clecates recorded in clecated, a variable's name or a list of them, left empty, working upward to the storage's root, recording each in name; preview=True says what would be removed."""
  _clecate.directory__make(Session.db__required() ,clecated ,name ,preview ,out=_out)

@_reported
def temporary__clecate(temporary ,clecated ,preview=False):
  """Clecate each node of temporary, for good: nothing of it is kept, so Archive.Record.restore passes it over; recorded in clecated. preview=True says what would be clecated."""
  _temporary.clecate__make(Session.db__required() ,temporary ,clecated ,preview ,out=_out)

@_reported
def archive__thin(archives ,classes ,clecated ,scratchpad=None ,preview=False):
  """For each archive of archives, by the digest classes of its members, classes: clecate it when the corpus holds all its files; write it again without those it holds when it holds some, in the scratchpad, a directory on another disk, by default /var/tmp/Jizo_scratchpad; recorded in clecated. preview=True says what would be done."""
  _archive.thin__make(Session.db__required() ,archives ,classes ,clecated ,scratchpad ,preview ,out=_out)

@_reported
def distribution__clecate(distributions ,clecated ,preview=False):
  """Clecate each distribution of distributions, for good, its publisher keeping it; recorded in clecated, a clone's origin among what is kept. preview=True says what would be clecated."""
  _distribution.clecate__make(Session.db__required() ,distributions ,clecated ,preview ,out=_out)
