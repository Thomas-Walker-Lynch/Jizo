# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Operation·Special - the files a storage's format keeps that are not archive
data, as lists to give ls as its exclude.

ls_<descriptor>_special(root ,name) appends to the variable name a member
for each node the format <descriptor> keeps on the storage whose root is
root: a directory or a file. Given to ls as exclude, a directory is not
entered and a file is not listed.

  ls_Jizo_special         Jizo's own data: home/Jizo_archive-tool_data, the
                          session, whose database changes while it is read
  ls_AccountTree_special  what Account-Tree keeps in home/Account-Tree other
                          than account-data, which holds the homes
  ls_Trash_special        the trash directories a desktop or a system
                          empties: at the root .Trash, .Trash-<uid>,
                          .Trashes, $RECYCLE.BIN, RECYCLER and RECYCLED;
                          and in each home, home/<name> and each of
                          Account-Tree's, .local/share/Trash and .Trash.
                          On the corpus, a file in one is no representative:
                          emptying the trash would clecate it. A trash
                          directory deeper in, such as one in a copy of an
                          old drive, is archive data, and is not listed.

A format is added with one function, giving the nodes it keeps on a storage
as paths relative to the storage's root, and one entry in MAP__SPECIAL; the
framework is the same for every one. A node missing from the storage is not
appended.

It reads no file, and is done in one transaction: an interruption leaves
nothing appended, and resuming it does the whole of it again.
"""

import os

import Place
import Storage
import Variable
import Operation
from Log import Log ,silent


# --------------------------------------------------------------------------------
# the formats: each gives the paths, relative to the storage's root, of the nodes it keeps

def list__Jizo(fpa__root):
  return [os.fsencode(Place.DIRR__JIZO_DATA)]

def list__AccountTree(fpa__root):
  "every entry of home/Account-Tree but account-data"
  dirr = os.fsencode(Place.DIRR__ACCOUNT_TREE)
  try:
    list__name = sorted(os.listdir(fpa__root + b"/" + dirr))
  except FileNotFoundError:
    return []
  return [dirr + b"/" + n for n in list__name if n != os.fsencode(Place.DIRR__ACCOUNT_DATA.name)]

# the trash a desktop, or a system, empties: at a storage's root, and in each home
LIST__TRASH_ROOT = [b".Trash" ,b".Trashes" ,b"$RECYCLE.BIN" ,b"RECYCLER" ,b"RECYCLED"]
LIST__TRASH_HOME = [b".local/share/Trash" ,b".Trash"]

def list__directory(fpa):
  "the names of the directories in fpa, sorted; none when fpa is not there"
  try:
    return sorted(n for n in os.listdir(fpa) if os.path.isdir(fpa + b"/" + n) and not os.path.islink(fpa + b"/" + n))
  except (FileNotFoundError ,NotADirectoryError):
    return []

def list__Trash(fpa__root):
  "the trash directories at the root, .Trash-<uid> among them, and in each home, home/<name> and Account-Tree's"
  found = [n for n in LIST__TRASH_ROOT]
  try:
    found += sorted(n for n in os.listdir(fpa__root) if n.startswith(b".Trash-"))
  except FileNotFoundError:
    pass
  list__home = [b"home/" + n for n in list__directory(fpa__root + b"/home")
                if n not in (os.fsencode(Place.DIRR__ACCOUNT_TREE.name) ,os.fsencode(Place.DIRR__JIZO_DATA.name))]
  dirr__data = os.fsencode(Place.DIRR__ACCOUNT_DATA)
  list__home += [dirr__data + b"/" + n for n in list__directory(fpa__root + b"/" + dirr__data)]
  for home in list__home:
    found += [home + b"/" + t for t in LIST__TRASH_HOME]
  return found

MAP__SPECIAL = {
  "ls_Jizo_special": list__Jizo
  ,"ls_AccountTree_special": list__AccountTree
  ,"ls_Trash_special": list__Trash
}


# --------------------------------------------------------------------------------
# the framework

def make(db ,function ,root ,name ,out=silent):
  """Record the call of the special list function, appending to the variable name, then run it."""
  if function not in MAP__SPECIAL:
    raise Operation.OperationError(f"no special list is named {function}")
  id__variable = Variable.id__of(db ,name)
  name__storage = Place.storage__name_of(root)
  Storage.sight(db ,name__storage)
  db.begin()
  id = Operation.start(db ,function ,id__variable
                       ,[os.fsencode(Place.text__display(Place.dirpa__storage(name__storage))) ,name])
  db.commit()
  run(db ,id ,out=out)

def run(db ,id ,out=silent):
  """Carry out the operation id, from the start: what it had appended, uncommitted, is gone."""
  function = db.value("SELECT function FROM Jizo__operation WHERE id = ?" ,(id,))
  root ,name = Operation.list__argument(db ,id)
  id__variable = Variable.id__of(db ,name)
  name__storage = Place.storage__name_of(root)
  storage = Storage.sight(db ,name__storage)
  fpa__root = os.fsencode(Place.dirpa__storage(name__storage))
  log = Log(f"{function}  {Place.path__display(name__storage ,b'')}  into {name}" ,out=out)
  db.begin()
  try:
    member = Operation.member__next(db ,id__variable)
    for path in MAP__SPECIAL[function](fpa__root):
      if not os.path.lexists(fpa__root + b"/" + path):
        continue
      db.execute("INSERT OR IGNORE INTO Jizo__node(storage ,path) VALUES(? ,?)" ,(storage ,path))
      node = db.value("SELECT id FROM Jizo__node WHERE storage = ? AND path = ?" ,(storage ,path))
      Operation.member__append(db ,id__variable ,member ,[node] ,id)
      member += 1
      log.line("appended" ,Place.path__display(name__storage ,path))
    Operation.complete(db ,id)
    db.commit()
  except KeyboardInterrupt:
    db.rollback()
    log.line("interrupted" ,f"{function} into {name}" ,f"nothing appended; carry it on with Variable.resume({name!r})")
  except BaseException:
    db.rollback()
    raise
  log.summary()
