# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Operation·ls - list a tree, as ls -lR does: a file metadata list.

ls(tree ,name [,exclude]) appends to the variable name a member for each
regular file under tree: the file's node, with its metadata, its length, modification
time and mode bits, recorded in Jizo__file_metadata as lstat found them. It
descends every directory in sorted order without following symbolic links.
Symbolic links, and nodes that are neither directories nor regular files,
are counted and left out.

exclude names a variable whose nodes ls leaves out: a file in it is not
appended, and a directory in it is not entered, so nothing below it is
read. Its nodes on another storage than tree's do not apply, and are
counted. The ls_<descriptor>_special operations make such lists, of the
files a storage's format keeps that are not archive data, such as Jizo's
own data directory.

ls can be interrupted. A directory is recorded in Jizo__operation__progress
once its whole subtree is done, and a resumed ls skips those. A directory it
was part way through is done again; a file it has appended already is not
appended twice.
"""

import os ,stat

import Place
import Storage
import Variable
import Operation
from Database import now
from Log import Log ,silent

FUNCTION = "ls"


def make(db ,tree ,name ,exclude=None ,out=silent):
  """Record ls of the tree at the path tree, appending to the variable name, then run it."""
  id__variable = Variable.id__of(db ,name)
  if exclude is not None: Variable.input__check(db ,exclude)
  name__storage ,path__tree = Place.storage_and_tree(tree)
  Storage.sight(db ,name__storage)
  fpa__tree = Place.fpa__node(name__storage ,path__tree)
  # the storage's root is a mount point; any other tree must be a directory itself
  st = os.stat(fpa__tree) if not path__tree else os.lstat(fpa__tree)
  if not stat.S_ISDIR(st.st_mode):
    raise Operation.OperationError(f"{tree} is not a directory")
  db.begin()
  id = Operation.start(db ,FUNCTION ,id__variable
                       ,[os.fsencode(Place.text__display(Place.path__system(name__storage ,path__tree))) ,name]
                       + ([exclude] if exclude is not None else []))
  db.commit()
  run(db ,id ,out=out)

def run(db ,id ,out=silent):
  """Carry out, or carry on, the ls operation id."""
  tree ,name ,*rest = Operation.list__argument(db ,id)
  exclude = rest[0] if rest else None
  id__variable = Variable.id__of(db ,name)
  name__storage ,path__tree = Place.storage_and_tree(tree)
  storage = Storage.sight(db ,name__storage)
  set__exclude ,count__elsewhere = set() ,0
  if exclude is not None:
    for r in db.execute(f"SELECT n.storage ,n.path FROM ({Variable.SQL__VALUE}) v JOIN Jizo__node n ON n.id = v.node"
                        ,(Variable.input__check(db ,exclude),)):
      if r["storage"] == storage: set__exclude.add(r["path"])
      else: count__elsewhere += 1
  fpa__root = os.fsencode(Place.dirpa__storage(name__storage))
  set__done = {r[0] for r in db.execute("SELECT directory FROM Jizo__operation__progress WHERE operation = ?" ,(id,))}
  log = Log(f"ls  {Place.path__display(name__storage ,path__tree)}  into {name}"
            + (f"  excluding {exclude}" if exclude else "") + ("  (resumed)" if set__done else "") ,out=out)
  if count__elsewhere:
    log.line("not applied" ,f"{count__elsewhere} nodes of {exclude}" ,f"they are on another storage than {name__storage}")
  member = [Operation.member__next(db ,id__variable)]
  count = {"appended": 0}

  def fpa(path):
    return fpa__root + b"/" + path if path else fpa__root

  def file__append(path ,st):
    db.execute("INSERT OR IGNORE INTO Jizo__node(storage ,path) VALUES(? ,?)" ,(storage ,path))
    node = db.value("SELECT id FROM Jizo__node WHERE storage = ? AND path = ?" ,(storage ,path))
    db.execute("INSERT INTO Jizo__file_metadata(node ,length ,modified ,mode ,listed) VALUES(? ,? ,? ,? ,?)"
               " ON CONFLICT(node) DO UPDATE SET length = excluded.length ,modified = excluded.modified"
               " ,mode = excluded.mode ,listed = excluded.listed"
               ,(node ,st.st_size ,st.st_mtime_ns ,stat.S_IMODE(st.st_mode) ,now()))
    if db.value("SELECT 1 FROM Jizo__element WHERE operation = ? AND node = ?" ,(id ,node)) is None:
      Operation.member__append(db ,id__variable ,member[0] ,[node] ,id)
      member[0] += 1
      count["appended"] += 1
    log.tally("regular files listed")

  def directory__process(path):
    """List the files of the directory path; return its subdirectories, sorted."""
    list__subdirectory = []
    try:
      with os.scandir(fpa(path)) as it:
        list__entry = sorted(it ,key=lambda e: e.name)
    except OSError as error:
      Operation.problem__record(db ,id ,storage ,path ,f"cannot list: {error.strerror}")
      log.error(Place.path__display(name__storage ,path) ,f"cannot list: {error.strerror}")
      return list__subdirectory
    log.tally("directories listed")
    for entry in list__entry:
      path__entry = path + b"/" + os.fsencode(entry.name) if path else os.fsencode(entry.name)
      if path__entry in set__exclude:
        log.tally(f"excluded, as in {exclude}")
        continue
      try:
        if entry.is_dir(follow_symlinks=False):
          list__subdirectory.append(path__entry)
        elif entry.is_file(follow_symlinks=False):
          file__append(path__entry ,entry.stat(follow_symlinks=False))
        elif entry.is_symlink():
          log.tally("symbolic links not followed")
        else:
          log.tally("other nodes left out (device, pipe, socket)")
      except OSError as error:
        Operation.problem__record(db ,id ,storage ,path__entry ,error.strerror)
        log.error(Place.path__display(name__storage ,path__entry) ,error.strerror)
      if log.is__progress_due():
        log.progress(f"{count['appended']} files appended, in {Place.path__display(name__storage ,path)}")
      db.commit__due()
    return list__subdirectory

  db.begin()
  try:
    if path__tree not in set__done:
      # each stack entry: a directory, and an iterator over its subdirectories
      stack = [(path__tree ,iter(directory__process(path__tree)))]
      while stack:
        path ,it = stack[-1]
        path__child = next(it ,None)
        if path__child is None:
          stack.pop()
          db.execute("INSERT OR IGNORE INTO Jizo__operation__progress(operation ,directory) VALUES(? ,?)" ,(id ,path))
          db.commit__due()
        elif path__child in set__done:
          log.tally("directories done before")
        else:
          stack.append((path__child ,iter(directory__process(path__child))))
    Operation.complete(db ,id)
    db.commit()
  except KeyboardInterrupt:
    db.commit()
    log.line("interrupted" ,f"ls into {name}" ,f"carry it on with Variable.resume({name!r})")
    log.summary()
    return
  except BaseException:
    db.commit()
    raise
  log.summary([(count["appended"] ,f"members appended to {name}" + (" since it was resumed" if set__done else ""))])
