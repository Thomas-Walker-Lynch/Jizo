# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Operation·Prefix - retired files the corpus holds an extended version
of: older copies of files that are only appended to.

A mailbox file, or a log, grows by having more appended. A retired copy whose
content is the start of a corpus file of the same name is an older
version of it: everything it holds, the corpus file holds, and the
corpus file holds more.

make__class__prefix(corpus ,retired ,name [,exclude]
[,exclude_corpus]) appends to the
variable name a class for each file of the file metadata list retired, other
than an empty one, whose content is a prefix of a corpus file of the
same file name and greater length, in the file metadata list corpus:
part 0 the corpus files it is a prefix of, part 1 the retired file.
exclude is a variable's name, or a list of names, whose nodes, and those
under them, are left out of retired, such as the digest classes, whose
retired files are duplicates file__clecate clecates. exclude_corpus is
the same for corpus, such as the corpus's trash, which is no
representative.

The candidates are found by name and length from the metadata ls recorded;
then the retired file's digest is read, and the digest of as many bytes of
the start of each candidate, and kept in Jizo__sha256_prefix, so each is
read once: an interruption keeps those read, and resuming reads only those
left. A file that cannot be read is recorded as a problem of the operation,
but for a corpus file gone since it was listed, which is counted: the
corpus is in use, and its files come and go.
The classes are made in one transaction, at the end.

file__clecate takes these classes as it takes make__class__sha256's: a
representative of a retired file is a corpus file whose start, as long as the
retired file, has the retired file's digest; and Archive.Record.restore copies
that start back.
"""

import hashlib ,os ,stat

import Digest
import Place
import Storage
import Variable
import Operation
from Log import Log ,silent

FUNCTION = "make__class__prefix"
BYTE__CHUNK = 1 << 20


def prefix__read(fpa ,length):
  "the SHA-256 digest of the first length bytes of the regular file at fpa, and its modification time; None when shorter"
  fd = os.open(fpa ,os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
  try:
    st = os.fstat(fd)
    if not stat.S_ISREG(st.st_mode):
      raise Digest.DigestError("it is not a regular file")
    h = hashlib.sha256()
    left = length
    with os.fdopen(fd ,"rb" ,buffering=0 ,closefd=False) as f:
      while left > 0:
        chunk = f.read(min(left ,BYTE__CHUNK))
        if not chunk: return None ,st.st_mtime_ns
        h.update(chunk)
        left -= len(chunk)
  finally:
    os.close(fd)
  return h.digest() ,st.st_mtime_ns

def prefix__current(db ,node ,fpa ,length):
  """
  (digest ,is__read): the digest of the first length bytes of the node's
  file at fpa, kept from before when the file has the modification time it
  had then, or read now and kept. None when the file is shorter. The caller
  commits.
  """
  st = os.lstat(fpa)
  r = db.row("SELECT value ,modified FROM Jizo__sha256_prefix WHERE node = ? AND length = ?" ,(node ,length))
  if r is not None and r["modified"] == st.st_mtime_ns:
    return r["value"] ,False
  value ,modified = prefix__read(fpa ,length)
  if value is None: return None ,True
  db.execute("INSERT INTO Jizo__sha256_prefix(node ,length ,value ,modified) VALUES(? ,? ,? ,?)"
             " ON CONFLICT(node ,length) DO UPDATE SET value = excluded.value ,modified = excluded.modified"
             ,(node ,length ,value ,modified))
  return value ,True

def is__representative(db ,node__representative ,length ,digest):
  "whether the start, length bytes long, of the corpus file node__representative has the digest, as make__class__prefix read it"
  return db.value("SELECT 1 FROM Jizo__sha256_prefix WHERE node = ? AND length = ? AND value = ?"
                  ,(node__representative ,length ,digest)) is not None


def list__of(value):
  return [] if value is None else ([value] if isinstance(value ,str) else list(value))

def make(db ,name__corpus ,name__retired ,name ,exclude=None ,exclude_corpus=None ,out=silent):
  id__variable = Variable.id__of(db ,name)
  list__exclude ,list__exclude_corpus = list__of(exclude) ,list__of(exclude_corpus)
  for each in [name__corpus ,name__retired] + list__exclude + list__exclude_corpus:
    Variable.input__check(db ,each)
  # the arguments: the three, then the retired archive's exclusions, then 'corpus' and the corpus's
  db.begin()
  id = Operation.start(db ,FUNCTION ,id__variable ,[name__corpus ,name__retired ,name] + list__exclude
                       + (["corpus"] + list__exclude_corpus if list__exclude_corpus else []))
  db.commit()
  run(db ,id ,out=out)

def run(db ,id ,out=silent):
  name__corpus ,name__retired ,name ,*rest = Operation.list__argument(db ,id)
  i = rest.index("corpus") if "corpus" in rest else len(rest)
  list__exclude ,list__exclude_corpus = rest[:i] ,rest[i + 1:]
  id__variable = Variable.id__of(db ,name)
  log = Log(f"{FUNCTION}  corpus {name__corpus}  retired {name__retired}  into {name}"
            + (f"  excluding {', '.join(list__exclude)}" if list__exclude else "")
            + (f"  excluding from the corpus {', '.join(list__exclude_corpus)}" if list__exclude_corpus else "") ,out=out)

  def excluded__of(list__name):
    found = {}
    for each in list__name:
      for r in db.execute(f"SELECT n.storage ,n.path FROM ({Variable.SQL__VALUE}) v JOIN Jizo__node n ON n.id = v.node"
                          ,(Variable.input__check(db ,each),)):
        found.setdefault(r["storage"] ,set()).add(bytes(r["path"]))
    return found
  excluded ,excluded__corpus = excluded__of(list__exclude) ,excluded__of(list__exclude_corpus)

  def is__excluded(storage ,path ,excluded=excluded):
    set__path = excluded.get(storage)
    while set__path:
      if path in set__path: return True
      if b"/" not in path: return False
      path = path.rpartition(b"/")[0]
    return False

  def by_name(id__input):
    "file name -> [(node ,storage ,storage name ,path ,length)]"
    found = {}
    for r in db.rows(f"SELECT DISTINCT v.node ,n.storage ,s.name ,n.path ,m.length FROM ({Variable.SQL__VALUE}) v"
                     " JOIN Jizo__node n ON n.id = v.node JOIN Jizo__storage s ON s.id = n.storage"
                     " JOIN Jizo__file_metadata m ON m.node = v.node WHERE m.length > 0 ORDER BY n.storage ,n.path"
                     ,(id__input,)):
      path = bytes(r["path"])
      found.setdefault(path.rpartition(b"/")[2] ,[]).append((r["node"] ,r["storage"] ,r["name"] ,path ,r["length"]))
    return found

  corpus = by_name(Variable.input__check(db ,name__corpus))
  retired = by_name(Variable.input__check(db ,name__retired))
  set__sighted = set()

  def sight(name__storage):
    if name__storage not in set__sighted:
      Storage.sight(db ,name__storage)
      set__sighted.add(name__storage)

  def problem(storage ,name__storage ,path ,error):
    why = error.strerror if isinstance(error ,OSError) and error.strerror else str(error)
    Operation.problem__record(db ,id ,storage ,path ,f"it cannot be read: {why}")
    log.error(Place.path__display(name__storage ,path) ,why)

  # first, the digests, read or kept; an interruption keeps those read
  list__class = []
  db.begin()
  try:
    for file_name in sorted(retired):
      list__candidate = corpus.get(file_name)
      if not list__candidate: continue
      for node ,storage ,name__storage ,path ,length in retired[file_name]:
        if is__excluded(storage ,path): continue
        list__longer = [c for c in list__candidate if c[4] > length and c[0] != node
                        and not is__excluded(c[1] ,c[3] ,excluded__corpus)]
        if not list__longer: continue
        sight(name__storage)
        try:
          digest ,is__read = Digest.digest__current(db ,node ,Place.fpa__node(name__storage ,path))
        except (Digest.DigestError ,OSError) as error:
          problem(storage ,name__storage ,path ,error)
          continue
        log.tally("retired files read" if is__read else "retired digests kept from before")
        list__representative = []
        for node__a ,storage__a ,name__a ,path__a ,_ in list__longer:
          sight(name__a)
          try:
            value ,is__read = prefix__current(db ,node__a ,Place.fpa__node(name__a ,path__a) ,length)
          except (Digest.DigestError ,OSError) as error:
            if Digest.is__gone(error):
              log.tally("corpus files gone since they were listed")
            else:
              problem(storage__a ,name__a ,path__a ,error)
            continue
          log.tally("corpus starts read" if is__read else "corpus starts kept from before")
          if value == digest: list__representative.append(node__a)
        if list__representative:
          list__class.append((list__representative ,[node]))
          log.line("prefix" ,Place.path__display(name__storage ,path)
                   ,"of " + ", ".join(Place.path__display(n ,p) for n__a ,_ ,n ,p ,_ in list__longer if n__a in list__representative))
        db.commit__due()
    db.commit()
  except KeyboardInterrupt:
    db.commit()
    log.line("interrupted" ,f"{FUNCTION} into {name}" ,f"the digests read are kept; carry it on with Variable.resume({name!r})")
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
    for list__part in list__class:
      Operation.member__append_part(db ,id__variable ,member ,list(list__part) ,id)
      member += 1
    Operation.complete(db ,id)
    db.commit()
  except BaseException:
    db.rollback()
    raise
  log.summary([(len(list__class) ,f"retired files the start of a corpus file of their name: classes appended to {name}")])
