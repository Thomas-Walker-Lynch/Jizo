# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Operation·GitHeld - retired git projects whose commits the corpus holds, but
whose working tree differs from them.

A furthered or related project whose every commit a corpus project holds
differs from it in its working tree alone: furthered when its commits are
the corpus project's, related when they are fewer. What differs is files
changed from the commit HEAD names, tracked files missing, files untracked,
and files ignored. When the corpus holds every file of those, by its
content, the project is clecated: its repository is kept in the record as a
subsumed project's is, each differing file as a file's is, with its
representatives, and each tracked file missing as a path. A restore
checks the project out from its commit, takes the missing files away, then
copies each differing file back from its representative.

  ls_git_difference(projects ,exclude ,held ,files)
      For each project of the list projects, such as the furthered or the
      related list, whose every commit a corpus project of its member
      holds, and that corpus project a representative, still there, outside
      the nodes of exclude, such as the corpus's trash and caches: append it to held,
      with those corpus projects, and append each differing file present to
      files, a file metadata list as ls makes. Then make__class__length,
      make__class__sha256 and make__class__exclude, given files for the
      retired list, find the corpus files holding their content.

  git_project__clecate_held(held ,classes ,clecated [,preview])
      Clecate each project of held whose differing files are each in a
      class of classes with a corpus file of its content: recorded in
      clecated, the project with the corpus projects holding its commits,
      then each differing file with its representatives.

A project is left, said why, when a file of it is staged and changed again,
as its staged content would be lost; when a symbolic link, or a node that is
neither a file nor a directory, differs, as the record keeps neither; when
a differing file has changed since its digest was read; and, by
git_project__clecate_held, when a differing file is not on the corpus: the
commit step, or the administrator, takes those. A project whose .git is a
file is left to git_project__clecate, as is a project with nothing that
differs. A restore brings the differing files back unstaged: what was
staged is staged no longer, its content in the working tree as it was.
"""

import importlib ,os ,stat ,errno

import Place
import Storage
import Variable
import Operation
import Record
from Database import now
from Log import Log ,silent

_git = importlib.import_module("Operation·Git")

FUNCTION__LS = "ls_git_difference"
FUNCTION__CLECATE = "git_project__clecate_held"


class DifferenceError(Exception):
  pass


# --------------------------------------------------------------------------------
# what differs

def entry__split(raw):
  "the entries of git's output separated by NUL, as bytes, the empty last one dropped"
  return [e for e in raw.split(b"\0") if e]

def difference__of(fpa__git_dir ,fpa__work_tree):
  """
  (present ,absent) of the working tree at fpa__work_tree: present, the
  paths, relative and in bytes, of the regular files that differ from the
  commit HEAD names, are untracked, or are ignored; absent, the tracked
  paths the working tree does not hold. A directory among them, a project
  nested in it, is left to that project. Refused with DifferenceError when a
  difference cannot be kept, as the module's text says.
  """
  set__present ,list__absent = set() ,[]

  def node__take(path):
    fpa = fpa__work_tree + b"/" + path
    try:
      st = os.lstat(fpa)
    except FileNotFoundError:
      return False
    if stat.S_ISDIR(st.st_mode): return True
    if not stat.S_ISREG(st.st_mode):
      raise DifferenceError(f"{Place.bytes__text(path)} differs and is "
                            + ("a symbolic link" if stat.S_ISLNK(st.st_mode) else "neither a file nor a directory")
                            + ", which the record does not keep")
    set__present.add(path)
    return True

  for entry in entry__split(_git.git__raw(fpa__git_dir ,fpa__work_tree ,"status" ,"--porcelain=v1" ,"-z"
                                          ,"--untracked-files=no" ,"--no-renames" ,"--ignore-submodules=none")):
    x ,y ,path = entry[0:1] ,entry[1:2] ,entry[3:]
    if x not in b" ?" and y not in b" ":
      raise DifferenceError(f"{Place.bytes__text(path)} is staged and changed again: its staged content would be lost")
    if not node__take(path): list__absent.append(path)
  for argument in (["--others" ,"--exclude-standard"] ,["--others" ,"--ignored" ,"--exclude-standard"]):
    for path in entry__split(_git.git__raw(fpa__git_dir ,fpa__work_tree ,"ls-files" ,"-z" ,*argument)):
      if path.endswith(b"/"): continue
      node__take(path)
  return sorted(set__present) ,sorted(list__absent)


def commit__set(name__storage ,path):
  "the commits of the project at path, from its branches, tags and reflogs"
  git_dir ,_ = _git.git_dir__of(name__storage ,path)
  if not _git.git(git_dir ,None ,"rev-list" ,"--all" ,"--reflog" ,"--no-walk"): return set()
  return set(_git.git(git_dir ,None ,"rev-list" ,"--all" ,"--reflog"))


def row__node(db ,node):
  return db.row("SELECT n.storage ,n.path ,s.name FROM Jizo__node n JOIN Jizo__storage s ON s.id = n.storage"
                " WHERE n.id = ?" ,(node,))

def storage__session(db):
  return db.value("SELECT s.id FROM Jizo__storage s JOIN Jizo__session j ON j.storage = s.name")


# --------------------------------------------------------------------------------
# ls_git_difference

def ls__make(db ,name__projects ,exclude ,name__held ,name__files ,out=silent):
  """Record the call, appending to held and files, then run it."""
  list__exclude = [exclude] if isinstance(exclude ,str) else list(exclude)
  if not list__exclude:
    raise Operation.OperationError("give exclude a variable's name, or a list of names")
  if name__held == name__files:
    raise Operation.OperationError("held and files are two variables")
  list__output = [Variable.id__of(db ,n) for n in (name__held ,name__files)]
  for each in [name__projects] + list__exclude:
    Variable.input__check(db ,each)
  db.begin()
  id = Operation.start(db ,FUNCTION__LS ,list__output ,[name__projects] + list__exclude + [name__held ,name__files])
  db.commit()
  ls__run(db ,id ,out=out)

def ls__run(db ,id ,out=silent):
  name__projects ,*list__exclude ,name__held ,name__files = Operation.list__argument(db ,id)
  id__held ,id__files = Variable.id__of(db ,name__held) ,Variable.id__of(db ,name__files)
  log = Log(f"{FUNCTION__LS}  {name__projects}  excluding {', '.join(list__exclude)}  into {name__held}, {name__files}"
            ,out=out)
  excluded = {}
  for each in list__exclude:
    for r in db.execute(f"SELECT n.storage ,n.path FROM ({Variable.SQL__VALUE}) v JOIN Jizo__node n ON n.id = v.node"
                        ,(Variable.input__check(db ,each),)):
      excluded.setdefault(r["storage"] ,set()).add(bytes(r["path"]))

  def is__excluded(r):
    set__path = excluded.get(r["storage"])
    if not set__path: return False
    path = bytes(r["path"])
    while True:
      if path in set__path: return True
      if b"/" not in path: return False
      path = path.rsplit(b"/" ,1)[0]

  cache__commit = {}
  def commit__of_corpus(node ,r):
    "the commits of the corpus project node, None when it is no representative or git cannot read it"
    if node not in cache__commit:
      fpa = Place.fpa__node(r["name"] ,bytes(r["path"]))
      if is__excluded(r) or not os.path.isdir(fpa) or os.path.islink(fpa):
        cache__commit[node] = None
      else:
        try: cache__commit[node] = commit__set(r["name"] ,bytes(r["path"]))
        except _git.GitError: cache__commit[node] = None
    return cache__commit[node]

  def problem(r ,why):
    log.line("left" ,Place.path__display(r["name"] ,r["path"]) ,why)
    Operation.problem__record(db ,id ,r["storage"] ,r["path"] ,why)

  set__done = {r[0] for r in db.execute("SELECT node FROM Jizo__element WHERE operation = ? AND variable = ? AND position = 0"
                                        ,(id ,id__held))}
  set__sighted = set()
  storage__corpus = storage__session(db)
  try:
    for member in Variable.list__member(db ,Variable.input__check(db ,name__projects)):
      node ,list__sharing = member[0] ,member[1:]
      if node in set__done:
        log.tally("done before this was resumed")
        continue
      r = row__node(db ,node)
      display = Place.path__display(r["name"] ,r["path"])
      if r["storage"] == storage__corpus: continue
      if r["name"] not in set__sighted:
        Storage.sight(db ,r["name"])
        set__sighted.add(r["name"])
      fpa = Place.fpa__node(r["name"] ,bytes(r["path"]))
      if not os.path.isdir(fpa) or os.path.islink(fpa):
        log.tally("gone, or not a directory now")
        continue
      if os.path.isfile(fpa + b"/.git"):
        log.tally("submodules passed over: git_project__clecate takes those")
        continue
      try:
        set__commit = commit__set(r["name"] ,bytes(r["path"]))
      except _git.GitError as why:
        db.begin(); problem(r ,f"git cannot read it: {why}"); db.commit()
        continue
      if not set__commit:
        log.tally("projects with no commits passed over")
        continue
      list__holder = [n for n in list__sharing
                      if (c := commit__of_corpus(n ,row__node(db ,n))) is not None and set__commit <= c]
      if not list__holder:
        log.tally("not held: the corpus projects it shares history with lack some of its commits, or are no representatives")
        continue
      git_dir ,work_tree = _git.git_dir__of(r["name"] ,bytes(r["path"]))
      try:
        list__present ,list__absent = difference__of(git_dir ,work_tree)
      except (DifferenceError ,_git.GitError) as why:
        db.begin(); problem(r ,f"its commits are held, but its working tree cannot be kept: {why}"); db.commit()
        continue
      if not list__present and not list__absent:
        log.tally("held, nothing differing: git_project__clecate takes those")
        continue
      db.begin()
      Operation.member__append(db ,id__held ,Operation.member__next(db ,id__held) ,[node] + list__holder ,id)
      for path in list__present:
        path__node = bytes(r["path"]) + b"/" + path
        st = os.lstat(fpa + b"/" + path)
        db.execute("INSERT OR IGNORE INTO Jizo__node(storage ,path) VALUES(? ,?)" ,(r["storage"] ,path__node))
        node__file = db.value("SELECT id FROM Jizo__node WHERE storage = ? AND path = ?" ,(r["storage"] ,path__node))
        db.execute("INSERT INTO Jizo__file_metadata(node ,length ,modified ,mode ,listed) VALUES(? ,? ,? ,? ,?)"
                   " ON CONFLICT(node) DO UPDATE SET length = excluded.length ,modified = excluded.modified"
                   " ,mode = excluded.mode ,listed = excluded.listed"
                   ,(node__file ,st.st_size ,st.st_mtime_ns ,st.st_mode ,now()))
        Operation.member__append(db ,id__files ,Operation.member__next(db ,id__files) ,[node__file] ,id)
      db.commit()
      log.line("held" ,display ,f"{_git.count__text(len(list__present) ,'differing file')}, {_git.count__text(len(list__absent) ,'tracked file')} missing;"
               f" its commits held by {Place.path__display(row__node(db ,list__holder[0])['name'] ,row__node(db ,list__holder[0])['path'])}")
    db.begin()
    Operation.complete(db ,id)
    db.commit()
  except KeyboardInterrupt:
    db.rollback()
    log.line("interrupted" ,FUNCTION__LS ,f"carry it on with Variable.resume({name__held!r})")
    log.summary()
    return
  except BaseException:
    db.rollback()
    raise
  log.summary([(Variable.count_of__member(db ,id__held) ,f"projects in {name__held}")
               ,(Variable.count_of__member(db ,id__files) ,f"files in {name__files}")])


# --------------------------------------------------------------------------------
# git_project__clecate_held

def clecate__make(db ,name__held ,name__classes ,name__clecated ,preview=False ,out=silent):
  """Record the call, appending to clecated, then run it; with preview, say only."""
  id__clecated = Variable.id__of(db ,name__clecated)
  for each in (name__held ,name__classes):
    Variable.input__check(db ,each)
  if preview:
    clecate__run(db ,None ,name__held ,name__classes ,preview=True ,out=out)
    return
  db.begin()
  id = Operation.start(db ,FUNCTION__CLECATE ,id__clecated ,[name__held ,name__classes ,name__clecated])
  db.commit()
  clecate__run(db ,id ,out=out)

def representative__map(db ,name__classes):
  "{retired node: (digest ,[corpus node of its digest])} of the classes"
  found = {}
  def digest__of(node):
    return db.value("SELECT value FROM Jizo__sha256 WHERE node = ?" ,(node,))
  for _ ,list__part in Variable.list__member__part(db ,Variable.input__check(db ,name__classes)):
    list__corpus = list__part[0] if list__part else []
    list__retired = list__part[1] if len(list__part) > 1 else []
    digest__corpus = [(n ,digest__of(n)) for n in list__corpus]
    for node in list__retired:
      digest = digest__of(node)
      if digest is None: continue
      found[node] = (digest ,[n for n ,d in digest__corpus if d == digest])
  return found

def file__recorded(db ,id ,r):
  "the nodes of the files the operation id recorded under the project of row r"
  path = bytes(r["path"])
  return [x["node"] for x in db.rows("SELECT d.node ,n.path FROM Jizo__clecate d JOIN Jizo__node n ON n.id = d.node"
                                    " WHERE d.operation = ? AND d.kind = 'file' AND n.storage = ?" ,(id ,r["storage"]))
          if bytes(x["path"]).startswith(path + b"/")]

def clecate__run(db ,id ,name__held=None ,name__classes=None ,preview=False ,out=silent):
  if not preview:
    name__held ,name__classes ,name__clecated = Operation.list__argument(db ,id)
    id__clecated = Variable.id__of(db ,name__clecated)
  log = Log(f"{FUNCTION__CLECATE}  {name__held}  by {name__classes}" + (f"  recorded in {name__clecated}" if not preview else "")
            ,preview=preview ,out=out)
  storage__corpus = storage__session(db)
  representative = representative__map(db ,name__classes)
  set__sighted = set()
  list__fpa__clecated = []
  length__freed = 0

  def refuse(r ,why):
    log.line("left" ,Place.path__display(r["name"] ,r["path"]) ,why)
    if not preview:
      Operation.problem__record(db ,id ,r["storage"] ,r["path"] ,f"not clecated: {why}")
      db.commit()

  def append(member ,list__file):
    db.begin()
    Operation.member__append(db ,id__clecated ,Operation.member__next(db ,id__clecated) ,member ,id)
    for node__file in list__file:
      Operation.member__append(db ,id__clecated ,Operation.member__next(db ,id__clecated)
                               ,[node__file] + representative.get(node__file ,(None ,[]))[1] ,id)
    db.commit()

  def record__drop(node ,list__file):
    db.begin()
    for table in ("Jizo__clecate__git_file" ,"Jizo__clecate__git_absent"):
      db.execute(f"DELETE FROM {table} WHERE operation = ? AND node = ?" ,(id ,node))
    for n in [node] + list__file:
      db.execute("DELETE FROM Jizo__clecate WHERE operation = ? AND node = ?" ,(id ,n))
    db.commit()

  list__member = Variable.list__member(db ,Variable.input__check(db ,name__held))
  list__member.sort(key=lambda m: -row__node(db ,m[0])["path"].count(b"/"))
  for member in list__member:
    node = member[0]
    r = row__node(db ,node)
    path = bytes(r["path"])
    display = Place.path__display(r["name"] ,path)
    if not preview and db.value("SELECT 1 FROM Jizo__element WHERE operation = ? AND node = ? AND position = 0" ,(id ,node)):
      log.tally("clecated before this was resumed")
      continue
    if r["storage"] == storage__corpus:
      refuse(r ,"it is on the corpus, which holds the session")
      continue
    if r["name"] not in set__sighted:
      Storage.sight(db ,r["name"])
      set__sighted.add(r["name"])
    fpa = Place.fpa__node(r["name"] ,path)
    if any(fpa.startswith(d + b"/") for d in list__fpa__clecated):
      log.line("gone" ,display ,"clecated with the project it is nested in")
      continue
    is__recorded = not preview and Record.is__recorded(db ,id ,node)
    if is__recorded and not os.path.lexists(fpa):
      append(member ,file__recorded(db ,id ,r))
      log.line("gone" ,display ,"clecated before this was resumed; recorded now")
      continue
    if Record.operation__clecating(db ,node ,id) is not None:
      log.tally(Record.TAG__CLECATED_BEFORE)
      continue
    if not os.path.isdir(fpa) or os.path.islink(fpa):
      refuse(r ,"it is not there as a directory now")
      continue
    if os.path.lexists(fpa + b"/.git") and not os.path.isdir(fpa + b"/.git"):
      refuse(r ,"its .git is not a directory; git_project__clecate takes submodules")
      continue
    list__nested__left = [p for p in _git.list__nested(fpa)
                          if not any(p == d or p.startswith(d + b"/") for d in list__fpa__clecated)]
    if list__nested__left:
      refuse(r ,f"the project nested in it at {Place.bytes__text(os.path.relpath(list__nested__left[0] ,fpa))}"
             " is not clecated with a record of its own")
      continue
    # what differs now, each file with its digest read, unchanged since, and a corpus file of its content
    try:
      git_dir ,work_tree = _git.git_dir__of(r["name"] ,path)
      list__present ,list__absent = difference__of(git_dir ,work_tree)
    except (DifferenceError ,_git.GitError) as why:
      refuse(r ,f"its working tree cannot be kept: {why}")
      continue
    list__file ,list__missing ,list__changed = [] ,[] ,[]
    length__file = 0
    for p in list__present:
      node__file = db.value("SELECT id FROM Jizo__node WHERE storage = ? AND path = ?" ,(r["storage"] ,path + b"/" + p))
      entry = representative.get(node__file)
      if entry is None or not entry[1]:
        list__missing.append(p)
        continue
      st = os.lstat(fpa + b"/" + p)
      digest = db.row("SELECT length ,modified FROM Jizo__sha256 WHERE node = ?" ,(node__file,))
      if digest is None or (digest["length"] ,digest["modified"]) != (st.st_size ,st.st_mtime_ns):
        list__changed.append(p)
        continue
      list__file.append(node__file)
      length__file += st.st_size
    if list__changed:
      refuse(r ,f"{Place.bytes__text(list__changed[0])}, and {len(list__changed) - 1} more, changed since its digest was read"
             if len(list__changed) > 1 else f"{Place.bytes__text(list__changed[0])} changed since its digest was read")
      continue
    if list__missing:
      refuse(r ,f"{len(list__missing)} of its {_git.count__text(len(list__present) ,'differing file')} not on the corpus,"
             f" such as {Place.bytes__text(list__missing[0])}")
      continue
    text__kept = (f"{_git.count__text(len(list__file) ,'differing file')} kept on the corpus, {_git.count__text(len(list__absent) ,'tracked file')} missing;"
                  f" its commits held by {Place.path__display(row__node(db ,member[1])['name'] ,row__node(db ,member[1])['path'])}")
    if preview:
      log.line("would clecate" ,display ,text__kept)
      list__fpa__clecated.append(fpa)
      length__freed += Record.byte__of(fpa)
      continue
    if not is__recorded:
      try:
        db.begin()
        Record.git__record(db ,id ,node ,fpa ,False)
        # the differing files are records of their own: the project's length is what its own record keeps
        db.execute("UPDATE Jizo__clecate SET length = length - ? WHERE operation = ? AND node = ?" ,(length__file ,id ,node))
        db.executemany("INSERT OR IGNORE INTO Jizo__clecate__git_absent(operation ,node ,path) VALUES(? ,? ,?)"
                       ,[(id ,node ,p) for p in list__absent])
        for node__file in list__file:
          Record.file__record(db ,id ,node__file ,representative[node__file][0])
        Record.holder__record(db ,id ,r["storage"] ,path)
        db.commit()
      except (Record.ClecateError ,OSError) as why:
        db.rollback()
        refuse(r ,f"what clecating it would lose cannot be recorded: {why}")
        continue
    else:
      list__file = file__recorded(db ,id ,r)
    try:
      length = Record.byte__of(fpa)
      _git.tree__clecate(fpa)
    except _git.ClecateRefused as why:
      refuse(r ,str(why))
      continue
    except OSError as error:
      if error.errno == errno.EROFS: record__drop(node ,list__file)
      refuse(r ,"the storage is mounted read-only; mount it read-write to clecate" if error.errno == errno.EROFS
             else f"clecating it failed, part way perhaps: {error.strerror}")
      continue
    list__fpa__clecated.append(fpa)
    append(member ,list__file)
    length__freed += length
    log.line("clecated" ,display ,f"record {Record.record__text(id ,node)}; {text__kept}")
  if not preview:
    db.begin()
    Operation.complete(db ,id)
    db.commit()
  log.summary([(length__freed ,"bytes freed" if not preview else "bytes that would be freed")])
  if not preview and log.count.get("clecated"):
    out(Record.hint__text(name__clecated))


# --------------------------------------------------------------------------------
# restoring: called by Operation·Restore once the project is checked out from its commit

def list__path__absent(db ,record):
  "the tracked files, relative to the project of the git record, its working tree did not hold"
  return [bytes(r["path"]) for r in db.rows("SELECT path FROM Jizo__clecate__git_absent WHERE operation = ? AND node = ?"
                                            ,(record["operation"] ,record["node"]))]

def list__path__differing(db ,record):
  "the files, relative to the project of the git record, that differed from its commit: their own records copy them back"
  path ,found = record["path"] ,[]
  for r in db.rows("SELECT n.path FROM Jizo__clecate d JOIN Jizo__node n ON n.id = d.node"
                   " WHERE d.operation = ? AND d.kind = 'file' AND n.storage = ?" ,(record["operation"] ,record["storage"])):
    p = bytes(r["path"])
    if p.startswith(path + b"/"): found.append(p[len(path) + 1:])
  return found

def checkout__adjust(db ,record ,fpa):
  """
  Take away from the project checked out at fpa what its working tree did
  not hold as the commit has it: each tracked file missing, with a directory
  that leaves empty and that was not recorded as an empty one; and each file
  that differed, which its own record copies back.
  """
  set__directory__kept = {bytes(r["path"]) for r in db.rows(
    "SELECT path FROM Jizo__clecate__git_file WHERE operation = ? AND node = ? AND content IS NULL"
    ,(record["operation"] ,record["node"]))}
  for p in list__path__differing(db ,record):
    if os.path.lexists(fpa + b"/" + p) and not os.path.isdir(fpa + b"/" + p): os.unlink(fpa + b"/" + p)
  for p in list__path__absent(db ,record):
    if os.path.lexists(fpa + b"/" + p) and not os.path.isdir(fpa + b"/" + p): os.unlink(fpa + b"/" + p)
    parent = os.path.dirname(p)
    while parent and parent not in set__directory__kept:
      try: os.rmdir(fpa + b"/" + parent)
      except OSError: break
      parent = os.path.dirname(parent)


# --------------------------------------------------------------------------------
# resuming

def run(db ,id ,out=silent):
  function = db.value("SELECT function FROM Jizo__operation WHERE id = ?" ,(id,))
  if function == FUNCTION__LS: ls__run(db ,id ,out=out)
  else: clecate__run(db ,id ,out=out)
