# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Walk - walk a tree on a storage, characterizing each regular file.

walk__make records a walk result, then walk__run carries it out. The walk
descends every directory of the tree, in sorted order, without following
symbolic links. It gives each regular file, by full path and lstat, to the
walk's characterizing function, and keeps the file when the function returns
a value: the file's node is added to the result, and the value recorded in
the table of the function's metadata type. Symbolic links, and nodes that
are neither directories nor regular files, are counted and left out.

Jizo's own data directory, home/Jizo_archive-tool_data, is not walked on any
storage: the database changes while it is walked, and is not archive data.

A walk is resumable. A directory is recorded in walk__progress once its whole
subtree is done, and an interrupted walk, resumed, skips those. A directory
it was part way through is done again; recording a node it has already
recorded changes nothing.
"""

import os ,stat

import Place
import Storage
import Result
import Characterization
from Log import Log

PATH__JIZO_DATA = os.fsencode(Place.DIRR__JIZO_DATA)


class WalkError(Exception):
  pass


def walk__make(db ,name__result ,path__system ,characterization ,documentation):
  """Record a walk result named name__result of the tree at path__system, then run it. Returns the result id."""
  if not hasattr(characterization ,"metadata_type"):
    raise WalkError(f"{characterization!r} is not a characterizing function; give length or length_in(<result>)")
  name ,tree = Place.storage_and_tree(path__system)
  storage = Storage.sight(db ,name)
  fpa__tree = Place.fpa__node(name ,tree)
  # the storage's root is a link in a test; any other tree must be a directory itself
  st = os.stat(fpa__tree) if not tree else os.lstat(fpa__tree)
  if not stat.S_ISDIR(st.st_mode):
    raise WalkError(f"{path__system} is not a directory")
  characterization.prepare(db)
  db.begin()
  id = Result.make(db ,"walk" ,name__result ,documentation)
  db.execute("INSERT INTO Jizo__result__walk(result ,storage ,tree ,characterization ,characterization__result) VALUES(? ,? ,? ,? ,?)"
             ,(id ,storage ,tree ,characterization.name ,characterization.result))
  db.commit()
  walk__run(db ,id)
  return id

def walk__run(db ,id):
  """Carry out, or carry on, the walk result id. Returns True when it is complete."""
  w = db.row("SELECT * FROM Jizo__result__walk WHERE result = ?" ,(id,))
  name = Storage.name__of(db ,w["storage"])
  Storage.sight(db ,name)
  characterization = Characterization.make(w["characterization"] ,w["characterization__result"])
  characterization.prepare(db)
  table = characterization.metadata_type
  storage ,tree = w["storage"] ,w["tree"]
  fpa__root = os.fsencode(Place.dirpa__storage(name))
  set__done = {r[0] for r in db.execute("SELECT directory FROM Jizo__walk__progress WHERE result = ?" ,(id,))}
  name__result = Result.name__of(db ,id)
  log = Log(f"walk  {Place.path__display(name ,tree)}  {characterization.describe(db)}  result {name__result}"
            + ("  (resumed)" if set__done else ""))
  count = {"kept": 0 ,"seen": 0}

  def fpa(path):
    return fpa__root + b"/" + path if path else fpa__root

  def file__keep(path ,fpa__file ,st):
    count["seen"] += 1
    value = characterization(fpa__file ,st)
    if value is None:
      log.tally("regular files left out")
      return
    db.execute("INSERT OR IGNORE INTO Jizo__node(storage ,path) VALUES(? ,?)" ,(storage ,path))
    node = db.value("SELECT id FROM Jizo__node WHERE storage = ? AND path = ?" ,(storage ,path))
    db.execute(f"INSERT INTO Jizo__{table}(node ,value) VALUES(? ,?) ON CONFLICT(node) DO UPDATE SET value = excluded.value"
               ,(node ,value))
    db.execute("INSERT OR IGNORE INTO Jizo__result__node(result ,node) VALUES(? ,?)" ,(id ,node))
    count["kept"] += 1
    log.tally("regular files kept")

  def directory__process(path):
    """Characterize the files of the directory path; return its subdirectories, sorted."""
    list__subdirectory = []
    try:
      with os.scandir(fpa(path)) as it:
        list__entry = sorted(it ,key=lambda e: e.name)
    except OSError as error:
      Result.problem__record(db ,id ,storage ,path ,f"cannot list: {error.strerror}")
      log.error(Place.path__display(name ,path) ,f"cannot list: {error.strerror}")
      return list__subdirectory
    log.tally("directories walked")
    for entry in list__entry:
      path__entry = path + b"/" + entry.name if path else entry.name
      try:
        if entry.is_dir(follow_symlinks=False):
          if path__entry == PATH__JIZO_DATA:
            log.line("skipped" ,Place.path__display(name ,path__entry) ,"Jizo's own data")
          else:
            list__subdirectory.append(path__entry)
        elif entry.is_file(follow_symlinks=False):
          file__keep(path__entry ,entry.path ,entry.stat(follow_symlinks=False))
        elif entry.is_symlink():
          log.tally("symbolic links not followed")
        else:
          log.tally("other nodes left out (device, pipe, socket)")
      except OSError as error:
        Result.problem__record(db ,id ,storage ,path__entry ,error.strerror)
        log.error(Place.path__display(name ,path__entry) ,error.strerror)
      if log.is__progress_due():
        log.progress(f"{count['kept']} kept of {count['seen']} files seen, in {Place.path__display(name ,path)}")
      db.commit__due()
    return list__subdirectory

  db.begin()
  try:
    if tree not in set__done:
      # each stack entry: a directory, and an iterator over its subdirectories
      stack = [(tree ,iter(directory__process(tree)))]
      while stack:
        path ,it = stack[-1]
        path__child = next(it ,None)
        if path__child is None:
          stack.pop()
          db.execute("INSERT OR IGNORE INTO Jizo__walk__progress(result ,directory) VALUES(? ,?)" ,(id ,path))
          db.commit__due()
        elif path__child in set__done:
          log.tally("directories done before")
        else:
          stack.append((path__child ,iter(directory__process(path__child))))
    Result.complete(db ,id)
    db.execute("DELETE FROM Jizo__walk__progress WHERE result = ?" ,(id,))
    db.commit()
  except KeyboardInterrupt:
    db.commit()
    log.line("interrupted" ,f"result {name__result}" ,f"carry it on with resume({name__result!r})")
    log.summary()
    return False
  except BaseException:
    db.commit()
    raise
  log.summary([(Result.count_of__node(db ,id) ,f"nodes in result {name__result}")])
  return True
