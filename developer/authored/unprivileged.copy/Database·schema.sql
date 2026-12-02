-- Database·schema.sql - Jizo's tables in the session database, standard 12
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
-- each member of the list is itself a list, of nodes, in one or more parts:
-- an equivalence class has two, the corpus's nodes and the retired archive's. An operation is a
-- function the person calls: it is given variables by name, and paths, and
-- appends members to its output variables, one or more. A member belongs to
-- the operation that appended it, and is part of the variable's value once
-- that operation is complete, so no operation reads another's work half
-- done.

CREATE TABLE Jizo__standard(
  version TEXT NOT NULL
);

-- The corpus storage this session is on, by name, and whether it is a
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

-- The SHA-256 digest of a regular file's content, 32 bytes, with the length
-- and modification time (nanoseconds) the file had when it was read. A
-- digest is used again only while the file still has both.
CREATE TABLE Jizo__sha256(
  node INTEGER PRIMARY KEY REFERENCES Jizo__node(id)
  ,value BLOB NOT NULL
  ,length INTEGER NOT NULL
  ,modified INTEGER NOT NULL
);
CREATE INDEX Jizo__sha256__value ON Jizo__sha256(value);

-- The SHA-256 digest of the start of a file, length bytes long, as
-- make__class__prefix read it, with the file's modification time then
CREATE TABLE Jizo__sha256_prefix(
  node INTEGER NOT NULL REFERENCES Jizo__node(id)
  ,length INTEGER NOT NULL
  ,value BLOB NOT NULL
  ,modified INTEGER NOT NULL
  ,PRIMARY KEY(node ,length)
) WITHOUT ROWID;

-- A variable: its name, by which operations are given it, and its
-- documentation, given when it is declared.
CREATE TABLE Jizo__variable(
  id INTEGER PRIMARY KEY
  ,name TEXT NOT NULL UNIQUE
  ,documentation TEXT NOT NULL
  ,declared TEXT NOT NULL
);

-- The printers a variable is declared with, in order: the first is the one
-- Variable.print uses when no other is named.
CREATE TABLE Jizo__variable__printer(
  variable INTEGER NOT NULL REFERENCES Jizo__variable(id)
  ,position INTEGER NOT NULL
  ,printer TEXT NOT NULL
  ,PRIMARY KEY(variable ,position)
) WITHOUT ROWID;

-- An operation, each time it is called: the function, and its state,
-- 'running' or 'complete'. An operation left 'running' was interrupted;
-- resume carries it on.
CREATE TABLE Jizo__operation(
  id INTEGER PRIMARY KEY
  ,function TEXT NOT NULL
  ,state TEXT NOT NULL
  ,started TEXT NOT NULL
  ,finished TEXT
);

-- The variables an operation appends to, in the order of its arguments.
CREATE TABLE Jizo__operation__output(
  operation INTEGER NOT NULL REFERENCES Jizo__operation(id)
  ,position INTEGER NOT NULL
  ,variable INTEGER NOT NULL REFERENCES Jizo__variable(id)
  ,PRIMARY KEY(operation ,position)
) WITHOUT ROWID;
CREATE INDEX Jizo__operation__output__variable ON Jizo__operation__output(variable);

-- An operation's arguments, in order: each a variable's name or a path,
-- held as the bytes given, since a path can be bytes that are not UTF-8.
CREATE TABLE Jizo__operation__argument(
  operation INTEGER NOT NULL REFERENCES Jizo__operation(id)
  ,position INTEGER NOT NULL
  ,value BLOB NOT NULL
  ,PRIMARY KEY(operation ,position)
) WITHOUT ROWID;

-- The value of each variable: member is the member's place in the list,
-- position the node's place in the member, part the part of the member it
-- is in, from 0, and operation the operation that appended it.
CREATE TABLE Jizo__element(
  variable INTEGER NOT NULL REFERENCES Jizo__variable(id)
  ,member INTEGER NOT NULL
  ,position INTEGER NOT NULL
  ,part INTEGER NOT NULL DEFAULT 0
  ,node INTEGER NOT NULL REFERENCES Jizo__node(id)
  ,operation INTEGER NOT NULL REFERENCES Jizo__operation(id)
  ,PRIMARY KEY(variable ,member ,position)
) WITHOUT ROWID;
CREATE INDEX Jizo__element__operation ON Jizo__element(operation ,node);

-- The key of a member that is an equivalence class keyed by a value, not a
-- node, such as the type of the groups ls_group puts in it.
CREATE TABLE Jizo__member(
  variable INTEGER NOT NULL REFERENCES Jizo__variable(id)
  ,member INTEGER NOT NULL
  ,key TEXT NOT NULL
  ,operation INTEGER NOT NULL REFERENCES Jizo__operation(id)
  ,PRIMARY KEY(variable ,member)
) WITHOUT ROWID;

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

-- What a clecate took, kept so that it can be undone: a row for each node an
-- operation clecated. kind is 'file', 'directory', 'git', 'git-bare',
-- 'archive', 'temporary' or 'distribution'. mode and modified, in
-- nanoseconds, are the node's; length is the bytes its files held, for a file
-- as ls listed it; and sha256 a file's content's, as make__class__sha256 read
-- it. The member that recorded the clecate holds the node, then where its
-- content is kept on the corpus: the corpus files of a file's
-- class, or the corpus projects holding a git project's commits.
CREATE TABLE Jizo__clecate(
  operation INTEGER NOT NULL REFERENCES Jizo__operation(id)
  ,node INTEGER NOT NULL REFERENCES Jizo__node(id)
  ,kind TEXT NOT NULL
  ,mode INTEGER NOT NULL
  ,modified INTEGER NOT NULL
  ,length INTEGER
  ,sha256 BLOB
  ,PRIMARY KEY(operation ,node)
) WITHOUT ROWID;

-- What of a clecated git project its commits do not hold: each file of its
-- repository but the objects and the index, with its content, such as its
-- refs, HEAD, config and reflogs; and each empty directory of the project, a
-- row with content NULL. path is relative to the project's directory.
CREATE TABLE Jizo__clecate__git_file(
  operation INTEGER NOT NULL REFERENCES Jizo__operation(id)
  ,node INTEGER NOT NULL REFERENCES Jizo__node(id)
  ,path BLOB NOT NULL
  ,mode INTEGER NOT NULL
  ,modified INTEGER NOT NULL
  ,content BLOB
  ,PRIMARY KEY(operation ,node ,path)
) WITHOUT ROWID;

-- Each tracked file a clecated git project's working tree did not hold, its
-- path relative to the project's directory: a restore checks the project
-- out from its commit, then takes these away. The files of its working tree
-- that differed from its commit are clecate records of their own, of kind
-- file, by the same operation, each with its representatives.
CREATE TABLE Jizo__clecate__git_absent(
  operation INTEGER NOT NULL REFERENCES Jizo__operation(id)
  ,node INTEGER NOT NULL REFERENCES Jizo__node(id)
  ,path BLOB NOT NULL
  ,PRIMARY KEY(operation ,node ,path)
) WITHOUT ROWID;

-- The modification time each directory holding a clecated node had before
-- the operation first clecated in it, as a clecate changes it: a restore
-- sets it back, from the first operation's
CREATE TABLE Jizo__clecate__holder(
  operation INTEGER NOT NULL REFERENCES Jizo__operation(id)
  ,node INTEGER NOT NULL REFERENCES Jizo__node(id)
  ,modified INTEGER NOT NULL
  ,PRIMARY KEY(operation ,node)
) WITHOUT ROWID;

-- An archive archive__thin clecated, or wrote again without the members the
-- corpus holds: its format, and length__kept, the length of the archive
-- put in its place, NULL when it was clecated
CREATE TABLE Jizo__clecate__archive(
  operation INTEGER NOT NULL REFERENCES Jizo__operation(id)
  ,node INTEGER NOT NULL REFERENCES Jizo__node(id)
  ,format TEXT NOT NULL
  ,length__kept INTEGER
  ,PRIMARY KEY(operation ,node)
) WITHOUT ROWID;

-- Each member of such an archive, in its place in the archive: what
-- writing the archive again needs. is__kept, whether it is in the archive
-- put in place; representative, for a file left out, a corpus file of its
-- content. The zip__ columns are zip's, the tar__ columns tar's.
CREATE TABLE Jizo__clecate__archive_member(
  operation INTEGER NOT NULL REFERENCES Jizo__operation(id)
  ,node INTEGER NOT NULL REFERENCES Jizo__node(id)
  ,position INTEGER NOT NULL
  ,name BLOB NOT NULL
  ,type TEXT NOT NULL
  ,mode INTEGER NOT NULL
  ,modified INTEGER NOT NULL
  ,length INTEGER NOT NULL
  ,sha256 BLOB
  ,is__kept INTEGER NOT NULL
  ,linkname BLOB
  ,zip__date_time INTEGER
  ,zip__external_attr INTEGER
  ,zip__compression INTEGER
  ,tar__uid INTEGER
  ,tar__gid INTEGER
  ,tar__uname TEXT
  ,tar__gname TEXT
  ,tar__type BLOB
  ,representative INTEGER REFERENCES Jizo__node(id)
  ,PRIMARY KEY(operation ,node ,position)
) WITHOUT ROWID;

-- Each line of a procedure's step started: the retired archive, the suffix its
-- variables were named with, the step, such as 'look', 'clecate' or a
-- reduction's, and the line's text, which names it; where it stood in the step
-- when last run; the last operation's id when it started, and when it
-- finished, NULL until then. A step interrupted is carried on from the line it
-- stopped at, and a line started whose work was committed is found finished,
-- not run again. A line is named by its text, not its place, so a line put in
-- among those a session has run takes nothing of theirs
CREATE TABLE Jizo__procedure__line(
  retired TEXT NOT NULL
  ,suffix TEXT NOT NULL
  ,step TEXT NOT NULL
  ,text TEXT NOT NULL
  ,position INTEGER NOT NULL
  ,operation__before INTEGER NOT NULL
  ,started TEXT NOT NULL
  ,finished TEXT
  ,PRIMARY KEY(retired ,suffix ,step ,text)
) WITHOUT ROWID;

-- Each clecate undone: the restoring operation, and the clecating one and
-- the node, so a clecate is restored once
CREATE TABLE Jizo__clecate__restored(
  operation__clecate INTEGER NOT NULL REFERENCES Jizo__operation(id)
  ,node INTEGER NOT NULL REFERENCES Jizo__node(id)
  ,operation INTEGER NOT NULL REFERENCES Jizo__operation(id)
  ,PRIMARY KEY(operation__clecate ,node)
) WITHOUT ROWID;
