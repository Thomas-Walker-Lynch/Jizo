# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Characterization - characterizing functions, and reading a file's digest.

A walk is given a characterizing function. The walk calls it for each
regular file, with the file's full path and its lstat, and the function
returns the file's value, or None to leave the file out of the result. The
value is recorded in the table of the function's metadata type.

  length                    every regular file, with its length
  length_in(result)         the regular files whose length is the length of
                            some node of result, with their length; the FI
                            gives the result by name, kept here by id

A characterization is recorded with its walk by name, and by the result it
was given, so an interrupted walk is resumed with the same one.
"""

import os ,hashlib ,errno ,stat


class CharacterizationError(Exception):
  pass


class Length:
  """Characterization: every regular file, with its length."""
  name = "length"
  metadata_type = "length"
  result = None

  def prepare(self ,db):
    pass

  def __call__(self ,fpa ,st):
    return st.st_size

  def describe(self ,db):
    return "length"

  def __repr__(self):
    return "length"


class LengthIn:
  """The regular files whose length is the length of some node of a result."""
  name = "length-in"
  metadata_type = "length"

  def __init__(self ,result):
    self.result = int(result)
    self.set__length = None

  def prepare(self ,db):
    r = db.row("SELECT name ,state FROM Jizo__result WHERE id = ?" ,(self.result,))
    if r is None:
      raise CharacterizationError(f"length_in: there is no result with id {self.result}")
    if r["state"] != "complete":
      raise CharacterizationError(f"length_in: result {r['name']} is {r['state']}; resume it first")
    self.set__length = {row[0] for row in db.execute(
      "SELECT DISTINCT l.value FROM Jizo__result__node rn JOIN Jizo__length l ON l.node = rn.node WHERE rn.result = ?" ,(self.result,))}

  def __call__(self ,fpa ,st):
    return st.st_size if st.st_size in self.set__length else None

  def describe(self ,db):
    return f"length_in({db.value('SELECT name FROM Jizo__result WHERE id = ?' ,(self.result,))!r})"

  def __repr__(self):
    return f"<characterization length_in, result id {self.result}>"


length = Length()

def length_in(result):
  return LengthIn(result)

def make(name ,result):
  """The characterization recorded with a walk as name, given result."""
  if name == "length": return length
  if name == "length-in": return LengthIn(result)
  raise CharacterizationError(f"no characterization named {name!r}")


# --------------------------------------------------------------------------------
# digest

def sha256__of(fpa):
  """
  Read the regular file at fpa (bytes). Returns (digest ,length ,modified):
  the SHA-256 digest of its content, and the length and modification time in
  nanoseconds it had while read. A file that changes while being read is an
  error. The access time is left alone where the kernel allows it.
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
      raise CharacterizationError("not a regular file")
    with os.fdopen(fd ,"rb" ,buffering=0 ,closefd=False) as f:
      digest = hashlib.file_digest(f ,"sha256").digest()
    after = os.fstat(fd)
  finally:
    os.close(fd)
  if (before.st_size ,before.st_mtime_ns) != (after.st_size ,after.st_mtime_ns):
    raise CharacterizationError("it changed while being read")
  return digest ,after.st_size ,after.st_mtime_ns
