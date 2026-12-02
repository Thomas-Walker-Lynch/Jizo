# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Operation·Restore - undoing clecates, from their records and the
corpus.

Archive.Record.restore(clecated ,name [,under] [,preview]) undoes the clecates
recorded in clecated, a variable's name or a list of names, as
git_project__clecate, file__clecate and directory__clecate_empty append them,
and appends to the variable name a member for each node restored. With
under, a path such as '/mnt/Jizo/Raisinette/old/photo', only the clecates
of that node and of nodes under it are undone. Given records, each a
record's name, '<operation>:<node>', as a clecate's log line and
Archive.Record.find print it, only those are undone: Archive.Record.undo
calls it so.

What each record gives back:

  directory  made again, with its mode, as below, and modification time
  git        made again: its repository's files from the record, its
  git-bare   objects from the corpus projects that hold its commits,
             then its working tree checked out from its HEAD. A
             submodule's repository is made again where its .git file
             names it, in the .git/modules of the project holding it,
             which is to be there, as restoring that project first makes it
  file       copied from a representative, a corpus file of its class, or
             the start of one, for a prefix make__class__prefix found, with
             its mode, as below, and modification time. The copy's digest is checked
             against the one recorded; a representative changed since, such as a
             file edited on the corpus, is passed over for the next.

  archive    written again whole, from the members kept in the archive
             there now, if archive__thin thinned it, and the representatives of
             those it left out: the same members, content and metadata, not
             the same bytes, as the compression differs

A temporary node, temporary__clecate clecated, is passed over: nothing of it
was kept. So is a distribution distribution__clecate clecated, its publisher
keeping it: the log says where to fetch a clone again.

Directories are made first, shallowest first, then the git projects, then
the files, so each has the directory that holds it; a directory that holds
a node restored and was not itself recorded is made, and said. A recorded
directory found there already, such as one made so, is given its
modification time.

A mode is given back as a node is made, so a restore gives back the bits
the view shows: the view of a storage in /mnt/Jizo shows the owner's bits,
none for group and other, and refuses chmod. A node is
not restored over anything there now; a git project is restored into a
directory that is there and empty, such as the one its holding project's
checkout makes for it. A restore that fails part way is taken back, and
why is recorded with the operation.

Each restore is recorded, and committed, as soon as it is done, with the
clecate it undoes, so a clecate is restored once: resuming carries on with
those left, and the clecates of a record restored before are passed over.
With preview, what would be restored is said, and nothing is changed.
"""

import errno ,hashlib ,importlib ,os ,stat ,subprocess

import Place
import Storage
import Variable
import Operation
import Record
from Log import Log ,silent

_git = importlib.import_module("Operation·Git")
_archive = importlib.import_module("Operation·Archive")
_distribution = importlib.import_module("Operation·Distribution")
_held = importlib.import_module("Operation·GitHeld")
import ArchiveFile

FUNCTION = "restore"
RANK__KIND = {"directory": 0 ,"git": 1 ,"git-bare": 1 ,"file": 2 ,"archive": 3 ,"temporary": 4 ,"distribution": 4}
BYTE__CHUNK = 1 << 20


class RestoreError(Exception):
  pass


MARK__SCRATCHPAD = "scratchpad="
MARK__RECORD = "record="

def make(db ,clecated ,name ,under=None ,scratchpad=None ,preview=False ,record=None ,out=silent):
  """Record the restore, appending to the variable name, then run it; with preview, say only. record, a record's name or a list of them, limits it to those."""
  list__clecated = [clecated] if isinstance(clecated ,str) else list(clecated)
  if not list__clecated:
    raise Operation.OperationError("give clecated a variable's name, or a list of names")
  if name in list__clecated:
    raise Operation.OperationError("the record of what is restored is a variable of its own, not one it reads")
  id__variable = Variable.id__of(db ,name)
  for each in list__clecated:
    Variable.input__check(db ,each)
  list__under = []
  if under is not None:
    Place.storage_and_tree(under)
    list__under = [Place.text__display(Place.absolute(under))]
  list__scratchpad = [] if scratchpad is None else [MARK__SCRATCHPAD + Place.text__display(Place.absolute(scratchpad))]
  list__chosen = [] if record is None else [Record.record__parse(r) for r in ([record] if isinstance(record ,str) else record)]
  if preview:
    run__restore(db ,None ,list__clecated ,list__under ,preview=True ,list__chosen=list__chosen ,out=out)
    return
  db.begin()
  id = Operation.start(db ,FUNCTION ,id__variable ,list__clecated + [name] + list__under + list__scratchpad
                       + [MARK__RECORD + Record.record__text(*r) for r in list__chosen])
  db.commit()
  run__restore(db ,id ,out=out)

def list__record(db ,list__clecated ,list__under ,list__chosen=()):
  "the clecate records of the variables, as dicts, each with its representatives, those under the path when one is given, and those chosen, (operation ,node) each, when some are"
  set__chosen = set(list__chosen)
  if list__under:
    name__under ,tree__under = Place.storage_and_tree(list__under[0])
  found = []
  for each in list__clecated:
    id__variable = Variable.input__check(db ,each)
    for r in db.rows(f"SELECT e.member ,d.operation ,d.node ,d.kind ,d.mode ,d.modified ,d.length ,d.sha256"
                     f" ,n.storage ,n.path ,s.name FROM ({Variable.SQL__VALUE}) e"
                     " JOIN Jizo__clecate d ON d.operation = e.operation AND d.node = e.node"
                     " JOIN Jizo__node n ON n.id = d.node JOIN Jizo__storage s ON s.id = n.storage"
                     " WHERE e.position = 0" ,(id__variable,)):
      record = dict(r)
      record["path"] = bytes(record["path"])
      if set__chosen and (record["operation"] ,record["node"]) not in set__chosen: continue
      if list__under:
        if record["name"] != name__under: continue
        if tree__under and record["path"] != tree__under and not record["path"].startswith(tree__under + b"/"): continue
      record["representative"] = [(w["name"] ,bytes(w["path"])) for w in db.rows(
        "SELECT s.name ,n.path FROM Jizo__element e JOIN Jizo__node n ON n.id = e.node JOIN Jizo__storage s ON s.id = n.storage"
        " WHERE e.variable = ? AND e.member = ? AND e.position > 0 ORDER BY e.position" ,(id__variable ,record["member"]))]
      found.append(record)
  if set__chosen:
    found = record__with_project(db ,list__clecated ,list__under ,found)
  # the same node clecated, or thinned, twice: the later undone first
  found.sort(key=lambda r: (RANK__KIND[r["kind"]] ,r["path"].count(b"/") ,r["path"] ,-r["operation"]))
  return found

def project__of(db ,record):
  """
  (operation ,node ,path) of the git record of the same operation holding
  record, a file the working tree of a clecated project held that differed
  from its commit; None when there is none.
  """
  if record["kind"] in ("git" ,"git-bare"): return None
  path = record["path"]
  for r in db.rows("SELECT d.node ,n.path FROM Jizo__clecate d JOIN Jizo__node n ON n.id = d.node"
                   " WHERE d.operation = ? AND d.kind = 'git' AND n.storage = ?" ,(record["operation"] ,record["storage"])):
    p = bytes(r["path"])
    if path.startswith(p + b"/"): return (record["operation"] ,r["node"] ,p)
  return None

def record__with_project(db ,list__clecated ,list__under ,found):
  """
  The records found, chosen ones, with each git record's differing files,
  and each such file's project, and its other files: a project and the
  files that differed from its commit are restored together.
  """
  every = list__record(db ,list__clecated ,list__under)
  set__project = set()
  for record in found:
    if record["kind"] == "git": set__project.add((record["operation"] ,record["node"] ,record["path"]))
    else:
      project = project__of(db ,record)
      if project is not None: set__project.add(project)
  set__chosen = {(r["operation"] ,r["node"]) for r in found}
  for operation ,node ,path in set__project:
    set__chosen.add((operation ,node))
    for record in every:
      if record["operation"] == operation and record["path"].startswith(path + b"/") and record["kind"] == "file":
        set__chosen.add((record["operation"] ,record["node"]))
  return [r for r in every if (r["operation"] ,r["node"]) in set__chosen]

def is__empty_directory(fpa):
  return os.path.isdir(fpa) and not os.path.islink(fpa) and next(os.scandir(fpa) ,None) is None

def representative__open(name__storage ,path):
  "the content of a representative: a file, or an archive's member, '<archive>//<member>'"
  if ArchiveFile.MARK__MEMBER in path: return _archive.member__open(name__storage ,path)
  return open(Place.fpa__node(name__storage ,path) ,"rb")

def file__copy(representative ,fpa__to ,length ,digest ,mode ,modified):
  """
  Copy the first length bytes of the representative (storage name ,path), all of
  it for a duplicate, the start for a prefix, to fpa__to, which is not
  there, through a file beside it; True when the copy is length bytes long,
  with the digest digest, and it is in place, with mode and modified; False,
  with nothing left, when it is not.
  """
  fpa__temporary = os.path.dirname(fpa__to) + b"/.Jizo-restore." + os.path.basename(fpa__to)
  h = hashlib.sha256()
  try:
    fd = os.open(fpa__temporary ,os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC ,stat.S_IMODE(mode))
    with representative__open(*representative) as stream ,open(fd ,"wb") as target:
      left = length
      while left > 0 and (chunk := stream.read(min(left ,BYTE__CHUNK))):
        h.update(chunk)
        target.write(chunk)
        left -= len(chunk)
    if left > 0 or h.digest() != digest:
      os.unlink(fpa__temporary)
      return False
    os.utime(fpa__temporary ,ns=(modified ,modified))
    if os.path.lexists(fpa__to):
      raise RestoreError("something was put there while it was copied")
    os.rename(fpa__temporary ,fpa__to)
    return True
  except BaseException:
    if os.path.lexists(fpa__temporary): os.unlink(fpa__temporary)
    raise

def git__command(*argument ,stdin=subprocess.DEVNULL):
  result = subprocess.run(_git.LIST__GIT + list(argument) ,stdin=stdin ,capture_output=True ,env=_git.ENV__GIT)
  if result.returncode != 0:
    said = result.stderr.decode("utf-8" ,"backslashreplace").strip().splitlines()
    raise RestoreError(f"git {argument[2] if argument[0] == '--git-dir' else argument[0]}: {said[-1] if said else 'failed'}")
  return result.stdout

def row__write(fpa__node ,r):
  "make the node of a git record's row at fpa__node: an empty directory, or a file with its content, mode and time"
  if r["content"] is None:
    os.makedirs(fpa__node ,exist_ok=True)
    return
  os.makedirs(os.path.dirname(fpa__node) ,exist_ok=True)
  with open(os.open(fpa__node ,os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC ,stat.S_IMODE(r["mode"])) ,"wb") as f:
    f.write(r["content"])
  os.utime(fpa__node ,ns=(r["modified"] ,r["modified"]))

def module__of(db ,record ,fpa):
  """
  The repository, as an absolute path in bytes, a submodule's record names
  in its .git row, resolved from fpa; None when the record is of no
  submodule. Refused when it lies outside the storage.
  """
  content = db.value("SELECT content FROM Jizo__clecate__git_file WHERE operation = ? AND node = ? AND path = ?"
                     " AND content IS NOT NULL" ,(record["operation"] ,record["node"] ,Record.PATH__DOT_GIT))
  if content is None: return None
  git_dir = Record.gitdir__parse(fpa ,bytes(content))
  fpa__root = os.path.realpath(Place.fpa__node(record["name"] ,b""))
  if git_dir is None or not (git_dir + b"/").startswith(fpa__root + b"/"):
    raise RestoreError("its record's .git file names no repository on its storage")
  return git_dir

def git__restore(db ,record ,fpa):
  """
  Make the git project of record again at fpa, a directory that is not
  there, or is empty; the representative supplies its objects. A
  submodule's repository is made again where its .git file names it, in
  the .git/modules of the project holding it, and is taken back should the
  restore fail.
  """
  is__bare = record["kind"] == "git-bare"
  git_dir__module = module__of(db ,record ,fpa)
  if git_dir__module is not None and os.path.lexists(git_dir__module) and not is__empty_directory(git_dir__module):
    raise RestoreError(f"its repository's place, {Place.text__display(git_dir__module)}, holds something now")
  try:
    git__restore__made(db ,record ,fpa ,is__bare ,git_dir__module)
  except BaseException:
    if git_dir__module is not None and os.path.lexists(git_dir__module): _git.tree__clecate(git_dir__module)
    raise

def git__restore__made(db ,record ,fpa ,is__bare ,git_dir__module):
  # made from the record, not by git init, which would chmod, refused by the view
  os.makedirs(fpa ,exist_ok=True)
  git_dir = fpa if is__bare else git_dir__module or fpa + b"/.git"
  for d in (b"objects/pack" ,b"objects/info" ,b"refs"):
    os.makedirs(git_dir + b"/" + d ,exist_ok=True)
  for r in db.rows("SELECT path ,mode ,modified ,content FROM Jizo__clecate__git_file WHERE operation = ? AND node = ?"
                   " ORDER BY path" ,(record["operation"] ,record["node"])):
    path = bytes(r["path"])
    if git_dir__module is not None and path.startswith(Record.PATH__DOT_GIT + b"/"):
      # a submodule's repository file, kept under .git/
      row__write(git_dir__module + path[len(Record.PATH__DOT_GIT):] ,r)
    else:
      row__write(fpa + b"/" + path ,r)
  if not record["representative"]:
    raise RestoreError("its record names no corpus project holding its commits")
  for name__storage ,path in record["representative"]:
    git_dir__representative ,_ = _git.git_dir__of(name__storage ,path)
    pack = subprocess.Popen(_git.LIST__GIT + ["--git-dir" ,git_dir__representative ,"pack-objects" ,"--all" ,"--reflog" ,"--stdout" ,"-q"]
                            ,stdin=subprocess.DEVNULL ,stdout=subprocess.PIPE ,stderr=subprocess.DEVNULL ,env=_git.ENV__GIT)
    try:
      git__command("--git-dir" ,git_dir ,"index-pack" ,"--stdin" ,stdin=pack.stdout)
    finally:
      pack.stdout.close()
      if pack.wait() != 0: raise RestoreError(f"git pack-objects of {Place.path__display(name__storage ,path)} failed")
  try:
    git__command("--git-dir" ,git_dir ,"fsck" ,"--connectivity-only" ,"--no-progress")
  except RestoreError as why:
    raise RestoreError(f"the corpus projects do not hold all of its commits now ({why})")
  if not is__bare and subprocess.run(_git.LIST__GIT + ["--git-dir" ,git_dir ,"rev-parse" ,"-q" ,"--verify" ,"HEAD"]
                                     ,stdin=subprocess.DEVNULL ,capture_output=True ,env=_git.ENV__GIT).returncode == 0:
    # read-tree, not reset or checkout, which would add to the reflogs restored
    git__command("--git-dir" ,git_dir ,"--work-tree" ,fpa ,"read-tree" ,"--reset" ,"-u" ,"HEAD")
    # a project whose working tree differed from its commit: what it did not hold is taken away, and its
    # differing files, records of their own, are copied back after it
    _held.checkout__adjust(db ,record ,fpa)

def run__restore(db ,id ,list__clecated=None ,list__under=None ,preview=False ,list__chosen=() ,out=silent):
  scratchpad = None
  if not preview:
    list__argument = Operation.list__argument(db ,id)
    list__chosen = []
    while list__argument[-1].startswith(MARK__RECORD):
      list__chosen.insert(0 ,Record.record__parse(list__argument.pop()[len(MARK__RECORD):]))
    if list__argument[-1].startswith(MARK__SCRATCHPAD):
      scratchpad = list__argument.pop()[len(MARK__SCRATCHPAD):]
    list__under = [list__argument.pop()] if list__argument[-1].startswith("/") else []
    *list__clecated ,name = list__argument
    id__variable = Variable.id__of(db ,name)
  log = Log(f"{FUNCTION}  {', '.join(list__clecated)}" + (f"  under {list__under[0]}" if list__under else "")
            + (f"  records {', '.join(Record.record__text(*r) for r in list__chosen)}" if list__chosen else "")
            + (f"  into {name}" if not preview else "") ,preview=preview ,out=out)
  list__found = list__record(db ,list__clecated ,list__under ,list__chosen)
  for name__storage in sorted({r["name"] for r in list__found} | {w[0] for r in list__found for w in r["representative"]}):
    Storage.sight(db ,name__storage)
  list__directory__made = []  # (storage name ,path ,modified) of the directories restored; their times are set last, once nothing more is put in them
  set__holder = set()         # (storage name ,path) of each directory holding a node restored
  set__made = set()           # in a preview, the directories that would be made
  set__project__restored = set()  # (operation ,node) of each git project restored, or that would be, in this run

  def problem(record ,why):
    log.line("left" ,Place.path__display(record["name"] ,record["path"]) ,why)
    if not preview:
      Operation.problem__record(db ,id ,record["storage"] ,record["path"] ,f"not restored: {why}")
      db.commit()

  def done(record):
    set__holder.add((record["name"] ,record["path"].rpartition(b"/")[0]))
    db.begin()
    db.execute("INSERT OR IGNORE INTO Jizo__clecate__restored(operation__clecate ,node ,operation) VALUES(? ,? ,?)"
               ,(record["operation"] ,record["node"] ,id))
    Operation.member__append(db ,id__variable ,Operation.member__next(db ,id__variable) ,[record["node"]] ,id)
    db.commit()

  def is__there(fpa):
    return os.path.lexists(fpa) or fpa in set__made

  def parent__make(record ,fpa):
    "make the directories holding fpa that are not there"
    fpa__parent = os.path.dirname(fpa)
    if os.path.isdir(fpa__parent) or fpa__parent in set__made: return
    # in a preview, a directory inside a project that would be checked out
    if preview and any(fpa__parent.startswith(d + b"/") for d in set__made): return
    log.line("made" ,Place.text__display(fpa__parent) + "/" ,"it held what is restored, and was not recorded")
    if preview: set__made.add(fpa__parent)
    else: os.makedirs(fpa__parent)

  for record in list__found:
    display = Place.path__display(record["name"] ,record["path"])
    if db.value("SELECT 1 FROM Jizo__clecate__restored WHERE operation__clecate = ? AND node = ?"
                ,(record["operation"] ,record["node"])):
      log.tally("restored before")
      continue
    fpa = Place.fpa__node(record["name"] ,record["path"])
    kind = record["kind"]
    if kind == "temporary":
      log.tally("temporary, clecated for good, passed over")
      continue
    if kind == "distribution":
      url = _distribution.origin__of(db ,record["operation"] ,record["node"])
      log.line("for good" ,display ,f"a distribution: fetch it again, {'from ' + url if url else 'from where it is published'}")
      continue
    if kind == "archive":
      length__kept = db.value("SELECT length__kept FROM Jizo__clecate__archive WHERE operation = ? AND node = ?"
                              ,(record["operation"] ,record["node"]))
      if length__kept is None: parent__make(record ,fpa)
      if preview:
        log.line("restored" ,display ,"written again whole, from " + ("its representatives" if length__kept is None
                                                                       else "the members kept and the representatives"))
        continue
      try:
        _archive.restore(db ,record ,fpa ,_archive.dirpa__scratchpad(scratchpad))
      except (ArchiveFile.ArchiveError ,OSError) as why:
        problem(record ,f"writing it again failed: {getattr(why ,'strerror' ,None) or why}")
        continue
      log.line("restored" ,display ,"written again whole: the same members and content, not the same bytes")
      done(record)
      continue
    if kind == "directory":
      if os.path.isdir(fpa) and not os.path.islink(fpa):
        log.line("there" ,display + "/" ,"a directory is there already; its modification time is set")
        if not preview:
          list__directory__made.append((record["name"] ,record["path"] ,record["modified"]))
          done(record)
        continue
      if is__there(fpa):
        problem(record ,"something that is not a directory is there now")
        continue
      parent__make(record ,fpa)
      log.line("restored" ,display + "/")
      if preview:
        set__made.add(fpa)
        continue
      try:
        os.mkdir(fpa ,stat.S_IMODE(record["mode"]))
      except OSError as error:
        problem(record ,f"making it failed: {error.strerror}")
        continue
      list__directory__made.append((record["name"] ,record["path"] ,record["modified"]))
      done(record)
    elif kind in ("git" ,"git-bare"):
      is__empty = is__empty_directory(fpa)
      if os.path.lexists(fpa) and not is__empty:
        problem(record ,"something is there now")
        continue
      representative = ", ".join(Place.path__display(*w) for w in record["representative"])
      if preview:
        parent__make(record ,fpa)
        log.line("restored" ,display ,f"its commits from {representative}")
        set__made.add(fpa)
        set__project__restored.add((record["operation"] ,record["node"]))
        continue
      parent__make(record ,fpa)
      try:
        git__restore(db ,record ,fpa)
      except (RestoreError ,_git.GitError ,OSError) as why:
        if os.path.lexists(fpa): _git.tree__clecate(fpa)
        if is__empty: os.mkdir(fpa)
        problem(record ,str(why))
        continue
      list__directory__made.append((record["name"] ,record["path"] ,record["modified"]))
      log.line("restored" ,display ,f"its commits from {representative}")
      set__project__restored.add((record["operation"] ,record["node"]))
      done(record)
    else:
      project = project__of(db ,record)
      if project is not None and project[:2] not in set__project__restored and not db.value(
          "SELECT 1 FROM Jizo__clecate__restored WHERE operation__clecate = ? AND node = ?" ,project[:2]):
        problem(record ,f"it differed from the commit of the project holding it, which is not restored:"
                f" undo it with {Record.record__text(*project[:2])}")
        continue
      if is__there(fpa):
        problem(record ,"something is there now")
        continue
      parent__make(record ,fpa)
      if preview:
        if any(os.path.isfile(Place.fpa__node(w[0] ,w[1].partition(ArchiveFile.MARK__MEMBER)[0])) for w in record["representative"]):
          log.line("restored" ,display ,"from " + Place.path__display(*record["representative"][0]))
        else:
          problem(record ,"no representative of it is on the corpus now")
        continue
      used = None
      # the representatives recorded, then any corpus file with the content, should they have changed or gone
      list__candidate = record["representative"] + [(r["name"] ,bytes(r["path"])) for r in db.rows(
        "SELECT s.name ,n.path FROM Jizo__sha256 h JOIN Jizo__node n ON n.id = h.node JOIN Jizo__storage s ON s.id = n.storage"
        " JOIN Jizo__session j ON j.storage = s.name WHERE h.value = ?" ,(record["sha256"],))]
      for w in list__candidate:
        if ArchiveFile.MARK__MEMBER not in w[1] and not os.path.isfile(Place.fpa__node(*w)): continue
        try:
          if file__copy(w ,fpa ,record["length"] ,record["sha256"] ,record["mode"] ,record["modified"]):
            used = w
            break
        except ArchiveFile.ArchiveError:
          continue
        except (RestoreError ,OSError) as why:
          problem(record ,f"copying it failed: {getattr(why ,'strerror' ,None) or why}")
          used = False
          break
      if used is False: continue
      if used is None:
        problem(record ,"no representative has its content now")
        continue
      log.line("restored" ,display ,"from " + Place.path__display(*used))
      done(record)

  # each directory restored, or holding a node restored, is given the time it had before the first clecate in it,
  # or for one restored and not recorded so, the time it had when clecated; deepest first, so setting one does not
  # change the time of one set before
  time = {(name__storage ,path): modified for name__storage ,path ,modified in list__directory__made}
  for name__storage ,path in set(time) | set__holder:
    modified = db.value("SELECT h.modified FROM Jizo__clecate__holder h JOIN Jizo__node n ON n.id = h.node"
                        " JOIN Jizo__storage s ON s.id = n.storage WHERE s.name = ? AND n.path = ? ORDER BY h.operation LIMIT 1"
                        ,(name__storage ,path))
    if modified is not None: time[(name__storage ,path)] = modified
  if not preview:
    for (name__storage ,path) ,modified in sorted(time.items() ,key=lambda d: -d[0][1].count(b"/") if d[0][1] else 1):
      fpa = Place.fpa__node(name__storage ,path)
      if os.path.isdir(fpa): os.utime(fpa ,ns=(modified ,modified))
  if not preview:
    db.begin()
    Operation.complete(db ,id)
    db.commit()
  log.summary()


# --------------------------------------------------------------------------------
# resuming: Operation finds the module by the function's name, and calls run

def run(db ,id ,out=silent):
  run__restore(db ,id ,out=out)
