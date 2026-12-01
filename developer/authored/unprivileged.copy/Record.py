# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Record - the record of what a clecate took, kept so that it can be undone.

Every clecate Jizo makes is of something the corpus holds, so it can
be undone from the corpus and the record. Before a node is clecated, a
row of Jizo__clecate is written, and committed, holding what the
corpus does not hold of it:

  file       its mode and modification time, as ls listed them, and its
             length and SHA-256 digest; its content is that of its representative,
             the corpus files of its class with the same digest
  directory  its mode and modification time; a directory clecated is empty
  git        every file of its repository but the objects and the index,
  git-bare   with content: refs, packed-refs, HEAD, config, reflogs, hooks;
             and each empty directory of the project. Its commits, and every
             object they need, are in the corpus projects that subsume
             it. The working tree is held by the commits: a project is
             subsumed only with nothing changed, untracked or ignored in it.
             A submodule's .git is a file naming its repository, kept in
             the .git/modules of the project holding it: the record keeps
             the .git file as a row, and the repository's files as rows
             under .git/, as if the repository were in the working tree.

The record is written before the clecate, so an interruption between the
two leaves a record of a node that is there still, or gone: resuming
clecates it, or finds it gone, and appends it to the operation's output.
Operation·Restore undoes clecates from these records.

A clecate changes the modification time of the directory holding the node
clecated, so the time that directory had before the operation first clecated
in it is recorded too, in Jizo__clecate__holder, and a restore sets it
back.

What a restore cannot give back: the modification times of a git project's
working tree files, which git does not keep; and the permission bits for
group and other, which the view of a storage hides, and refuses to set.
"""

import re
import os ,stat

import Place

DIRR__GIT_OBJECT = b"objects"


class ClecateError(Exception):
  pass


def file__record(db ,id ,node ,digest):
  """Record the clecate of the file node, with its content's digest, from the metadata ls kept. The caller commits."""
  r = db.row("SELECT length ,modified ,mode FROM Jizo__file_metadata WHERE node = ?" ,(node,))
  if r is None:
    raise ClecateError("ls has not listed it, so its mode and modification time are not known")
  db.execute("INSERT OR IGNORE INTO Jizo__clecate(operation ,node ,kind ,mode ,modified ,length ,sha256)"
             " VALUES(? ,? ,'file' ,? ,? ,? ,?)" ,(id ,node ,r["mode"] ,r["modified"] ,r["length"] ,digest))

def holder__record(db ,id ,storage ,path):
  """
  Record the modification time of the directory holding the node path on
  the storage id storage, unless this operation has clecated in it before.
  The caller commits, with the record of the clecate.
  """
  path__holder = path.rpartition(b"/")[0]
  db.execute("INSERT OR IGNORE INTO Jizo__node(storage ,path) VALUES(? ,?)" ,(storage ,path__holder))
  node = db.value("SELECT id FROM Jizo__node WHERE storage = ? AND path = ?" ,(storage ,path__holder))
  if db.value("SELECT 1 FROM Jizo__clecate__holder WHERE operation = ? AND node = ?" ,(id ,node)): return
  name = db.value("SELECT name FROM Jizo__storage WHERE id = ?" ,(storage,))
  st = os.stat(Place.fpa__node(name ,path__holder))
  db.execute("INSERT INTO Jizo__clecate__holder(operation ,node ,modified) VALUES(? ,? ,?)" ,(id ,node ,st.st_mtime_ns))

def directory__record(db ,id ,node ,st):
  """Record the clecate of the directory node, whose stat st was taken before it was removed. The caller commits."""
  db.execute("INSERT OR IGNORE INTO Jizo__clecate(operation ,node ,kind ,mode ,modified) VALUES(? ,? ,'directory' ,? ,?)"
             ,(id ,node ,st.st_mode ,st.st_mtime_ns))

# A clecate record is named by the operation that clecated, and the node it
# clecated: Jizo__clecate's key. Written <operation>:<node>, such as
# '57:1203448', it is given to Archive.Record.undo.

class RecordError(Exception):
  pass

def record__text(id ,node):
  "the name of the clecate record of node by the operation id"
  return f"{id}:{node}"

def record__parse(text):
  "(operation ,node) of a record's name, '<operation>:<node>'"
  match = re.fullmatch(r"\s*(\d+)\s*:\s*(\d+)\s*" ,str(text))
  if match is None:
    raise RecordError(f"{text!r} is not a clecate record: one is written '<operation>:<node>', as Archive.Record.find"
                      " prints it")
  return int(match.group(1)) ,int(match.group(2))

def hint__text(name__clecated):
  "what a clecate's log ends with: how its records are found, and undone"
  return (f"each clecate is recorded: Archive.Record.find(<part of a path>) lists the records, and"
          f" Archive.Record.undo(<record>) undoes one; Archive.Record.restore(\"{name__clecated}\" ,\"<restored>\") undoes all")

def list__found(db ,text ,is__all=False):
  """
  Each clecate record whose node's path, as /mnt/Jizo/<storage>/<path>,
  contains text, oldest first, as a dict: record, operation, node, kind,
  length, path (its display), variable (the one it was recorded in), when
  (the clecating operation's start), and restored, the restoring operation
  or None. Those restored are left out unless is__all.
  """
  found = []
  for r in db.rows("SELECT d.operation ,d.node ,d.kind ,d.length ,n.path ,s.name AS storage ,v.name AS variable"
                   " ,o.started ,x.operation AS restored"
                   " FROM Jizo__clecate d JOIN Jizo__node n ON n.id = d.node JOIN Jizo__storage s ON s.id = n.storage"
                   " JOIN Jizo__operation o ON o.id = d.operation"
                   " JOIN Jizo__element e ON e.operation = d.operation AND e.node = d.node AND e.position = 0"
                   " JOIN Jizo__variable v ON v.id = e.variable"
                   " LEFT JOIN Jizo__clecate__restored x ON x.operation__clecate = d.operation AND x.node = d.node"
                   " ORDER BY d.operation ,n.path"):
    display = Place.path__display(r["storage"] ,bytes(r["path"]))
    if text not in display: continue
    if r["restored"] is not None and not is__all: continue
    found.append({"record": record__text(r["operation"] ,r["node"]) ,"operation": r["operation"] ,"node": r["node"]
                  ,"kind": r["kind"] ,"length": r["length"] ,"path": display ,"variable": r["variable"]
                  ,"when": r["started"] ,"restored": r["restored"]})
  return found

def variable__of_record(db ,id ,node):
  "the name of the variable the clecate of node by the operation id was recorded in"
  name = db.value("SELECT v.name FROM Jizo__element e JOIN Jizo__variable v ON v.id = e.variable"
                  " WHERE e.operation = ? AND e.node = ? AND e.position = 0" ,(id ,node))
  if name is None:
    raise RecordError(f"there is no clecate record {record__text(id ,node)}")
  return name

def operation__clecating(db ,node ,id=None):
  """
  The operation, other than id, whose clecate of node stands: recorded,
  appended to its output, and not restored; an archive thinned is not
  clecated. None when there is none. An operation that finds a node gone
  asks this, so a node another operation clecated is not taken for a problem.
  """
  return db.value(
    "SELECT d.operation FROM Jizo__clecate d JOIN Jizo__element e ON e.operation = d.operation AND e.node = d.node"
    " AND e.position = 0 LEFT JOIN Jizo__clecate__archive a ON a.operation = d.operation AND a.node = d.node"
    " WHERE d.node = ? AND d.operation != ? AND (d.kind != 'archive' OR a.length__kept IS NULL)"
    " AND NOT EXISTS (SELECT 1 FROM Jizo__clecate__restored r WHERE r.operation__clecate = d.operation AND r.node = d.node)"
    " ORDER BY d.operation DESC LIMIT 1" ,(node ,-1 if id is None else id))

TAG__CLECATED_BEFORE = "clecated before, by another operation"

def is__recorded(db ,id ,node):
  return db.value("SELECT 1 FROM Jizo__clecate WHERE operation = ? AND node = ?" ,(id ,node)) is not None

PREFIX__GITDIR = b"gitdir:"
PATH__DOT_GIT = b".git"

def gitdir__parse(fpa ,content):
  """
  The repository, as an absolute path in bytes with links resolved, that
  the content of a .git file in the working tree fpa names; None when the
  content names none.
  """
  text = content.strip()
  if not text.startswith(PREFIX__GITDIR): return None
  target = text[len(PREFIX__GITDIR):].strip()
  return os.path.realpath(target if os.path.isabs(target) else fpa + b"/" + target)

def gitdir__module(fpa ,fpa__root):
  """
  The repository of the submodule at fpa, whose .git is a file, as an
  absolute path in bytes. Refused with ClecateError when the file names no
  repository, one outside the storage at fpa__root, one inside the working
  tree, or a linked worktree's, whose objects are another repository's.
  """
  with open(os.open(fpa + b"/" + PATH__DOT_GIT ,os.O_RDONLY | os.O_NOFOLLOW) ,"rb") as f:
    git_dir = gitdir__parse(fpa ,f.read())
  if git_dir is None:
    raise ClecateError(".git is a file that does not name a repository")
  if not (git_dir + b"/").startswith(os.path.realpath(fpa__root) + b"/"):
    raise ClecateError(f"its .git file names {os.fsdecode(git_dir)}, outside the storage")
  if (git_dir + b"/").startswith(os.path.realpath(fpa) + b"/"):
    raise ClecateError("its .git file names a repository inside its own working tree")
  if os.path.lexists(git_dir + b"/commondir"):
    raise ClecateError("it is a linked worktree, its objects in another repository; it goes with that repository")
  if not os.path.isdir(git_dir + b"/" + DIRR__GIT_OBJECT) or os.path.islink(git_dir):
    raise ClecateError(f"its .git file names {os.fsdecode(git_dir)}, which is not a repository")
  return git_dir

def git__list_row(fpa ,is__bare ,git_dir=None):
  """
  The rows to keep of the git project at fpa: (path ,mode ,modified
  ,content), path relative to fpa, content None for an empty directory.
  Given git_dir, the repository a submodule's .git file names, the .git file
  is a row, and the repository's files are rows under .git/. Refused with
  ClecateError when the project holds a node the record cannot keep, such
  as a symbolic link in its repository.
  """
  found = []
  if git_dir is not None:
    found = git__list_row(fpa ,False)
    st = os.lstat(fpa + b"/" + PATH__DOT_GIT)
    with open(os.open(fpa + b"/" + PATH__DOT_GIT ,os.O_RDONLY | os.O_NOFOLLOW) ,"rb") as f:
      found.append((PATH__DOT_GIT ,st.st_mode ,st.st_mtime_ns ,f.read()))
    found += [(PATH__DOT_GIT + b"/" + path ,mode ,modified ,content)
              for path ,mode ,modified ,content in git__list_row(git_dir ,True)]
    return found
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
        raise ClecateError(f"its repository holds {os.fsdecode(path)}, not a regular file, which the record cannot keep")
      if path == (b"index" if is__bare else dir__git + b"/index"): continue
      with open(os.open(name ,os.O_RDONLY | os.O_NOFOLLOW ,dir_fd=fd) ,"rb") as f:
        found.append((path ,st.st_mode ,st.st_mtime_ns ,f.read()))
    for name in list__dir:
      if stat.S_ISLNK(os.lstat(name ,dir_fd=fd).st_mode):
        path = (path__root + b"/" + name) if path__root else name
        raise ClecateError(f"its repository holds {os.fsdecode(path)}, a symbolic link, which the record cannot keep")
  return found

def byte__of(fpa):
  "the bytes the regular files under the directory fpa hold, links not followed"
  total = 0
  for _ ,_ ,list__file ,fd in os.fwalk(fpa ,follow_symlinks=False):
    for name in list__file:
      st = os.lstat(name ,dir_fd=fd)
      if stat.S_ISREG(st.st_mode): total += st.st_size
  return total

def git__record(db ,id ,node ,fpa ,is__bare ,git_dir=None):
  """
  Record the clecate of the git project node, at fpa, with the bytes its
  files hold; given git_dir, the repository a submodule's .git file names,
  that repository's too. The caller commits.
  """
  st = os.stat(fpa)
  list__row = git__list_row(fpa ,is__bare ,git_dir)
  length = byte__of(fpa) + (byte__of(git_dir) if git_dir is not None else 0)
  db.execute("INSERT OR IGNORE INTO Jizo__clecate(operation ,node ,kind ,mode ,modified ,length) VALUES(? ,? ,? ,? ,? ,?)"
             ,(id ,node ,"git-bare" if is__bare else "git" ,st.st_mode ,st.st_mtime_ns ,length))
  db.executemany("INSERT OR IGNORE INTO Jizo__clecate__git_file(operation ,node ,path ,mode ,modified ,content)"
                 " VALUES(? ,? ,? ,? ,? ,?)" ,[(id ,node) + row for row in list__row])

def is__submodule_record(db ,id ,node):
  "whether the git clecate of node by the operation id is of a submodule: its record keeps a .git file"
  return db.value("SELECT 1 FROM Jizo__clecate__git_file WHERE operation = ? AND node = ? AND path = ? AND content IS NOT NULL"
                  ,(id ,node ,PATH__DOT_GIT)) is not None
