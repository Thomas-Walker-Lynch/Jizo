# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Operation·Expansion - an archive and its expansion, both on the retired archive.

An archive is often found beside what was unpacked from it. One of the two
is then redundant: which one depends on how the expansion compares with
the archive.

make__class__archive_expansion(archives ,files ,archive ,expansion ,unclear)
finds, for each archive of the variable archives, as ls_archive makes it,
its expansion among the files of the file metadata list files: the
directory holding the most files at the paths the archive's file members
have, below the directories all its members share, such as the foo of
foo.zip holding foo/a and foo/b, with the content of a member. Comparing the
two, by length and then by digest:

  complete  every file member is in the expansion, with its content, or
            changed there since, the expansion's file the newer. The
            archive is redundant, but for what was changed. To the variable
            archive is appended a class for each member with its content in
            the expansion: the expansion's file, then the member; given to
            archive__thin, they clecate the archive, or, when files were
            changed, write it again holding the originals of those alone.
  partial   some members are not in the expansion; those it has hold the
            members' content; and it holds nothing more. The expansion is
            redundant. To the variable expansion is appended a class for
            each of its files: the member, then the file; given to
            file__clecate, they clecate the expansion's files, and
            directory__clecate_empty its directories. Archive.Record.restore takes
            a file back out of the archive.
  unclear   anything else: an expansion with files older than the members
            they differ from, or with members missing and files changed or
            added. To the variable unclear is appended the archive, then the
            expansion's directory, for the administrator, and why is said.

An archive with no file of a member's content at a member's path has no
expansion, and is passed over. It reads the digests of the expansion's
files that have a member's length, or takes them from Jizo__sha256, and
makes the lists in one transaction, at the end: an interruption keeps the
digests read, and resuming reads only those left.
"""

import bisect ,os

import ArchiveFile
import Digest
import Place
import Storage
import Variable
import Operation
from Log import Log ,silent

FUNCTION = "make__class__archive_expansion"
SECOND__NEWER = 2  # zip keeps times to two seconds


def node__row(db ,node):
  r = db.row("SELECT n.storage ,n.path ,s.name FROM Jizo__node n JOIN Jizo__storage s ON s.id = n.storage WHERE n.id = ?" ,(node,))
  return {"storage": r["storage"] ,"path": bytes(r["path"]) ,"name": r["name"]}

def make(db ,archives ,files ,archive ,expansion ,unclear ,out=silent):
  list__name = [archive ,expansion ,unclear]
  if len(set(list__name)) != 3:
    raise Operation.OperationError("archive, expansion and unclear are three variables")
  list__output = [Variable.id__of(db ,n) for n in list__name]
  for each in (archives ,files):
    Variable.input__check(db ,each)
  db.begin()
  id = Operation.start(db ,FUNCTION ,list__output ,[archives ,files] + list__name)
  db.commit()
  run(db ,id ,out=out)

def run(db ,id ,out=silent):
  archives ,files ,archive ,expansion ,unclear = Operation.list__argument(db ,id)
  id__archive ,id__expansion ,id__unclear = (Variable.id__of(db ,n) for n in (archive ,expansion ,unclear))
  log = Log(f"{FUNCTION}  {archives}  among {files}  into {archive}, {expansion} and {unclear}" ,out=out)

  # the retired archive's files: path -> node, by storage, and their paths sorted, for those under a directory
  by_path = {}
  for node in Variable.list__node(db ,Variable.input__check(db ,files)):
    r = node__row(db ,node)
    if ArchiveFile.MARK__MEMBER in r["path"]: continue
    by_path.setdefault(r["storage"] ,{})[r["path"]] = node
  sorted__path = {storage: sorted(d) for storage ,d in by_path.items()}
  by_name = {}
  for storage ,d in by_path.items():
    for path in d:
      by_name.setdefault((storage ,path.rpartition(b"/")[2]) ,[]).append(path)
  set__sighted = set()

  def meta(node):
    return db.row("SELECT length ,modified FROM Jizo__file_metadata WHERE node = ?" ,(node,))

  def digest(storage ,name__storage ,path ,node):
    if name__storage not in set__sighted:
      Storage.sight(db ,name__storage)
      set__sighted.add(name__storage)
    try:
      value ,is__read = Digest.digest__current(db ,node ,Place.fpa__node(name__storage ,path))
    except (Digest.DigestError ,OSError) as error:
      Operation.problem__record(db ,id ,storage ,path ,f"its digest cannot be read: {getattr(error ,'strerror' ,None) or error}")
      return None
    log.tally("expansion files read" if is__read else "expansion digests kept from before")
    db.commit__due()
    return value

  def under(storage ,root):
    "the paths of the files under the directory root"
    list__path = sorted__path.get(storage ,[])
    prefix = root + b"/" if root else b""
    i = bisect.bisect_left(list__path ,prefix)
    found = []
    while i < len(list__path) and list__path[i].startswith(prefix):
      found.append(list__path[i])
      i += 1
    return found

  list__archive_class ,list__expansion_class ,list__unclear = [] ,[] ,[]
  db.begin()
  try:
    for member in Variable.list__member(db ,Variable.input__check(db ,archives)):
      node__archive ,list__node__member = member[0] ,member[1:]
      a = node__row(db ,node__archive)
      display = Place.path__display(a["name"] ,a["path"])
      if not list__node__member: continue
      # each file member: its path below the directories all members share
      list__path = [node__row(db ,n)["path"].partition(ArchiveFile.MARK__MEMBER)[2] for n in list__node__member]
      list__part = [p.split(b"/") for p in list__path]
      common = 0
      while all(len(p) > common + 1 for p in list__part) and len({p[common] for p in list__part}) == 1:
        common += 1
      member__of = {b"/".join(p[common:]): n for p ,n in zip(list__part ,list__node__member)}
      # the candidate expansions: directories holding a file at a member's path, with its content
      vote = {}
      for relative ,node__member in member__of.items():
        for path in by_name.get((a["storage"] ,relative.rpartition(b"/")[2]) ,[]):
          if path != relative and not path.endswith(b"/" + relative): continue
          root = path[:-len(relative)].rstrip(b"/")
          if root == a["path"]: continue
          vote[root] = vote.get(root ,0) + 1
      best = None
      for root in sorted(vote ,key=lambda r: (-vote[r] ,r))[:3]:
        count = {"identical": [] ,"newer": [] ,"older": [] ,"missing": [] ,"extra": []}
        set__matched = set()
        for relative ,node__member in member__of.items():
          path = root + b"/" + relative if root else relative
          node = by_path[a["storage"]].get(path)
          if node is None:
            count["missing"].append(relative)
            continue
          set__matched.add(path)
          m__member ,m__file = meta(node__member) ,meta(node)
          is__same = False
          if m__member["length"] == m__file["length"]:
            value = digest(a["storage"] ,a["name"] ,path ,node)
            is__same = value is not None and value == db.value("SELECT value FROM Jizo__sha256 WHERE node = ?" ,(node__member,))
          if is__same:
            count["identical"].append((node__member ,node))
          elif m__file["modified"] > m__member["modified"] + SECOND__NEWER * 1_000_000_000:
            count["newer"].append(relative)
          else:
            count["older"].append(relative)
        count["extra"] = [p for p in under(a["storage"] ,root) if p not in set__matched and p != a["path"]]
        if count["identical"] and (best is None or len(count["identical"]) > len(best[1]["identical"])):
          best = (root ,count)
      if best is None:
        log.tally("archives with no expansion on the retired archive")
        continue
      root ,count = best
      text__root = Place.path__display(a["name"] ,root)
      n = {k: len(v) for k ,v in count.items()}
      if not count["missing"] and not count["older"]:
        for node__member ,node in count["identical"]:
          list__archive_class.append(([node] ,[node__member]))
        log.line("complete" ,display ,f"expanded at {text__root}: {n['identical']} files as they are"
                 + (f", {n['newer']} changed since" if n["newer"] else ""))
      elif not count["newer"] and not count["older"] and not count["extra"]:
        for node__member ,node in count["identical"]:
          list__expansion_class.append(([node__member] ,[node]))
        log.line("partial" ,display ,f"expanded in part at {text__root}: {n['identical']} files of its {len(member__of)}")
      else:
        db.execute("INSERT OR IGNORE INTO Jizo__node(storage ,path) VALUES(? ,?)" ,(a["storage"] ,root))
        node__root = db.value("SELECT id FROM Jizo__node WHERE storage = ? AND path = ?" ,(a["storage"] ,root))
        list__unclear.append([node__archive ,node__root])
        why = ", ".join(f"{v} {k}" for k ,v in (("as they are" ,n["identical"]) ,("changed since" ,n["newer"])
                                                 ,("older than the member" ,n["older"]) ,("missing" ,n["missing"])
                                                 ,("added" ,n["extra"])) if v)
        log.line("unclear" ,display ,f"expanded at {text__root}: {why}")
    db.commit()
  except KeyboardInterrupt:
    db.commit()
    log.line("interrupted" ,f"{FUNCTION} into {archive}" ,f"the digests read are kept; carry it on with Variable.resume({archive!r})")
    log.summary()
    return
  except BaseException:
    db.commit()
    raise

  db.begin()
  try:
    db.execute("DELETE FROM Jizo__element WHERE operation = ?" ,(id,))
    for id__variable ,list__found in ((id__archive ,list__archive_class) ,(id__expansion ,list__expansion_class)):
      member = Operation.member__next(db ,id__variable)
      for list__part in list__found:
        Operation.member__append_part(db ,id__variable ,member ,list(list__part) ,id)
        member += 1
    member = Operation.member__next(db ,id__unclear)
    for list__node in list__unclear:
      Operation.member__append(db ,id__unclear ,member ,list__node ,id)
      member += 1
    Operation.complete(db ,id)
    db.commit()
  except BaseException:
    db.rollback()
    raise
  log.summary()
