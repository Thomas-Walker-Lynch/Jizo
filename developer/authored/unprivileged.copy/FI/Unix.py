# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Unix - the Unix commands, as functions, ['Unix'].

The commands a person types at a Unix prompt, given arguments as a call is.
Three are here now; the module holds the place for the rest.

  ls([path] [,all])   list a directory, marking a directory with / and a
                      symbolic link with @; dot names with all=True
  cp(source ,target)  copy a file, with its mode and times, to target, or
                      into target when it is a directory
  rm(path)            remove a file, or a symbolic link

As the Unix commands do, cp replaces a file at the target, and neither cp
nor rm takes a directory. On a retired archive, clecate with Archive's
functions, not rm: they record each clecate, so it can be undone.
"""

import builtins as _builtins
import importlib as _importlib

import Shell

_unix = _importlib.import_module("Shell·Unix")
_reported = Shell.reported__make(Shell.LIST__ERROR + (_unix.UnixError ,))


@_reported
def ls(path="." ,all=False):
  """List the directory at path: each name, a directory's with / after it, a symbolic link's with @; dot names too with all=True."""
  for name in _unix.entry__list(path ,all):
    _builtins.print(name)

@_reported
def cp(source ,target):
  """Copy the file source, with its mode and times, to target, or into target when it is a directory; a file at the target is replaced."""
  _unix.file__copy(source ,target)

@_reported
def rm(path):
  """Remove the file, or the symbolic link, at path; a directory is refused."""
  _unix.file__remove(path)
