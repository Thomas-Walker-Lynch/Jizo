# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Shell·Session - the session: a directory holding one SQLite database.

A session is made by name, a directory the person chooses, with
`session make <dirp>`, and reused with `session reset <dirp>`, which empties
its database. The database is <dirp>/session.sqlite3. Everything a
computation needs in order to carry on after an interruption is kept there;
what the person binds at the prompt is lost when the shell ends.

The shell's own tables are named Shell__<table>. Each program the shell
loads adds its tables in the init function of its modules, named
<program>__<table>: SQLite has no namespace inside one database file, so the
component separator of the RT naming rules is demoted to '__' there.

While the shell has the session open it holds an exclusive lock on the
session directory, so two shells never work on one session at once.
"""

import os ,fcntl ,sqlite3

FILEN__DATABASE = "session.sqlite3"
STANDARD = "1"
TABLE__COUNT = 50
SCHEMA = """
CREATE TABLE Shell__standard(
  version TEXT NOT NULL
);
"""


class SessionError(Exception):
  pass


def fpa__database(dirpa):
  return os.path.join(dirpa ,FILEN__DATABASE)

def list__table(connection):
  return [r[0] for r in connection.execute(
    "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite%' ORDER BY name")]

def standard__problem(connection):
  """Why the database is not a session database of this standard, or None."""
  if "Shell__standard" not in list__table(connection):
    return "it has no Shell__standard table: it is not a session database"
  version = [r[0] for r in connection.execute("SELECT version FROM Shell__standard")]
  if version != [STANDARD]:
    return f"it is of session standard {', '.join(version) or 'none'}; this shell follows standard {STANDARD}"
  return None


# --------------------------------------------------------------------------------
# making and resetting

def make(dirpa ,log ,preview):
  """Make the session directory, mode 0700, and its database. A session that exists is refused."""
  fpa = fpa__database(dirpa)
  if os.path.exists(fpa):
    log.error(fpa ,f"a session exists here; session reset {dirpa} empties it for reuse")
    return
  if os.path.isdir(dirpa):
    log.line("kept" ,dirpa)
  else:
    if not preview: os.makedirs(dirpa ,0o700)
    log.line("made" ,dirpa ,"mode 0700")
  if not preview:
    # built under another name and renamed into place, so a database that
    # exists is always a whole one
    fpa__making = fpa + ".making"
    if os.path.exists(fpa__making): os.unlink(fpa__making)
    connection = sqlite3.connect(fpa__making ,isolation_level=None)
    try:
      connection.executescript(SCHEMA)
      connection.execute("INSERT INTO Shell__standard(version) VALUES(?)" ,(STANDARD,))
    finally:
      connection.close()
    os.replace(fpa__making ,fpa)
  log.line("made" ,fpa ,f"session standard {STANDARD}")

def reset(dirpa ,log ,preview):
  """Empty the session's database for reuse: every table is dropped, and the shell's made again."""
  fpa = fpa__database(dirpa)
  if not os.path.isfile(fpa):
    log.error(fpa ,f"no session here; session make {dirpa} makes one")
    return
  session = Session(dirpa)
  try:
    problem = standard__problem(session.connection)
    if problem:
      log.error(fpa ,problem)
      return
    # a dropped table's rows would otherwise be checked against the tables that reference them
    session.connection.execute("PRAGMA foreign_keys = OFF")
    for name in list__table(session.connection):
      count = session.connection.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
      if not preview: session.connection.execute(f'DROP TABLE "{name}"')
      log.line("deleted" ,f"table {name}" ,f"{count} rows")
    if not preview:
      session.connection.executescript(SCHEMA)
      session.connection.execute("INSERT INTO Shell__standard(version) VALUES(?)" ,(STANDARD,))
      session.connection.execute("VACUUM")
    log.line("made" ,"table Shell__standard" ,f"session standard {STANDARD}")
  finally:
    session.close()


# --------------------------------------------------------------------------------
# opening

class Session:
  """An open session: its directory, its lock, and the connection to its database."""

  def __init__(self ,dirpa):
    self.dirpa = os.path.abspath(dirpa)
    fpa = fpa__database(self.dirpa)
    if not os.path.isfile(fpa):
      raise SessionError(f"no session database at {fpa}")
    self.fd__lock = os.open(self.dirpa ,os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
      fcntl.flock(self.fd__lock ,fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
      os.close(self.fd__lock)
      raise SessionError(f"another shell has the session {self.dirpa} open")
    self.connection = sqlite3.connect(fpa ,isolation_level=None)
    self.connection.execute("PRAGMA foreign_keys = ON")

  def check(self):
    problem = standard__problem(self.connection)
    if problem:
      raise SessionError(f"{fpa__database(self.dirpa)}: {problem}")

  def close(self):
    if self.connection is not None:
      if self.connection.in_transaction: self.connection.execute("COMMIT")
      self.connection.close()
      self.connection = None
    if self.fd__lock is not None:
      os.close(self.fd__lock)
      self.fd__lock = None


# --------------------------------------------------------------------------------
# printing a table

def cell__text(column ,cell):
  """A cell as text: a BLOB that is UTF-8 as text, any other BLOB in hex."""
  if cell is None: return ""
  if isinstance(cell ,bytes):
    try:
      return cell.decode("utf-8")
    except UnicodeDecodeError:
      return cell.hex()
  return str(cell)

def table__print(connection ,name ,count=TABLE__COUNT ,cell_text=cell__text):
  """
  Print the table name: a heading of its column names, then its first count
  rows, all of them when count is None. cell_text(column ,cell) gives each
  cell's text; a program passes its own to show its BLOBs its way.
  """
  if name not in list__table(connection):
    raise SessionError(f"there is no table {name!r}; the tables are {', '.join(list__table(connection))}")
  total = connection.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
  limit = "" if count is None else f" LIMIT {int(count)}"
  cursor = connection.execute(f'SELECT * FROM "{name}"{limit}')
  list__column = [d[0] for d in cursor.description]
  list__row = [[cell_text(column ,cell) for column ,cell in zip(list__column ,row)] for row in cursor]
  width = [max([len(c)] + [len(r[i]) for r in list__row]) for i ,c in enumerate(list__column)]
  print(f"{name}: {total} rows")
  print("  " + "  ".join(c.ljust(w) for c ,w in zip(list__column ,width)).rstrip())
  for r in list__row:
    print("  " + "  ".join(c.ljust(w) for c ,w in zip(r ,width)).rstrip())
  if total > len(list__row):
    print(f"  ... {total - len(list__row)} more rows; count=None prints them all")
