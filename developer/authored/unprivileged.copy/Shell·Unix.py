# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Shell·Unix - the work of the Unix module's functions: each does what the
Unix command of its name does, given arguments as a call is, and prints
nothing; FI/Unix.py is what the person calls.

  entry__list(path ,is__all)  the names in a directory, sorted, each with a
                              mark of its kind, as ls -F gives them: / after a
                              directory, @ after a symbolic link
  file__copy(source ,target)  copy a file, its content, mode and times, to
                              target, or into target when it is a directory
  file__remove(path)          remove a file, or a symbolic link, not following it

As the Unix commands do, cp replaces a file at the target, and neither cp
nor rm takes a directory: there is no -r here.
"""

import os ,shutil ,stat


class UnixError(Exception):
  pass


def entry__list(path="." ,is__all=False):
  "the names in the directory path, sorted, marked as ls -F marks them; dot names only when is__all"
  found = []
  for name in sorted(os.listdir(path)):
    if name.startswith(".") and not is__all: continue
    st = os.lstat(os.path.join(path ,name))
    mark = "@" if stat.S_ISLNK(st.st_mode) else "/" if stat.S_ISDIR(st.st_mode) else ""
    found.append(name + mark)
  return found

def file__copy(source ,target):
  "copy the file source to target, or into the directory target, with its mode and times; returns where it went"
  if os.path.isdir(source) and not os.path.islink(source):
    raise UnixError(f"cp: {source} is a directory; cp copies files, and has no -r here")
  return shutil.copy2(source ,target ,follow_symlinks=False)

def file__remove(path):
  "remove the file, or the symbolic link, at path"
  if os.path.isdir(path) and not os.path.islink(path):
    raise UnixError(f"rm: {path} is a directory; rm removes files, and has no -r here")
  os.unlink(path)
