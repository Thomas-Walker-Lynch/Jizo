# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Storage - the storages the database knows, and the check made each time one
is used.

A storage is known by name, its /dev/mapper name and the name of its view in /mnt/Jizo. The uuid of its
file system is recorded the first time it is seen. Every later use sights it
again: the storage must be mounted at /mnt/Jizo/<name>, and a file system with a
different uuid there is refused, since the database's records describe the
other drive. In a test there are no file system uuids, and none are checked.
"""

import Place
from Database import now


class StorageError(Exception):
  pass


def sight(db ,name):
  """
  Check that the storage named name is mounted, and is the one the database
  knows by that name; record it when it is new. Returns its id. Commits.
  """
  problem = Place.name__problem(name)
  if problem: raise StorageError(problem)
  dirpa__root = Place.dirpa__storage(name)
  if not Place.is__mounted(dirpa__root):
    command = f"mount test {name}" if Place.is__test else f"under root, /usr/local/lib/Jizo/privileged/mount {name} for <account>"
    raise StorageError(f"no storage is mounted at {Place.text__display(dirpa__root)}; mount it with: {command}")
  uuid = Place.file_system__uuid(dirpa__root)
  r = db.row("SELECT * FROM Jizo__storage WHERE name = ?" ,(name,))
  db.begin()
  if r is None:
    id = db.execute("INSERT INTO Jizo__storage(name ,file_system__uuid ,first_seen ,last_seen) VALUES(? ,? ,? ,?)"
                    ,(name ,uuid ,now() ,now())).lastrowid
  else:
    id = r["id"]
    if r["file_system__uuid"] and uuid and r["file_system__uuid"] != uuid:
      db.rollback()
      raise StorageError(f"the file system at {Place.text__display(dirpa__root)} has uuid {uuid}, but the storage {name} this database"
                         f" knows has uuid {r['file_system__uuid']}; it is another drive under the same name")
    db.execute("UPDATE Jizo__storage SET last_seen = ? ,file_system__uuid = COALESCE(file_system__uuid ,?) WHERE id = ?"
               ,(now() ,uuid ,id))
  db.commit()
  return id

def name__of(db ,id):
  return db.value("SELECT name FROM Jizo__storage WHERE id = ?" ,(id,))
