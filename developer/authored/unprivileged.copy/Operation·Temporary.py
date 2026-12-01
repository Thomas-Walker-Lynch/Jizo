# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Operation·Temporary - temporary files: what programs make, and make again,
and that no person keeps.

ls_temporary(tree ,name [,exclude]) appends to the variable name a member
for each temporary node under tree:

  directory  .cache, __pycache__, .thumbnails: caches, of downloads,
             compiled modules, and picture thumbnails
  file       .#<name>, Emacs's lock of a file being edited; and <name>.o,
             an object file, when a source file it is compiled from,
             <name> with a suffix of LIST__SUFFIX_RETIRED, is beside it

An object file with no source beside it is left: it can be the only copy of
what it was compiled from. Backup and autosave files, <name>~, #<name># and
.<name>.swp, are not temporary: they can hold edits made nowhere else, so
they are kept unless they are duplicates. A temporary directory is not
entered. exclude is as for ls, such as the groups, whose files are the
groups' own business. It reads no file, and is done in one transaction: an
interruption leaves nothing appended, and resuming it does the whole of it
again.

temporary__clecate(temporary ,clecated [,preview]) clecates each node of the
variable temporary, and appends to the variable clecated a member for each.
Nothing of a temporary node is kept elsewhere, so this clecate is the one
Jizo makes that cannot be undone: its record says what was clecated, its
kind 'temporary', and Archive.Record.restore passes it over. It never clecates on
the corpus storage, nor across into another file system mounted in a
directory, and it removes symbolic links without following them. With
preview, what would be clecated is said, and nothing is.
"""

import errno ,importlib ,os ,stat

import Record
import Place
import Storage
import Variable
import Operation
from Log import Log ,silent

_git = importlib.import_module("Operation·Git")

FUNCTION__LS = "ls_temporary"
FUNCTION__CLECATE = "temporary__clecate"
LIST__DIRECTORY = [b".cache" ,b"__pycache__" ,b".thumbnails"]
LIST__SUFFIX_RETIRED = [b".c" ,b".cc" ,b".cpp" ,b".cxx" ,b".C" ,b".s" ,b".S" ,b".f" ,b".f90" ,b".m" ,b".mm"]


def is__temporary_file(name ,list__name__sibling):
  "whether the file name, in a directory holding list__name__sibling, is temporary"
  if name.startswith(b".#"): return True
  if name.endswith(b".o") and len(name) > 2:
    stem = name[:-2]
    return any(stem + s in list__name__sibling for s in LIST__SUFFIX_RETIRED)
  return False


# --------------------------------------------------------------------------------
# ls_temporary

def ls__make(db ,tree ,name ,exclude=None ,out=silent):
  id__variable = Variable.id__of(db ,name)
  list__exclude = [] if exclude is None else ([exclude] if isinstance(exclude ,str) else list(exclude))
  for each in list__exclude:
    Variable.input__check(db ,each)
  name__storage ,path__tree = Place.storage_and_tree(tree)
  Storage.sight(db ,name__storage)
  db.begin()
  id = Operation.start(db ,FUNCTION__LS ,id__variable
                       ,[os.fsencode(Place.text__display(Place.path__system(name__storage ,path__tree))) ,name] + list__exclude)
  db.commit()
  ls__run(db ,id ,out=out)

def ls__run(db ,id ,out=silent):
  tree ,name ,*list__exclude = Operation.list__argument(db ,id)
  id__variable = Variable.id__of(db ,name)
  name__storage ,path__tree = Place.storage_and_tree(tree)
  storage = Storage.sight(db ,name__storage)
  fpa__root = os.fsencode(Place.dirpa__storage(name__storage))
  set__exclude = set()
  for each in list__exclude:
    set__exclude |= {bytes(r["path"]) for r in db.execute(
      f"SELECT n.path FROM ({Variable.SQL__VALUE}) v JOIN Jizo__node n ON n.id = v.node WHERE n.storage = ?"
      ,(Variable.input__check(db ,each) ,storage))}
  log = Log(f"{FUNCTION__LS}  {Place.path__display(name__storage ,path__tree)}  into {name}"
            + (f"  excluding {', '.join(list__exclude)}" if list__exclude else "") ,out=out)

  def relative(fpa):
    return fpa[len(fpa__root) + 1:] if fpa != fpa__root else b""

  db.begin()
  try:
    member = Operation.member__next(db ,id__variable)

    def append(path ,kind):
      nonlocal member
      db.execute("INSERT OR IGNORE INTO Jizo__node(storage ,path) VALUES(? ,?)" ,(storage ,path))
      node = db.value("SELECT id FROM Jizo__node WHERE storage = ? AND path = ?" ,(storage ,path))
      Operation.member__append(db ,id__variable ,member ,[node] ,id)
      member += 1
      log.line("appended" ,Place.path__display(name__storage ,path) + ("/" if kind == "directory" else ""))

    fpa__tree = Place.fpa__node(name__storage ,path__tree)
    for root ,list__dir ,list__file ,fd in os.fwalk(fpa__tree ,follow_symlinks=False):
      path__root = relative(root)
      keep = []
      for d in sorted(list__dir):
        path = path__root + b"/" + d if path__root else d
        if path in set__exclude or stat.S_ISLNK(os.lstat(d ,dir_fd=fd).st_mode): continue
        if d in LIST__DIRECTORY: append(path ,"directory")
        else: keep.append(d)
      list__dir[:] = keep
      set__name = set(list__file)
      for f in sorted(list__file):
        path = path__root + b"/" + f if path__root else f
        if path in set__exclude: continue
        if is__temporary_file(f ,set__name): append(path ,"file")
    Operation.complete(db ,id)
    db.commit()
  except KeyboardInterrupt:
    db.rollback()
    log.line("interrupted" ,f"{FUNCTION__LS} into {name}" ,f"nothing appended; carry it on with Variable.resume({name!r})")
  except BaseException:
    db.rollback()
    raise
  log.summary()


# --------------------------------------------------------------------------------
# temporary__clecate

def clecate__make(db ,name__temporary ,name__clecated ,preview=False ,out=silent):
  if name__clecated == name__temporary:
    raise Operation.OperationError("the record of what is clecated is a variable of its own, not the list it clecates")
  id__clecated = Variable.id__of(db ,name__clecated)
  Variable.input__check(db ,name__temporary)
  if preview:
    clecate__run(db ,None ,name__temporary ,preview=True ,out=out)
    return
  db.begin()
  id = Operation.start(db ,FUNCTION__CLECATE ,id__clecated ,[name__temporary ,name__clecated])
  db.commit()
  clecate__run(db ,id ,out=out)

def byte__of(fpa):
  "the bytes the regular files at or under fpa hold, links not followed"
  st = os.lstat(fpa)
  if not stat.S_ISDIR(st.st_mode): return st.st_size if stat.S_ISREG(st.st_mode) else 0
  total = 0
  for _ ,_ ,list__file ,fd in os.fwalk(fpa ,follow_symlinks=False):
    for f in list__file:
      s = os.lstat(f ,dir_fd=fd)
      if stat.S_ISREG(s.st_mode): total += s.st_size
  return total

def clecate__run(db ,id ,name__temporary=None ,preview=False ,out=silent):
  if not preview:
    name__temporary ,name__clecated = Operation.list__argument(db ,id)
    id__clecated = Variable.id__of(db ,name__clecated)
  storage__corpus = db.value("SELECT s.id FROM Jizo__storage s JOIN Jizo__session j ON j.storage = s.name")
  log = Log(f"{FUNCTION__CLECATE}  {name__temporary}" + (f"  recorded in {name__clecated}" if not preview else "")
            ,preview=preview ,out=out)
  set__sighted = set()
  byte__freed = 0

  def problem(r ,why):
    log.line("left" ,Place.path__display(r["name"] ,r["path"]) ,why)
    if not preview:
      Operation.problem__record(db ,id ,r["storage"] ,r["path"] ,f"not clecated: {why}")
      db.commit()

  def append(node):
    db.begin()
    Operation.member__append(db ,id__clecated ,Operation.member__next(db ,id__clecated) ,[node] ,id)
    db.commit()

  for member in Variable.list__member(db ,Variable.input__check(db ,name__temporary)):
    node = member[0]
    r = db.row("SELECT n.storage ,n.path ,s.name FROM Jizo__node n JOIN Jizo__storage s ON s.id = n.storage WHERE n.id = ?"
               ,(node,))
    r = dict(r)
    r["path"] = bytes(r["path"])
    display = Place.path__display(r["name"] ,r["path"])
    if not preview and db.value("SELECT 1 FROM Jizo__element WHERE operation = ? AND node = ? AND position = 0" ,(id ,node)):
      log.tally("clecated before this was resumed")
      continue
    if r["storage"] == storage__corpus:
      problem(r ,"it is on the corpus, which holds the session")
      continue
    if r["name"] not in set__sighted:
      Storage.sight(db ,r["name"])
      set__sighted.add(r["name"])
    fpa = Place.fpa__node(r["name"] ,r["path"])
    is__recorded = not preview and Record.is__recorded(db ,id ,node)
    if not is__recorded and Record.operation__clecating(db ,node ,id) is not None:
      log.tally(Record.TAG__CLECATED_BEFORE)
      continue
    if not os.path.lexists(fpa):
      if is__recorded:
        append(node)
        log.line("gone" ,display ,"clecated before this was resumed; recorded as clecated now")
      else:
        problem(r ,"it is not there now")
      continue
    try:
      byte = byte__of(fpa)
      st = os.lstat(fpa)
    except OSError as error:
      problem(r ,f"it cannot be read: {error.strerror}")
      continue
    is__directory = stat.S_ISDIR(st.st_mode)
    text = display + ("/" if is__directory else "")
    if preview:
      log.line("clecated" ,text ,"temporary; it cannot be restored")
      byte__freed += byte
      continue
    if not is__recorded:
      db.begin()
      db.execute("INSERT OR IGNORE INTO Jizo__clecate(operation ,node ,kind ,mode ,modified ,length) VALUES(? ,? ,'temporary' ,? ,? ,?)"
                 ,(id ,node ,st.st_mode ,st.st_mtime_ns ,byte))
      Record.holder__record(db ,id ,r["storage"] ,r["path"])
      db.commit()
    try:
      if is__directory: _git.tree__clecate(fpa)
      else: os.unlink(fpa)
    except _git.ClecateRefused as why:
      problem(r ,str(why))
      continue
    except OSError as error:
      if error.errno == errno.EROFS:
        db.begin()
        db.execute("DELETE FROM Jizo__clecate WHERE operation = ? AND node = ?" ,(id ,node))
        db.commit()
      problem(r ,"the storage is mounted read-only; mount it read-write to clecate" if error.errno == errno.EROFS
              else f"clecating it failed, part way perhaps: {error.strerror}")
      continue
    append(node)
    byte__freed += byte
    log.line("clecated" ,text ,"temporary; it cannot be restored")
  if not preview:
    db.begin()
    Operation.complete(db ,id)
    db.commit()
  log.summary([(byte__freed ,"bytes freed" if not preview else "bytes that would be freed")])


# --------------------------------------------------------------------------------
# resuming: Operation finds the module by the function's name, and calls run

def run(db ,id ,out=silent):
  function = db.value("SELECT function FROM Jizo__operation WHERE id = ?" ,(id,))
  if function == FUNCTION__LS: ls__run(db ,id ,out=out)
  else: clecate__run(db ,id ,out=out)
