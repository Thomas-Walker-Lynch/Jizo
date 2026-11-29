-- Database·schema.sql - Jizo's tables in the session database, standard 2
--
-- Names follow the RT naming rules for an SQL identifier: words of one
-- component are joined by '_', components by '__'. The session database
-- holds the tables of each program the shell loads; SQLite has no namespace
-- inside one database file, so each of Jizo's tables, and each index, which
-- shares the tables' namespace, is named Jizo__<name>.
--
-- A node is a location on a storage: a path, relative to the storage's root.
-- Paths are BLOBs holding the bytes the file system has, since an old
-- archive can hold names that are not UTF-8. A node is characterized by
-- metadata, one table per metadata type, named after the type. A result is
-- a set of nodes, made by an FI function, with a documentation string from
-- the administrator; the parameters of each kind of result have a table of
-- their own.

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

-- The metadata types this standard knows. Code reads this table and checks
-- it against its own list, so a database and the code using it agree.
CREATE TABLE Jizo__metadata_type(
  id INTEGER PRIMARY KEY
  ,name TEXT NOT NULL UNIQUE
  ,documentation TEXT NOT NULL
);

-- A storage, by name: its /dev/mapper name and its /mnt name. The uuid of its
-- file system is recorded when first seen, and checked at every later
-- sighting, so that another drive given the same name is not taken for it.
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

-- metadata type 'length': the length in bytes, when last walked
CREATE TABLE Jizo__length(
  node INTEGER PRIMARY KEY REFERENCES Jizo__node(id)
  ,value INTEGER NOT NULL
);
CREATE INDEX Jizo__length__value ON Jizo__length(value);

-- metadata type 'sha256': the digest of the content, 32 bytes, with the length
-- and modification time (nanoseconds) the file had when it was read. A digest
-- is used again only while the file still has both.
CREATE TABLE Jizo__sha256(
  node INTEGER PRIMARY KEY REFERENCES Jizo__node(id)
  ,value BLOB NOT NULL
  ,length INTEGER NOT NULL
  ,modified INTEGER NOT NULL
);
CREATE INDEX Jizo__sha256__value ON Jizo__sha256(value);

-- name: the administrator's name for the result, by which FI functions are
-- given it; kind: 'walk' or 'redundant'; state: 'running' or 'complete'. A result left
-- 'running' was interrupted, and resume() carries it on.
CREATE TABLE Jizo__result(
  id INTEGER PRIMARY KEY
  ,name TEXT NOT NULL UNIQUE
  ,kind TEXT NOT NULL
  ,documentation TEXT NOT NULL
  ,state TEXT NOT NULL
  ,made TEXT NOT NULL
  ,finished TEXT
);

-- a walk of a tree on a storage, keeping each regular file its
-- characterization keeps; characterization: 'length' or 'length-in', the
-- latter with the result whose lengths it keeps
CREATE TABLE Jizo__result__walk(
  result INTEGER PRIMARY KEY REFERENCES Jizo__result(id)
  ,storage INTEGER NOT NULL REFERENCES Jizo__storage(id)
  ,tree BLOB NOT NULL
  ,characterization TEXT NOT NULL
  ,characterization__result INTEGER REFERENCES Jizo__result(id)
);

-- the nodes of a source result that have the same sha256 as a node of an
-- accumulator result
CREATE TABLE Jizo__result__redundant(
  result INTEGER PRIMARY KEY REFERENCES Jizo__result(id)
  ,source INTEGER NOT NULL REFERENCES Jizo__result(id)
  ,accumulator INTEGER NOT NULL REFERENCES Jizo__result(id)
);

-- the set of nodes each result holds
CREATE TABLE Jizo__result__node(
  result INTEGER NOT NULL REFERENCES Jizo__result(id)
  ,node INTEGER NOT NULL REFERENCES Jizo__node(id)
  ,PRIMARY KEY(result ,node)
) WITHOUT ROWID;
CREATE INDEX Jizo__result__node__node ON Jizo__result__node(node);

-- the structured redundant file list: for each node of a redundant result, a
-- witness, one accumulator node holding the same content; the others are
-- found by matching sha256
CREATE TABLE Jizo__redundant(
  result INTEGER NOT NULL REFERENCES Jizo__result(id)
  ,node INTEGER NOT NULL REFERENCES Jizo__node(id)
  ,witness INTEGER NOT NULL REFERENCES Jizo__node(id)
  ,PRIMARY KEY(result ,node)
) WITHOUT ROWID;

-- the directories, relative to the storage's root, whose whole subtree a walk
-- has finished; an interrupted walk skips them when resumed
CREATE TABLE Jizo__walk__progress(
  result INTEGER NOT NULL REFERENCES Jizo__result(id)
  ,directory BLOB NOT NULL
  ,PRIMARY KEY(result ,directory)
) WITHOUT ROWID;

-- what a result's function could not do: a directory it could not list, a
-- file it could not read
CREATE TABLE Jizo__problem(
  id INTEGER PRIMARY KEY
  ,result INTEGER NOT NULL REFERENCES Jizo__result(id)
  ,storage INTEGER NOT NULL REFERENCES Jizo__storage(id)
  ,path BLOB NOT NULL
  ,text TEXT NOT NULL
  ,seen TEXT NOT NULL
  ,UNIQUE(result ,storage ,path ,text)
);
