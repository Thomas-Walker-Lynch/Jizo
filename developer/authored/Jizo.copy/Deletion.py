# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Deletion - the record of what a deletion took, kept so that it can be undone.

Every deletion Jizo makes is of something the accumulator holds, so it can
be undone from the accumulator and the record. Before a node is deleted, a
row of Jizo__deletion is written, and committed, holding what the
accumulator does not hold of it:

  file       its mode and modification time, as ls listed them, and its
             length and SHA-256 digest; its content is that of its witness,
             the accumulator files of its class with the same digest
  directory  its mode and modification time; a directory deleted is empty
  git        every file of its repository but the objects and the index,
  git-bare   with content: refs, packed-refs, HEAD, config, reflogs, hooks;
             and each empty directory of the project. Its commits, and every
             object they need, are in the accumulator projects that subsume
             it. The working tree is held by the commits: a project is
             subsumed only with nothing changed, untracked or ignored in it.

The record is written before the deletion, so an interruption between the
two leaves a record of a node that is there still, or gone: resuming
deletes it, or finds it gone, and appends it to the operation's output.
Operation·Restore undoes deletions from these records.

A deletion changes the modification time of the directory holding the node
deleted, so the time that directory had before the operation first deleted
in it is recorded too, in Jizo__deletion__holder, and a restore sets it
back.

What a restore cannot give back: the modification times of a git project's
working tree files, which git does not keep; and the permission bits for
group and other, which the view of a storage hides, and refuses to set.
"""

import os ,stat

import Place

DIRR__GIT_OBJECT = b"objects"


class DeletionError(Exception):
  pass


def file__record(db ,id ,node ,digest):
  """Record the deletion of the file node, with its content's digest, from the metadata ls kept. The caller commits."""
  r = db.row("SELECT length ,modified ,mode FROM Jizo__file_metadata WHERE node = ?" ,(node,))
  if r is None:
    raise DeletionError("ls has not listed it, so its mode and modification time are not known")
  db.execute("INSERT OR IGNORE INTO Jizo__deletion(operation ,node ,kind ,mode ,modified ,length ,sha256)"
             " VALUES(? ,? ,'file' ,? ,? ,? ,?)" ,(id ,node ,r["mode"] ,r["modified"] ,r["length"] ,digest))

def holder__record(db ,id ,storage ,path):
  """
  Record the modification time of the directory holding the node path on
  the storage id storage, unless this operation has deleted in it before.
  The caller commits, with the record of the deletion.
  """
  path__holder = path.rpartition(b"/")[0]
  db.execute("INSERT OR IGNORE INTO Jizo__node(storage ,path) VALUES(? ,?)" ,(storage ,path__holder))
  node = db.value("SELECT id FROM Jizo__node WHERE storage = ? AND path = ?" ,(storage ,path__holder))
  if db.value("SELECT 1 FROM Jizo__deletion__holder WHERE operation = ? AND node = ?" ,(id ,node)): return
  name = db.value("SELECT name FROM Jizo__storage WHERE id = ?" ,(storage,))
  st = os.stat(Place.fpa__node(name ,path__holder))
  db.execute("INSERT INTO Jizo__deletion__holder(operation ,node ,modified) VALUES(? ,? ,?)" ,(id ,node ,st.st_mtime_ns))

def directory__record(db ,id ,node ,st):
  """Record the deletion of the directory node, whose stat st was taken before it was removed. The caller commits."""
  db.execute("INSERT OR IGNORE INTO Jizo__deletion(operation ,node ,kind ,mode ,modified) VALUES(? ,? ,'directory' ,? ,?)"
             ,(id ,node ,st.st_mode ,st.st_mtime_ns))

def undo__text(name__deleted ,name__storage ,path):
  "the call that undoes the deletion of the node path on the storage name__storage, recorded in the variable name__deleted"
  return f'deletion__restore("{name__deleted}" ,"<restored>" ,under={Place.text__python(name__storage ,path)})'

def operation__deleting(db ,node ,id=None):
  """
  The operation, other than id, whose deletion of node stands: recorded,
  appended to its output, and not restored; an archive thinned is not
  deleted. None when there is none. An operation that finds a node gone
  asks this, so a node another operation deleted is not taken for a problem.
  """
  return db.value(
    "SELECT d.operation FROM Jizo__deletion d JOIN Jizo__element e ON e.operation = d.operation AND e.node = d.node"
    " AND e.position = 0 LEFT JOIN Jizo__deletion__archive a ON a.operation = d.operation AND a.node = d.node"
    " WHERE d.node = ? AND d.operation != ? AND (d.kind != 'archive' OR a.length__kept IS NULL)"
    " AND NOT EXISTS (SELECT 1 FROM Jizo__deletion__restored r WHERE r.operation__deletion = d.operation AND r.node = d.node)"
    " ORDER BY d.operation DESC LIMIT 1" ,(node ,-1 if id is None else id))

TAG__DELETED_BEFORE = "deleted before, by another operation"

def is__recorded(db ,id ,node):
  return db.value("SELECT 1 FROM Jizo__deletion WHERE operation = ? AND node = ?" ,(id ,node)) is not None

def git__list_row(fpa ,is__bare):
  """
  The rows to keep of the git project at fpa: (path ,mode ,modified
  ,content), path relative to fpa, content None for an empty directory.
  Refused with DeletionError when the project holds a node the record
  cannot keep, such as a symbolic link in its repository.
  """
  found = []
  dir__git = b"" if is__bare else b".git"
  for root ,list__dir ,list__file ,fd in os.fwalk(fpa ,follow_symlinks=False):
    path__root = os.path.relpath(root ,fpa) if root != fpa else b""
    path__root = b"" if path__root == b"." else path__root
    is__in_git = is__bare or path__root == dir__git or path__root.startswith(dir__git + b"/")
    if is__in_git and path__root == (DIRR__GIT_OBJECT if is__bare else dir__git + b"/" + DIRR__GIT_OBJECT):
      list__dir[:] = []
      continue
    if not list__dir and not list__file and path__root:
      st = os.stat(root)
      found.append((path__root ,st.st_mode ,st.st_mtime_ns ,None))
    if not is__in_git:
      # the working tree: its files are the commits'; go on, for the empty directories, and into .git
      list__dir[:] = [d for d in list__dir if not stat.S_ISLNK(os.lstat(d ,dir_fd=fd).st_mode)]
      continue
    for name in list__file:
      path = (path__root + b"/" + name) if path__root else name
      st = os.lstat(name ,dir_fd=fd)
      if not stat.S_ISREG(st.st_mode):
        raise DeletionError(f"its repository holds {os.fsdecode(path)}, not a regular file, which the record cannot keep")
      if path == (b"index" if is__bare else dir__git + b"/index"): continue
      with open(os.open(name ,os.O_RDONLY | os.O_NOFOLLOW ,dir_fd=fd) ,"rb") as f:
        found.append((path ,st.st_mode ,st.st_mtime_ns ,f.read()))
    for name in list__dir:
      if stat.S_ISLNK(os.lstat(name ,dir_fd=fd).st_mode):
        path = (path__root + b"/" + name) if path__root else name
        raise DeletionError(f"its repository holds {os.fsdecode(path)}, a symbolic link, which the record cannot keep")
  return found

def byte__of(fpa):
  "the bytes the regular files under the directory fpa hold, links not followed"
  total = 0
  for _ ,_ ,list__file ,fd in os.fwalk(fpa ,follow_symlinks=False):
    for name in list__file:
      st = os.lstat(name ,dir_fd=fd)
      if stat.S_ISREG(st.st_mode): total += st.st_size
  return total

def git__record(db ,id ,node ,fpa ,is__bare):
  """Record the deletion of the git project node, at fpa, with the bytes its files hold. The caller commits."""
  st = os.stat(fpa)
  list__row = git__list_row(fpa ,is__bare)
  db.execute("INSERT OR IGNORE INTO Jizo__deletion(operation ,node ,kind ,mode ,modified ,length) VALUES(? ,? ,? ,? ,? ,?)"
             ,(id ,node ,"git-bare" if is__bare else "git" ,st.st_mode ,st.st_mtime_ns ,byte__of(fpa)))
  db.executemany("INSERT OR IGNORE INTO Jizo__deletion__git_file(operation ,node ,path ,mode ,modified ,content)"
                 " VALUES(? ,? ,? ,? ,? ,?)" ,[(id ,node) + row for row in list__row])
