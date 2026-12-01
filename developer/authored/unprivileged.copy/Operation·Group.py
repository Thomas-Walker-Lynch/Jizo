# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Operation·Group - recognizing groups of files, by type.

A group is a directory whose files belong together: a version control
project, a makefile project. ls_group(tree ,name [,exclude]) walks the tree
and appends to the variable name an equivalence class for each type of
group it finds, keyed by the type, holding the directories of that type.
Each type is then handled by a function made for it, given its class as a
list by make__list__group: git projects by make__list__git_relation.

A type is recognized by a marker the directory holds; the recognizers, in
the order they are tried:

  git        it holds .git, a directory or a file
  git-bare   it is a bare git repository: HEAD, objects/ and refs/
  hg         it holds .hg, a directory
  makefile   it holds Makefile, makefile or GNUmakefile

A type is added with one function and one entry in LIST__RECOGNIZER.

A group owns what is in it, so nesting goes by kind. Inside a version
control project's working tree only version control projects are
recognized: a Makefile there is the project's. Inside a makefile group a
version control project is a group of its own, but a Makefile below belongs
to the outer group, as recursive make has it. Nothing inside .git, .hg or a
bare repository is looked at.

An informal group, such as the directory a book is written in, has no
marker: what it is is in its name. It is not recognized here; its handler,
comparing directories by their files' paths and content, works on any
directory, such as those left once the groups found here are taken out.

ls_group can be interrupted, and resumed, as ls can. exclude is as for ls.

make__list__group(groups ,type ,name) appends to the variable name a member
for each directory of the class of type, or of each type of a list, in the
variable groups: a list of directories, one to a member.
"""

import os

import Place
import Storage
import Variable
import Operation
from Log import Log ,silent

FUNCTION__LS = "ls_group"
FUNCTION__LIST = "make__list__group"

KIND__VCS = "version control"
KIND__BUILD = "build"


# --------------------------------------------------------------------------------
# the recognizers: each is given the directory, as bytes, and the names in it,
# and says whether it is a group of its type

def is__git(fpa ,set__name):
  return b".git" in set__name

def is__git_bare(fpa ,set__name):
  return {b"HEAD" ,b"objects" ,b"refs"} <= set__name and os.path.isfile(fpa + b"/HEAD") and os.path.isdir(fpa + b"/objects")

def is__hg(fpa ,set__name):
  return b".hg" in set__name and os.path.isdir(fpa + b"/.hg")

def is__makefile(fpa ,set__name):
  return bool({b"Makefile" ,b"makefile" ,b"GNUmakefile"} & set__name)

# (type ,recognizer ,kind ,whether it is gone into ,the names in it not gone into)
LIST__RECOGNIZER = (
  ("git" ,is__git ,KIND__VCS ,True ,{b".git"})
  ,("git-bare" ,is__git_bare ,KIND__VCS ,False ,set())
  ,("hg" ,is__hg ,KIND__VCS ,True ,{b".hg"})
  ,("makefile" ,is__makefile ,KIND__BUILD ,True ,set())
)


def recognize(fpa ,set__name ,kind__inside):
  """
  The first recognizer whose type is recognized at the directory, given the
  kind of group it is inside, or None: inside a version control project only
  version control projects are; inside a build group, all but build groups.
  """
  for entry in LIST__RECOGNIZER:
    type ,recognizer ,kind ,_ ,_ = entry
    if kind__inside == KIND__VCS and kind != KIND__VCS: continue
    if kind__inside == KIND__BUILD and kind == KIND__BUILD: continue
    if recognizer(fpa ,set__name): return entry
  return None


# --------------------------------------------------------------------------------
# ls_group

def ls__make(db ,tree ,name ,exclude=None ,out=silent):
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

  def fpa(path):
    return fpa__root + b"/" + path if path else fpa__root

  def member__of(type):
    "the member of the class of type, made when the variable has none"
    member = db.value("SELECT member FROM Jizo__member WHERE variable = ? AND key = ?" ,(id__variable ,type))
    if member is None:
      member = Operation.member__next(db ,id__variable)
      last = db.value("SELECT MAX(member) FROM Jizo__member WHERE variable = ?" ,(id__variable,))
      if last is not None and last >= member: member = last + 1
      db.execute("INSERT INTO Jizo__member(variable ,member ,key ,operation) VALUES(? ,? ,? ,?)" ,(id__variable ,member ,type ,id))
    return member

  def group__append(path ,type):
    db.execute("INSERT OR IGNORE INTO Jizo__node(storage ,path) VALUES(? ,?)" ,(storage ,path))
    node = db.value("SELECT id FROM Jizo__node WHERE storage = ? AND path = ?" ,(storage ,path))
    if db.value("SELECT 1 FROM Jizo__element WHERE operation = ? AND node = ?" ,(id ,node)) is not None: return
    member = member__of(type)
    position = db.value("SELECT COALESCE(MAX(position) + 1 ,0) FROM Jizo__element WHERE variable = ? AND member = ?"
                        ,(id__variable ,member))
    db.execute("INSERT INTO Jizo__element(variable ,member ,position ,node ,operation) VALUES(? ,? ,? ,? ,?)"
               ,(id__variable ,member ,position ,node ,id))
    log.line("found" ,Place.path__display(name__storage ,path) ,type)

  def directory__process(path ,kind__inside):
    "Recognize the directory path; return (each subdirectory to go into ,the kind of group it is inside), sorted."
    try:
      with os.scandir(fpa(path)) as it:
        list__entry = sorted(it ,key=lambda e: e.name)
    except OSError as error:
      Operation.problem__record(db ,id ,storage ,path ,f"cannot list: {error.strerror}")
      log.error(Place.path__display(name__storage ,path) ,f"cannot list: {error.strerror}")
      return []
    log.tally("directories looked at")
    set__name = {e.name for e in list__entry}
    entry = recognize(fpa(path) ,set__name ,kind__inside)
    set__skip = set()
    if entry is not None:
      type ,_ ,kind ,is__gone_into ,set__skip = entry
      group__append(path ,type)
      if not is__gone_into: return []
      kind__inside = kind
    found = []
    for e in list__entry:
      path__entry = path + b"/" + e.name if path else e.name
      if path__entry in set__exclude:
        log.tally(f"excluded, as in {exclude}")
        continue
      if e.name in set__skip: continue
      if e.is_dir(follow_symlinks=False):
        found.append((path__entry ,kind__inside))
    if log.is__progress_due():
      log.progress(f"in {Place.path__display(name__storage ,path)}")
    db.commit__due()
    return found

  db.begin()
  try:
    if path__tree not in set__done:
      # each stack entry: a directory, and an iterator over (subdirectory ,the kind of group it is inside)
      stack = [(path__tree ,iter(directory__process(path__tree ,None)))]
      while stack:
        path ,it = stack[-1]
        child = next(it ,None)
        if child is None:
          stack.pop()
          db.execute("INSERT OR IGNORE INTO Jizo__operation__progress(operation ,directory) VALUES(? ,?)" ,(id ,path))
          db.commit__due()
        elif child[0] in set__done:
          log.tally("directories done before")
        else:
          stack.append((child[0] ,iter(directory__process(*child))))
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
  by_key = Variable.list__member__key(db ,id__variable)
  log.summary([(len(v) ,f"{k} groups in {name}") for k ,v in by_key.items()])


# --------------------------------------------------------------------------------
# make__list__group

def list__make(db ,name__groups ,type ,name ,out=silent):
  id__variable = Variable.id__of(db ,name)
  list__type = [type] if isinstance(type ,str) else list(type)
  set__known = {entry[0] for entry in LIST__RECOGNIZER}
  for each in list__type:
    if each not in set__known:
      raise Operation.OperationError(f"no group type is named {each!r}; the types are: {', '.join(e[0] for e in LIST__RECOGNIZER)}")
  Variable.input__check(db ,name__groups)
  db.begin()
  id = Operation.start(db ,FUNCTION__LIST ,id__variable ,[name__groups] + list__type + [name])
  db.commit()
  list__run(db ,id ,out=out)

def list__run(db ,id ,out=silent):
  name__groups ,*list__type ,name = Operation.list__argument(db ,id)
  id__variable = Variable.id__of(db ,name)
  log = Log(f"{FUNCTION__LIST}  {name__groups}  {', '.join(list__type)}  into {name}" ,out=out)
  by_key = Variable.list__member__key(db ,Variable.input__check(db ,name__groups))
  db.begin()
  try:
    db.execute("DELETE FROM Jizo__element WHERE operation = ?" ,(id,))
    member = Operation.member__next(db ,id__variable)
    for type in list__type:
      for node in by_key.get(type ,[]):
        Operation.member__append(db ,id__variable ,member ,[node] ,id)
        member += 1
        log.tally(f"{type} groups appended to {name}")
    Operation.complete(db ,id)
    db.commit()
  except BaseException:
    db.rollback()
    raise
  log.summary()


# --------------------------------------------------------------------------------
# resuming

def run(db ,id ,out=silent):
  function = db.value("SELECT function FROM Jizo__operation WHERE id = ?" ,(id,))
  if function == FUNCTION__LS: ls__run(db ,id ,out=out)
  else: list__run(db ,id ,out=out)
