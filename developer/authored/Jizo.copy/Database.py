# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Database - Jizo's tables in the session database, and committing work.

The session database belongs to the shell; it is opened, and locked, by the
shell's session. Jizo's tables in it are named Jizo__<table>, and are in
Database·schema.sql. schema__make makes them when the session has none, and
check checks them when it has.

Long work, such as ls of a tree, is committed in batches: Database.commit__due
commits when COMMIT__SECOND seconds have passed since the last commit. Every
write a long function makes can be made a second time without harm, so work
lost to an interruption since the last commit is done again when the
operation is resumed.
"""

import sqlite3 ,time
from datetime import datetime ,timezone
from pathlib import Path

import Place

STANDARD = "3"
COMMIT__SECOND = 2
FPA__SCHEMA = Path(__file__).resolve().parent / "Database·schema.sql"


class DatabaseError(Exception):
  pass


def now():
  return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def list__statement(script):
  """
  The statements of an SQL script, split where SQLite's tokenizer finds one
  complete, so a ';' in a comment or a string does not split one.
  """
  found ,text = [] ,""
  for line in script.splitlines(keepends=True):
    text += line
    if sqlite3.complete_statement(text):
      found.append(text)
      text = ""
  return found

def list__table(connection):
  return [r[0] for r in connection.execute(
    "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite%' ORDER BY name")]


class Database:
  """Jizo's work on a connection to the session database."""

  def __init__(self ,connection):
    self.connection = connection
    self.connection.row_factory = sqlite3.Row
    self.commit__last = time.monotonic()

  # ------------------------------------------------------------------------------
  # Jizo's tables

  def is__schema(self):
    return "Jizo__standard" in list__table(self.connection)

  def schema__make(self):
    """Make Jizo's tables in the session database, in one transaction."""
    script = FPA__SCHEMA.read_text(encoding="utf-8")
    self.connection.execute("BEGIN")
    try:
      for statement in list__statement(script):
        self.connection.execute(statement)
      self.connection.execute("INSERT INTO Jizo__standard(version) VALUES(?)" ,(STANDARD,))
      self.connection.execute("COMMIT")
    except BaseException:
      self.connection.execute("ROLLBACK")
      raise

  def check(self):
    version = [r[0] for r in self.connection.execute("SELECT version FROM Jizo__standard")]
    if version != [STANDARD]:
      raise DatabaseError(f"the session's Jizo tables are of standard {', '.join(version) or 'none'}; this code follows"
                          f" standard {STANDARD}; session reset makes them again, empty")

  # ------------------------------------------------------------------------------
  # statements and commits

  def execute(self ,statement ,parameter=()):
    return self.connection.execute(statement ,parameter)

  def executemany(self ,statement ,list__parameter):
    return self.connection.executemany(statement ,list__parameter)

  def row(self ,statement ,parameter=()):
    return self.connection.execute(statement ,parameter).fetchone()

  def rows(self ,statement ,parameter=()):
    return self.connection.execute(statement ,parameter).fetchall()

  def value(self ,statement ,parameter=()):
    r = self.connection.execute(statement ,parameter).fetchone()
    return None if r is None else r[0]

  def begin(self):
    if not self.connection.in_transaction: self.connection.execute("BEGIN")

  def commit(self):
    if self.connection.in_transaction: self.connection.execute("COMMIT")
    self.commit__last = time.monotonic()

  def rollback(self):
    if self.connection.in_transaction: self.connection.execute("ROLLBACK")

  def commit__due(self):
    """Commit, and begin again, when COMMIT__SECOND seconds have passed since the last commit."""
    if time.monotonic() - self.commit__last >= COMMIT__SECOND:
      self.commit()
      self.begin()


# --------------------------------------------------------------------------------
# printing Jizo's tables

# columns holding a path, as bytes
SET__PATH_COLUMN = {"path" ,"tree" ,"directory" ,"value"}

def cell__text(column ,cell):
  """A cell as text: a path with its bytes that are not UTF-8 as \\xNN, any other BLOB, such as a sha256, in hex."""
  if cell is None: return ""
  if isinstance(cell ,bytes):
    if column in SET__PATH_COLUMN: return Place.bytes__text(cell)
    return cell.hex()
  return str(cell)
