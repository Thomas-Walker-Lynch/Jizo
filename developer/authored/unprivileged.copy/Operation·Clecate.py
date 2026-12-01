# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Operation·Clecate - clecating the retired archive's duplicates of corpus files,
and the directories that leaves empty.

file__clecate(classes ,clecated [,preview]) clecates each retired file of each
class of the variable classes, the files of part 1, and appends to the
variable clecated a member for each: the file clecated, then its representatives,
the corpus files of its class whose digest is its digest. The classes
are to be ones make__class__sha256 made, or make__class__prefix, whose
representatives are the corpus files whose start, as long as the retired file,
has its digest. A file is clecated only with a
representative: one whose digest has not been read, or that no corpus file of
its class has the digest of, is left, so classes by length alone clecate
nothing their digests do not match. The digests are those
make__class__sha256 read, and the files are not read again: a file changed
since is clecated as it is now. It unlinks each file, so a
symbolic link is removed and not followed, and a directory is refused. It
never clecates on the corpus storage, which holds the session.

directory__clecate_empty(clecated ,name [,preview]) removes each directory a
clecate left empty. clecated is a variable's name, or a list of names, of
records git_project__clecate and file__clecate appended: the first node of
each member is what was clecated. Working upward from the directory holding
each, it removes the directory when it is empty, then tries the one above,
and so on, up to and not including the storage's root, and appends to the
variable name a member for each directory removed. A directory empty before
any clecate lies above none, and is left, since an empty directory can be
something a person made to be there.

What clecating a node loses is recorded, as Clecate says, before the node
is clecated, so Archive.Record.restore can undo it; each clecate is then
appended, and committed, as soon as it is done, so an interruption leaves
the record as the storage is, and resuming carries on. A node recorded and
then found gone is appended as clecated. Each line of the log saying what
was clecated is followed by the call that undoes it.
What cannot be clecated is left, and why is recorded with the operation as a
problem. With preview, what would be clecated is said, and nothing is
recorded or clecated. The retired storage is to be mounted read-write.
"""

import errno ,os ,stat

import Record
import importlib
import Place
import Storage
import Variable
import Operation
from Log import Log ,silent

_prefix = importlib.import_module("Operation·Prefix")

FUNCTION__FILE = "file__clecate"
FUNCTION__DIRECTORY = "directory__clecate_empty"


def why__of(error):
  "the reason an OSError gives for leaving a node, for a person to read"
  if error.errno == errno.EROFS: return "the storage is mounted read-only; mount it read-write to clecate"
  if error.errno == errno.EISDIR: return "it is a directory now, not a file"
  if error.errno == errno.EBUSY: return "it is in use, a mount point perhaps"
  return f"clecating it failed: {error.strerror}"

def node__row(db ,node):
  return db.row("SELECT n.storage ,n.path ,s.name FROM Jizo__node n JOIN Jizo__storage s ON s.id = n.storage"
                " WHERE n.id = ?" ,(node,))

def storage__session(db):
  return db.value("SELECT s.id FROM Jizo__storage s JOIN Jizo__session j ON j.storage = s.name")


# --------------------------------------------------------------------------------
# file__clecate

def file__make(db ,name__classes ,name__clecated ,preview=False ,out=silent):
  """Record the clecate, appending to the variable name__clecated, then run it; with preview, say only."""
  if name__clecated == name__classes:
    raise Operation.OperationError("the record of what is clecated is a variable of its own, not the classes it clecates from")
  id__clecated = Variable.id__of(db ,name__clecated)
  Variable.input__check(db ,name__classes)
  if preview:
    file__run(db ,None ,name__classes ,preview=True ,out=out)
    return
  db.begin()
  id = Operation.start(db ,FUNCTION__FILE ,id__clecated ,[name__classes ,name__clecated])
  db.commit()
  file__run(db ,id ,out=out)

def file__run(db ,id ,name__classes=None ,preview=False ,out=silent):
  if not preview:
    name__classes ,name__clecated = Operation.list__argument(db ,id)
    id__clecated = Variable.id__of(db ,name__clecated)
  storage__corpus = storage__session(db)
  log = Log(f"{FUNCTION__FILE}  {name__classes}" + (f"  recorded in {name__clecated}" if not preview else "")
            ,preview=preview ,out=out)
  set__sighted = set()
  length__freed = 0

  def problem(r ,why):
    log.line("left" ,Place.path__display(r["name"] ,r["path"]) ,why)
    if not preview:
      Operation.problem__record(db ,id ,r["storage"] ,r["path"] ,f"not clecated: {why}")
      db.commit()

  def append(node ,list__representative):
    db.begin()
    Operation.member__append(db ,id__clecated ,Operation.member__next(db ,id__clecated) ,[node] + list__representative ,id)
    db.commit()

  def digest__of(node):
    return db.value("SELECT value FROM Jizo__sha256 WHERE node = ?" ,(node,))

  for _ ,list__part in Variable.list__member__part(db ,Variable.input__check(db ,name__classes)):
    list__corpus = list__part[0] if list__part else []
    list__retired = list__part[1] if len(list__part) > 1 else []
    if not list__corpus:
      for node in list__retired:
        problem(node__row(db ,node) ,"its class has no corpus file to representative that its content is kept")
      continue
    for node in list__retired:
      r = node__row(db ,node)
      display = Place.path__display(r["name"] ,r["path"])
      digest = digest__of(node)
      length = db.value("SELECT length FROM Jizo__file_metadata WHERE node = ?" ,(node,)) or 0
      list__representative = [n for n in list__corpus if digest is not None
                       and (digest__of(n) == digest or _prefix.is__representative(db ,n ,length ,digest))]
      if not preview and db.value("SELECT 1 FROM Jizo__element WHERE operation = ? AND node = ? AND position = 0"
                                  ,(id ,node)):
        log.tally("clecated before this was resumed")
        continue
      if r["storage"] == storage__corpus:
        problem(r ,"it is on the corpus, which holds the session")
        continue
      if b"//" in bytes(r["path"]):
        log.tally("archive members passed over: archive__thin takes those")
        continue
      if Record.operation__clecating(db ,node ,id) is not None:
        log.tally(Record.TAG__CLECATED_BEFORE)
        continue
      if r["name"] not in set__sighted:
        Storage.sight(db ,r["name"])
        set__sighted.add(r["name"])
      if digest is None:
        problem(r ,"its content's digest has not been read; give file__clecate the classes make__class__sha256 made")
        continue
      if not list__representative:
        problem(r ,"no corpus file of its class has its digest")
        continue
      fpa = Place.fpa__node(r["name"] ,r["path"])
      text__kept = "kept at " + Place.path__display(node__row(db ,list__representative[0])["name"] ,node__row(db ,list__representative[0])["path"])
      if preview:
        if os.path.lexists(fpa):
          log.line("clecated" ,display ,text__kept)
          length__freed += length
        else:
          log.line("gone" ,display ,"not there now")
        continue
      is__recorded = Record.is__recorded(db ,id ,node)
      if not is__recorded:
        try:
          db.begin()
          Record.file__record(db ,id ,node ,digest)
          Record.holder__record(db ,id ,r["storage"] ,r["path"])
          db.commit()
        except Record.ClecateError as why:
          db.rollback()
          problem(r ,f"what clecating it would lose cannot be recorded: {why}")
          continue
      try:
        os.unlink(fpa)
      except FileNotFoundError:
        if not is__recorded:
          # gone before this operation recorded it: nothing of it is known to restore
          db.begin()
          db.execute("DELETE FROM Jizo__clecate WHERE operation = ? AND node = ?" ,(id ,node))
          db.commit()
          problem(r ,"it is not there now")
          continue
        append(node ,list__representative)
        log.line("gone" ,display ,"clecated before this was resumed; recorded as clecated now")
        continue
      except OSError as error:
        if not is__recorded:
          db.begin()
          db.execute("DELETE FROM Jizo__clecate WHERE operation = ? AND node = ?" ,(id ,node))
          db.commit()
        problem(r ,why__of(error))
        continue
      append(node ,list__representative)
      length__freed += length
      log.line("clecated" ,display ,f"record {Record.record__text(id ,node)}; {text__kept}")
  if not preview:
    db.begin()
    Operation.complete(db ,id)
    db.commit()
  log.summary([(length__freed ,"bytes freed, by the metadata ls recorded" if not preview else "bytes that would be freed")])
  if not preview and log.count.get("clecated"):
    out(Record.hint__text(name__clecated))


# --------------------------------------------------------------------------------
# directory__clecate_empty

def directory__make(db ,clecated ,name ,preview=False ,out=silent):
  """Record the removal, appending to the variable name, then run it; with preview, say only."""
  list__clecated = [clecated] if isinstance(clecated ,str) else list(clecated)
  if not list__clecated:
    raise Operation.OperationError("give clecated a variable's name, or a list of names")
  if name in list__clecated:
    raise Operation.OperationError("the record of the directories removed is a variable of its own, not one it reads")
  id__variable = Variable.id__of(db ,name)
  for each in list__clecated:
    Variable.input__check(db ,each)
  if preview:
    directory__run(db ,None ,list__clecated ,preview=True ,out=out)
    return
  db.begin()
  id = Operation.start(db ,FUNCTION__DIRECTORY ,id__variable ,list__clecated + [name])
  db.commit()
  directory__run(db ,id ,out=out)

def parent__of(path):
  "the path of the directory holding path, b'' for the storage's root"
  return path.rpartition(b"/")[0]

def depth__of(path):
  return path.count(b"/")

def directory__run(db ,id ,list__clecated=None ,preview=False ,out=silent):
  if not preview:
    *list__clecated ,name = Operation.list__argument(db ,id)
    id__variable = Variable.id__of(db ,name)
  storage__corpus = storage__session(db)
  log = Log(f"{FUNCTION__DIRECTORY}  {', '.join(list__clecated)}" + (f"  into {name}" if not preview else "")
            ,preview=preview ,out=out)

  # the directories to try: (storage id ,storage name ,path), each holding a clecated node
  candidate = set()
  for each in list__clecated:
    for member in Variable.list__member(db ,Variable.input__check(db ,each)):
      r = node__row(db ,member[0])
      if r["storage"] == storage__corpus:
        log.line("left" ,Place.path__display(r["name"] ,r["path"]) ,"it is on the corpus, which holds the session")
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
      log.line("clecated" ,display + "/")
    else:
      node = node__of(storage ,path)
      if Record.is__recorded(db ,id ,node) and not os.path.lexists(fpa):
        log.line("gone" ,display + "/" ,"clecated before this was resumed; recorded as clecated now")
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
        Record.directory__record(db ,id ,node ,st)
        Record.holder__record(db ,id ,storage ,path)
        db.commit()
        try:
          os.rmdir(fpa)
        except OSError as error:
          db.begin()
          db.execute("DELETE FROM Jizo__clecate WHERE operation = ? AND node = ?" ,(id ,node))
          db.commit()
          if error.errno in (errno.ENOTEMPTY ,errno.EEXIST): log.tally("directories left, not empty")
          else: problem(storage ,name__storage ,path ,why__of(error))
          continue
        append(node)
        log.line("clecated" ,display + "/" ,f"record {Record.record__text(id ,node)}")
    parent = parent__of(path)
    if parent: candidate.add((storage ,name__storage ,parent))
  if not preview:
    db.begin()
    Operation.complete(db ,id)
    db.commit()
  log.summary()
  if not preview and log.count.get("clecated"):
    out(Record.hint__text(name))


# --------------------------------------------------------------------------------
# resuming: Operation finds the module by the function's name, and calls run

def run(db ,id ,out=silent):
  function = db.value("SELECT function FROM Jizo__operation WHERE id = ?" ,(id,))
  if function == FUNCTION__FILE: file__run(db ,id ,out=out)
  else: directory__run(db ,id ,out=out)
