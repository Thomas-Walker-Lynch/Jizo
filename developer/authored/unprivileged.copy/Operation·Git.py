# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Operation·Git - git projects: finding them, and what the corpus has of them.

ls_git_project(tree ,name [,exclude]) appends to the variable name a member
for each git project under tree: a directory holding .git, a directory or a
file, or a bare repository, a directory holding HEAD, objects/ and refs/.
It does not go into .git, nor into a bare repository, but it does go into a
project's working tree, where other projects can be nested. exclude is as
for ls. It can be interrupted, and resumed, as ls can.

make__list__git_relation(corpus ,retired ,subsumed ,furthered ,related
,unrepresented) compares each project of the variable retired with the projects
of the variable corpus, by their commits, and appends it to one of four
variables, the first that fits:

  subsumed     every branch, tag and stash of it, and every commit its
               reflogs name, is a commit a corpus project holds, and
               it has nothing outside its commits: no change, untracked file
               or ignored file in its working tree. The member is the
               project, then each corpus project holding it.
  furthered    it holds every branch, tag and stash of a corpus
               project whose working tree is clean, and more: commits the
               corpus project lacks, or changes in its working tree.
               Further work was done on it. The member is the project, then
               each corpus project it holds all of.
  related      it shares a root commit with a corpus project, and each
               holds something the other lacks: they have diverged. The
               member is the project, then each related corpus project;
               why it is neither subsumed nor furthered is recorded with the
               operation.
  unrepresented  it shares no history with any corpus project: nothing
               on the corpus vouches for it. The member is the project
               alone. make__list__git_represented appends to the same variable
               the subsumed projects held only in the trash or a cache.

A project that cannot be read, such as one whose .git file names a
repository outside its storage, is recorded as a problem of the operation.
So the four variables and the problems account for every project of
retired. A commit is named by a hash of its content and its history, so this
compares what the projects hold, not their names or file times; an
corpus project with more commits is a newer version.

git is run with nothing of the repository's own that would run a command,
core.fsmonitor and hooks, with no system or account configuration, and with
GIT_OPTIONAL_LOCKS=0, so it writes nothing to a retired archive mounted read-only.
safe.directory=* lets it read a repository another account owns.

make__list__git_relation runs git, and writes nothing until it is done, in
one transaction: an interruption leaves nothing appended, and resuming it
does the whole of it again.

Clecating a project clecates every project nested in its working tree, so
make__list__git_relation counts a project as subsumed only when each project
nested in it is subsumed too, and is in retired; otherwise it is related, and
why is recorded.

make__list__git_represented(projects ,exclude ,represented ,unrepresented) sorts
the members of projects, such as the subsumed list, by their holders: a
member is the retired project, then each corpus project holding it. A
holder is a representative when it is a directory on the corpus still, and
lies in no node of exclude, a variable's name or a list of names, such as
the corpus's trash and caches: a program or its owner clecates what is
there, and the content a clecate relies on is to be kept. A member with a
representative is appended to represented, the retired project then its representatives; a
member without one to unrepresented, the retired project then its holders, for
the administrator. It reads no file, and is done in one transaction: an
interruption leaves nothing appended, and resuming it does the whole again.

git_project__clecate(projects ,clecated [,preview]) clecates the project each
member of the variable projects begins with, and appends to the variable
clecated a member for each: the project clecated, then the rest of its member
in projects, such as the corpus projects that held it. Which projects
are to be clecated is the administrator's choice of list, such as the
subsumed list make__list__git_relation made, and is not checked again: a
project changed since the list was made is clecated as it is now. It never
clecates on the corpus storage, which holds the session, nor
across into another file system mounted inside a project, and it removes
symbolic links without following them; a project it cannot clecate is left,
and why is recorded with the operation.

What clecating a project would lose is recorded first, as Clecate says,
so Archive.Record.restore can undo it: its repository's files but the objects,
which are in the corpus projects. A submodule, whose .git is a file naming
its repository in the .git/modules of the project holding it, is clecated
with that repository, and its directory is left empty, as git submodule
deinit leaves it: the project holding it keeps its reference, the commit
it names, and its status stays clean. A .git file naming a repository
outside the storage, or a linked worktree's, is left. So is a project with
another nested in it that this clecate does not record; nested projects are
clecated deepest first, each with its own record. Each clecate is recorded, and
committed, as soon as it is done, so an interruption leaves the record as
the storage is, and resuming carries on with the projects left. With preview, the checks are made and what would be
clecated is said; nothing is recorded or clecated. The retired storage is to
be mounted read-write.
"""

import errno ,os ,stat ,subprocess

import Record
import Place
import Storage
import Variable
import Operation
from Database import now
from Log import Log ,silent

ENV__GIT = {"PATH": "/usr/bin:/bin" ,"LC_ALL": "C" ,"HOME": "/nonexistent" ,"GIT_OPTIONAL_LOCKS": "0"
            ,"GIT_CONFIG_NOSYSTEM": "1" ,"GIT_CONFIG_GLOBAL": "/dev/null" ,"GIT_TERMINAL_PROMPT": "0"}
LIST__GIT = ["git" ,"-c" ,"core.fsmonitor=false" ,"-c" ,"core.hooksPath=/dev/null" ,"-c" ,"safe.directory=*"
             ,"-c" ,"core.untrackedCache=false"]


class GitError(Exception):
  pass


def count__text(count ,noun):
  return f"{count} {noun}" + ("" if count == 1 else "s")


# --------------------------------------------------------------------------------
# what a directory is

def is__bare(fpa):
  "whether the directory fpa (bytes) is a bare repository"
  return (os.path.isfile(fpa + b"/HEAD") and os.path.isdir(fpa + b"/objects") and os.path.isdir(fpa + b"/refs")
          and not os.path.islink(fpa + b"/objects"))


# --------------------------------------------------------------------------------
# ls_git_project

FUNCTION__LS = "ls_git_project"

def ls__make(db ,tree ,name ,exclude=None ,out=silent):
  """Record ls_git_project of the tree at the path tree, appending to the variable name, then run it."""
  id__variable = Variable.id__of(db ,name)
  if exclude is not None: Variable.input__check(db ,exclude)
  name__storage ,path__tree = Place.storage_and_tree(tree)
  Storage.sight(db ,name__storage)
  if not os.path.isdir(Place.fpa__node(name__storage ,path__tree)):
    raise Operation.OperationError(f"{tree} is not a directory")
  db.begin()
  id = Operation.start(db ,FUNCTION__LS ,id__variable
                       ,[os.fsencode(Place.text__display(Place.path__system(name__storage ,path__tree))) ,name]
                       + ([exclude] if exclude is not None else []))
  db.commit()
  ls__run(db ,id ,out=out)

def ls__run(db ,id ,out=silent):
  tree ,name ,*rest = Operation.list__argument(db ,id)
  exclude = rest[0] if rest else None
  id__variable = Variable.id__of(db ,name)
  name__storage ,path__tree = Place.storage_and_tree(tree)
  storage = Storage.sight(db ,name__storage)
  fpa__root = os.fsencode(Place.dirpa__storage(name__storage))
  set__exclude = set()
  if exclude is not None:
    set__exclude = {r["path"] for r in db.execute(
      f"SELECT n.path FROM ({Variable.SQL__VALUE}) v JOIN Jizo__node n ON n.id = v.node WHERE n.storage = ?"
      ,(Variable.input__check(db ,exclude) ,storage))}
  set__done = {r[0] for r in db.execute("SELECT directory FROM Jizo__operation__progress WHERE operation = ?" ,(id,))}
  log = Log(f"{FUNCTION__LS}  {Place.path__display(name__storage ,path__tree)}  into {name}"
            + (f"  excluding {exclude}" if exclude else "") + ("  (resumed)" if set__done else "") ,out=out)
  member = [Operation.member__next(db ,id__variable)]

  def fpa(path):
    return fpa__root + b"/" + path if path else fpa__root

  def project__append(path ,kind):
    db.execute("INSERT OR IGNORE INTO Jizo__node(storage ,path) VALUES(? ,?)" ,(storage ,path))
    node = db.value("SELECT id FROM Jizo__node WHERE storage = ? AND path = ?" ,(storage ,path))
    if db.value("SELECT 1 FROM Jizo__element WHERE operation = ? AND node = ?" ,(id ,node)) is None:
      Operation.member__append(db ,id__variable ,member[0] ,[node] ,id)
      member[0] += 1
      log.line("found" ,Place.path__display(name__storage ,path) ,kind)

  def directory__process(path):
    "Record the directory path if it is a project; return the subdirectories to go into, sorted."
    if path and is__bare(fpa(path)):
      project__append(path ,"a bare repository")
      return []
    try:
      with os.scandir(fpa(path)) as it:
        list__entry = sorted(it ,key=lambda e: e.name)
    except OSError as error:
      Operation.problem__record(db ,id ,storage ,path ,f"cannot list: {error.strerror}")
      log.error(Place.path__display(name__storage ,path) ,f"cannot list: {error.strerror}")
      return []
    log.tally("directories looked at")
    list__subdirectory = []
    for entry in list__entry:
      path__entry = path + b"/" + entry.name if path else entry.name
      if path__entry in set__exclude:
        log.tally(f"excluded, as in {exclude}")
        continue
      if entry.name == b".git":
        project__append(path ,"a working tree, with .git " + ("a file" if entry.is_file(follow_symlinks=False) else "a directory"))
        continue
      if entry.is_dir(follow_symlinks=False):
        list__subdirectory.append(path__entry)
    if log.is__progress_due():
      log.progress(f"in {Place.path__display(name__storage ,path)}")
    db.commit__due()
    return list__subdirectory

  db.begin()
  try:
    if path__tree not in set__done:
      stack = [(path__tree ,iter(directory__process(path__tree)))]
      while stack:
        path ,it = stack[-1]
        path__child = next(it ,None)
        if path__child is None:
          stack.pop()
          db.execute("INSERT OR IGNORE INTO Jizo__operation__progress(operation ,directory) VALUES(? ,?)" ,(id ,path))
          db.commit__due()
        elif path__child in set__done:
          log.tally("directories done before")
        else:
          stack.append((path__child ,iter(directory__process(path__child))))
    Operation.complete(db ,id)
    db.commit()
  except KeyboardInterrupt:
    db.commit()
    log.line("interrupted" ,f"{FUNCTION__LS} into {name}" ,f"carry it on with Variable.resume({name!r})")
    log.summary()
    return
  except BaseException:
    db.commit()
    raise
  log.summary([(Variable.count_of__member(db ,id__variable) ,f"projects in {name}")])


# --------------------------------------------------------------------------------
# reading a project with git

def git(fpa__git_dir ,fpa__work_tree ,*argument):
  "git's output lines, run on the repository fpa__git_dir, with the working tree fpa__work_tree or none"
  command = LIST__GIT + ["--git-dir" ,fpa__git_dir] + (["--work-tree" ,fpa__work_tree] if fpa__work_tree else []) + list(argument)
  result = subprocess.run(command ,stdin=subprocess.DEVNULL ,capture_output=True ,env=ENV__GIT)
  if result.returncode != 0:
    said = result.stderr.decode("utf-8" ,"backslashreplace").strip().splitlines()
    raise GitError(said[-1] if said else f"git {argument[0]} failed")
  return result.stdout.decode("utf-8" ,"surrogateescape").splitlines()

def git__raw(fpa__git_dir ,fpa__work_tree ,*argument):
  "git's output as bytes, for output separated by NUL, run as git does"
  command = LIST__GIT + ["--git-dir" ,fpa__git_dir] + (["--work-tree" ,fpa__work_tree] if fpa__work_tree else []) + list(argument)
  result = subprocess.run(command ,stdin=subprocess.DEVNULL ,capture_output=True ,env=ENV__GIT)
  if result.returncode != 0:
    said = result.stderr.decode("utf-8" ,"backslashreplace").strip().splitlines()
    raise GitError(said[-1] if said else f"git {argument[0]} failed")
  return result.stdout

def git_dir__of(name__storage ,path):
  """
  (git_dir ,work_tree) of the project at the node path on the storage named
  name__storage, as absolute paths in bytes; work_tree is None for a bare
  repository. A .git file naming a repository outside the storage is refused.
  """
  fpa__root = os.fsencode(Place.dirpa__storage(name__storage))
  fpa = fpa__root + b"/" + path if path else fpa__root
  fpa__dot_git = fpa + b"/.git"
  if os.path.isdir(fpa__dot_git) and not os.path.islink(fpa__dot_git):
    return fpa__dot_git ,fpa
  if os.path.isfile(fpa__dot_git):
    text = open(fpa__dot_git ,"rb").read().strip()
    if not text.startswith(b"gitdir:"):
      raise GitError(".git is a file that does not name a repository")
    target = text[len(b"gitdir:"):].strip()
    git_dir = os.path.realpath(target if os.path.isabs(target) else fpa + b"/" + target)
    if not (git_dir + b"/").startswith(os.path.realpath(fpa__root) + b"/"):
      raise GitError(f"its .git file names {os.fsdecode(target)}, outside the storage; it is not followed")
    return git_dir ,fpa
  if is__bare(fpa):
    return fpa ,None
  raise GitError("it is no longer a git project")

class Project:
  """What git says of the project at the node path on a storage: its tips, roots, commits, and working tree."""

  def __init__(self ,name__storage ,path ,is__corpus=False):
    self.path = path
    self.git_dir ,self.work_tree = git_dir__of(name__storage ,path)
    # the reflogs count: a commit reachable from a reflog alone, such as a stash entry below the top one, is held
    self.set__tip = set(git(self.git_dir ,None ,"rev-list" ,"--all" ,"--reflog" ,"--no-walk"))
    self.set__root = set(git(self.git_dir ,None ,"rev-list" ,"--all" ,"--reflog" ,"--max-parents=0")) if self.set__tip else set()
    self.set__commit = set(git(self.git_dir ,None ,"rev-list" ,"--all" ,"--reflog")) if self.set__tip else set()
    self.count = {"changed": 0 ,"untracked": 0 ,"ignored": 0}
    if self.work_tree is not None:
      for line in git(self.git_dir ,self.work_tree ,"status" ,"--porcelain=v1" ,"--untracked-files=all" ,"--ignored"):
        if line.startswith("??"): self.count["untracked"] += 1
        elif line.startswith("!!"): self.count["ignored"] += 1
        elif line.strip(): self.count["changed"] += 1

  def text__working_tree(self):
    return ", ".join(count__text(n ,f"{k} file") for k ,n in self.count.items() if n) or "nothing"


# --------------------------------------------------------------------------------
# make__list__git_relation

FUNCTION__RELATION = "make__list__git_relation"

def relation__make(db ,name__corpus ,name__retired ,name__subsumed ,name__furthered ,name__related ,name__unrepresented ,out=silent):
  """Record the call, appending to the four output variables, then run it."""
  list__output = [Variable.id__of(db ,n) for n in (name__subsumed ,name__furthered ,name__related ,name__unrepresented)]
  for each in (name__corpus ,name__retired):
    Variable.input__check(db ,each)
  db.begin()
  id = Operation.start(db ,FUNCTION__RELATION ,list__output
                       ,[name__corpus ,name__retired ,name__subsumed ,name__furthered ,name__related ,name__unrepresented])
  db.commit()
  relation__run(db ,id ,out=out)

def relation__run(db ,id ,out=silent):
  name__corpus ,name__retired ,name__subsumed ,name__furthered ,name__related ,name__unrepresented = Operation.list__argument(db ,id)
  id__subsumed ,id__furthered ,id__related ,id__unrepresented = (Variable.id__of(db ,n)
                                                      for n in (name__subsumed ,name__furthered ,name__related ,name__unrepresented))
  log = Log(f"{FUNCTION__RELATION}  corpus {name__corpus}  retired {name__retired}"
            f"  into {name__subsumed}, {name__furthered}, {name__related}, {name__unrepresented}" ,out=out)

  def list__project(name ,is__corpus):
    "(node ,Project or None) of each project of the variable, in path order; a project git cannot read is a problem"
    found = []
    for r in db.rows(f"SELECT DISTINCT v.node ,n.storage ,n.path ,s.name FROM ({Variable.SQL__VALUE}) v"
                     " JOIN Jizo__node n ON n.id = v.node JOIN Jizo__storage s ON s.id = n.storage"
                     " ORDER BY n.storage ,n.path" ,(Variable.input__check(db ,name),)):
      try:
        found.append((r["node"] ,Project(r["name"] ,r["path"] ,is__corpus) ,r))
      except (GitError ,OSError) as error:
        found.append((r["node"] ,None ,r))
        problem.append((r["storage"] ,r["path"] ,str(error)))
        log.error(Place.path__display(r["name"] ,r["path"]) ,str(error))
    return found

  problem = []
  list__corpus = [(n ,p) for n ,p ,_ in list__project(name__corpus ,True) if p is not None]
  list__retired = list__project(name__retired ,False)
  member = {v: None for v in (id__subsumed ,id__furthered ,id__related ,id__unrepresented)}
  db.begin()
  try:
    for v in member:
      db.execute("DELETE FROM Jizo__element WHERE operation = ? AND variable = ?" ,(id ,v))
      member[v] = Operation.member__next(db ,v)
    db.execute("DELETE FROM Jizo__problem WHERE operation = ?" ,(id,))
    for storage ,path ,text in problem:
      Operation.problem__record(db ,id ,storage ,path ,text)

    def append(v ,list__node):
      Operation.member__append(db ,v ,member[v] ,list__node ,id)
      member[v] += 1

    # each retired project's verdict: (kind ,corpus projects ,why)
    verdict = {}
    for node ,project ,r in list__retired:
      if project is None: continue
      if not project.set__tip:
        Operation.problem__record(db ,id ,r["storage"] ,r["path"] ,"it has no commits")
        log.error(Place.path__display(r["name"] ,r["path"]) ,"it has no commits")
        continue
      is__clean = not any(project.count.values())
      list__holding = [a for a ,p in list__corpus if a != node and project.set__tip <= p.set__commit]
      if list__holding and is__clean:
        verdict[node] = ("subsumed" ,list__holding ,f"held by {count__text(len(list__holding) ,'corpus project')}")
        continue
      # the corpus projects it holds all of, and more: their commits are all its, their working trees clean
      list__held = [a for a ,p in list__corpus if a != node and p.set__tip and p.set__tip <= project.set__commit
                    and not any(p.count.values())]
      if list__held:
        list__more = (["commits the corpus project lacks"] if not list__holding else []) + (
          [] if is__clean else [f"a working tree with {project.text__working_tree()}"])
        more = " and ".join(list__more)
        verdict[node] = ("furthered" ,list__held
                         ,f"it holds all of {count__text(len(list__held) ,'corpus project')}, and more: {more}")
        continue
      list__sharing = list__holding or [a for a ,p in list__corpus if a != node and project.set__root & p.set__root]
      if list__sharing:
        why = (f"its commits are held, but its working tree has {project.text__working_tree()}" if list__holding
               else "it and the corpus project have each commits the other lacks")
        verdict[node] = ("related" ,list__sharing ,why)
        continue
      verdict[node] = ("unrepresented" ,[] ,"it shares no history with a corpus project")

    # clecating a project clecates what is nested in it, so a project is subsumed only when each
    # project nested in it is; the deepest are settled first, so each one's nested projects are
    by_path = {(r["storage"] ,r["path"]): node for node ,_ ,r in list__retired}
    for node ,project ,r in sorted(list__retired ,key=lambda e: -e[2]["path"].count(b"/")):
      if verdict.get(node ,("" ,))[0] != "subsumed": continue
      fpa__root = os.fsencode(Place.dirpa__storage(r["name"]))
      fpa = fpa__root + b"/" + r["path"] if r["path"] else fpa__root
      for fpa__nested in list__nested(fpa) if project.work_tree is not None else []:
        path__nested = fpa__nested[len(fpa__root) + 1:]
        nested = by_path.get((r["storage"] ,path__nested))
        if nested is None:
          why = f"the project nested in it at {Place.bytes__text(path__nested)} is not in {name__retired}"
        elif verdict.get(nested ,("" ,))[0] != "subsumed":
          why = f"the project nested in it at {Place.bytes__text(path__nested)} is not subsumed"
        else:
          continue
        verdict[node] = ("related" ,verdict[node][1] ,why)
        break

    id__of_kind = {"subsumed": id__subsumed ,"furthered": id__furthered ,"related": id__related ,"unrepresented": id__unrepresented}
    for node ,project ,r in list__retired:
      if node not in verdict: continue
      kind ,list__corpus_project ,why = verdict[node]
      append(id__of_kind[kind] ,[node] + list__corpus_project)
      if kind == "related":
        Operation.problem__record(db ,id ,r["storage"] ,r["path"] ,f"related, neither subsumed nor furthered: {why}")
      log.line(kind ,Place.path__display(r["name"] ,r["path"]) ,why)
    Operation.complete(db ,id)
    db.commit()
  except KeyboardInterrupt:
    db.rollback()
    log.line("interrupted" ,FUNCTION__RELATION ,f"nothing appended; carry it on with Variable.resume({name__subsumed!r})")
    log.summary()
    return
  except BaseException:
    db.rollback()
    raise
  log.summary()


# --------------------------------------------------------------------------------
# make__list__git_represented

FUNCTION__REPRESENTED = "make__list__git_represented"

def represented__make(db ,name__projects ,exclude ,name__represented ,name__unrepresented ,out=silent):
  """Record the call, appending to represented and unrepresented, then run it."""
  list__exclude = [exclude] if isinstance(exclude ,str) else list(exclude)
  if not list__exclude:
    raise Operation.OperationError("give exclude a variable's name, or a list of names")
  if name__represented == name__unrepresented:
    raise Operation.OperationError("represented and unrepresented are two variables")
  list__output = [Variable.id__of(db ,n) for n in (name__represented ,name__unrepresented)]
  for each in [name__projects] + list__exclude:
    Variable.input__check(db ,each)
  db.begin()
  id = Operation.start(db ,FUNCTION__REPRESENTED ,list__output
                       ,[name__projects] + list__exclude + [name__represented ,name__unrepresented])
  db.commit()
  represented__run(db ,id ,out=out)

def represented__run(db ,id ,out=silent):
  name__projects ,*list__exclude ,name__represented ,name__unrepresented = Operation.list__argument(db ,id)
  id__represented ,id__unrepresented = (Variable.id__of(db ,n) for n in (name__represented ,name__unrepresented))
  log = Log(f"{FUNCTION__REPRESENTED}  {name__projects}  excluding {', '.join(list__exclude)}"
            f"  into {name__represented}, {name__unrepresented}" ,out=out)
  excluded = {}
  for each in list__exclude:
    for r in db.execute(f"SELECT n.storage ,n.path FROM ({Variable.SQL__VALUE}) v JOIN Jizo__node n ON n.id = v.node"
                        ,(Variable.input__check(db ,each),)):
      excluded.setdefault(r["storage"] ,set()).add(bytes(r["path"]))

  def row(node):
    return db.row("SELECT n.storage ,n.path ,s.name FROM Jizo__node n JOIN Jizo__storage s ON s.id = n.storage"
                  " WHERE n.id = ?" ,(node,))

  def is__excluded(r):
    set__path = excluded.get(r["storage"])
    if not set__path: return False
    path = bytes(r["path"])
    while True:
      if path in set__path: return True
      if b"/" not in path: return False
      path = path.rsplit(b"/" ,1)[0]

  def why__not_representative(r):
    "None when the holder is a representative; else why not"
    if is__excluded(r): return "in the trash or a cache"
    fpa = Place.fpa__node(r["name"] ,bytes(r["path"]))
    if not os.path.isdir(fpa) or os.path.islink(fpa): return "gone from the corpus"
    return None

  list__member = Variable.list__member__part(db ,Variable.input__check(db ,name__projects))
  db.begin()
  try:
    db.execute("DELETE FROM Jizo__element WHERE operation = ?" ,(id,))
    member = {v: Operation.member__next(db ,v) for v in (id__represented ,id__unrepresented)}
    count = {"represented": 0 ,"unrepresented": 0}
    for _ ,list__part in list__member:
      list__node = [n for part in list__part for n in part]
      if not list__node: continue
      project ,list__holder = list__node[0] ,list__node[1:]
      list__representative ,list__why = [] ,[]
      for holder in list__holder:
        r = row(holder)
        why = why__not_representative(r)
        if why is None: list__representative.append(holder)
        else: list__why.append(f"{Place.path__display(r['name'] ,bytes(r['path']))} is {why}")
      r = row(project)
      if list__representative:
        Operation.member__append(db ,id__represented ,member[id__represented] ,[project] + list__representative ,id)
        member[id__represented] += 1
        count["represented"] += 1
      else:
        Operation.member__append(db ,id__unrepresented ,member[id__unrepresented] ,[project] + list__holder ,id)
        member[id__unrepresented] += 1
        count["unrepresented"] += 1
        log.line("unrepresented" ,Place.path__display(r["name"] ,bytes(r["path"]))
                 ,"; ".join(list__why) if list__why else "it has no holder")
    Operation.complete(db ,id)
    db.commit()
  except KeyboardInterrupt:
    db.rollback()
    log.line("interrupted" ,FUNCTION__REPRESENTED ,f"nothing appended; carry it on with Variable.resume({name__represented!r})")
    log.summary()
    return
  except BaseException:
    db.rollback()
    raise
  log.summary([(count["represented"] ,f"projects appended to {name__represented}, each with a representative")
               ,(count["unrepresented"] ,f"projects appended to {name__unrepresented}, with none")])


# --------------------------------------------------------------------------------
# git_project__clecate

FUNCTION__CLECATE = "git_project__clecate"

class ClecateRefused(Exception):
  "a project that is not to be clecated, and why"
  pass

def list__nested(fpa__project):
  "the paths (bytes) of the projects nested in the project's working tree, not its own .git"
  found = []
  for root ,list__dir ,_ ,fd in os.fwalk(fpa__project ,follow_symlinks=False):
    if root != fpa__project and (os.path.lexists(root + b"/.git") or is__bare(root)):
      found.append(root)
      list__dir[:] = []
      continue
    list__dir[:] = [d for d in list__dir if d != b".git" and not os.path.islink(root + b"/" + d)]
  return found

def tree__clecate(fpa ,is__kept=False):
  """
  Clecate the directory fpa and everything in it, removing symbolic links
  without following them; with is__kept, everything in it, leaving fpa
  empty. Refused, before anything is clecated, when a directory in it is on
  another file system, mounted there.
  """
  dev = os.lstat(fpa).st_dev
  for root ,_ ,_ ,fd in os.fwalk(fpa ,follow_symlinks=False):
    if os.fstat(fd).st_dev != dev:
      raise ClecateRefused(f"{os.fsdecode(root)} is another file system, mounted in it; nothing is clecated")
  for root ,list__dir ,list__file ,fd in os.fwalk(fpa ,topdown=False ,follow_symlinks=False):
    for name in list__file:
      os.unlink(name ,dir_fd=fd)
    for name in list__dir:
      if stat.S_ISLNK(os.lstat(name ,dir_fd=fd).st_mode): os.unlink(name ,dir_fd=fd)
      else: os.rmdir(name ,dir_fd=fd)
  if not is__kept: os.rmdir(fpa)

def is__empty(fpa):
  "whether fpa is a directory, not a link, with nothing in it"
  if not os.path.isdir(fpa) or os.path.islink(fpa): return False
  with os.scandir(fpa) as it:
    return next(it ,None) is None

def clecate__make(db ,name__projects ,name__clecated ,preview=False ,out=silent):
  """Record the clecate, appending to the variable name__clecated, then run it; with preview, say only."""
  if name__clecated == name__projects:
    raise Operation.OperationError("the record of what is clecated is a variable of its own, not the list it clecates")
  id__clecated = Variable.id__of(db ,name__clecated)
  Variable.input__check(db ,name__projects)
  if preview:
    clecate__run(db ,None ,name__projects ,preview=True ,out=out)
    return
  db.begin()
  id = Operation.start(db ,FUNCTION__CLECATE ,id__clecated ,[name__projects ,name__clecated])
  db.commit()
  clecate__run(db ,id ,out=out)

def clecate__run(db ,id ,name__projects=None ,preview=False ,out=silent):
  if not preview:
    name__projects ,name__clecated = Operation.list__argument(db ,id)
    id__clecated = Variable.id__of(db ,name__clecated)
  storage__session = db.value("SELECT s.id FROM Jizo__storage s JOIN Jizo__session j ON j.storage = s.name")
  log = Log(f"{FUNCTION__CLECATE}  {name__projects}" + (f"  recorded in {name__clecated}" if not preview else "")
            + ("  (preview)" if preview else "") ,out=out)
  set__sighted = set()
  list__fpa__clecated = []

  def row(node):
    return db.row("SELECT n.storage ,n.path ,s.name FROM Jizo__node n JOIN Jizo__storage s ON s.id = n.storage"
                  " WHERE n.id = ?" ,(node,))

  def append(member):
    db.begin()
    Operation.member__append(db ,id__clecated ,Operation.member__next(db ,id__clecated) ,member ,id)
    db.commit()

  def refuse(r ,why):
    log.line("left" ,Place.path__display(r["name"] ,r["path"]) ,why)
    if not preview:
      Operation.problem__record(db ,id ,r["storage"] ,r["path"] ,f"not clecated: {why}")
      db.commit()

  # deepest first, so a project nested in another is clecated, and recorded, before the one holding it
  list__member = Variable.list__member(db ,Variable.input__check(db ,name__projects))
  list__member.sort(key=lambda m: -row(m[0])["path"].count(b"/"))
  for member in list__member:
    node = member[0]
    r = row(node)
    display = Place.path__display(r["name"] ,r["path"])
    if not preview and db.value("SELECT 1 FROM Jizo__element WHERE operation = ? AND node = ? AND position = 0" ,(id ,node)):
      log.tally("clecated before this was resumed")
      continue
    if r["storage"] == storage__session:
      refuse(r ,"it is on the corpus, which holds the session")
      continue
    if r["name"] not in set__sighted:
      Storage.sight(db ,r["name"])
      set__sighted.add(r["name"])
    fpa = Place.fpa__node(r["name"] ,r["path"])
    outer = next((d for d in list__fpa__clecated if fpa.startswith(d + b"/")) ,None)
    if outer is not None:
      log.line("gone" ,display ,"clecated with the project it is nested in")
      continue
    is__recorded = not preview and Record.is__recorded(db ,id ,node)
    is__submodule = (Record.is__submodule_record(db ,id ,node) if is__recorded
                     else os.path.isfile(fpa + b"/.git") and not os.path.islink(fpa + b"/.git"))
    if is__recorded and (not os.path.lexists(fpa) or (is__submodule and is__empty(fpa))):
      # recorded, and clecated, before an interruption
      append(member)
      log.line("gone" ,display ,"clecated before this was resumed; recorded now")
      continue
    if Record.operation__clecating(db ,node ,id) is not None:
      log.tally(Record.TAG__CLECATED_BEFORE)
      continue
    if not os.path.isdir(fpa) or os.path.islink(fpa):
      refuse(r ,"it is not there as a directory now")
      continue
    # a submodule: its repository is in the .git/modules of the project holding it, named by its .git file
    git_dir__module = None
    if is__submodule and os.path.lexists(fpa + b"/.git"):
      try:
        git_dir__module = Record.gitdir__module(fpa ,Place.fpa__node(r["name"] ,b""))
      except Record.ClecateError as why:
        # its repository clecated before an interruption: the record keeps it
        if not (is__recorded and "not a repository" in str(why)):
          refuse(r ,f"a submodule whose repository cannot be clecated with it: {why}")
          continue
      except OSError as error:
        refuse(r ,f"its .git file cannot be read: {error.strerror}")
        continue
    list__nested__left = [p for p in list__nested(fpa)
                          if not any(p == d or p.startswith(d + b"/") for d in list__fpa__clecated)]
    if list__nested__left:
      refuse(r ,f"the project nested in it at {Place.bytes__text(os.path.relpath(list__nested__left[0] ,fpa))}"
             " is not clecated with a record of its own; give it in the same list")
      continue
    # sorted subsumed by its commits, with nothing differing in its working tree: still so now
    if not is__recorded and not is__bare(fpa):
      try:
        git_dir ,work_tree = git_dir__of(r["name"] ,bytes(r["path"]))
        list__status = git(git_dir ,work_tree ,"status" ,"--porcelain=v1" ,"--untracked-files=all" ,"--ignored")
      except GitError as why:
        refuse(r ,f"git cannot read it now: {why}")
        continue
      if any(line.strip() for line in list__status):
        refuse(r ,"its working tree differs from its commit now; it has changed since it was sorted")
        continue
    if preview:
      log.line("would clecate" ,display ,"" if git_dir__module is None
               else f"a submodule, with its repository {Place.text__display(git_dir__module)}; its directory is left empty")
      list__fpa__clecated.append(fpa)
      continue
    if not is__recorded:
      try:
        db.begin()
        Record.git__record(db ,id ,node ,fpa ,is__bare(fpa) ,git_dir__module)
        Record.holder__record(db ,id ,r["storage"] ,r["path"])
        db.commit()
      except (Record.ClecateError ,OSError) as why:
        db.rollback()
        refuse(r ,f"what clecating it would lose cannot be recorded: {why}")
        continue
    try:
      # a submodule's repository first: an interruption then leaves the working tree, whose .git file names it
      if git_dir__module is not None and os.path.isdir(git_dir__module):
        tree__clecate(git_dir__module)
      tree__clecate(fpa ,is__kept=is__submodule)
    except ClecateRefused as why:
      refuse(r ,str(why))
      continue
    except OSError as error:
      if error.errno == errno.EROFS:
        # nothing was clecated, so the record of it goes
        db.begin()
        db.execute("DELETE FROM Jizo__clecate__git_file WHERE operation = ? AND node = ?" ,(id ,node))
        db.execute("DELETE FROM Jizo__clecate WHERE operation = ? AND node = ?" ,(id ,node))
        db.commit()
      why = ("the storage is mounted read-only; mount it read-write to clecate" if error.errno == errno.EROFS
             else f"clecating it failed, part way perhaps: {error.strerror}")
      refuse(r ,why)
      continue
    list__fpa__clecated.append(fpa)
    append(member)
    log.line("clecated" ,display ,f"record {Record.record__text(id ,node)}; its commits are kept in "
             + ", ".join(Place.path__display(row(n)["name"] ,row(n)["path"]) for n in member[1:]))
  if not preview:
    db.begin()
    Operation.complete(db ,id)
    db.commit()
  log.summary()
  if not preview and log.count.get("clecated"):
    out(Record.hint__text(name__clecated))


# --------------------------------------------------------------------------------
# resuming: Operation finds the module by the function's name, and calls run

def run(db ,id ,out=silent):
  function = db.value("SELECT function FROM Jizo__operation WHERE id = ?" ,(id,))
  if function == FUNCTION__LS: ls__run(db ,id ,out=out)
  elif function == FUNCTION__CLECATE: clecate__run(db ,id ,out=out)
  elif function == FUNCTION__REPRESENTED: represented__run(db ,id ,out=out)
  else: relation__run(db ,id ,out=out)
