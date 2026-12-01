# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Storage - mounting storages, the corpus, and the homes, ['Archive' ,'Storage'].
In a real run root mounts a storage named <name>, from /dev/mapper/<name>,
and gives it to an account, outside the shell; it is seen at
/mnt/Jizo/<name>. In a test session mount and unmount here mount the faux
device /dev/mapper/<name> at /mnt/Jizo/<name>, both in tester/data, the
test's /.
"""

import Shell
import Place
import Mount
import Session
import Log

_reported = Shell.reported__make(Session.LIST__ERROR)


@_reported
def mount(storage ,read_only=False ,preview=False):
  """In a test session, mount the faux device of that name. A real storage is mounted under root, outside the shell."""
  log = Log.Log(f"mount  {storage}" + ("  read-only" if read_only else "") + ("  (test)" if Place.is__test else "") ,preview ,out=Log.out__print)
  Mount.storage__mount(storage ,read_only ,None ,log ,preview)
  log.summary()

@_reported
def unmount(storage ,preview=False):
  """In a test session, unmount the faux device. The corpus holds the session, so it is unmounted after leaving the shell."""
  name = Place.storage__name_of(storage)
  if name == Session.storage:
    raise Session.SessionError(f"{name} is the corpus, which holds this session; leave the shell, then unmount it"
                               " with the unmount command")
  log = Log.Log(f"unmount  {storage}" + ("  (test)" if Place.is__test else "") ,preview ,out=Log.out__print)
  Mount.storage__unmount(name ,log ,preview)
  log.summary()

@_reported
def mounted():
  """Print the storages mounted in the mount directory: /mnt/Jizo, in a test under tester/data."""
  for point ,device ,type in Mount.list__storage():
    print(f"  {point}  {device}  {type}")

@_reported
def corpus():
  """The root of the corpus storage, which holds this session, such as '/mnt/Jizo/Eagle'."""
  Session.db__required()
  return Place.path__system(Session.storage ,b"")

@_reported
def account_data(storage):
  """The path of the homes on the Account-Tree storage given by name or root, to give to ls."""
  return Place.account_data(storage)
