# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Operation·Distribution - software as it is published: releases, the archives
they come in, and clones of public repositories. What is published is kept
by its publisher, so a retired copy of it is redundant; the administrator
confirms each, then it is clecated for good.

ls_distribution(tree ,name [,exclude]) appends to the variable name a
member for each distribution found under tree, keyed by its kind, saying
the evidence:

  release          a directory named <name>-<version>, such as zlib-1.2.11
                   or gcc-13.2.0, or <name>-<branch> as GitHub's download
                   names one, such as tool-master, holding a file a build
                   starts from (LIST__MARK_BUILD) and a release's document
                   (LIST__MARK_DOCUMENT)
  release-archive  a file so named, with an archive's suffix, such as
                   hello-2.10.tar.gz
  clone            a git project whose origin is on a public host
                   (LIST__HOST_PUBLIC), with nothing of its own: every
                   branch and tag in the origin's branches, no stash, and
                   nothing changed or untracked in its working tree

A clone of a project the administrator publishes is not a distribution: the
retired copy can be the authoritative source, and the published one a
copy of it. So a clone is passed over whose origin's owner, the first part
of its path, as Thomas-Walker-Lynch in
https://github.com/Thomas-Walker-Lynch/Mosaic.git, is in
LIST__OWNER_AUTHORITATIVE, or one of whose commits is authored by an
address in LIST__AUTHOR_AUTHORITATIVE, both compared ignoring case.

It does not look inside a distribution found, nor inside any other project:
a directory holding .git, .hg or a makefile, so a library vendored in a
project of the person's own, such as project/vendor/zlib-1.2.11, is left to
that project. It reads no file but each candidate clone's, by git, and is
done in one transaction: an interruption leaves nothing appended, and
resuming it does the whole of it again.

make__list__drop(list ,drop ,name) appends to the variable name each member
of the variable list but those whose first node is at or under a path of
drop, a path or a list of paths: how the administrator confirms a list,
leaving out what is not to be clecated.

distribution__clecate(distributions ,clecated [,preview]) clecates each
distribution of the variable distributions, a directory and all in it or a
file, and appends to the variable clecated a member for each. Nothing of it
is kept on the corpus, so, as temporary__clecate's, this clecate cannot
be undone from Jizo: its record says what was clecated, with, for a clone,
its repository's files but the objects, its config naming the origin among
them, and Archive.Record.restore passes it over, saying where to fetch it again.
It never clecates on the corpus storage, nor across into another file
system mounted in a directory. With preview, what would be clecated is said,
and nothing is.
"""

import errno ,importlib ,os ,re ,stat ,subprocess

import ArchiveFile
import Record
import Place
import Storage
import Variable
import Operation
from Log import Log ,silent

_git = importlib.import_module("Operation·Git")
_temporary = importlib.import_module("Operation·Temporary")

FUNCTION__LS = "ls_distribution"
FUNCTION__DROP = "make__list__drop"
FUNCTION__CLECATE = "distribution__clecate"

PATTERN__VERSION = re.compile(rb"^[A-Za-z][A-Za-z0-9_+.]*?-(v?\d+(\.\d+)+([._-]?(rc|alpha|beta|pre|a|b|p)\d*)?|master|main|trunk|develop)$")
LIST__SUFFIX_ARCHIVE = [b".tar.gz" ,b".tar.bz2" ,b".tar.xz" ,b".tar.zst" ,b".tar.lz" ,b".tgz" ,b".tbz2" ,b".txz" ,b".tar"
                        ,b".zip" ,b".7z"]
LIST__MARK_BUILD = [b"configure" ,b"configure.ac" ,b"configure.in" ,b"Makefile.in" ,b"Makefile.am" ,b"CMakeLists.txt"
                    ,b"meson.build" ,b"setup.py" ,b"pyproject.toml" ,b"package.json" ,b"Cargo.toml" ,b"go.mod" ,b"Makefile"
                    ,b"makefile" ,b"GNUmakefile" ,b"SConstruct" ,b"build.gradle" ,b"pom.xml" ,b"build.xml"]
LIST__MARK_DOCUMENT = [b"README" ,b"LICENSE" ,b"LICENCE" ,b"COPYING" ,b"INSTALL" ,b"NEWS" ,b"ChangeLog" ,b"AUTHORS"]
LIST__MARK_PROJECT = [b".git" ,b".hg" ,b"Makefile" ,b"makefile" ,b"GNUmakefile"]
LIST__HOST_PUBLIC = ["github.com" ,"gitlab.com" ,"bitbucket.org" ,"codeberg.org" ,"git.kernel.org" ,"kernel.googlesource.com"
                     ,"sourceforge.net" ,"git.code.sf.net" ,"git.savannah.gnu.org" ,"git.savannah.nongnu.org" ,"salsa.debian.org"
                     ,"gitlab.gnome.org" ,"invent.kde.org" ,"gitlab.freedesktop.org" ,"git.sr.ht" ,"pagure.io" ,"gitee.com"
                     ,"go.googlesource.com" ,"android.googlesource.com" ,"chromium.googlesource.com"]

# the administrator's own publishers and author addresses: a clone of theirs is no distribution kept by someone else
LIST__OWNER_AUTHORITATIVE = ["Thomas-Walker-Lynch" ,"ReasoningTechnology"]
LIST__AUTHOR_AUTHORITATIVE = []


def host__of(url):
  "the host of a git remote's URL: https://host/..., ssh://user@host/..., user@host:path; None for a local path"
  m = re.match(r"^[a-z+]+://(?:[^@/]*@)?([^/:]+)" ,url) or re.match(r"^(?:[^@/]*@)?([^/:]+):(?!//)" ,url)
  return m.group(1).lower() if m else None

def owner__of(url):
  "the owner of a git remote's URL, the first part of its path after the host, as https://host/<owner>/<project>; None when it has none"
  m = (re.match(r"^[a-z+]+://(?:[^@/]*@)?[^/:]+(?::\d+)?/+([^/]+)/" ,url)
       or re.match(r"^(?:[^@/]*@)?[^/:]+:(?!//)/*([^/]+)/" ,url))
  return m.group(1) if m else None

def is__name_release(name):
  return PATTERN__VERSION.match(name) is not None

def is__name_release_archive(name):
  for suffix in LIST__SUFFIX_ARCHIVE:
    if name.endswith(suffix) and len(name) > len(suffix):
      return is__name_release(name[:-len(suffix)])
  return False

def is__release(list__name):
  "whether a directory holding list__name has a release's build file and document"
  has__build = any(n in LIST__MARK_BUILD for n in list__name)
  has__document = any(n.split(b".")[0].upper() in (d.upper() for d in LIST__MARK_DOCUMENT) for n in list__name)
  return has__build and has__document

def clone__evidence(fpa):
  "for the git project at fpa: its origin's URL when it is a clone with nothing of its own; otherwise None, and why"
  def git(*argument):
    result = subprocess.run(_git.LIST__GIT + ["-C" ,fpa] + list(argument) ,stdin=subprocess.DEVNULL ,capture_output=True
                            ,env=_git.ENV__GIT)
    return result.returncode ,result.stdout.decode("utf-8" ,"surrogateescape").strip()
  code ,url = git("config" ,"--get" ,"remote.origin.url")
  if code != 0 or not url: return None ,"it has no origin"
  host = host__of(url)
  if host is None or not any(host == h or host.endswith("." + h) for h in LIST__HOST_PUBLIC):
    return None ,f"its origin, {url}, is not on a public host"
  owner = owner__of(url)
  if owner is not None and owner.lower() in (o.lower() for o in LIST__OWNER_AUTHORITATIVE):
    return None ,f"its origin, {url}, is the administrator's own, published by {owner}"
  if LIST__AUTHOR_AUTHORITATIVE:
    code ,author = git("log" ,"--all" ,"--format=%ae")
    if code != 0: return None ,"git cannot read it"
    set__author = {a.lower() for a in author.splitlines()} & {a.lower() for a in LIST__AUTHOR_AUTHORITATIVE}
    if set__author: return None ,f"it holds commits the administrator authored, as {sorted(set__author)[0]}"
  code ,count = git("rev-list" ,"--count" ,"--branches" ,"--tags" ,"--not" ,"--remotes=origin")
  if code != 0: return None ,"git cannot read it"
  if count != "0": return None ,f"it has {count} commits its origin's branches lack"
  code ,stash = git("rev-parse" ,"-q" ,"--verify" ,"refs/stash")
  if code == 0: return None ,"it has a stash"
  code ,status = git("status" ,"--porcelain=v1" ,"--untracked-files=all")
  if code != 0: return None ,"git cannot read its working tree"
  if status: return None ,"its working tree has changes or untracked files"
  return url ,None


# --------------------------------------------------------------------------------
# ls_distribution

def ls__make(db ,tree ,name ,exclude=None ,out=silent):
  id__variable = Variable.id__of(db ,name)
  list__exclude = [] if exclude is None else ([exclude] if isinstance(exclude ,str) else list(exclude))
  for each in list__exclude:
    Variable.input__check(db ,each)
  name__storage ,path__tree = Place.storage_and_tree(tree)
  Storage.sight(db ,name__storage)
  db.begin()
  id = Operation.start(db ,FUNCTION__LS ,id__variable
                       ,[os.fsencode(Place.text__display(Place.path__system(name__storage ,path__tree))) ,name] + list__exclude)
  db.commit()
  ls__run(db ,id ,out=out)

def ls__run(db ,id ,out=silent):
  tree ,name ,*list__exclude = Operation.list__argument(db ,id)
  id__variable = Variable.id__of(db ,name)
  name__storage ,path__tree = Place.storage_and_tree(tree)
  storage = Storage.sight(db ,name__storage)
  fpa__root = os.fsencode(Place.dirpa__storage(name__storage))
  set__exclude = set()
  for each in list__exclude:
    set__exclude |= {bytes(r["path"]) for r in db.execute(
      f"SELECT n.path FROM ({Variable.SQL__VALUE}) v JOIN Jizo__node n ON n.id = v.node WHERE n.storage = ?"
      ,(Variable.input__check(db ,each) ,storage))}
  log = Log(f"{FUNCTION__LS}  {Place.path__display(name__storage ,path__tree)}  into {name}"
            + (f"  excluding {', '.join(list__exclude)}" if list__exclude else "") ,out=out)
  db.begin()
  try:
    member = Operation.member__next(db ,id__variable)

    def append(path ,kind ,evidence):
      nonlocal member
      db.execute("INSERT OR IGNORE INTO Jizo__node(storage ,path) VALUES(? ,?)" ,(storage ,path))
      node = db.value("SELECT id FROM Jizo__node WHERE storage = ? AND path = ?" ,(storage ,path))
      Operation.member__append(db ,id__variable ,member ,[node] ,id)
      db.execute("INSERT INTO Jizo__member(variable ,member ,key ,operation) VALUES(? ,? ,? ,?)" ,(id__variable ,member ,kind ,id))
      member += 1
      log.line(kind ,Place.path__display(name__storage ,path) ,evidence)

    fpa__tree = Place.fpa__node(name__storage ,path__tree)
    for root ,list__dir ,list__file ,fd in os.fwalk(fpa__tree ,follow_symlinks=False):
      path__root = root[len(fpa__root) + 1:] if root != fpa__root else b""
      list__name = list__dir + list__file
      if path__root and path__root in set__exclude:
        list__dir[:] = []
        continue
      base = path__root.rpartition(b"/")[2]
      if path__root and b".git" in list__name:
        url ,why = clone__evidence(root)
        if url is not None: append(path__root ,"clone" ,f"its origin {url}, and nothing of its own")
        list__dir[:] = []
        continue
      if path__root and is__name_release(base) and is__release(list__name):
        append(path__root ,"release" ,"named with a version, holding a build file and a release's document")
        list__dir[:] = []
        continue
      if path__root and (any(n in LIST__MARK_PROJECT for n in list__name) or _git.is__bare(root)):
        # a project of another kind: what is in it is its own
        list__dir[:] = []
        continue
      for f in sorted(list__file):
        path = path__root + b"/" + f if path__root else f
        if path in set__exclude: continue
        if is__name_release_archive(f) and stat.S_ISREG(os.lstat(f ,dir_fd=fd).st_mode):
          append(path ,"release-archive" ,"an archive named with a version")
      list__dir[:] = sorted(d for d in list__dir if not stat.S_ISLNK(os.lstat(d ,dir_fd=fd).st_mode))
    Operation.complete(db ,id)
    db.commit()
  except KeyboardInterrupt:
    db.rollback()
    log.line("interrupted" ,f"{FUNCTION__LS} into {name}" ,f"nothing appended; carry it on with Variable.resume({name!r})")
  except BaseException:
    db.rollback()
    raise
  log.summary()


# --------------------------------------------------------------------------------
# make__list__drop

def drop__make(db ,name__list ,drop ,name ,out=silent):
  id__variable = Variable.id__of(db ,name)
  if name == name__list:
    raise Operation.OperationError("the list made is a variable of its own")
  Variable.input__check(db ,name__list)
  list__drop = [drop] if isinstance(drop ,str) else list(drop)
  for path in list__drop:
    Place.storage_and_tree(path)
  db.begin()
  id = Operation.start(db ,FUNCTION__DROP ,id__variable
                       ,[name__list ,name] + [Place.text__display(Place.absolute(p)) for p in list__drop])
  db.commit()
  drop__run(db ,id ,out=out)

def drop__run(db ,id ,out=silent):
  name__list ,name ,*list__drop = Operation.list__argument(db ,id)
  id__variable ,id__list = Variable.id__of(db ,name) ,Variable.input__check(db ,name__list)
  log = Log(f"{FUNCTION__DROP}  {name__list}  into {name}  dropping {', '.join(list__drop) or 'nothing'}" ,out=out)
  dropped = {}
  for p in list__drop:
    storage__name ,tree = Place.storage_and_tree(p)
    dropped.setdefault(storage__name ,[]).append(tree)
  db.begin()
  try:
    db.execute("DELETE FROM Jizo__element WHERE operation = ?" ,(id,))
    db.execute("DELETE FROM Jizo__member WHERE operation = ?" ,(id,))
    member = Operation.member__next(db ,id__variable)
    list__member = Variable.list__member__part(db ,id__list)
    list__number = [r[0] for r in db.rows(f"SELECT DISTINCT member FROM ({Variable.SQL__VALUE}) ORDER BY member" ,(id__list,))]
    for number ,(_ ,list__part) in zip(list__number ,list__member):
      head = next(n for part in list__part for n in part)
      r = db.row("SELECT s.name ,n.path FROM Jizo__node n JOIN Jizo__storage s ON s.id = n.storage WHERE n.id = ?" ,(head,))
      path = bytes(r["path"])
      if any(not t or path == t or path.startswith(t + b"/") for t in dropped.get(r["name"] ,[])):
        log.line("dropped" ,Place.path__display(r["name"] ,path))
        continue
      Operation.member__append_part(db ,id__variable ,member ,list__part ,id)
      key = Variable.key__of(db ,id__list ,number)
      if key is not None:
        db.execute("INSERT INTO Jizo__member(variable ,member ,key ,operation) VALUES(? ,? ,? ,?)" ,(id__variable ,member ,key ,id))
      member += 1
      log.tally("appended")
    Operation.complete(db ,id)
    db.commit()
  except BaseException:
    db.rollback()
    raise
  log.summary()


# --------------------------------------------------------------------------------
# distribution__clecate

def clecate__make(db ,name__list ,name__clecated ,preview=False ,out=silent):
  if name__clecated == name__list:
    raise Operation.OperationError("the record of what is clecated is a variable of its own, not the list it clecates")
  id__clecated = Variable.id__of(db ,name__clecated)
  Variable.input__check(db ,name__list)
  if preview:
    clecate__run(db ,None ,name__list ,preview=True ,out=out)
    return
  db.begin()
  id = Operation.start(db ,FUNCTION__CLECATE ,id__clecated ,[name__list ,name__clecated])
  db.commit()
  clecate__run(db ,id ,out=out)

def clecate__run(db ,id ,name__list=None ,preview=False ,out=silent):
  if not preview:
    name__list ,name__clecated = Operation.list__argument(db ,id)
    id__clecated = Variable.id__of(db ,name__clecated)
  storage__corpus = db.value("SELECT s.id FROM Jizo__storage s JOIN Jizo__session j ON j.storage = s.name")
  log = Log(f"{FUNCTION__CLECATE}  {name__list}" + (f"  recorded in {name__clecated}" if not preview else "") ,preview=preview ,out=out)
  set__sighted = set()
  byte__freed = 0

  def problem(r ,why):
    log.line("left" ,Place.path__display(r["name"] ,r["path"]) ,why)
    if not preview:
      Operation.problem__record(db ,id ,r["storage"] ,r["path"] ,f"not clecated: {why}")
      db.commit()

  def record__drop(node):
    db.begin()
    db.execute("DELETE FROM Jizo__clecate__git_file WHERE operation = ? AND node = ?" ,(id ,node))
    db.execute("DELETE FROM Jizo__clecate WHERE operation = ? AND node = ?" ,(id ,node))
    db.commit()

  for member in Variable.list__member(db ,Variable.input__check(db ,name__list)):
    node = member[0]
    r = db.row("SELECT n.storage ,n.path ,s.name FROM Jizo__node n JOIN Jizo__storage s ON s.id = n.storage WHERE n.id = ?" ,(node,))
    r = {"storage": r["storage"] ,"path": bytes(r["path"]) ,"name": r["name"]}
    display = Place.path__display(r["name"] ,r["path"])
    if not preview and db.value("SELECT 1 FROM Jizo__element WHERE operation = ? AND node = ? AND position = 0" ,(id ,node)):
      log.tally("clecated before this was resumed")
      continue
    if r["storage"] == storage__corpus:
      problem(r ,"it is on the corpus, which holds the session")
      continue
    is__recorded = not preview and Record.is__recorded(db ,id ,node)
    if not is__recorded and Record.operation__clecating(db ,node ,id) is not None:
      log.tally(Record.TAG__CLECATED_BEFORE)
      continue
    if r["name"] not in set__sighted:
      Storage.sight(db ,r["name"])
      set__sighted.add(r["name"])
    fpa = Place.fpa__node(r["name"] ,r["path"])
    if not os.path.lexists(fpa):
      if is__recorded:
        db.begin()
        Operation.member__append(db ,id__clecated ,Operation.member__next(db ,id__clecated) ,[node] ,id)
        db.commit()
        log.line("gone" ,display ,"clecated before this was resumed; recorded as clecated now")
      else:
        problem(r ,"it is not there now")
      continue
    try:
      byte = _temporary.byte__of(fpa)
      st = os.lstat(fpa)
    except OSError as error:
      problem(r ,f"it cannot be read: {error.strerror}")
      continue
    is__directory = stat.S_ISDIR(st.st_mode)
    text = display + ("/" if is__directory else "")
    if preview:
      log.line("clecated" ,text ,"a distribution; clecated for good, as its publisher keeps it")
      byte__freed += byte
      continue
    if not is__recorded:
      try:
        db.begin()
        db.execute("INSERT INTO Jizo__clecate(operation ,node ,kind ,mode ,modified ,length) VALUES(? ,? ,'distribution' ,? ,? ,?)"
                   ,(id ,node ,st.st_mode ,st.st_mtime_ns ,byte))
        if is__directory and os.path.isdir(fpa + b"/.git"):
          # a clone: its repository's files but the objects, its config naming the origin
          db.executemany("INSERT OR IGNORE INTO Jizo__clecate__git_file(operation ,node ,path ,mode ,modified ,content)"
                         " VALUES(? ,? ,? ,? ,? ,?)" ,[(id ,node) + row for row in Record.git__list_row(fpa ,False)
                                                      if row[0].startswith(b".git")])
        Record.holder__record(db ,id ,r["storage"] ,r["path"])
        db.commit()
      except (Record.ClecateError ,OSError) as why:
        db.rollback()
        problem(r ,f"what it is cannot be recorded: {why}")
        continue
    try:
      if is__directory: _git.tree__clecate(fpa)
      else: os.unlink(fpa)
    except _git.ClecateRefused as why:
      if not is__recorded: record__drop(node)
      problem(r ,str(why))
      continue
    except OSError as error:
      if error.errno == errno.EROFS: record__drop(node)
      problem(r ,"the storage is mounted read-only; mount it read-write to clecate" if error.errno == errno.EROFS
              else f"clecating it failed, part way perhaps: {error.strerror}")
      continue
    db.begin()
    Operation.member__append(db ,id__clecated ,Operation.member__next(db ,id__clecated) ,[node] ,id)
    db.commit()
    byte__freed += byte
    log.line("clecated" ,text ,"a distribution; clecated for good, as its publisher keeps it")
  if not preview:
    db.begin()
    Operation.complete(db ,id)
    db.commit()
  log.summary([(byte__freed ,"bytes freed" if not preview else "bytes that would be freed")])

def origin__of(db ,operation ,node):
  "the origin's URL in the recorded config of a clone clecated, or None"
  content = db.value("SELECT content FROM Jizo__clecate__git_file WHERE operation = ? AND node = ? AND path = ?"
                     ,(operation ,node ,b".git/config"))
  if content is None: return None
  m = re.search(rb'\[remote "origin"\][^\[]*?\burl\s*=\s*(\S+)' ,bytes(content))
  return m.group(1).decode("utf-8" ,"replace") if m else None


# --------------------------------------------------------------------------------
# resuming: Operation finds the module by the function's name, and calls run

def run(db ,id ,out=silent):
  function = db.value("SELECT function FROM Jizo__operation WHERE id = ?" ,(id,))
  if function == FUNCTION__LS: ls__run(db ,id ,out=out)
  elif function == FUNCTION__DROP: drop__run(db ,id ,out=out)
  else: clecate__run(db ,id ,out=out)
