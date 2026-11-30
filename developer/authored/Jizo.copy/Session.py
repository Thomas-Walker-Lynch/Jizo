# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Session - Jizo's part of a shell session: the accumulator storage and
Jizo's tables in the session database.

A Jizo session is on the accumulator storage, in
<storage root>/home/Jizo_archive-tool_data, and is made there by Jizo's
session command, which makes Jizo's tables and records in Jizo__session
which storage the accumulator is, and whether the session is a test. Jizo's
tables need to know the accumulator, so a session made with the shell's own
session command has none, and Jizo refuses it.

init is called by the shell when a session opens. It checks Jizo's tables,
sets the system root for a test session, checks that the session is where
the accumulator's Jizo directory is, and sights the accumulator. It holds no
state that a computation needs: running it again after an interruption
gives the same result.
"""

import os

import Place
import Storage
import Variable
import Operation
import Printer
import Digest
import Mount
from Database import Database ,DatabaseError


class SessionError(Exception):
  pass

# the errors an FI function reports as one line
LIST__ERROR = (SessionError ,Place.PlaceError ,Storage.StorageError ,Variable.VariableError ,Printer.PrinterError ,Digest.DigestError
               ,Operation.OperationError ,DatabaseError ,Mount.MountError ,OSError ,TypeError ,ValueError)

db = None
storage = None
dirpa = None


def dirpa__of(connection):
  """The directory of the database file the connection is on."""
  for r in connection.execute("PRAGMA database_list"):
    if r[1] == "main": return os.path.dirname(os.path.realpath(r[2]))
  raise SessionError("the session database has no main file")

def record(connection ,name__storage ,is__test):
  """Make Jizo's tables when they are missing, and record the session's accumulator storage."""
  d = Database(connection)
  if not d.is__schema(): d.schema__make()
  d.check()
  d.begin()
  d.execute("DELETE FROM Jizo__session")
  d.execute("INSERT INTO Jizo__session(storage ,is_test) VALUES(? ,?)" ,(name__storage ,1 if is__test else 0))
  d.commit()

def init(connection):
  global db ,storage ,dirpa
  d = Database(connection)
  if not d.is__schema():
    raise SessionError("this session has no Jizo tables; a Jizo session is made on the accumulator storage"
                       " with Jizo's session command: session make <storage dirp>")
  r = d.row("SELECT storage ,is_test FROM Jizo__session")
  if r is None:
    raise SessionError("this session records no accumulator storage; make it again with Jizo's session command")
  Place.root__set(bool(r["is_test"]))
  try:
    d.check()
  except DatabaseError as error:
    command = f"session {'test ' if r['is_test'] else ''}reset {Place.text__display(Place.dirpa__storage(r['storage']))}"
    raise SessionError(f"{error}; this empties the session, deleting every variable, and makes Jizo's tables again:"
                       f" {command}")
  here = dirpa__of(connection)
  expected = os.path.realpath(Place.dirpa__Jizo_data(Place.dirpa__storage(r["storage"])))
  if here != expected:
    raise SessionError(f"this session records the accumulator {r['storage']}, whose Jizo session is at {expected},"
                       f" but the session is at {here}")
  Storage.sight(d ,r["storage"])
  db ,storage ,dirpa = d ,r["storage"] ,here

def db__required():
  if db is None:
    raise SessionError("Jizo has no session open")
  return db
