# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Operation·Archive - archives looked into as directories of more files, and
thinned of the members the corpus holds.

ls_archive(files ,archives ,members [,exclude]) looks into each archive of
the file metadata list files, a zip or tar file as ArchiveFile says, and
appends to the variable archives a member for each: the archive, then the
nodes of its file members; and to the variable members, a file metadata
list, a member for each file member, with its length, modification time
and mode, and its content's SHA-256 digest, read as the archive is read. A
member's node is the archive's path, '//', the member's name, so members go
through make__class__length and make__class__sha256 as files do, and their
classes say which members the corpus holds. exclude is a variable's
name, or a list of names, whose nodes are left out of files, such as the
digest classes, whose retired files file__clecate clecates whole. An archive
that cannot be read, such as one with an encrypted member, is recorded as a
problem, and left out. Each archive is committed once it is read, so an
interruption loses the one being read, and resuming reads only those left.

archive__thin(archives ,classes ,clecated [,scratchpad] [,preview]) takes each
archive of the variable archives, as ls_archive makes it, and the digest
classes of its members, classes, and:

  every file member is in a class   the archive is clecated
  some are                          the archive is written again without
                                    them, and put in place of the original
  none is                           the archive is left as it is

It reads the archive again, and a member is left out only when its content
has the digest its class has, so an archive changed since ls_archive read
it loses nothing. Directory and link members are kept with the files kept;
an archive left with none of its files is clecated. The archive is written
in the scratchpad, a directory given by its path, by default
/var/tmp/Jizo_scratchpad on the computer's own disk, which an Account-Tree
system leaves free for this, then copied beside the original and put in its
place, with the original's modification time. The scratchpad is refused on
the retired storage itself, and an archive is left when the scratchpad has
not the room to write it again: its length, and its largest member's.

What is clecated is recorded first, as Clecate says: the archive's format,
and each member's name, type, metadata and digest, with a representative, an
corpus file of its content, for each member left out. So
Archive.Record.restore writes the archive again whole, from the members kept and
the representatives: the same members, content and metadata, though not the same
bytes, as the compression differs. Each archive is appended to clecated, and
committed, as soon as it is done. With preview, what would be done is said,
and nothing is.
"""

import contextlib ,errno ,hashlib ,os ,shutil ,stat ,tempfile

import ArchiveFile
import Record
import Digest
import Place
import Storage
import Variable
import Operation
from Database import now
from Log import Log ,silent

FUNCTION__LS = "ls_archive"
FUNCTION__THIN = "archive__thin"


def list__of(value):
  return [] if value is None else ([value] if isinstance(value ,str) else list(value))

def node__row(db ,node):
  r = db.row("SELECT n.storage ,n.path ,s.name FROM Jizo__node n JOIN Jizo__storage s ON s.id = n.storage WHERE n.id = ?" ,(node,))
  return {"storage": r["storage"] ,"path": bytes(r["path"]) ,"name": r["name"]}

def node__of(db ,storage ,path):
  db.execute("INSERT OR IGNORE INTO Jizo__node(storage ,path) VALUES(? ,?)" ,(storage ,path))
  return db.value("SELECT id FROM Jizo__node WHERE storage = ? AND path = ?" ,(storage ,path))

def storage__session(db):
  return db.value("SELECT s.id FROM Jizo__storage s JOIN Jizo__session j ON j.storage = s.name")

LOCATION__SCRATCHPAD = "/var/tmp/Jizo_scratchpad"

def dirpa__scratchpad(scratchpad=None):
  """
  The directory to write archives in: the path scratchpad, or
  LOCATION__SCRATCHPAD, on the computer's own disk. scratchpad__problem
  makes it when it is not there, for the account alone. In a test the path
  is taken from tester/data as its root, as every path is.
  """
  return Place.absolute(scratchpad if scratchpad is not None else LOCATION__SCRATCHPAD)

def scratchpad__problem(dirpa ,name__storage ,byte__need):
  "why the scratchpad dirpa cannot take an archive of the storage name__storage needing byte__need bytes, or None"
  root ,here = os.path.realpath(Place.dirpa__storage(name__storage)) ,os.path.realpath(dirpa)
  if here == root or here.startswith(root + "/"):
    return (f"the scratchpad {Place.text__display(dirpa)} is on the storage {name__storage} itself; give scratchpad= a"
            " directory on another disk, such as the computer's own")
  try:
    dirpa.mkdir(mode=0o700 ,parents=True ,exist_ok=True)
  except OSError as error:
    return f"the scratchpad {Place.text__display(dirpa)} cannot be made: {error.strerror}"
  st = os.statvfs(dirpa)
  free = st.f_bavail * st.f_frsize
  if free < byte__need:
    return (f"the scratchpad {Place.text__display(dirpa)} has {free:,} bytes free, and writing it again needs about"
            f" {byte__need:,}; give scratchpad= a directory with more room")
  return None

def spool(stream ,length ,dirpa):
  "(a temporary file in dirpa holding length bytes of stream, at its start ,their SHA-256 digest)"
  f = tempfile.TemporaryFile(dir=dirpa)
  h = hashlib.sha256()
  left = length
  while left > 0:
    chunk = stream.read(min(left ,ArchiveFile.BYTE__CHUNK))
    if not chunk: raise ArchiveFile.ArchiveError("a member's content is shorter than its length")
    h.update(chunk)
    f.write(chunk)
    left -= len(chunk)
  f.seek(0)
  return f ,h.digest()

def file__place(fpa__from ,fpa__to ,mode ,modified):
  "copy fpa__from to a file beside fpa__to, then put it in place of whatever is at fpa__to, with mode and modified"
  fpa__temporary = os.path.dirname(fpa__to) + b"/.Jizo-archive." + os.path.basename(fpa__to)
  fd = os.open(fpa__temporary ,os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_CLOEXEC ,stat.S_IMODE(mode))
  try:
    with open(fpa__from ,"rb") as retired ,open(fd ,"wb") as target:
      shutil.copyfileobj(retired ,target ,ArchiveFile.BYTE__CHUNK)
    os.utime(fpa__temporary ,ns=(modified ,modified))
    os.rename(fpa__temporary ,fpa__to)
  except BaseException:
    if os.path.lexists(fpa__temporary): os.unlink(fpa__temporary)
    raise


# --------------------------------------------------------------------------------
# ls_archive

def ls__make(db ,files ,archives ,members ,exclude=None ,out=silent):
  if archives == members:
    raise Operation.OperationError("archives and members are two variables")
  list__output = [Variable.id__of(db ,archives) ,Variable.id__of(db ,members)]
  list__exclude = list__of(exclude)
  for each in [files] + list__exclude:
    Variable.input__check(db ,each)
  db.begin()
  id = Operation.start(db ,FUNCTION__LS ,list__output ,[files ,archives ,members] + list__exclude)
  db.commit()
  ls__run(db ,id ,out=out)

def ls__run(db ,id ,out=silent):
  files ,archives ,members ,*list__exclude = Operation.list__argument(db ,id)
  id__archives ,id__members = Variable.id__of(db ,archives) ,Variable.id__of(db ,members)
  set__done = {bytes(r[0]) for r in db.execute("SELECT directory FROM Jizo__operation__progress WHERE operation = ?" ,(id,))}
  log = Log(f"{FUNCTION__LS}  {files}  into {archives} and {members}"
            + (f"  excluding {', '.join(list__exclude)}" if list__exclude else "") + ("  (resumed)" if set__done else "") ,out=out)
  excluded = set()
  for each in list__exclude:
    excluded |= set(Variable.list__node(db ,Variable.input__check(db ,each)))
  set__sighted = set()

  for node in Variable.list__node(db ,Variable.input__check(db ,files)):
    r = node__row(db ,node)
    format = ArchiveFile.format__of(r["path"].rpartition(b"/")[2])
    if format is None or node in excluded or ArchiveFile.MARK__MEMBER in r["path"]: continue
    if r["path"] in set__done:
      log.tally("archives read before this was resumed")
      continue
    if r["name"] not in set__sighted:
      Storage.sight(db ,r["name"])
      set__sighted.add(r["name"])
    fpa = Place.fpa__node(r["name"] ,r["path"])
    display = Place.path__display(r["name"] ,r["path"])
    db.begin()
    try:
      list__member = []
      count__byte = 0
      for member ,stream in ArchiveFile.list__member(fpa ,format):
        path = member.path()
        if member.type != "file" or path is None: continue
        h = hashlib.sha256()
        while chunk := stream.read(ArchiveFile.BYTE__CHUNK):
          h.update(chunk)
        count__byte += member.length
        node__member = node__of(db ,r["storage"] ,r["path"] + ArchiveFile.MARK__MEMBER + path)
        db.execute("INSERT INTO Jizo__file_metadata(node ,length ,modified ,mode ,listed) VALUES(? ,? ,? ,? ,?)"
                   " ON CONFLICT(node) DO UPDATE SET length = excluded.length ,modified = excluded.modified"
                   " ,mode = excluded.mode ,listed = excluded.listed"
                   ,(node__member ,member.length ,member.modified ,stat.S_IFREG | stat.S_IMODE(member.mode) ,now()))
        db.execute("INSERT INTO Jizo__sha256(node ,value ,length ,modified) VALUES(? ,? ,? ,?)"
                   " ON CONFLICT(node) DO UPDATE SET value = excluded.value ,length = excluded.length ,modified = excluded.modified"
                   ,(node__member ,h.digest() ,member.length ,member.modified))
        if node__member not in list__member: list__member.append(node__member)
        if log.is__progress_due(): log.progress(f"{display}: {count__byte} bytes read")
      Operation.member__append(db ,id__archives ,Operation.member__next(db ,id__archives) ,[node] + list__member ,id)
      for node__member in list__member:
        Operation.member__append(db ,id__members ,Operation.member__next(db ,id__members) ,[node__member] ,id)
      db.execute("INSERT OR IGNORE INTO Jizo__operation__progress(operation ,directory) VALUES(? ,?)" ,(id ,r["path"]))
      db.commit()
      log.line("listed" ,display ,f"{format}, {len(list__member)} files")
    except (ArchiveFile.ArchiveError ,OSError) as error:
      db.rollback()
      why = error.strerror if isinstance(error ,OSError) and error.strerror else str(error)
      Operation.problem__record(db ,id ,r["storage"] ,r["path"] ,f"it cannot be looked into: {why}")
      db.commit()
      log.line("left" ,display ,why)
    except KeyboardInterrupt:
      db.rollback()
      log.line("interrupted" ,display ,f"the archives read are kept; carry it on with Variable.resume({archives!r})")
      log.summary()
      return
  db.begin()
  Operation.complete(db ,id)
  db.commit()
  log.summary()


# --------------------------------------------------------------------------------
# archive__thin

def thin__make(db ,archives ,classes ,clecated ,scratchpad=None ,preview=False ,out=silent):
  if clecated in (archives ,classes):
    raise Operation.OperationError("the record of what is clecated is a variable of its own")
  id__clecated = Variable.id__of(db ,clecated)
  for each in (archives ,classes):
    Variable.input__check(db ,each)
  list__scratch = [] if scratchpad is None else [Place.text__display(Place.absolute(scratchpad))]
  if preview:
    thin__run(db ,None ,archives ,classes ,list__scratch ,preview=True ,out=out)
    return
  db.begin()
  id = Operation.start(db ,FUNCTION__THIN ,id__clecated ,[archives ,classes ,clecated] + list__scratch)
  db.commit()
  thin__run(db ,id ,out=out)

def member__row(id ,node ,position ,member ,is__kept ,digest ,representative):
  return (id ,node ,position ,member.name ,member.type ,member.mode ,member.modified ,member.length ,digest ,int(is__kept)
          ,member.linkname ,member.zip__date_time ,member.zip__external_attr ,member.zip__compression
          ,member.tar__uid ,member.tar__gid ,member.tar__uname ,member.tar__gname ,member.tar__type ,representative)

SQL__MEMBER_INSERT = ("INSERT INTO Jizo__clecate__archive_member(operation ,node ,position ,name ,type ,mode ,modified ,length"
                      " ,sha256 ,is__kept ,linkname ,zip__date_time ,zip__external_attr ,zip__compression ,tar__uid ,tar__gid"
                      " ,tar__uname ,tar__gname ,tar__type ,representative) VALUES(" + " ,".join(["?"] * 20) + ")")

def thin__run(db ,id ,archives=None ,classes=None ,list__scratch=None ,preview=False ,out=silent):
  if not preview:
    archives ,classes ,clecated ,*list__scratch = Operation.list__argument(db ,id)
    id__clecated = Variable.id__of(db ,clecated)
  dirpa = dirpa__scratchpad(list__scratch[0] if list__scratch else None)
  storage__corpus = storage__session(db)
  log = Log(f"{FUNCTION__THIN}  {archives}  by {classes}" + (f"  recorded in {clecated}" if not preview else "")
            ,preview=preview ,out=out)

  # each member node a class holds in its retired part -> (its digest ,the corpus files of that content)
  representative = {}
  for _ ,list__part in Variable.list__member__part(db ,Variable.input__check(db ,classes)):
    if len(list__part) < 2 or not list__part[0]: continue
    for node in list__part[1]:
      digest = db.value("SELECT value FROM Jizo__sha256 WHERE node = ?" ,(node,))
      if digest is not None: representative[node] = (digest ,list__part[0])
  set__sighted = set()
  count__byte = {"freed": 0}

  def problem(r ,why):
    log.line("left" ,Place.path__display(r["name"] ,r["path"]) ,why)
    if not preview:
      Operation.problem__record(db ,id ,r["storage"] ,r["path"] ,f"not thinned: {why}")
      db.commit()

  def record__drop():
    db.begin()
    for table in ("Jizo__clecate__archive_member" ,"Jizo__clecate__archive" ,"Jizo__clecate"):
      db.execute(f"DELETE FROM {table} WHERE operation = ? AND node = ?" ,(id ,node))
    db.commit()

  for member in Variable.list__member(db ,Variable.input__check(db ,archives)):
    node ,list__node__member = member[0] ,member[1:]
    r = node__row(db ,node)
    display = Place.path__display(r["name"] ,r["path"])
    format = ArchiveFile.format__of(r["path"].rpartition(b"/")[2])
    set__dup = {n for n in list__node__member if n in representative}
    if not preview and db.value("SELECT 1 FROM Jizo__element WHERE operation = ? AND node = ? AND position = 0" ,(id ,node)):
      log.tally("done before this was resumed")
      continue
    if not set__dup:
      log.tally("archives left: none of their files is on the corpus")
      continue
    if r["storage"] == storage__corpus:
      problem(r ,"it is on the corpus, which holds the session")
      continue
    if r["name"] not in set__sighted:
      Storage.sight(db ,r["name"])
      set__sighted.add(r["name"])
    fpa = Place.fpa__node(r["name"] ,r["path"])
    if not preview and Record.is__recorded(db ,id ,node):
      # recorded before an interruption: done, if the archive is as the record says it was left
      length__kept = db.value("SELECT length__kept FROM Jizo__clecate__archive WHERE operation = ? AND node = ?" ,(id ,node))
      is__done = (not os.path.lexists(fpa)) if length__kept is None else (os.path.isfile(fpa) and os.lstat(fpa).st_size == length__kept)
      if is__done:
        Operation.member__append(db ,id__clecated ,Operation.member__next(db ,id__clecated) ,[node] ,id)
        db.commit()
        log.line("gone" if length__kept is None else "thinned" ,display ,"done before this was resumed; recorded now")
        continue
      record__drop()
    if Record.operation__clecating(db ,node ,id) is not None:
      log.tally(Record.TAG__CLECATED_BEFORE)
      continue
    if not os.path.isfile(fpa):
      problem(r ,"it is not there now")
      continue
    meta = db.row("SELECT length ,modified ,mode FROM Jizo__file_metadata WHERE node = ?" ,(node,))
    # the room to write it again: the archive, and its largest member, spooled as it is read
    byte__need = (meta["length"] if meta else os.lstat(fpa).st_size) + (db.value(
      "SELECT MAX(m.length) FROM Jizo__file_metadata m WHERE m.node IN (" + " ,".join("?" * len(list__node__member)) + ")"
      ,list__node__member) or 0)
    why = scratchpad__problem(dirpa ,r["name"] ,byte__need)
    if why is not None:
      problem(r ,why)
      continue
    if preview:
      if len(set__dup) == len(list__node__member):
        log.line("clecated" ,display ,f"all {len(list__node__member)} of its files are on the corpus")
      else:
        log.line("thinned" ,display ,f"{len(set__dup)} of its {len(list__node__member)} files are on the corpus")
      continue

    # read the archive, writing it again in the scratchpad without the members the corpus holds
    fpa__scratch = os.fsencode(dirpa) + b"/thin." + str(node).encode() + b"." + r["path"].rpartition(b"/")[2]
    list__row = []
    list__representative = []
    count = {"kept": 0 ,"dropped": 0}
    try:
      writer = ArchiveFile.Writer(fpa__scratch ,format)
      try:
        for position ,(m ,stream) in enumerate(ArchiveFile.list__member(fpa ,format)):
          path = m.path()
          node__member = db.value("SELECT id FROM Jizo__node WHERE storage = ? AND path = ?"
                                  ,(r["storage"] ,r["path"] + ArchiveFile.MARK__MEMBER + path)) if path else None
          if m.type == "file" and node__member in set__dup:
            f ,digest = spool(stream ,m.length ,dirpa)
            with f:
              digest__class ,list__acc = representative[node__member]
              if digest == digest__class:
                list__row.append(member__row(id ,node ,position ,m ,False ,digest ,list__acc[0]))
                list__representative += [w for w in list__acc if w not in list__representative]
                count["dropped"] += 1
                continue
              writer.member__add(m ,f)
              list__row.append(member__row(id ,node ,position ,m ,True ,digest ,None))
              count["kept"] += 1
            continue
          if m.type == "file":
            f ,digest = spool(stream ,m.length ,dirpa)
            with f:
              writer.member__add(m ,f)
            list__row.append(member__row(id ,node ,position ,m ,True ,digest ,None))
            count["kept"] += 1
          else:
            writer.member__add(m)
            list__row.append(member__row(id ,node ,position ,m ,True ,None ,None))
      finally:
        writer.close()
    except (ArchiveFile.ArchiveError ,OSError) as error:
      if os.path.lexists(fpa__scratch): os.unlink(fpa__scratch)
      problem(r ,f"it cannot be read or written again: {getattr(error ,'strerror' ,None) or error}")
      continue
    if not count["dropped"]:
      os.unlink(fpa__scratch)
      log.tally("archives left: none of their files has the content its class has now")
      continue
    is__whole = count["kept"] == 0
    length__kept = None if is__whole else os.lstat(fpa__scratch).st_size
    if is__whole:
      # the directories and links go with the files: none is kept, and the record holds all of them
      list__row = [row[:9] + (0 ,) + row[10:] for row in list__row]

    # record, then clecate or replace, then append
    db.begin()
    db.execute("INSERT INTO Jizo__clecate(operation ,node ,kind ,mode ,modified ,length) VALUES(? ,? ,'archive' ,? ,? ,?)"
               ,(id ,node ,meta["mode"] if meta else 0o100600 ,meta["modified"] if meta else os.lstat(fpa).st_mtime_ns
                 ,meta["length"] if meta else os.lstat(fpa).st_size))
    db.execute("INSERT INTO Jizo__clecate__archive(operation ,node ,format ,length__kept) VALUES(? ,? ,? ,?)"
               ,(id ,node ,format ,length__kept))
    db.executemany(SQL__MEMBER_INSERT ,list__row)
    Record.holder__record(db ,id ,r["storage"] ,r["path"])
    db.commit()
    length__before = os.lstat(fpa).st_size
    try:
      if is__whole:
        os.unlink(fpa)
      else:
        st = os.lstat(fpa)
        file__place(fpa__scratch ,fpa ,st.st_mode ,st.st_mtime_ns)
    except OSError as error:
      os.unlink(fpa__scratch)
      record__drop()
      problem(r ,"the storage is mounted read-only; mount it read-write to clecate" if error.errno == errno.EROFS
              else f"it could not be put in place: {error.strerror}")
      continue
    os.unlink(fpa__scratch)
    db.begin()
    Operation.member__append(db ,id__clecated ,Operation.member__next(db ,id__clecated) ,[node] + list__representative ,id)
    db.commit()
    count__byte["freed"] += length__before - (length__kept or 0)
    if is__whole:
      log.line("clecated" ,display ,f"record {Record.record__text(id ,node)}; all {count['dropped']} of its files are on the corpus")
    else:
      log.line("thinned" ,display ,f"record {Record.record__text(id ,node)}; {count['dropped']} of its files, on the corpus,"
               f" left out; {count['kept']} kept")
  if not preview:
    db.begin()
    Operation.complete(db ,id)
    db.commit()
  log.summary([] if preview else [(count__byte["freed"] ,"bytes freed")])
  if not preview and (log.count.get("clecated") or log.count.get("thinned")):
    out(Record.hint__text(clecated))


# --------------------------------------------------------------------------------
# restoring an archive: called by Operation·Restore

def restore(db ,record ,fpa ,dirpa):
  """
  Write the archive of record again, whole, at fpa, from the members kept in
  the archive there now, if any, and the representatives of those left out;
  writing it in dirpa first. Returns nothing; refused with
  ArchiveFile.ArchiveError, leaving fpa as it was, when a member cannot be had
  with its content.
  """
  r = db.row("SELECT format ,length__kept FROM Jizo__clecate__archive WHERE operation = ? AND node = ?"
             ,(record["operation"] ,record["node"]))
  format ,length__kept = r["format"] ,r["length__kept"]
  why = scratchpad__problem(dirpa ,record["name"] ,db.value(
    "SELECT COALESCE(SUM(length) ,0) + COALESCE(MAX(length) ,0) FROM Jizo__clecate__archive_member"
    " WHERE operation = ? AND node = ?" ,(record["operation"] ,record["node"])))
  if why is not None: raise ArchiveFile.ArchiveError(why)
  if length__kept is None and os.path.lexists(fpa):
    raise ArchiveFile.ArchiveError("something is there now")
  if length__kept is not None and not (os.path.isfile(fpa) and os.lstat(fpa).st_size == length__kept):
    raise ArchiveFile.ArchiveError("the archive thinned is not there as it was left")
  list__row = db.rows("SELECT * FROM Jizo__clecate__archive_member WHERE operation = ? AND node = ? ORDER BY position"
                      ,(record["operation"] ,record["node"]))
  kept = ArchiveFile.list__member(fpa ,format) if length__kept is not None else iter(())
  fpa__scratch = os.fsencode(dirpa) + b"/restore." + str(record["node"]).encode() + b"." + os.path.basename(fpa)
  try:
    writer = ArchiveFile.Writer(fpa__scratch ,format)
    try:
      for row in list__row:
        m = ArchiveFile.Member(bytes(row["name"]) ,row["type"] ,row["mode"] ,row["modified"] ,row["length"]
                           ,linkname=bytes(row["linkname"]) if row["linkname"] is not None else None
                           ,zip__date_time=row["zip__date_time"] ,zip__external_attr=row["zip__external_attr"]
                           ,zip__compression=row["zip__compression"] ,tar__uid=row["tar__uid"] ,tar__gid=row["tar__gid"]
                           ,tar__uname=row["tar__uname"] ,tar__gname=row["tar__gname"]
                           ,tar__type=bytes(row["tar__type"]) if isinstance(row["tar__type"] ,(bytes ,memoryview)) else row["tar__type"])
        if row["is__kept"]:
          k ,stream = next(kept ,(None ,None))
          if k is None or k.name != m.name:
            raise ArchiveFile.ArchiveError(f"the archive there now does not hold {os.fsdecode(m.name)} where the record has it")
          if m.type != "file":
            writer.member__add(m)
            continue
          f ,digest = spool(stream ,m.length ,dirpa)
        elif m.type != "file":
          writer.member__add(m)
          continue
        else:
          f ,digest = representative__spool(db ,row ,dirpa)
        with f:
          if digest != bytes(row["sha256"]):
            raise ArchiveFile.ArchiveError(f"the content of {os.fsdecode(m.name)} is not what was recorded")
          writer.member__add(m ,f)
    finally:
      writer.close()
    file__place(fpa__scratch ,fpa ,record["mode"] ,record["modified"])
  finally:
    if os.path.lexists(fpa__scratch): os.unlink(fpa__scratch)

def representative__spool(db ,row ,dirpa):
  "the content of a member left out, from its representative, or another corpus file of its digest"
  list__candidate = [row["representative"]] + [r[0] for r in db.rows(
    "SELECT h.node FROM Jizo__sha256 h JOIN Jizo__node n ON n.id = h.node JOIN Jizo__storage s ON s.id = n.storage"
    " JOIN Jizo__session j ON j.storage = s.name WHERE h.value = ? AND h.node != ?" ,(bytes(row["sha256"]) ,row["representative"]))]
  for node in list__candidate:
    if node is None: continue
    w = node__row(db ,node)
    if ArchiveFile.MARK__MEMBER in w["path"]: continue
    fpa = Place.fpa__node(w["name"] ,w["path"])
    if not os.path.isfile(fpa): continue
    try:
      with open(fpa ,"rb") as stream:
        f ,digest = spool(stream ,row["length"] ,dirpa)
    except (ArchiveFile.ArchiveError ,OSError):
      continue
    if digest == bytes(row["sha256"]): return f ,digest
    f.close()
  raise ArchiveFile.ArchiveError(f"no corpus file has the content of {os.fsdecode(bytes(row['name']))} now")


@contextlib.contextmanager
def member__open(name__storage ,path):
  """
  The content of the archive member whose node is path, '<archive>//<member>',
  on the storage named name__storage, as a stream to read within the with.
  Refused with ArchiveFile.ArchiveError when the archive does not hold it.
  """
  path__archive ,_ ,path__member = path.partition(ArchiveFile.MARK__MEMBER)
  format = ArchiveFile.format__of(path__archive.rpartition(b"/")[2])
  fpa = Place.fpa__node(name__storage ,path__archive)
  if format is None or not os.path.isfile(fpa):
    raise ArchiveFile.ArchiveError("its archive is not there")
  for m ,stream in ArchiveFile.list__member(fpa ,format):
    if m.type == "file" and m.path() == path__member:
      yield stream
      return
  raise ArchiveFile.ArchiveError("its archive does not hold it now")


# --------------------------------------------------------------------------------
# resuming: Operation finds the module by the function's name, and calls run

def run(db ,id ,out=silent):
  function = db.value("SELECT function FROM Jizo__operation WHERE id = ?" ,(id,))
  if function == FUNCTION__LS: ls__run(db ,id ,out=out)
  else: thin__run(db ,id ,out=out)
