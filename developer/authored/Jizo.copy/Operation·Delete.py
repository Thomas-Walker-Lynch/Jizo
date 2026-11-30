# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Operation·Delete - deleting the source's duplicates of accumulator files,
and the directories that leaves empty.

file__delete(classes ,deleted [,preview]) deletes each source file of each
class of the variable classes, the files of part 1, and appends to the
variable deleted a member for each: the file deleted, then its witnesses,
the accumulator files of its class whose digest is its digest. The classes
are to be ones make__class__sha256 made, or make__class__prefix, whose
witnesses are the accumulator files whose start, as long as the source file,
has its digest. A file is deleted only with a
witness: one whose digest has not been read, or that no accumulator file of
its class has the digest of, is left, so classes by length alone delete
nothing their digests do not match. The digests are those
make__class__sha256 read, and the files are not read again: a file changed
since is deleted as it is now. It unlinks each file, so a
symbolic link is removed and not followed, and a directory is refused. It
never deletes on the accumulator storage, which holds the session.

directory__delete_empty(deleted ,name [,preview]) removes each directory a
deletion left empty. deleted is a variable's name, or a list of names, of
records git_project__delete and file__delete appended: the first node of
each member is what was deleted. Working upward from the directory holding
each, it removes the directory when it is empty, then tries the one above,
and so on, up to and not including the storage's root, and appends to the
variable name a member for each directory removed. A directory empty before
any deletion lies above none, and is left, since an empty directory can be
something a person made to be there.

What deleting a node loses is recorded, as Deletion says, before the node
is deleted, so deletion__restore can undo it; each deletion is then
appended, and committed, as soon as it is done, so an interruption leaves
the record as the storage is, and resuming carries on. A node recorded and
then found gone is appended as deleted. Each line of the log saying what
was deleted is followed by the call that undoes it.
What cannot be deleted is left, and why is recorded with the operation as a
problem. With preview, what would be deleted is said, and nothing is
recorded or deleted. The source storage is to be mounted read-write.
"""

import errno ,os ,stat

import Deletion
import importlib
import Place
import Storage
import Variable
import Operation
from Log import Log

_prefix = importlib.import_module("Operation·Prefix")

FUNCTION__FILE = "file__delete"
FUNCTION__DIRECTORY = "directory__delete_empty"


def why__of(error):
  "the reason an OSError gives for leaving a node, for a person to read"
  if error.errno == errno.EROFS: return "the storage is mounted read-only; mount it read-write to delete"
  if error.errno == errno.EISDIR: return "it is a directory now, not a file"
  if error.errno == errno.EBUSY: return "it is in use, a mount point perhaps"
  return f"deleting it failed: {error.strerror}"

def node__row(db ,node):
  return db.row("SELECT n.storage ,n.path ,s.name FROM Jizo__node n JOIN Jizo__storage s ON s.id = n.storage"
                " WHERE n.id = ?" ,(node,))

def storage__session(db):
  return db.value("SELECT s.id FROM Jizo__storage s JOIN Jizo__session j ON j.storage = s.name")


# --------------------------------------------------------------------------------
# file__delete

def file__make(db ,name__classes ,name__deleted ,preview=False):
  """Record the deletion, appending to the variable name__deleted, then run it; with preview, say only."""
  if name__deleted == name__classes:
    raise Operation.OperationError("the record of what is deleted is a variable of its own, not the classes it deletes from")
  id__deleted = Variable.id__of(db ,name__deleted)
  Variable.input__check(db ,name__classes)
  if preview:
    file__run(db ,None ,name__classes ,preview=True)
    return
  db.begin()
  id = Operation.start(db ,FUNCTION__FILE ,id__deleted ,[name__classes ,name__deleted])
  db.commit()
  file__run(db ,id)

def file__run(db ,id ,name__classes=None ,preview=False):
  if not preview:
    name__classes ,name__deleted = Operation.list__argument(db ,id)
    id__deleted = Variable.id__of(db ,name__deleted)
  storage__accumulator = storage__session(db)
  log = Log(f"{FUNCTION__FILE}  {name__classes}" + (f"  recorded in {name__deleted}" if not preview else "")
            ,preview=preview)
  set__sighted = set()
  length__freed = 0

  def problem(r ,why):
    log.line("left" ,Place.path__display(r["name"] ,r["path"]) ,why)
    if not preview:
      Operation.problem__record(db ,id ,r["storage"] ,r["path"] ,f"not deleted: {why}")
      db.commit()

  def append(node ,list__witness):
    db.begin()
    Operation.member__append(db ,id__deleted ,Operation.member__next(db ,id__deleted) ,[node] + list__witness ,id)
    db.commit()

  def digest__of(node):
    return db.value("SELECT value FROM Jizo__sha256 WHERE node = ?" ,(node,))

  for _ ,list__part in Variable.list__member__part(db ,Variable.input__check(db ,name__classes)):
    list__accumulator = list__part[0] if list__part else []
    list__source = list__part[1] if len(list__part) > 1 else []
    if not list__accumulator:
      for node in list__source:
        problem(node__row(db ,node) ,"its class has no accumulator file to witness that its content is kept")
      continue
    for node in list__source:
      r = node__row(db ,node)
      display = Place.path__display(r["name"] ,r["path"])
      digest = digest__of(node)
      length = db.value("SELECT length FROM Jizo__file_metadata WHERE node = ?" ,(node,)) or 0
      list__witness = [n for n in list__accumulator if digest is not None
                       and (digest__of(n) == digest or _prefix.is__witness(db ,n ,length ,digest))]
      if not preview and db.value("SELECT 1 FROM Jizo__element WHERE operation = ? AND node = ? AND position = 0"
                                  ,(id ,node)):
        log.tally("deleted before this was resumed")
        continue
      if r["storage"] == storage__accumulator:
        problem(r ,"it is on the accumulator, which holds the session")
        continue
      if b"//" in bytes(r["path"]):
        log.tally("archive members passed over: archive__thin takes those")
        continue
      if Deletion.operation__deleting(db ,node ,id) is not None:
        log.tally(Deletion.TAG__DELETED_BEFORE)
        continue
      if r["name"] not in set__sighted:
        Storage.sight(db ,r["name"])
        set__sighted.add(r["name"])
      if digest is None:
        problem(r ,"its content's digest has not been read; give file__delete the classes make__class__sha256 made")
        continue
      if not list__witness:
        problem(r ,"no accumulator file of its class has its digest")
        continue
      fpa = Place.fpa__node(r["name"] ,r["path"])
      text__kept = "kept at " + Place.path__display(node__row(db ,list__witness[0])["name"] ,node__row(db ,list__witness[0])["path"])
      if preview:
        if os.path.lexists(fpa):
          log.line("deleted" ,display ,text__kept)
          length__freed += length
        else:
          log.line("gone" ,display ,"not there now")
        continue
      is__recorded = Deletion.is__recorded(db ,id ,node)
      if not is__recorded:
        try:
          db.begin()
          Deletion.file__record(db ,id ,node ,digest)
          Deletion.holder__record(db ,id ,r["storage"] ,r["path"])
          db.commit()
        except Deletion.DeletionError as why:
          db.rollback()
          problem(r ,f"what deleting it would lose cannot be recorded: {why}")
          continue
      try:
        os.unlink(fpa)
      except FileNotFoundError:
        if not is__recorded:
          # gone before this operation recorded it: nothing of it is known to restore
          db.begin()
          db.execute("DELETE FROM Jizo__deletion WHERE operation = ? AND node = ?" ,(id ,node))
          db.commit()
          problem(r ,"it is not there now")
          continue
        append(node ,list__witness)
        log.line("gone" ,display ,"deleted before this was resumed; recorded as deleted now")
        continue
      except OSError as error:
        if not is__recorded:
          db.begin()
          db.execute("DELETE FROM Jizo__deletion WHERE operation = ? AND node = ?" ,(id ,node))
          db.commit()
        problem(r ,why__of(error))
        continue
      append(node ,list__witness)
      length__freed += length
      log.line("deleted" ,display ,text__kept)
      log.note("undo" ,Deletion.undo__text(name__deleted ,r["name"] ,r["path"]))
  if not preview:
    db.begin()
    Operation.complete(db ,id)
    db.commit()
  log.summary([(length__freed ,"bytes freed, by the metadata ls recorded" if not preview else "bytes that would be freed")])
  if not preview and log.count.get("deleted"):
    print(f'to undo all of it: deletion__restore("{name__deleted}" ,"<restored>")')


# --------------------------------------------------------------------------------
# directory__delete_empty

def directory__make(db ,deleted ,name ,preview=False):
  """Record the removal, appending to the variable name, then run it; with preview, say only."""
  list__deleted = [deleted] if isinstance(deleted ,str) else list(deleted)
  if not list__deleted:
    raise Operation.OperationError("give deleted a variable's name, or a list of names")
  if name in list__deleted:
    raise Operation.OperationError("the record of the directories removed is a variable of its own, not one it reads")
  id__variable = Variable.id__of(db ,name)
  for each in list__deleted:
    Variable.input__check(db ,each)
  if preview:
    directory__run(db ,None ,list__deleted ,preview=True)
    return
  db.begin()
  id = Operation.start(db ,FUNCTION__DIRECTORY ,id__variable ,list__deleted + [name])
  db.commit()
  directory__run(db ,id)

def parent__of(path):
  "the path of the directory holding path, b'' for the storage's root"
  return path.rpartition(b"/")[0]

def depth__of(path):
  return path.count(b"/")

def directory__run(db ,id ,list__deleted=None ,preview=False):
  if not preview:
    *list__deleted ,name = Operation.list__argument(db ,id)
    id__variable = Variable.id__of(db ,name)
  storage__accumulator = storage__session(db)
  log = Log(f"{FUNCTION__DIRECTORY}  {', '.join(list__deleted)}" + (f"  into {name}" if not preview else "")
            ,preview=preview)

  # the directories to try: (storage id ,storage name ,path), each holding a deleted node
  candidate = set()
  for each in list__deleted:
    for member in Variable.list__member(db ,Variable.input__check(db ,each)):
      r = node__row(db ,member[0])
      if r["storage"] == storage__accumulator:
        log.line("left" ,Place.path__display(r["name"] ,r["path"]) ,"it is on the accumulator, which holds the session")
        continue
      parent = parent__of(r["path"])
      if parent: candidate.add((r["storage"] ,r["name"] ,parent))
  for name__storage in sorted({c[1] for c in candidate}):
    Storage.sight(db ,name__storage)

  set__removed = set()  # in a preview, the directories that would be removed

  def is__empty_by_preview(fpa ,storage ,path):
    "in a preview, whether the directory would be empty once the ones below it that would be removed are"
    for entry in os.listdir(fpa):
      if (storage ,path + b"/" + entry) not in set__removed: return False
    return True

  def node__of(storage ,path):
    db.begin()
    db.execute("INSERT OR IGNORE INTO Jizo__node(storage ,path) VALUES(? ,?)" ,(storage ,path))
    db.commit()
    return db.value("SELECT id FROM Jizo__node WHERE storage = ? AND path = ?" ,(storage ,path))

  def append(node):
    db.begin()
    if db.value("SELECT 1 FROM Jizo__element WHERE operation = ? AND node = ?" ,(id ,node)) is None:
      Operation.member__append(db ,id__variable ,Operation.member__next(db ,id__variable) ,[node] ,id)
    db.commit()

  def problem(storage ,name__storage ,path ,why):
    log.line("left" ,Place.path__display(name__storage ,path) ,why)
    if not preview:
      Operation.problem__record(db ,id ,storage ,path ,f"not removed: {why}")
      db.commit()

  # deepest first, so each directory is tried after every one below it
  while candidate:
    c = max(candidate ,key=lambda c: (depth__of(c[2]) ,c))
    candidate.discard(c)
    storage ,name__storage ,path = c
    display = Place.path__display(name__storage ,path)
    fpa = Place.fpa__node(name__storage ,path)
    if preview:
      if not os.path.isdir(fpa) or os.path.islink(fpa):
        continue
      if not is__empty_by_preview(fpa ,storage ,path):
        log.tally("directories left, not empty")
        continue
      set__removed.add((storage ,path))
      log.line("deleted" ,display + "/")
    else:
      node = node__of(storage ,path)
      if Deletion.is__recorded(db ,id ,node) and not os.path.lexists(fpa):
        log.line("gone" ,display + "/" ,"deleted before this was resumed; recorded as deleted now")
        append(node)
      else:
        try:
          if next(os.scandir(fpa) ,None) is not None:
            log.tally("directories left, not empty")
            continue
          st = os.lstat(fpa)
          if not stat.S_ISDIR(st.st_mode):
            problem(storage ,name__storage ,path ,"it is not a directory now")
            continue
        except FileNotFoundError:
          log.tally("directories gone already")
          continue
        except OSError as error:
          problem(storage ,name__storage ,path ,why__of(error))
          continue
        db.begin()
        Deletion.directory__record(db ,id ,node ,st)
        Deletion.holder__record(db ,id ,storage ,path)
        db.commit()
        try:
          os.rmdir(fpa)
        except OSError as error:
          db.begin()
          db.execute("DELETE FROM Jizo__deletion WHERE operation = ? AND node = ?" ,(id ,node))
          db.commit()
          if error.errno in (errno.ENOTEMPTY ,errno.EEXIST): log.tally("directories left, not empty")
          else: problem(storage ,name__storage ,path ,why__of(error))
          continue
        append(node)
        log.line("deleted" ,display + "/")
        log.note("undo" ,Deletion.undo__text(name ,name__storage ,path))
    parent = parent__of(path)
    if parent: candidate.add((storage ,name__storage ,parent))
  if not preview:
    db.begin()
    Operation.complete(db ,id)
    db.commit()
  log.summary()
  if not preview and log.count.get("deleted"):
    print(f'to undo all of it: deletion__restore("{name}" ,"<restored>")')


# --------------------------------------------------------------------------------
# resuming: Operation finds the module by the function's name, and calls run

def run(db ,id):
  function = db.value("SELECT function FROM Jizo__operation WHERE id = ?" ,(id,))
  if function == FUNCTION__FILE: file__run(db ,id)
  else: directory__run(db ,id)
