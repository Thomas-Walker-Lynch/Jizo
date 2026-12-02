# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
List - the functions that make lists: finding, sorting and classifying what
the corpus and the retired archive hold, ['Archive' ,'List'].

Each is given variables by name, and paths, and appends to its output
variables, the last arguments; it returns nothing, and changes nothing on a
storage. A variable is declared, with Archive.Variable.declare, before an
operation is given it. An operation that is interrupted has appended nothing
anyone reads; Archive.Variable.resume(<name>) carries it on.
"""

import Shell
import Session
from Log import out__print as _out
import Variable as _Variable
import importlib as _importlib

_reported = Shell.reported__make(Session.LIST__ERROR)
_ls = _importlib.import_module("Operation·ls")
_same_length = _importlib.import_module("Operation·SameLength")
_special = _importlib.import_module("Operation·Special")
_git = _importlib.import_module("Operation·Git")
_held = _importlib.import_module("Operation·GitHeld")
_class = _importlib.import_module("Operation·Class")
_group = _importlib.import_module("Operation·Group")
_clecate = _importlib.import_module("Operation·Clecate")
_restore = _importlib.import_module("Operation·Restore")
_prefix = _importlib.import_module("Operation·Prefix")
_temporary = _importlib.import_module("Operation·Temporary")
_archive = _importlib.import_module("Operation·Archive")
_expansion = _importlib.import_module("Operation·Expansion")
_distribution = _importlib.import_module("Operation·Distribution")


@_reported
def ls(tree ,name ,exclude=None):
  """Append to the variable name a member for each regular file under tree, such as '/mnt/Jizo/Raisinette', with its metadata; leaving out the nodes of the variable exclude."""
  _ls.make(Session.db__required() ,tree ,name ,exclude ,out=_out)

@_reported
def ls_Jizo_special(root ,name):
  """Append to the variable name Jizo's own data on the storage at root, to give ls as exclude."""
  _special.make(Session.db__required() ,"ls_Jizo_special" ,root ,name ,out=_out)

@_reported
def ls_AccountTree_special(root ,name):
  """Append to the variable name what Account-Tree keeps in home/Account-Tree, other than the homes, on the storage at root, to give ls as exclude."""
  _special.make(Session.db__required() ,"ls_AccountTree_special" ,root ,name ,out=_out)

@_reported
def ls_Trash_special(root ,name):
  """Append to the variable name the trash directories, at the root and in each home, on the storage at root: on the corpus, files in them are no representatives."""
  _special.make(Session.db__required() ,"ls_Trash_special" ,root ,name ,out=_out)

@_reported
def make__list__same_length(field ,corpus ,retired ,name):
  """Append to the variable name, for each file of corpus with a retired file of the same field, 'length', a member: that file, then the retired files."""
  _same_length.make(Session.db__required() ,field ,corpus ,retired ,name ,out=_out)

@_reported
def ls_git_project(tree ,name ,exclude=None):
  """Append to the variable name a member for each git project under tree: a directory holding .git, or a bare repository."""
  _git.ls__make(Session.db__required() ,tree ,name ,exclude ,out=_out)

@_reported
def make__list__git_relation(corpus ,retired ,subsumed ,furthered ,related ,unrepresented):
  """Append each project of the list retired, by its commits, to subsumed (the corpus has all of it), furthered (it has all of a corpus project, and more), related (they have diverged), or unrepresented (it shares no history with the corpus's)."""
  _git.relation__make(Session.db__required() ,corpus ,retired ,subsumed ,furthered ,related ,unrepresented ,out=_out)

@_reported
def make__list__git_represented(projects ,exclude ,represented ,unrepresented):
  """Sort the members of projects, such as the subsumed list, by their holders: those with a corpus project that is still there and lies outside the nodes of exclude, such as the trash and the caches, to represented, with those representatives; the rest to unrepresented, with the projects that share no history with the corpus's."""
  _git.represented__make(Session.db__required() ,projects ,exclude ,represented ,unrepresented ,out=_out)

@_reported
def ls_git_difference(projects ,exclude ,held ,files):
  """For each project of projects, such as the furthered or the related list, whose every commit a corpus project of its member holds, a representative outside the nodes of exclude, such as the trash and the caches: append it to held with those corpus projects, and each file of its working tree that differs from its commit, untracked or ignored, to files, a file metadata list, for make__class__length."""
  _held.ls__make(Session.db__required() ,projects ,exclude ,held ,files ,out=_out)

@_reported
def make__class__length(corpus ,retired ,name ,empty=False ,exclude_corpus=None):
  """Append to the variable name a class for each length, but 0, both file metadata lists have files of: the corpus's files of it, then the retired archive's; empty=True makes a class of the empty files too; the nodes of exclude_corpus, a variable's name or a list of them, such as the corpus's trash and caches, and what lies under them, are left out of the corpus's files."""
  _class.length__make(Session.db__required() ,corpus ,retired ,name ,empty ,exclude_corpus ,out=_out)

@_reported
def make__class__sha256(classes ,name):
  """Split each class of classes by its files' SHA-256 digest: append to name a class for each digest of a corpus file that a retired file has too."""
  _class.sha256__make(Session.db__required() ,classes ,name ,out=_out)

@_reported
def make__class__exclude(classes ,exclude ,name):
  """Append to name each member of classes with the nodes of exclude, a variable's name or a list of them, such as git project lists, taken out, with what lies under them; a member left with an empty part is dropped."""
  _class.exclude__make(Session.db__required() ,classes ,exclude ,name ,out=_out)

@_reported
def ls_group(tree ,name ,exclude=None):
  """Append to name a class for each type of group found under tree, keyed by the type, holding its directories: git, git-bare, hg, makefile."""
  _group.ls__make(Session.db__required() ,tree ,name ,exclude ,out=_out)

@_reported
def make__list__group(groups ,type ,name):
  """Append to name each directory of the class of type, a group type or a list of them, in groups: a list, one directory to a member."""
  _group.list__make(Session.db__required() ,groups ,type ,name ,out=_out)

@_reported
def make__class__prefix(corpus ,retired ,name ,exclude=None ,exclude_corpus=None):
  """Append to name a class for each retired file whose content is the start of a longer corpus file of its name, an older version, such as a mailbox appended to since: the corpus files, then the retired file; leaving out of retired the nodes of exclude, and of corpus those of exclude_corpus, each a variable's name or a list of them."""
  _prefix.make(Session.db__required() ,corpus ,retired ,name ,exclude ,exclude_corpus ,out=_out)

@_reported
def ls_temporary(tree ,name ,exclude=None):
  """Append to name each temporary node under tree: .cache, __pycache__ and .thumbnails directories, Emacs's .#<name> locks, and <name>.o beside its source; leaving out the nodes of exclude, a variable's name or a list of them."""
  _temporary.ls__make(Session.db__required() ,tree ,name ,exclude ,out=_out)

@_reported
def ls_archive(files ,archives ,members ,exclude=None):
  """Look into each zip and tar file of the file metadata list files: append to archives the archive, then its file members; and to members, a file metadata list, each file member, as <archive>//<member>, with its digest. Leaves out the nodes of exclude, a variable's name or a list of them."""
  _archive.ls__make(Session.db__required() ,files ,archives ,members ,exclude ,out=_out)

@_reported
def make__class__archive_expansion(archives ,files ,archive ,expansion ,unclear):
  """For each archive of archives, find its expansion among files, on the retired archive. Complete, or changed since: append to archive the classes, expansion file then member, archive__thin takes to clecate the archive or keep the originals of what changed. Partial: append to expansion the classes, member then file, file__clecate takes to clecate the expansion. Anything else: append the archive and the expansion to unclear."""
  _expansion.make(Session.db__required() ,archives ,files ,archive ,expansion ,unclear ,out=_out)

@_reported
def ls_distribution(tree ,name ,exclude=None):
  """Append to name each distribution under tree, keyed by its kind: a release, a directory named <name>-<version> with a build file and a release's document; a release-archive, an archive so named; a clone, a git project of a public host's with nothing of its own. Not inside other projects."""
  _distribution.ls__make(Session.db__required() ,tree ,name ,exclude ,out=_out)

@_reported
def make__list__drop(list ,drop ,name):
  """Append to name each member of list but those whose first node is at or under a path of drop, a path or a list of them: confirming a list by leaving out what is not to be acted on."""
  _distribution.drop__make(Session.db__required() ,list ,drop ,name ,out=_out)
