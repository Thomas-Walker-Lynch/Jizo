# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Mount·Kernel - the mounts Jizo makes.

A storage is given to one account. A real storage <name> is mounted in two
layers, both made under root:

  /dev/mapper/<name>  mount(2)  /run/Jizo/<name>   the backing mount
  /run/Jizo/<name>    bindfs    /mnt/Jizo/<name>   the account's view

The backing mount shows the files as they are on the storage, owned by
whichever uids own them there. /run/Jizo is root's alone, mode 700, so no
other account reaches the files through it. The view is a FUSE file system
that bindfs serves under root: it shows every file and directory as owned
by the account and its group, with the owner's permission bits and no
group's or other's, and the kernel checks access against what it shows
(default_permissions). So the account can read every file, and on a storage
mounted read-write change any of them, and no other account can enter the
view. A file the account makes is made on the storage as the account's, mode
for the owner alone. The view refuses chown, chgrp and chmod, so it never
changes who owns a file on the storage, and it is nosuid, nodev and noexec:
an archive is read and pruned, never run. A symbolic link on the storage is
shown as a link, and the kernel follows it under the account's own rights,
so a link out of the storage reaches nothing the account could not reach.

The view is not put at /mnt/<name>, where the system's own mount of the
storage often is: Eagle, holding the homes, is mounted there at boot, and a
second mount of the same file system at /run/Jizo/<name> leaves that one as
it is.

Root works here only in directories root alone can change, /run/Jizo and
/mnt/Jizo, and checks that each is so before using it.

A test mounts a faux device, a directory in the tester's data, without
root: the tester's own account runs bindfs, from tester/data/dev/mapper/<name>
to tester/data/mnt/Jizo/<name>, with the view's options. The account owns the
files already, so the view need not give them to it; FUSE lets an account
mount a directory it owns on a mount point it owns, and only that account
sees the mount. A test is not made under root on purpose. Root serving a
view of a tree another account can change could be turned: swap a directory
the view has looked up for a link to /etc, and root would read or write /etc
for the account.
"""

import ctypes ,errno ,os ,pwd ,stat ,subprocess ,time

MS_RDONLY = 1
MS_NOSUID = 2
MS_NODEV = 4
MS_NOEXEC = 8
UMOUNT_NOFOLLOW = 8
SECOND__BINDFS_EXIT = 10   # how long unmount waits for bindfs to let go of the backing mount

DIRPA__DEVICE = "/dev/mapper"
DIRPA__BACKING = "/run/Jizo"
DIRPA__VIEW = "/mnt/Jizo"
# where bindfs is looked for: a package puts it in /usr/bin, a build from source in /usr/local/bin
LIST__FPA__BINDFS = ("/usr/bin/bindfs" ,"/usr/local/bin/bindfs")
FPA__FUSERMOUNT = "/usr/bin/fusermount3"
ENV__CHILD = {"PATH": "/usr/bin:/bin" ,"LC_ALL": "C"}

# (offset ,magic ,file system type) of the superblocks recognized
LIST__SUPERBLOCK = (
  (0x10040 ,b"_BHRfS_M" ,"btrfs"),
  (0x438 ,b"\x53\xef" ,"ext4"),  # ext2 and ext3 too; the ext4 driver mounts them
  (0 ,b"XFSB" ,"xfs"),
)


class KernelError(Exception):
  pass


_libc = ctypes.CDLL(None ,use_errno=True)

def call(result ,what):
  if result < 0:
    errno = ctypes.get_errno()
    raise KernelError(f"{what}: {os.strerror(errno)}")
  return result


# --------------------------------------------------------------------------------
# the mount table, and the places used

def unescape__mountinfo(text):
  out ,i = [] ,0
  while i < len(text):
    if text[i] == "\\" and i + 3 < len(text) and text[i+1:i+4].isdigit():
      out.append(chr(int(text[i+1:i+4] ,8))); i += 4
    else:
      out.append(text[i]); i += 1
  return "".join(out)

def is__mount_point(path):
  path = str(path)
  with open("/proc/self/mountinfo" ,encoding="utf-8" ,errors="surrogateescape") as f:
    return any(unescape__mountinfo(line.split()[4]) == path for line in f)

def directory__root_only(path ,mode):
  """
  Make the directory path, owned by root with mode mode, when it is missing;
  refuse one that is a symbolic link, another account owns, or another
  account can write. The directory above is checked the same way.
  """
  parent = os.path.dirname(path)
  st = os.lstat(parent)
  if not stat.S_ISDIR(st.st_mode) or st.st_uid != 0 or st.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
    raise KernelError(f"{parent} is to be a directory owned by root that no other account can write")
  try:
    st = os.lstat(path)
  except FileNotFoundError:
    os.mkdir(path ,0o700)
    os.chmod(path ,mode)   # the mode is set after the mkdir, so the umask does not change it
    return
  if not stat.S_ISDIR(st.st_mode):
    raise KernelError(f"{path} is not a directory")
  if st.st_uid != 0 or st.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
    raise KernelError(f"{path} is to be owned by root and writable by no other account")

def mount_point__ready(path ,mode):
  """A directory to mount on: made when missing, empty, and with nothing mounted on it."""
  directory__root_only(path ,mode)
  if is__mount_point(path):
    raise KernelError(f"something is mounted at {path} already")
  if os.listdir(path):
    raise KernelError(f"{path} is not empty")


# --------------------------------------------------------------------------------
# the account

def account(name):
  """(uid ,gid) of the account given the storage; root is refused, as it owns everything already."""
  try:
    entry = pwd.getpwnam(name)
  except KeyError:
    raise KernelError(f"there is no account {name}")
  if entry.pw_uid == 0:
    raise KernelError("a storage is given to an account other than root")
  return entry.pw_uid ,entry.pw_gid


# --------------------------------------------------------------------------------
# the view

def list__bindfs_option(read_only):
  "the options a view gets, in a real run and a test"
  return [
    "-o" ,"nosuid,nodev,noexec"
    ,f"--perms=og-rwx:u+r{'' if read_only else 'w'}D"
    ,"--create-with-perms=og-rwx"
    ,"--chown-deny" ,"--chgrp-deny" ,"--chmod-deny"
    ,"--xattr-ro"
  ] + (["-r"] if read_only else [])

def fpa__bindfs():
  """
  The bindfs to run: the first found of LIST__FPA__BINDFS, refused when it,
  or a directory above it, is not root's or another account can write it.
  """
  for fpa in LIST__FPA__BINDFS:
    if not os.path.exists(fpa): continue
    for each in [fpa] + [os.path.dirname(fpa) ,os.path.dirname(os.path.dirname(fpa)) ,"/"]:
      st = os.stat(each)
      if st.st_uid != 0 or st.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
        raise KernelError(f"{each} is to be owned by root and writable by no other account")
    return fpa
  raise KernelError(f"bindfs is not installed; it is looked for at {' and '.join(LIST__FPA__BINDFS)}")

def view__mount(list__option ,dirpa__source ,dirpa__view):
  result = subprocess.run([fpa__bindfs()] + list__option + [str(dirpa__source) ,str(dirpa__view)]
                          ,stdin=subprocess.DEVNULL ,capture_output=True ,text=True ,env=ENV__CHILD)
  if result.returncode != 0:
    said = (result.stderr or result.stdout).strip().replace("\n" ,"; ")
    raise KernelError(f"bindfs did not mount {dirpa__view}: {said}")

def option__text(type ,read_only ,account_name):
  return (f"{type}, {'read-only' if read_only else 'read-write'}, nosuid nodev noexec"
          + (f", every file shown as {account_name}'s" if account_name else ""))


# --------------------------------------------------------------------------------
# a real storage

def file_system__type(path__device):
  with open(path__device ,"rb") as f:
    for offset ,magic ,type in LIST__SUPERBLOCK:
      f.seek(offset)
      if f.read(len(magic)) == magic: return type
  return None

def device__check(name):
  "the device's path and file system type; raises KernelError"
  path__device = os.path.join(DIRPA__DEVICE ,name)
  try:
    st = os.stat(path__device)
  except OSError as error:
    raise KernelError(f"{path__device}: {error.strerror}")
  if not stat.S_ISBLK(st.st_mode):
    raise KernelError(f"{path__device} is not a block device")
  type = file_system__type(path__device)
  if type is None:
    raise KernelError(f"{path__device}: file system type not recognized; btrfs, ext2/3/4 and XFS are")
  return path__device ,type

def storage__mount(name ,read_only ,account_name):
  """
  Mount /dev/mapper/<name> at /run/Jizo/<name>, and its view for the account
  at /mnt/Jizo/<name>. Run under root. Returns (view ,options text).
  """
  uid ,gid = account(account_name)
  path__device ,type = device__check(name)
  directory__root_only(DIRPA__BACKING ,0o700)
  directory__root_only(DIRPA__VIEW ,0o755)
  dirpa__backing = os.path.join(DIRPA__BACKING ,name)
  dirpa__view = os.path.join(DIRPA__VIEW ,name)
  mount_point__ready(dirpa__backing ,0o700)
  mount_point__ready(dirpa__view ,0o755)

  flag = MS_NOSUID | MS_NODEV | MS_NOEXEC | (MS_RDONLY if read_only else 0)
  call(_libc.mount(os.fsencode(path__device) ,os.fsencode(dirpa__backing) ,type.encode() ,ctypes.c_ulong(flag) ,None)
       ,f"mount {path__device} at {dirpa__backing}")
  list__option = list__bindfs_option(read_only) + [
    f"--force-user={uid}" ,f"--force-group={gid}"
    ,f"--create-for-user={uid}" ,f"--create-for-group={gid}"
  ]
  try:
    view__mount(list__option ,dirpa__backing ,dirpa__view)
  except KernelError:
    _libc.umount2(os.fsencode(dirpa__backing) ,UMOUNT_NOFOLLOW)
    raise
  return dirpa__view ,option__text(type ,read_only ,account_name)

def storage__unmount(name):
  """Unmount the view, then the backing mount. Run under root. Returns the view's path."""
  dirpa__backing = os.path.join(DIRPA__BACKING ,name)
  dirpa__view = os.path.join(DIRPA__VIEW ,name)
  if not is__mount_point(dirpa__view) and not is__mount_point(dirpa__backing):
    raise KernelError(f"nothing is mounted at {dirpa__view}")
  if is__mount_point(dirpa__view):
    call(_libc.umount2(os.fsencode(dirpa__view) ,UMOUNT_NOFOLLOW) ,f"unmount {dirpa__view}")
  if is__mount_point(dirpa__backing):
    backing__unmount(dirpa__backing)
  return dirpa__view

def backing__unmount(dirpa__backing):
  """
  Unmount the backing mount. Once its view is unmounted, bindfs exits on its
  own, and until it has it holds the backing mount open, which is then busy;
  so a busy backing mount is tried again until bindfs has had time to exit.
  """
  deadline = time.monotonic() + SECOND__BINDFS_EXIT
  while True:
    if _libc.umount2(os.fsencode(dirpa__backing) ,UMOUNT_NOFOLLOW) == 0: return
    code = ctypes.get_errno()
    if code != errno.EBUSY or time.monotonic() > deadline:
      raise KernelError(f"unmount {dirpa__backing}: {os.strerror(code)}"
                        + ("; something still has a file open on the storage" if code == errno.EBUSY else ""))
    time.sleep(0.1)


# --------------------------------------------------------------------------------
# a faux device, under the tester's own account

def faux__mount(dirpa__device ,dirpa__view ,read_only):
  """
  Mount the view of the faux device dirpa__device at dirpa__view, both in
  the tester's data. Run under the tester's account. Returns the options text.
  """
  if not os.path.isdir(dirpa__device) or os.path.islink(dirpa__device):
    raise KernelError(f"there is no faux device {dirpa__device}; make it with faux_device make")
  if not os.path.lexists(dirpa__view):
    os.mkdir(dirpa__view)
  if os.path.islink(dirpa__view) or not os.path.isdir(dirpa__view):
    raise KernelError(f"{dirpa__view} is not a directory")
  if is__mount_point(dirpa__view):
    raise KernelError(f"something is mounted at {dirpa__view} already")
  if os.listdir(dirpa__view):
    raise KernelError(f"{dirpa__view} is not empty")
  view__mount(list__bindfs_option(read_only) + ["--no-allow-other"] ,dirpa__device ,dirpa__view)
  return option__text("faux device" ,read_only ,None)

def faux__unmount(dirpa__view):
  if not is__mount_point(dirpa__view):
    raise KernelError(f"nothing is mounted at {dirpa__view}")
  result = subprocess.run([FPA__FUSERMOUNT ,"-u" ,str(dirpa__view)] ,stdin=subprocess.DEVNULL
                          ,capture_output=True ,text=True ,env=ENV__CHILD)
  if result.returncode != 0:
    raise KernelError(f"{dirpa__view}: {(result.stderr or result.stdout).strip()}")
