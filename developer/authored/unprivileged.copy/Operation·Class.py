# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Operation·Class - equivalence classes of corpus and retired files, by
length, then by content.

A class is a member in two parts: part 0, the corpus's files of the
class, and part 1, the retired archive's. Its key is what its files share: their
length, or their content's SHA-256 digest; the key is read from its files,
not kept apart. Empty files are left out unless make__class__length is
asked for them: every empty file has the same length and the same digest,
and what an empty file means is in its name or its place, which a class
does not show.

make__class__length(corpus ,retired ,name [,empty] [,exclude_corpus]) appends to the
variable name a class for each length, other than 0, at which both the file
metadata list corpus and the file metadata list retired have files; with
empty, length 0 makes a class too, of the empty files, every one of which
has the same content as every other. A length the
corpus has no file of makes no class: no retired file of it can be in
the corpus. exclude_corpus is a variable's name, or a list of names, whose
nodes, and those under them, are left out of the corpus's files, such as
the corpus's trash and caches: a file in one is no representative, and a
cache churns, so its files would be read only to be taken out after. It
reads the metadata ls recorded and no file, so it is quick, and is done in
one transaction: an interruption leaves nothing appended, and resuming it
does the whole of it again. A node in both lists is counted in the
corpus's part alone.

make__class__sha256(classes ,name) splits each class of the variable
classes, as make__class__length makes, by the SHA-256 digest of its files'
content, and appends to the variable name a class for each digest of an
corpus file of it that a retired file of it also has: the corpus's
files with that digest, then the retired archive's. A digest no retired file has
makes no class. It reads every file of the classes, the long work, in two
steps. First each file's digest is read, or taken from Jizo__sha256 when the
file has not changed since it was read, and kept, committed in batches; an
interruption keeps the digests read so far, and resuming reads only those
left. Then the classes are made, in one transaction. A file that cannot be
read, or has vanished, is recorded as a problem of the operation and left
out, but for a corpus file gone since it was listed: the corpus is in use,
its files come and go, and one gone is no representative, so it is
counted, not reported. The classes come largest first, as space is what is
short.

make__class__exclude(classes ,exclude ,name) appends to the variable name
each member of the variable classes with the nodes of exclude taken out:
each node that is a node of exclude, or lies under one, on the same
storage. exclude is a variable's name, or a list of names, such as the git
project lists ls_git_project makes, a project being a directory: its whole
tree is taken out, .git with it. A member is kept only when each part it had
keeps a node, so a class that loses all its corpus files, or all its
retired files, is dropped. It reads no file, and is done in one transaction.
"""

import os

import Place
import Storage
import Variable
import Operation
import Digest
from Log import Log ,silent

FUNCTION__LENGTH = "make__class__length"
FUNCTION__SHA256 = "make__class__sha256"
TAG__CORPUS_GONE = "corpus files gone since they were listed"
FUNCTION__EXCLUDE = "make__class__exclude"


def count__text(count ,noun):
  return f"{count} {noun}" + ("" if count == 1 else "s")


# --------------------------------------------------------------------------------
# make__class__length

def list__of(value):
  return [] if value is None else ([value] if isinstance(value ,str) else list(value))

def length__make(db ,name__corpus ,name__retired ,name ,empty=False ,exclude_corpus=None ,out=silent):
  id__variable = Variable.id__of(db ,name)
  list__exclude_corpus = list__of(exclude_corpus)
  for each in [name__corpus ,name__retired] + list__exclude_corpus:
    Variable.input__check(db ,each)
  # the arguments: the three, 'empty' when asked, then 'corpus' and the corpus's exclusions
  db.begin()
  id = Operation.start(db ,FUNCTION__LENGTH ,id__variable ,[name__corpus ,name__retired ,name] + (["empty"] if empty else [])
                       + (["corpus"] + list__exclude_corpus if list__exclude_corpus else []))
  db.commit()
  length__run(db ,id ,out=out)

def excluded__of(db ,list__name):
  "storage -> the set of paths of the nodes of the variables named"
  found = {}
  for each in list__name:
    for r in db.execute(f"SELECT n.storage ,n.path FROM ({Variable.SQL__VALUE}) v JOIN Jizo__node n ON n.id = v.node"
                        ,(Variable.input__check(db ,each),)):
      found.setdefault(r["storage"] ,set()).add(bytes(r["path"]))
  return found

def is__under(excluded ,storage ,path):
  "whether path, on storage, is a path of excluded or lies under one"
  set__path = excluded.get(storage)
  while set__path:
    if path in set__path: return True
    if b"/" not in path: return False
    path = path.rpartition(b"/")[0]
  return False

def by_length(db ,id__input ,is__empty=False ,excluded=None):
  """
  (length -> the nodes of the variable of that length, other than 0 unless
  is__empty, in storage and path order ,the count of nodes left out, being
  under a path of excluded, a dictionary as excluded__of makes)
  """
  found = {}
  count__excluded = 0
  for r in db.rows(f"SELECT DISTINCT v.node ,m.length ,n.storage ,n.path FROM ({Variable.SQL__VALUE}) v"
                   " JOIN Jizo__node n ON n.id = v.node JOIN Jizo__file_metadata m ON m.node = v.node"
                   f" WHERE m.length {'>=' if is__empty else '>'} 0 ORDER BY n.storage ,n.path" ,(id__input,)):
    if excluded and is__under(excluded ,r["storage"] ,bytes(r["path"])):
      count__excluded += 1
      continue
    found.setdefault(r["length"] ,[]).append(r["node"])
  return found ,count__excluded

def length__run(db ,id ,out=silent):
  name__corpus ,name__retired ,name ,*rest = Operation.list__argument(db ,id)
  i = rest.index("corpus") if "corpus" in rest else len(rest)
  is__empty = "empty" in rest[:i]
  list__exclude_corpus = rest[i + 1:]
  id__variable = Variable.id__of(db ,name)
  log = Log(f"{FUNCTION__LENGTH}  corpus {name__corpus}  retired {name__retired}  into {name}"
            + ("  (empty files too)" if is__empty else "")
            + (f"  excluding from the corpus {', '.join(list__exclude_corpus)}" if list__exclude_corpus else "") ,out=out)
  corpus ,count__excluded = by_length(db ,Variable.input__check(db ,name__corpus) ,is__empty
                                      ,excluded__of(db ,list__exclude_corpus))
  retired ,_ = by_length(db ,Variable.input__check(db ,name__retired) ,is__empty)
  db.begin()
  try:
    db.execute("DELETE FROM Jizo__element WHERE operation = ?" ,(id,))
    member = Operation.member__next(db ,id__variable)
    count = {"class": 0 ,"corpus": 0 ,"retired": 0}
    for length in sorted(set(corpus) & set(retired) ,reverse=True):
      set__corpus = set(corpus[length])
      list__retired = [n for n in retired[length] if n not in set__corpus]
      if not list__retired: continue
      Operation.member__append_part(db ,id__variable ,member ,[corpus[length] ,list__retired] ,id)
      member += 1
      count["class"] += 1
      count["corpus"] += len(corpus[length])
      count["retired"] += len(list__retired)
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
    (sum(len(v) for v in retired.values()) ,f"retired files{'' if is__empty else ', not empty,'} in {name__retired}")]
    + ([(count__excluded ,f"corpus files left out, under {', '.join(list__exclude_corpus)}")] if list__exclude_corpus else [])
    + [(count["class"] ,f"lengths both have: classes appended to {name}")
    ,(count["retired"] ,"retired files in them")
    ,(count["corpus"] ,"corpus files in them")
  ])


# --------------------------------------------------------------------------------
# make__class__sha256

def sha256__make(db ,name__classes ,name ,out=silent):
  id__variable = Variable.id__of(db ,name)
  Variable.input__check(db ,name__classes)
  db.begin()
  id = Operation.start(db ,FUNCTION__SHA256 ,id__variable ,[name__classes ,name])
  db.commit()
  sha256__run(db ,id ,out=out)

def sha256__run(db ,id ,out=silent):
  name__classes ,name = Operation.list__argument(db ,id)
  id__variable = Variable.id__of(db ,name)
  list__class = [list__part for _ ,list__part in Variable.list__member__part(db ,Variable.input__check(db ,name__classes))]
  log = Log(f"{FUNCTION__SHA256}  {name__classes}  into {name}" ,out=out)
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
      set__corpus = set(list__part[0])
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
          digest[node] = None
          if node in set__corpus and Digest.is__gone(error):
            log.tally(TAG__CORPUS_GONE)
            continue
          why = error.strerror if isinstance(error ,OSError) and error.strerror else str(error)
          Operation.problem__record(db ,id ,r["storage"] ,r["path"] ,f"its digest cannot be read: {why}")
          log.error(Place.path__display(r["name"] ,r["path"]) ,why)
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
    count = {"class": 0 ,"retired": 0}
    for list__corpus ,list__retired in list__class:
      by_digest = {}
      for node in list__corpus:
        if digest.get(node) is not None: by_digest.setdefault(digest[node] ,([] ,[]))[0].append(node)
      for node in list__retired:
        if digest.get(node) in by_digest: by_digest[digest[node]][1].append(node)
      for value in sorted(by_digest):
        part__corpus ,part__retired = by_digest[value]
        if not part__retired: continue
        Operation.member__append_part(db ,id__variable ,member ,[part__corpus ,part__retired] ,id)
        member += 1
        count["class"] += 1
        count["retired"] += len(part__retired)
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
    ,(count["retired"] ,"retired files whose content a corpus file has")
  ])


# --------------------------------------------------------------------------------
# make__class__exclude

def exclude__make(db ,name__classes ,exclude ,name ,out=silent):
  id__variable = Variable.id__of(db ,name)
  list__exclude = [exclude] if isinstance(exclude ,str) else list(exclude)
  if not list__exclude:
    raise Operation.OperationError("give exclude a variable's name, or a list of names")
  for each in [name__classes] + list__exclude:
    Variable.input__check(db ,each)
  db.begin()
  id = Operation.start(db ,FUNCTION__EXCLUDE ,id__variable ,[name__classes] + list__exclude + [name])
  db.commit()
  exclude__run(db ,id ,out=out)

def exclude__run(db ,id ,out=silent):
  name__classes ,*list__exclude ,name = Operation.list__argument(db ,id)
  id__variable = Variable.id__of(db ,name)
  log = Log(f"{FUNCTION__EXCLUDE}  {name__classes}  excluding {', '.join(list__exclude)}  into {name}" ,out=out)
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

def run(db ,id ,out=silent):
  function = db.value("SELECT function FROM Jizo__operation WHERE id = ?" ,(id,))
  if function == FUNCTION__LENGTH: length__run(db ,id ,out=out)
  elif function == FUNCTION__EXCLUDE: exclude__run(db ,id ,out=out)
  else: sha256__run(db ,id ,out=out)
