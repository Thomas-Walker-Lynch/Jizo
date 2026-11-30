# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Operation·Class - equivalence classes of accumulator and source files, by
length, then by content.

A class is a member in two parts: part 0, the accumulator's files of the
class, and part 1, the source's. Its key is what its files share: their
length, or their content's SHA-256 digest; the key is read from its files,
not kept apart. Empty files are left out unless make__class__length is
asked for them: every empty file has the same length and the same digest,
and what an empty file means is in its name or its place, which a class
does not show.

make__class__length(accumulator ,source ,name [,empty]) appends to the
variable name a class for each length, other than 0, at which both the file
metadata list accumulator and the file metadata list source have files; with
empty, length 0 makes a class too, of the empty files, every one of which
has the same content as every other. A length the
accumulator has no file of makes no class: no source file of it can be in
the accumulator. It reads the metadata ls recorded and no file, so it is
quick, and is done in one transaction: an interruption leaves nothing
appended, and resuming it does the whole of it again. A node in both lists
is counted in the accumulator's part alone.

make__class__sha256(classes ,name) splits each class of the variable
classes, as make__class__length makes, by the SHA-256 digest of its files'
content, and appends to the variable name a class for each digest of an
accumulator file of it that a source file of it also has: the accumulator's
files with that digest, then the source's. A digest no source file has
makes no class. It reads every file of the classes, the long work, in two
steps. First each file's digest is read, or taken from Jizo__sha256 when the
file has not changed since it was read, and kept, committed in batches; an
interruption keeps the digests read so far, and resuming reads only those
left. Then the classes are made, in one transaction. A file that cannot be
read, or has vanished, is recorded as a problem of the operation and left
out. The classes come largest first, as space is what is short.

make__class__exclude(classes ,exclude ,name) appends to the variable name
each member of the variable classes with the nodes of exclude taken out:
each node that is a node of exclude, or lies under one, on the same
storage. exclude is a variable's name, or a list of names, such as the git
project lists ls_git_project makes, a project being a directory: its whole
tree is taken out, .git with it. A member is kept only when each part it had
keeps a node, so a class that loses all its accumulator files, or all its
source files, is dropped. It reads no file, and is done in one transaction.
"""

import os

import Place
import Storage
import Variable
import Operation
import Digest
from Log import Log

FUNCTION__LENGTH = "make__class__length"
FUNCTION__SHA256 = "make__class__sha256"
FUNCTION__EXCLUDE = "make__class__exclude"


def count__text(count ,noun):
  return f"{count} {noun}" + ("" if count == 1 else "s")


# --------------------------------------------------------------------------------
# make__class__length

def length__make(db ,name__accumulator ,name__source ,name ,empty=False):
  id__variable = Variable.id__of(db ,name)
  for each in (name__accumulator ,name__source):
    Variable.input__check(db ,each)
  db.begin()
  id = Operation.start(db ,FUNCTION__LENGTH ,id__variable ,[name__accumulator ,name__source ,name] + (["empty"] if empty else []))
  db.commit()
  length__run(db ,id)

def by_length(db ,id__input ,is__empty=False):
  "length -> the nodes of the variable of that length, other than 0 unless is__empty, in storage and path order"
  found = {}
  for r in db.rows(f"SELECT DISTINCT v.node ,m.length FROM ({Variable.SQL__VALUE}) v"
                   " JOIN Jizo__node n ON n.id = v.node JOIN Jizo__file_metadata m ON m.node = v.node"
                   f" WHERE m.length {'>=' if is__empty else '>'} 0 ORDER BY n.storage ,n.path" ,(id__input,)):
    found.setdefault(r["length"] ,[]).append(r["node"])
  return found

def length__run(db ,id):
  name__accumulator ,name__source ,name ,*rest = Operation.list__argument(db ,id)
  is__empty = rest == ["empty"]
  id__variable = Variable.id__of(db ,name)
  log = Log(f"{FUNCTION__LENGTH}  accumulator {name__accumulator}  source {name__source}  into {name}"
            + ("  (empty files too)" if is__empty else ""))
  accumulator = by_length(db ,Variable.input__check(db ,name__accumulator) ,is__empty)
  source = by_length(db ,Variable.input__check(db ,name__source) ,is__empty)
  db.begin()
  try:
    db.execute("DELETE FROM Jizo__element WHERE operation = ?" ,(id,))
    member = Operation.member__next(db ,id__variable)
    count = {"class": 0 ,"accumulator": 0 ,"source": 0}
    for length in sorted(set(accumulator) & set(source) ,reverse=True):
      set__accumulator = set(accumulator[length])
      list__source = [n for n in source[length] if n not in set__accumulator]
      if not list__source: continue
      Operation.member__append_part(db ,id__variable ,member ,[accumulator[length] ,list__source] ,id)
      member += 1
      count["class"] += 1
      count["accumulator"] += len(accumulator[length])
      count["source"] += len(list__source)
    Operation.complete(db ,id)
    db.commit()
  except KeyboardInterrupt:
    db.rollback()
    log.line("interrupted" ,f"{FUNCTION__LENGTH} into {name}" ,f"nothing appended; carry it on with Variable.resume({name!r})")
    log.summary()
    return
  except BaseException:
    db.rollback()
    raise
  log.summary([
    (sum(len(v) for v in source.values()) ,f"source files{'' if is__empty else ', not empty,'} in {name__source}")
    ,(count["class"] ,f"lengths both have: classes appended to {name}")
    ,(count["source"] ,"source files in them")
    ,(count["accumulator"] ,"accumulator files in them")
  ])


# --------------------------------------------------------------------------------
# make__class__sha256

def sha256__make(db ,name__classes ,name):
  id__variable = Variable.id__of(db ,name)
  Variable.input__check(db ,name__classes)
  db.begin()
  id = Operation.start(db ,FUNCTION__SHA256 ,id__variable ,[name__classes ,name])
  db.commit()
  sha256__run(db ,id)

def sha256__run(db ,id):
  name__classes ,name = Operation.list__argument(db ,id)
  id__variable = Variable.id__of(db ,name)
  list__class = [list__part for _ ,list__part in Variable.list__member__part(db ,Variable.input__check(db ,name__classes))]
  log = Log(f"{FUNCTION__SHA256}  {name__classes}  into {name}")
  set__sighted = set()

  def row(node):
    return db.row("SELECT n.storage ,n.path ,s.name FROM Jizo__node n JOIN Jizo__storage s ON s.id = n.storage WHERE n.id = ?"
                  ,(node,))

  # first, each file's digest, read or kept; an interruption keeps those read
  digest = {}
  count__byte = 0
  db.begin()
  try:
    for list__part in list__class:
      if len(list__part) != 2:
        raise Operation.OperationError(f"{name__classes} holds a member that is not a class of two parts, as"
                                       f" {FUNCTION__LENGTH} makes")
      for node in list__part[0] + list__part[1]:
        if node in digest: continue
        r = row(node)
        if r["name"] not in set__sighted:
          Storage.sight(db ,r["name"])
          set__sighted.add(r["name"])
        fpa = Place.fpa__node(r["name"] ,r["path"])
        try:
          digest[node] ,is__read = Digest.digest__current(db ,node ,fpa)
        except (Digest.DigestError ,OSError) as error:
          why = error.strerror if isinstance(error ,OSError) and error.strerror else str(error)
          Operation.problem__record(db ,id ,r["storage"] ,r["path"] ,f"its digest cannot be read: {why}")
          log.error(Place.path__display(r["name"] ,r["path"]) ,why)
          digest[node] = None
          continue
        if is__read:
          log.tally("files read")
          count__byte += os.lstat(fpa).st_size
        else:
          log.tally("digests kept from before")
        if log.is__progress_due():
          log.progress(f"{count__byte} bytes read")
        db.commit__due()
    db.commit()
  except KeyboardInterrupt:
    db.commit()
    log.line("interrupted" ,f"{FUNCTION__SHA256} into {name}"
             ,f"the digests read are kept; carry it on with Variable.resume({name!r})")
    log.summary()
    return
  except BaseException:
    db.commit()
    raise

  # then the classes, in one transaction
  db.begin()
  try:
    db.execute("DELETE FROM Jizo__element WHERE operation = ?" ,(id,))
    member = Operation.member__next(db ,id__variable)
    count = {"class": 0 ,"source": 0}
    for list__accumulator ,list__source in list__class:
      by_digest = {}
      for node in list__accumulator:
        if digest.get(node) is not None: by_digest.setdefault(digest[node] ,([] ,[]))[0].append(node)
      for node in list__source:
        if digest.get(node) in by_digest: by_digest[digest[node]][1].append(node)
      for value in sorted(by_digest):
        part__accumulator ,part__source = by_digest[value]
        if not part__source: continue
        Operation.member__append_part(db ,id__variable ,member ,[part__accumulator ,part__source] ,id)
        member += 1
        count["class"] += 1
        count["source"] += len(part__source)
    Operation.complete(db ,id)
    db.commit()
  except KeyboardInterrupt:
    db.rollback()
    log.line("interrupted" ,f"{FUNCTION__SHA256} into {name}"
             ,f"the digests read are kept; carry it on with Variable.resume({name!r})")
    log.summary()
    return
  except BaseException:
    db.rollback()
    raise
  log.summary([
    (count["class"] ,f"digests both have: classes appended to {name}")
    ,(count["source"] ,"source files whose content an accumulator file has")
  ])


# --------------------------------------------------------------------------------
# make__class__exclude

def exclude__make(db ,name__classes ,exclude ,name):
  id__variable = Variable.id__of(db ,name)
  list__exclude = [exclude] if isinstance(exclude ,str) else list(exclude)
  if not list__exclude:
    raise Operation.OperationError("give exclude a variable's name, or a list of names")
  for each in [name__classes] + list__exclude:
    Variable.input__check(db ,each)
  db.begin()
  id = Operation.start(db ,FUNCTION__EXCLUDE ,id__variable ,[name__classes] + list__exclude + [name])
  db.commit()
  exclude__run(db ,id)

def exclude__run(db ,id):
  name__classes ,*list__exclude ,name = Operation.list__argument(db ,id)
  id__variable = Variable.id__of(db ,name)
  log = Log(f"{FUNCTION__EXCLUDE}  {name__classes}  excluding {', '.join(list__exclude)}  into {name}")
  # the excluded paths, by storage
  excluded = {}
  for each in list__exclude:
    for r in db.execute(f"SELECT n.storage ,n.path FROM ({Variable.SQL__VALUE}) v JOIN Jizo__node n ON n.id = v.node"
                        ,(Variable.input__check(db ,each),)):
      excluded.setdefault(r["storage"] ,set()).add(r["path"])

  def is__excluded(node):
    r = db.row("SELECT storage ,path FROM Jizo__node WHERE id = ?" ,(node,))
    set__path = excluded.get(r["storage"])
    if not set__path: return False
    path = r["path"]
    while True:
      if path in set__path: return True
      if b"/" not in path: return False
      path = path.rsplit(b"/" ,1)[0]

  list__member = Variable.list__member__part(db ,Variable.input__check(db ,name__classes))
  db.begin()
  try:
    db.execute("DELETE FROM Jizo__element WHERE operation = ?" ,(id,))
    member = Operation.member__next(db ,id__variable)
    count = {"kept": 0 ,"dropped": 0 ,"node": 0}
    for _ ,list__part in list__member:
      list__part__kept = [[n for n in part if not is__excluded(n)] for part in list__part]
      count["node"] += sum(len(p) for p in list__part) - sum(len(p) for p in list__part__kept)
      if any(not part for part in list__part__kept):
        count["dropped"] += 1
        continue
      Operation.member__append_part(db ,id__variable ,member ,list__part__kept ,id)
      member += 1
      count["kept"] += 1
    Operation.complete(db ,id)
    db.commit()
  except KeyboardInterrupt:
    db.rollback()
    log.line("interrupted" ,f"{FUNCTION__EXCLUDE} into {name}" ,f"nothing appended; carry it on with Variable.resume({name!r})")
    log.summary()
    return
  except BaseException:
    db.rollback()
    raise
  log.summary([
    (count["node"] ,"nodes taken out")
    ,(count["dropped"] ,"members dropped, a part left empty")
    ,(count["kept"] ,f"members appended to {name}")
  ])


# --------------------------------------------------------------------------------
# resuming

def run(db ,id):
  function = db.value("SELECT function FROM Jizo__operation WHERE id = ?" ,(id,))
  if function == FUNCTION__LENGTH: length__run(db ,id)
  elif function == FUNCTION__EXCLUDE: exclude__run(db ,id)
  else: sha256__run(db ,id)
