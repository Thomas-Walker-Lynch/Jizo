# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Operation - the functions that change the variables, ['Jizo' ,'Operation'].

Each is given variables by name, and paths, and appends to its output
variable, the last argument; it returns nothing. A variable is declared
before an operation is given it. An operation that is interrupted has
appended nothing anyone reads; Variable.resume(<name>) carries it on.
"""

import Shell
import Session
import Variable as _Variable
import importlib as _importlib

_reported = Shell.reported__make(Session.LIST__ERROR)
_ls = _importlib.import_module("Operation·ls")
_same_length = _importlib.import_module("Operation·SameLength")
_special = _importlib.import_module("Operation·Special")
_git = _importlib.import_module("Operation·Git")
_class = _importlib.import_module("Operation·Class")
_group = _importlib.import_module("Operation·Group")
_delete = _importlib.import_module("Operation·Delete")
_restore = _importlib.import_module("Operation·Restore")
_prefix = _importlib.import_module("Operation·Prefix")
_temporary = _importlib.import_module("Operation·Temporary")
_archive = _importlib.import_module("Operation·Archive")
_expansion = _importlib.import_module("Operation·Expansion")
_distribution = _importlib.import_module("Operation·Distribution")


@_reported
def declare(name ,printer ,documentation):
  """Declare the variable name, printed by printer, a printer's name or a list of them, saying what it holds and what it is for."""
  _Variable.declare(Session.db__required() ,name ,printer ,documentation)

@_reported
def ls(tree ,name ,exclude=None):
  """Append to the variable name a member for each regular file under tree, such as '/mnt/Jizo/Raisinette', with its metadata; leaving out the nodes of the variable exclude."""
  _ls.make(Session.db__required() ,tree ,name ,exclude)

@_reported
def ls_Jizo_special(root ,name):
  """Append to the variable name Jizo's own data on the storage at root, to give ls as exclude."""
  _special.make(Session.db__required() ,"ls_Jizo_special" ,root ,name)

@_reported
def ls_AccountTree_special(root ,name):
  """Append to the variable name what Account-Tree keeps in home/Account-Tree, other than the homes, on the storage at root, to give ls as exclude."""
  _special.make(Session.db__required() ,"ls_AccountTree_special" ,root ,name)

@_reported
def ls_Trash_special(root ,name):
  """Append to the variable name the trash directories, at the root and in each home, on the storage at root: on the accumulator, files in them are no witnesses."""
  _special.make(Session.db__required() ,"ls_Trash_special" ,root ,name)

@_reported
def make__list__same_length(field ,accumulator ,source ,name):
  """Append to the variable name, for each file of accumulator with a source file of the same field, 'length', a member: that file, then the source files."""
  _same_length.make(Session.db__required() ,field ,accumulator ,source ,name)

@_reported
def ls_git_project(tree ,name ,exclude=None):
  """Append to the variable name a member for each git project under tree: a directory holding .git, or a bare repository."""
  _git.ls__make(Session.db__required() ,tree ,name ,exclude)

@_reported
def make__list__git_relation(accumulator ,source ,subsumed ,subsuming ,related ,new):
  """Append each project of source, by its commits, to subsumed (the accumulator has all of it), subsuming (it has all of an accumulator project, and more), related (they have diverged), or new."""
  _git.relation__make(Session.db__required() ,accumulator ,source ,subsumed ,subsuming ,related ,new)

@_reported
def git_project__delete(projects ,deleted ,preview=False):
  """Delete the project each member of projects begins with, such as the subsumed list make__list__git_relation made, recording each in deleted; preview=True says what would be deleted."""
  _git.delete__make(Session.db__required() ,projects ,deleted ,preview)

@_reported
def make__class__length(accumulator ,source ,name ,empty=False):
  """Append to the variable name a class for each length, but 0, both file metadata lists have files of: the accumulator's files of it, then the source's; empty=True makes a class of the empty files too."""
  _class.length__make(Session.db__required() ,accumulator ,source ,name ,empty)

@_reported
def make__class__sha256(classes ,name):
  """Split each class of classes by its files' SHA-256 digest: append to name a class for each digest of an accumulator file that a source file has too."""
  _class.sha256__make(Session.db__required() ,classes ,name)

@_reported
def make__class__exclude(classes ,exclude ,name):
  """Append to name each member of classes with the nodes of exclude, a variable's name or a list of them, such as git project lists, taken out, with what lies under them; a member left with an empty part is dropped."""
  _class.exclude__make(Session.db__required() ,classes ,exclude ,name)

@_reported
def ls_group(tree ,name ,exclude=None):
  """Append to name a class for each type of group found under tree, keyed by the type, holding its directories: git, git-bare, hg, makefile."""
  _group.ls__make(Session.db__required() ,tree ,name ,exclude)

@_reported
def make__list__group(groups ,type ,name):
  """Append to name each directory of the class of type, a group type or a list of them, in groups: a list, one directory to a member."""
  _group.list__make(Session.db__required() ,groups ,type ,name)

@_reported
def file__delete(classes ,deleted ,preview=False):
  """Delete each source file of each class of classes, as make__class__sha256 makes them, recording each in deleted with the accumulator file holding its content; preview=True says what would be deleted."""
  _delete.file__make(Session.db__required() ,classes ,deleted ,preview)

@_reported
def directory__delete_empty(deleted ,name ,preview=False):
  """Remove each directory the deletions recorded in deleted, a variable's name or a list of them, left empty, working upward to the storage's root, recording each in name; preview=True says what would be removed."""
  _delete.directory__make(Session.db__required() ,deleted ,name ,preview)

@_reported
def deletion__restore(deleted ,restored ,under=None ,preview=False):
  """Undo the deletions recorded in deleted, a variable's name or a list of them, from the records and the accumulator, recording each node restored in restored; under='<path>' undoes only those at or under the path; preview=True says what would be restored."""
  _restore.make(Session.db__required() ,deleted ,restored ,under ,preview)

@_reported
def make__class__prefix(accumulator ,source ,name ,exclude=None ,exclude_accumulator=None):
  """Append to name a class for each source file whose content is the start of a longer accumulator file of its name, an older version, such as a mailbox appended to since: the accumulator files, then the source file; leaving out of source the nodes of exclude, and of accumulator those of exclude_accumulator, each a variable's name or a list of them."""
  _prefix.make(Session.db__required() ,accumulator ,source ,name ,exclude ,exclude_accumulator)

@_reported
def ls_temporary(tree ,name ,exclude=None):
  """Append to name each temporary node under tree: .cache, __pycache__ and .thumbnails directories, Emacs's .#<name> locks, and <name>.o beside its source; leaving out the nodes of exclude, a variable's name or a list of them."""
  _temporary.ls__make(Session.db__required() ,tree ,name ,exclude)

@_reported
def temporary__delete(temporary ,deleted ,preview=False):
  """Delete each node of temporary, for good: nothing of it is kept, so deletion__restore passes it over; recorded in deleted. preview=True says what would be deleted."""
  _temporary.delete__make(Session.db__required() ,temporary ,deleted ,preview)

@_reported
def ls_archive(files ,archives ,members ,exclude=None):
  """Look into each zip and tar file of the file metadata list files: append to archives the archive, then its file members; and to members, a file metadata list, each file member, as <archive>//<member>, with its digest. Leaves out the nodes of exclude, a variable's name or a list of them."""
  _archive.ls__make(Session.db__required() ,files ,archives ,members ,exclude)

@_reported
def archive__thin(archives ,classes ,deleted ,scratch=None ,preview=False):
  """For each archive of archives, by the digest classes of its members, classes: delete it when the accumulator holds all its files; write it again without those it holds when it holds some, in scratch, by default Jizo's data on the accumulator; recorded in deleted. preview=True says what would be done."""
  _archive.thin__make(Session.db__required() ,archives ,classes ,deleted ,scratch ,preview)

@_reported
def make__class__archive_expansion(archives ,files ,archive ,expansion ,unclear):
  """For each archive of archives, find its expansion among files, on the source. Complete, or changed since: append to archive the classes, expansion file then member, archive__thin takes to delete the archive or keep the originals of what changed. Partial: append to expansion the classes, member then file, file__delete takes to delete the expansion. Anything else: append the archive and the expansion to unclear."""
  _expansion.make(Session.db__required() ,archives ,files ,archive ,expansion ,unclear)

@_reported
def ls_distribution(tree ,name ,exclude=None):
  """Append to name each distribution under tree, keyed by its kind: a release, a directory named <name>-<version> with a build file and a release's document; a release-archive, an archive so named; a clone, a git project of a public host's with nothing of its own. Not inside other projects."""
  _distribution.ls__make(Session.db__required() ,tree ,name ,exclude)

@_reported
def make__list__drop(list ,drop ,name):
  """Append to name each member of list but those whose first node is at or under a path of drop, a path or a list of them: confirming a list by leaving out what is not to be acted on."""
  _distribution.drop__make(Session.db__required() ,list ,drop ,name)

@_reported
def distribution__delete(distributions ,deleted ,preview=False):
  """Delete each distribution of distributions, for good, its publisher keeping it; recorded in deleted, a clone's origin among what is kept. preview=True says what would be deleted."""
  _distribution.delete__make(Session.db__required() ,distributions ,deleted ,preview)
