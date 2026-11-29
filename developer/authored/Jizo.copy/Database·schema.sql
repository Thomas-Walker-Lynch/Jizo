-- Database·schema.sql - Jizo's tables in the session database, standard 3
--
-- Names follow the RT naming rules for an SQL identifier: words of one
-- component are joined by '_', components by '__'. The session database
-- holds the tables of each program the shell loads; SQLite has no namespace
-- inside one database file, so each of Jizo's tables, and each index, which
-- shares the tables' namespace, is named Jizo__<name>.
--
-- A node is a location on a storage: a path, relative to the storage's root.
-- Paths are BLOBs holding the bytes the file system has, since an old
-- archive can hold names that are not UTF-8.
--
-- A variable is named, declared with its documentation, and holds a list:
-- each member of the list is itself a list, of nodes. An operation is a
-- function the person calls: it is given variables by name, and paths, and
-- appends members to its output variable. A member belongs to the operation
-- that appended it, and is part of the variable's value once that operation
-- is complete, so no operation reads another's work half done.

CREATE TABLE Jizo__standard(
  version TEXT NOT NULL
);

-- The accumulator storage this session is on, by name, and whether it is a
-- test session, whose / is $REPO_HOME/tester/data. One row, written by
-- Jizo's session command.
CREATE TABLE Jizo__session(
  storage TEXT NOT NULL
  ,is_test INTEGER NOT NULL
);

-- A storage, by name: its /dev/mapper name and the name of its view in
-- /mnt/Jizo. The uuid of its file system is recorded when first seen, and
-- checked at every later sighting, so that another drive given the same
-- name is not taken for it.
CREATE TABLE Jizo__storage(
  id INTEGER PRIMARY KEY
  ,name TEXT NOT NULL UNIQUE
  ,file_system__uuid TEXT
  ,first_seen TEXT NOT NULL
  ,last_seen TEXT NOT NULL
);

CREATE TABLE Jizo__node(
  id INTEGER PRIMARY KEY
  ,storage INTEGER NOT NULL REFERENCES Jizo__storage(id)
  ,path BLOB NOT NULL
  ,UNIQUE(storage ,path)
);

-- The metadata of a regular file, as ls found it when it last listed the
-- node: its length in bytes, its modification time in nanoseconds, and its
-- mode bits.
CREATE TABLE Jizo__file_metadata(
  node INTEGER PRIMARY KEY REFERENCES Jizo__node(id)
  ,length INTEGER NOT NULL
  ,modified INTEGER NOT NULL
  ,mode INTEGER NOT NULL
  ,listed TEXT NOT NULL
);
CREATE INDEX Jizo__file_metadata__length ON Jizo__file_metadata(length);

-- A variable: its name, by which operations are given it, and its
-- documentation, given when it is declared.
CREATE TABLE Jizo__variable(
  id INTEGER PRIMARY KEY
  ,name TEXT NOT NULL UNIQUE
  ,documentation TEXT NOT NULL
  ,declared TEXT NOT NULL
);

-- An operation, each time it is called: the function, the variable it
-- appends to, and its state, 'running' or 'complete'. An operation left
-- 'running' was interrupted; resume carries it on.
CREATE TABLE Jizo__operation(
  id INTEGER PRIMARY KEY
  ,function TEXT NOT NULL
  ,variable INTEGER NOT NULL REFERENCES Jizo__variable(id)
  ,state TEXT NOT NULL
  ,started TEXT NOT NULL
  ,finished TEXT
);

-- An operation's arguments, in order: each a variable's name or a path,
-- held as the bytes given, since a path can be bytes that are not UTF-8.
CREATE TABLE Jizo__operation__argument(
  operation INTEGER NOT NULL REFERENCES Jizo__operation(id)
  ,position INTEGER NOT NULL
  ,value BLOB NOT NULL
  ,PRIMARY KEY(operation ,position)
) WITHOUT ROWID;

-- The value of each variable: member is the member's place in the list,
-- position the node's place in the member, and operation the operation that
-- appended it.
CREATE TABLE Jizo__element(
  variable INTEGER NOT NULL REFERENCES Jizo__variable(id)
  ,member INTEGER NOT NULL
  ,position INTEGER NOT NULL
  ,node INTEGER NOT NULL REFERENCES Jizo__node(id)
  ,operation INTEGER NOT NULL REFERENCES Jizo__operation(id)
  ,PRIMARY KEY(variable ,member ,position)
) WITHOUT ROWID;
CREATE INDEX Jizo__element__operation ON Jizo__element(operation ,node);

-- The directories, relative to the storage's root, whose whole subtree a
-- running ls has finished; an interrupted ls skips them when resumed
CREATE TABLE Jizo__operation__progress(
  operation INTEGER NOT NULL REFERENCES Jizo__operation(id)
  ,directory BLOB NOT NULL
  ,PRIMARY KEY(operation ,directory)
) WITHOUT ROWID;

-- What an operation could not do: a directory it could not list, a file it
-- could not read
CREATE TABLE Jizo__problem(
  id INTEGER PRIMARY KEY
  ,operation INTEGER NOT NULL REFERENCES Jizo__operation(id)
  ,storage INTEGER NOT NULL REFERENCES Jizo__storage(id)
  ,path BLOB NOT NULL
  ,text TEXT NOT NULL
  ,seen TEXT NOT NULL
  ,UNIQUE(operation ,storage ,path ,text)
);
