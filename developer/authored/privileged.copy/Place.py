# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Place - where Jizo finds things on the system, in a real run and in a test.

A storage is a persistent storage device. Its name is both its device name
and its mount point name: in a real run the storage Raisinette is opened as
/dev/mapper/Raisinette, and Jizo's view of it is mounted at
/mnt/Jizo/Raisinette, its root (Mount·Kernel says how). A path on a storage
is kept relative to the storage's root, so a record stays correct wherever
the storage is next mounted.

A test refers to no real device and to nothing outside the tester's data,
$REPO_HOME/tester/data, which a test takes as its /: an absolute path given
in a test is a path under tester/data, and a path is shown that way, so a
test command reads as the real one does. tester/data holds dev/mapper and
mnt/Jizo as a system does. A test storage's device is a directory made to
look like a storage, tester/data/dev/mapper/<name>, and its view is mounted,
with the storage's options, at tester/data/mnt/Jizo/<name>: in the test, at
/mnt/Jizo/<name>. Paths are given
as the paths they are, such as $REPO_HOME/tester/data/mnt/faux_retired/old,
or relative to the working directory, data/mnt/faux_retired/old from the
tester directory; a path outside tester/data is refused. root__set is called
once, before anything else, and every function here then answers for the
real run or the test.

Jizo's session is in one of two places. On the corpus storage, in
<storage root>/home/Jizo_archive-tool_data: on an Account-Tree storage /home
is the btrfs subvolume holding the homes, so a rollback of the subvolume rolls
the session database back with the homes it describes. Or on the machine's
own disk, in /var/lib/Jizo/<corpus name>, where /var/lib holds the lasting
data of the machine's programs: the session, which on a large drive grows to
gigabytes, and the backups each pass makes of it, then take no room from the
corpus, at the cost of that rollback.
"""

import os
from pathlib import Path

import Mount·Kernel as Kernel

DIRPA__MOUNT__REAL = Path(Kernel.DIRPA__VIEW)
DIRPA__DEVICE__REAL = Path("/dev/mapper")
# where a session kept on the machine's own disk is, one directory for each corpus
DIRPA__SESSION_LOCAL__REAL = Path("/var/lib/Jizo")
DIRPR__TEST_DATA = Path("tester") / "data"

# Jizo's data directory, relative to a storage's root: the session directory
DIRR__JIZO_DATA = Path("home") / "Jizo_archive-tool_data"
FILEN__ABOUT = "about_this-directory.txt"
TEXT__ABOUT = """\
This directory holds the data of Jizo, an archive management utility. It is
a shell session: session.sqlite3, its database, records what Jizo found on
the storages it has listed and what it concluded about them.

It is not a home directory, and no account has this name. It is in home/
because on an Account-Tree storage home/ is the btrfs subvolume that holds
the account homes, and the database describes the files in those homes. A
rollback of the subvolume then rolls the database back with them, so the
two stay in step.
"""

# The Account-Tree layout on a storage, relative to its root
DIRR__ACCOUNT_TREE = Path("home") / "Account-Tree"
DIRR__ACCOUNT_DATA = DIRR__ACCOUNT_TREE / "account-data"


class PlaceError(Exception):
  pass


# --------------------------------------------------------------------------------
# a real run, or a test

is__test = False
dirpa__mount = DIRPA__MOUNT__REAL
dirpa__device = DIRPA__DEVICE__REAL
dirpa__test_data = None
dirpa__session_local = DIRPA__SESSION_LOCAL__REAL

def root__set(test):
  """
  Set, for the rest of the run, where storages are mounted and where their
  devices are: /mnt/Jizo and /dev/mapper in a real run, and the same under
  tester/data, which is the test's /, in a test.
  """
  global is__test ,dirpa__mount ,dirpa__device ,dirpa__test_data ,dirpa__session_local
  if test:
    repo_home = os.environ.get("REPO_HOME")
    if not repo_home:
      raise PlaceError("test needs REPO_HOME; enter the tester role with ./setup tester")
    dirpa__test_data = Path(os.path.realpath(repo_home)) / DIRPR__TEST_DATA
    dirpa__mount = dirpa__test_data / DIRPA__MOUNT__REAL.relative_to("/")
    dirpa__device = dirpa__test_data / DIRPA__DEVICE__REAL.relative_to("/")
    dirpa__session_local = dirpa__test_data / DIRPA__SESSION_LOCAL__REAL.relative_to("/")
  else:
    dirpa__test_data = None
    dirpa__mount = DIRPA__MOUNT__REAL
    dirpa__device = DIRPA__DEVICE__REAL
    dirpa__session_local = DIRPA__SESSION_LOCAL__REAL
  is__test = bool(test)

def is__in_test_data(dirpa):
  return dirpa == dirpa__test_data or dirpa__test_data in dirpa.parents

def absolute(path):
  """
  The system path of path, with '.' and '..' taken out by the path's text
  alone; symbolic links are not followed. A relative path is taken from the
  working directory. In a test, an absolute path is under tester/data, the
  test's /, unless it is a system path there already; and a path outside
  tester/data is refused.
  """
  text = os.fsdecode(path)
  dirpa = Path(os.path.normpath(os.path.abspath(text)))
  if not is__test: return dirpa
  if os.path.isabs(text) and not is__in_test_data(dirpa):
    dirpa = Path(os.path.normpath(str(dirpa__test_data) + text))
  if not is__in_test_data(dirpa):
    raise PlaceError(f"{text} is outside the test data, {dirpa__test_data}; a test refers to nothing outside it")
  return dirpa

def text__display(path):
  """A system path as a person reads it: in a test, from the test's /."""
  dirpa = Path(os.path.normpath(os.fsdecode(path)))
  if is__test and is__in_test_data(dirpa):
    return "/" + str(dirpa.relative_to(dirpa__test_data)) if dirpa != dirpa__test_data else "/"
  return str(dirpa)

def is__inside(path ,dirpa):
  """Whether path, already absolute, is a direct entry of the directory dirpa."""
  return Path(path).parent == Path(dirpa)


# --------------------------------------------------------------------------------
# storages

def name__problem(name):
  """Why name cannot be a storage name, or None."""
  if not name or name in ("." ,".."):
    return "a storage name is not empty, '.' or '..'"
  if "/" in name or "\0" in name:
    return f"a storage name has no '/': {name!r}"
  return None

def dirpa__storage(name):
  """The root of the storage named name: its mount point, <mount directory>/<name>."""
  problem = name__problem(name)
  if problem: raise PlaceError(problem)
  return dirpa__mount / name

def path__device(name):
  """The device of the storage named name, <device directory>/<name>."""
  problem = name__problem(name)
  if problem: raise PlaceError(problem)
  return dirpa__device / name

def storage_and_tree(path):
  """
  Split path, such as /mnt/Jizo/Raisinette/old/photo, into the storage name and the
  tree below the storage's root, as bytes: ('Raisinette' ,b'old/photo'). The
  storage's root itself is the tree b''. A path not on a storage, one not in
  the mount directory, is refused.
  """
  dirpa = absolute(path)
  if dirpa__mount not in dirpa.parents:
    raise PlaceError(f"{text__display(dirpa)} is not on a storage: a storage named <name> is mounted at"
                     f" {text__display(dirpa__mount)}/<name>")
  part = dirpa.relative_to(dirpa__mount).parts
  return part[0] ,os.fsencode("/".join(part[1:]))

def storage__name_of(text):
  """
  The name of a storage given as its name, such as Eagle, or as its root,
  such as /mnt/Jizo/Eagle; in a test /mnt/Jizo/faux_corpus is a root.
  """
  text = os.fsdecode(text)
  if "/" in text:
    name ,tree = storage_and_tree(text)
    if tree:
      raise PlaceError(f"{text} is not a storage's root; give {text__display(dirpa__mount / name)}")
    return name
  problem = name__problem(text)
  if problem: raise PlaceError(problem)
  return text

def path__system(name ,tree):
  """
  The path of the tree tree (bytes) on the storage named name, as text that
  can be given back to os functions: bytes that are not UTF-8 are kept as
  surrogate escapes.
  """
  return str(dirpa__mount / name / os.fsdecode(tree)) if tree else str(dirpa__mount / name)

def path__display(name ,tree):
  """The same path as text for a person to read: bytes that are not UTF-8 show as \\xNN; in a test, from the test's /."""
  return text__display(dirpa__mount / name) + ("/" + bytes__text(tree) if tree else "")

def text__python(name ,path):
  """
  The node path on the storage named name as a Python string literal, for a
  person to give a Jizo function: in a test, from the test's /; bytes that
  are not UTF-8 are surrogate escapes, as os.fsdecode makes them.
  """
  return repr(text__display(dirpa__mount / name) + ("/" + os.fsdecode(path) if path else ""))

def fpa__node(name ,path):
  """
  The absolute path, as bytes, of the node path (bytes, relative to the
  storage's root) on the storage named name.
  """
  dirpa = os.fsencode(dirpa__storage(name))
  return dirpa + b"/" + path if path else dirpa

def bytes__text(path):
  """A path given as bytes, as text for a person to read; bytes that are not UTF-8 show as \\xNN."""
  return path.decode("utf-8" ,"backslashreplace")


# --------------------------------------------------------------------------------
# Jizo's data directory on a storage

def dirpa__Jizo_data(dirpa__storage_root):
  return Path(dirpa__storage_root) / DIRR__JIZO_DATA

def dirpa__session_of(name__corpus):
  "the places a session of the corpus named name__corpus is: on the corpus, and on the machine's own disk"
  return [dirpa__Jizo_data(dirpa__storage(name__corpus)) ,dirpa__session_local / name__corpus]

def is__Account_Tree_storage(dirpa__storage_root):
  return (Path(dirpa__storage_root) / DIRR__ACCOUNT_DATA).is_dir()

def account_data(storage):
  """
  The system path text of the account-data directory, holding the homes, of
  the Account-Tree storage given by name or root.
  """
  return str(dirpa__mount / storage__name_of(storage) / DIRR__ACCOUNT_DATA)


# --------------------------------------------------------------------------------
# mounts

def unescape__mountinfo(text):
  """/proc/self/mountinfo writes a space as \\040, a tab as \\011, and so on."""
  out ,i = [] ,0
  while i < len(text):
    if text[i] == "\\" and i + 3 < len(text) and text[i+1:i+4].isdigit():
      out.append(chr(int(text[i+1:i+4] ,8))); i += 4
    else:
      out.append(text[i]); i += 1
  return "".join(out)

def list__mount_detail():
  """
  (mount point ,mount source ,file system type ,root) for each mount, from
  /proc/self/mountinfo. root is the directory of the file system the mount
  shows: / for a whole file system, the bound directory for a bind mount.
  """
  found = []
  with open("/proc/self/mountinfo" ,encoding="utf-8" ,errors="surrogateescape") as f:
    for line in f:
      field = line.split()
      if "-" not in field: continue
      dash = field.index("-")
      found.append((unescape__mountinfo(field[4]) ,unescape__mountinfo(field[dash + 2]) ,field[dash + 1]
                    ,unescape__mountinfo(field[3])))
  return found

def list__mount():
  """(mount point ,mount source ,file system type) for each mount."""
  return [(point ,source ,type) for point ,source ,type ,_ in list__mount_detail()]

def is__mounted(dirpa__mount_point):
  """
  Whether something is mounted at dirpa__mount_point.
  """
  text = str(dirpa__mount_point)
  return any(point == text for point ,_ ,_ in list__mount())

def file_system__uuid(dirpa__mount_point):
  """
  The uuid of the file system mounted at dirpa__mount_point, or None when it
  cannot be found. A storage's view names its backing mount as its source,
  and the backing mount names the device; the device is matched, by device
  number, against the links in /dev/disk/by-uuid. A test storage is a
  directory on the tester's file system, so it has no uuid of its own: None.
  """
  if is__test: return None
  by_point = {point: source for point ,source ,_ in list__mount()}
  source = by_point.get(str(dirpa__mount_point))
  if source in by_point: source = by_point[source]
  if not source or not source.startswith("/dev/"): return None
  try:
    rdev = os.stat(source).st_rdev
  except OSError:
    return None
  dirpa__by_uuid = Path("/dev/disk/by-uuid")
  if not dirpa__by_uuid.is_dir(): return None
  for link in sorted(dirpa__by_uuid.iterdir()):
    try:
      if os.stat(link).st_rdev == rdev: return link.name
    except OSError:
      continue
  return None
