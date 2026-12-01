# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Mount - mounting a storage for an account, and unmounting it.

A real storage is mounted under root, by root's choice: root names the
storage, whether it is read-only, and the account it is given to. The
account then sees itself as the owner of every file on the storage, and can
read them all, or on a read-write storage change them; it reaches nothing
else it could not reach before. Mount·Kernel says how.

Root runs only the installed copy, /usr/local/lib/Jizo/privileged/mount, which the
install command copies there owned by root and started with python3 -I.
Root running code another account can change would give that account root:
change the code, and wait. So a real mount refuses to run from anywhere
else, and refuses an installed copy another account can change.

A test is mounted under the tester's own account and refuses root.
"""

import os ,stat ,sys
from pathlib import Path

import Place
import Mount·Kernel as Kernel

DIRPA__INSTALL = Path("/usr/local/lib/Jizo/privileged")


class MountError(Exception):
  pass


# --------------------------------------------------------------------------------
# where a mount is run from

def path__changeable(fsnodpa):
  "None when fsnodpa and every directory above it are owned by root and writable by no other account"
  for each in [fsnodpa] + list(fsnodpa.parents):
    st = os.lstat(each)
    if stat.S_ISLNK(st.st_mode):
      return f"{each} is a symbolic link"
    if st.st_uid != 0:
      return f"{each} is owned by uid {st.st_uid}, not root"
    if st.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
      return f"{each} is writable by group or other accounts"
  return None

def real__problem():
  """Why a real mount cannot be made from this program, or None."""
  if os.geteuid() != 0:
    return f"a storage is mounted under root, with {DIRPA__INSTALL}/mount"
  dirpa__here = Path(os.path.realpath(__file__)).parent
  if dirpa__here != DIRPA__INSTALL:
    return (f"under root, run the installed copy, {DIRPA__INSTALL}/mount: root does not run code another account"
            " can change; install it with the install command")
  problem = path__changeable(dirpa__here)
  if problem: return problem
  for fsnodpa in dirpa__here.iterdir():
    problem = path__changeable(fsnodpa)
    if problem: return problem
  if not sys.flags.isolated:
    return f"run {DIRPA__INSTALL}/mount as installed, which starts python3 -I"
  return None

def test__problem(account_name):
  if os.geteuid() == 0:
    return "a test storage is mounted under the tester's account, not under root"
  if account_name is not None:
    return "a test storage is the tester's own already; a test mount takes no 'for <account>'"
  return None


# --------------------------------------------------------------------------------
# work functions

def storage__mount(storage ,read_only ,account_name ,log ,preview):
  """
  Mount the storage, given by name or by its mount point. In a real run it
  is given to the account named account_name; in a test, account_name is None.
  """
  try:
    name = Place.storage__name_of(storage)
    dirpa__view = Place.dirpa__storage(name)
    problem = test__problem(account_name) if Place.is__test else real__problem()
    if problem: raise MountError(problem)
    if Place.is__test:
      if preview:
        log.line("mounted" ,f"{name} at {Place.text__display(dirpa__view)}" ,Kernel.option__text("faux device" ,read_only ,None)); return
      option = Kernel.faux__mount(Place.path__device(name) ,dirpa__view ,read_only)
    else:
      if account_name is None:
        raise MountError("name the account the storage is given to: mount <storage> for <account>")
      if preview:
        Kernel.account(account_name)
        _ ,type = Kernel.device__check(name)
        log.line("mounted" ,f"{name} at {Place.text__display(dirpa__view)}" ,Kernel.option__text(type ,read_only ,account_name)); return
      _ ,option = Kernel.storage__mount(name ,read_only ,account_name)
  except (Place.PlaceError ,MountError ,Kernel.KernelError ,OSError) as error:
    log.error(str(storage) ,str(error)); return
  log.line("mounted" ,f"{name} at {Place.text__display(dirpa__view)}" ,option)

def storage__unmount(storage ,log ,preview):
  """Unmount the storage, given by name or by its mount point."""
  try:
    name = Place.storage__name_of(storage)
    dirpa__view = Place.dirpa__storage(name)
    problem = test__problem(None) if Place.is__test else real__problem()
    if problem: raise MountError(problem)
    if not preview:
      if Place.is__test: Kernel.faux__unmount(dirpa__view)
      else: Kernel.storage__unmount(name)
    elif not Kernel.is__mount_point(dirpa__view):
      raise MountError(f"nothing is mounted at {Place.text__display(dirpa__view)}")
  except (Place.PlaceError ,MountError ,Kernel.KernelError ,OSError) as error:
    log.error(str(storage) ,str(error)); return
  log.line("unmounted" ,f"{name} at {Place.text__display(dirpa__view)}")

def list__storage():
  """
  (mount point ,source ,type) for each storage mounted in the mount
  directory. A real storage's view shows the device of its backing mount.
  """
  list__detail = Place.list__mount_detail()
  by_point = {point: (source ,type) for point ,source ,type ,_ in list__detail}
  prefix = str(Place.dirpa__mount) + "/"
  found = []
  for point ,source ,type ,_ in list__detail:
    if not point.startswith(prefix) or "/" in point[len(prefix):]: continue
    if source in by_point:
      device ,type__backing = by_point[source]
      found.append((Place.text__display(point) ,device ,f"{type__backing}, shown by bindfs"))
    else:
      found.append((Place.text__display(point) ,Place.text__display(source) if Place.is__test else source
                    ,"faux device, shown by bindfs" if Place.is__test else type))
  return found
