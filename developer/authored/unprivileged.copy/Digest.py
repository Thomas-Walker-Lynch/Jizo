# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Digest - a file's SHA-256 digest, read once, and kept.

A digest is recorded in Jizo__sha256 with the length and modification time
the file had while it was read, and used again while the file still has
both; a file changed since is read again. A file that changes while being
read is refused. The access time is left alone where the kernel allows it.
"""

import errno ,hashlib ,os ,stat

from Database import now


class DigestError(Exception):
  pass


def is__gone(error):
  "whether error, as reading a file's digest raised it, says the file, or a directory above it, is no longer there"
  return isinstance(error ,OSError) and error.errno in (errno.ENOENT ,errno.ENOTDIR)

def sha256__of(fpa):
  """
  Read the regular file at fpa (bytes). Returns (digest ,length ,modified):
  the SHA-256 digest of its content, and the length and modification time,
  in nanoseconds, it had while read.
  """
  flag = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC
  try:
    fd = os.open(fpa ,flag | os.O_NOATIME)
  except PermissionError as error:
    # O_NOATIME is allowed only to the file's owner, or to root
    if error.errno != errno.EPERM: raise
    fd = os.open(fpa ,flag)
  try:
    before = os.fstat(fd)
    if not stat.S_ISREG(before.st_mode):
      raise DigestError("it is not a regular file")
    with os.fdopen(fd ,"rb" ,buffering=0 ,closefd=False) as f:
      digest = hashlib.file_digest(f ,"sha256").digest()
    after = os.fstat(fd)
  finally:
    os.close(fd)
  if (before.st_size ,before.st_mtime_ns) != (after.st_size ,after.st_mtime_ns):
    raise DigestError("it changed while being read")
  return digest ,after.st_size ,after.st_mtime_ns

def digest__current(db ,node ,fpa):
  """
  (digest ,is__read): the digest of the node's file at fpa, kept from before
  when the file has the length and modification time it had then, or read
  now and kept. The caller commits.
  """
  r = db.row("SELECT value ,length ,modified FROM Jizo__sha256 WHERE node = ?" ,(node,))
  if b"//" in fpa:
    # a member of an archive: ls_archive read its digest as it read the archive
    if r is None: raise DigestError("it is a member of an archive, whose digest ls_archive reads")
    return r["value"] ,False
  st = os.lstat(fpa)
  if not stat.S_ISREG(st.st_mode):
    raise DigestError("it is not a regular file now")
  if r is not None and (r["length"] ,r["modified"]) == (st.st_size ,st.st_mtime_ns):
    return r["value"] ,False
  digest ,length ,modified = sha256__of(fpa)
  db.execute("INSERT INTO Jizo__sha256(node ,value ,length ,modified) VALUES(? ,? ,? ,?)"
             " ON CONFLICT(node) DO UPDATE SET value = excluded.value ,length = excluded.length ,modified = excluded.modified"
             ,(node ,digest ,length ,modified))
  return digest ,True
