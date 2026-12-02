# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Procedure - the procedure for clearing a retired storage of what the
corpus holds, as lines of the shell, so a test and a real drive run the
same lines.

retired__reduce, in Archive.Procedure, runs the steps; the lines are here.
The procedure is in two steps, each a list of shell lines:

  LIST__LINE_LOOK    with the retired archive mounted read-only: find the groups, sort
                     the git projects, list the files, make the classes, look
                     into the archives, find the older versions, the
                     distributions and the temporary nodes; print what is
                     for the administrator; and preview every clecate
  LIST__LINE_CLECATE  with the retired archive mounted read-write: clecate, in order,
                     what the previews said, then the directories that
                     leaves empty

Every variable the lines declare is named list_<...>; text__of gives each
the suffix given, such as _Raisinette, so the session on the corpus can
hold the variables of more than one retired archive. In the lines, {corpus} and
{retired} stand for the two storages' names, {suffix} for the suffix, and
{scratchpad} for the directory an archive is written again in, None for
archive__thin's default. A line can call a reduction of Archive.Reduce,
which runs steps of its own, recorded as its name, a colon, and look or
clecate.
The distributions the administrator does not confirm are given to the
clecate step as drop__distribution, a list of paths.
"""

import os ,re

import Operation
import Place
from Database import now
from Log import silent

PATTERN__VARIABLE = re.compile(r'"(list_[A-Za-z0-9_-]+)"')

LIST__LINE_LOOK = """\
declare("list_group_corpus" ,"equivalence_class" ,"the groups on the corpus, by type")
ls_group("/mnt/Jizo/{corpus}" ,"list_group_corpus")
declare("list_group_retired" ,"equivalence_class" ,"the groups on the retired archive, by type")
ls_group("/mnt/Jizo/{retired}" ,"list_group_retired")
declare("list_git-project_corpus" ,"path" ,"the git projects on the corpus")
make__list__group("list_group_corpus" ,["git" ,"git-bare"] ,"list_git-project_corpus")
declare("list_git-project_retired" ,"path" ,"the git projects on the retired archive")
make__list__group("list_group_retired" ,["git" ,"git-bare"] ,"list_git-project_retired")
declare("list_git-project_subsumed" ,"path" ,"retired projects the corpus has all of")
declare("list_git-project_furthered" ,"path" ,"retired projects that hold all of a corpus project, and more: further work was done on them")
declare("list_git-project_related" ,"path" ,"retired projects that have diverged from the corpus's")
declare("list_git-project_unrepresented" ,"path" ,"projects found on a retired archive that are not in the corpus, or are held there only as ephemeral: in its trash or a cache, or by a project gone")
make__list__git_relation("list_git-project_corpus" ,"list_git-project_retired" ,"list_git-project_subsumed" ,"list_git-project_furthered" ,"list_git-project_related" ,"list_git-project_unrepresented")
declare("list_hg_retired" ,"path" ,"the hg repositories on the retired archive")
make__list__group("list_group_retired" ,"hg" ,"list_hg_retired")
declare("list_makefile_retired" ,"path" ,"the makefile groups on the retired archive")
make__list__group("list_group_retired" ,"makefile" ,"list_makefile_retired")
Archive.Variable.print("list_git-project_furthered")
Archive.Variable.print("list_git-project_related")
Archive.Variable.print("list_git-project_unrepresented")
Archive.Variable.print("list_hg_retired")
Archive.Variable.print("list_makefile_retired")
declare("list_special_corpus" ,"path" ,"Jizo's data and Account-Tree's files on the corpus")
ls_Jizo_special("/mnt/Jizo/{corpus}" ,"list_special_corpus")
ls_AccountTree_special("/mnt/Jizo/{corpus}" ,"list_special_corpus")
declare("list_ephemeral_corpus" ,"path" ,"the trash directories and the caches on the corpus: a file in one is no representative")
ls_Trash_special("/mnt/Jizo/{corpus}" ,"list_ephemeral_corpus")
declare("list_special_retired" ,"path" ,"Jizo's data and every group on the retired archive")
ls_Jizo_special("/mnt/Jizo/{retired}" ,"list_special_retired")
make__list__group("list_group_retired" ,["git" ,"git-bare" ,"hg" ,"makefile"] ,"list_special_retired")
declare("list_file-metadata_corpus" ,"ls_l" ,"every file on the corpus, but its special files")
ls("/mnt/Jizo/{corpus}" ,"list_file-metadata_corpus" ,exclude="list_special_corpus")
ls_temporary("/mnt/Jizo/{corpus}" ,"list_ephemeral_corpus" ,exclude="list_special_corpus")
declare("list_temporary_corpus" ,"path" ,"the caches, lock files and object files on the corpus: their files come and go, and none is a representative")
ls_temporary("/mnt/Jizo/{corpus}" ,"list_temporary_corpus" ,exclude="list_special_corpus")
declare("list_file-metadata_retired" ,"ls_l" ,"every file on the retired archive outside the groups, but its special files")
ls("/mnt/Jizo/{retired}" ,"list_file-metadata_retired" ,exclude="list_special_retired")
declare("list_class_length" ,"equivalence_class" ,"corpus and retired files of each length they share, empty files among them")
make__class__length("list_file-metadata_corpus" ,"list_file-metadata_retired" ,"list_class_length" ,empty=True ,exclude_corpus="list_temporary_corpus")
declare("list_class_sha256" ,"equivalence_class" ,"corpus and retired files of each content they share")
make__class__sha256("list_class_length" ,"list_class_sha256")
declare("list_class_sha256_represented" ,"equivalence_class" ,"the digest classes, the corpus's trash taken out")
make__class__exclude("list_class_sha256" ,"list_ephemeral_corpus" ,"list_class_sha256_represented")
declare("list_class_prefix" ,"equivalence_class" ,"retired files whose content starts a longer corpus file of their name")
make__class__prefix("list_file-metadata_corpus" ,"list_file-metadata_retired" ,"list_class_prefix" ,exclude="list_class_sha256_represented" ,exclude_corpus="list_ephemeral_corpus")
declare("list_archive_retired" ,"path" ,"the zip and tar files on the retired archive, but those clecated whole: each, then its file members")
declare("list_file-metadata_member" ,"ls_l" ,"the file members of the retired archive's archives, as <archive>//<member>")
ls_archive("list_file-metadata_retired" ,"list_archive_retired" ,"list_file-metadata_member" ,exclude="list_class_sha256_represented")
declare("list_class_archive_expansion" ,"equivalence_class" ,"each archive member its expansion on the retired archive holds as it is: the expansion's file, then the member")
declare("list_class_expansion_partial" ,"equivalence_class" ,"each file of an archive's expansion in part: the archive's member, then the file")
declare("list_archive_expansion_unclear" ,"path" ,"archives with an expansion on the retired archive neither whole nor in part: the archive, then the expansion; for the administrator")
make__class__archive_expansion("list_archive_retired" ,"list_file-metadata_retired" ,"list_class_archive_expansion" ,"list_class_expansion_partial" ,"list_archive_expansion_unclear")
Archive.Variable.print("list_archive_expansion_unclear")
declare("list_archive_expansion_clecated" ,"path" ,"the archives clecated, or kept holding what was changed alone, as their expansion holds them")
archive__thin("list_archive_retired" ,"list_class_archive_expansion" ,"list_archive_expansion_clecated" ,scratchpad={scratchpad} ,preview=True)
declare("list_expansion_clecated" ,"path" ,"the files of expansions in part clecated, each with the archive's member")
file__clecate("list_class_expansion_partial" ,"list_expansion_clecated" ,preview=True)
declare("list_class_length_member" ,"equivalence_class" ,"corpus files and archive members of each length they share")
make__class__length("list_file-metadata_corpus" ,"list_file-metadata_member" ,"list_class_length_member" ,empty=True ,exclude_corpus="list_temporary_corpus")
declare("list_class_sha256_member" ,"equivalence_class" ,"corpus files and archive members of each content they share")
make__class__sha256("list_class_length_member" ,"list_class_sha256_member")
declare("list_class_sha256_member_represented" ,"equivalence_class" ,"the same, the corpus's trash taken out")
make__class__exclude("list_class_sha256_member" ,"list_ephemeral_corpus" ,"list_class_sha256_member_represented")
declare("list_temporary_retired" ,"path" ,"the caches, lock files and object files on the retired archive, outside the groups")
ls_temporary("/mnt/Jizo/{retired}" ,"list_temporary_retired" ,exclude="list_special_retired")
clecate_represented_project("{corpus}" ,"{retired}" ,suffix={suffix} ,preview=True)
clecate_held_project("{corpus}" ,"{retired}" ,suffix={suffix} ,preview=True)
declare("list_file_clecated" ,"path" ,"the retired files clecated, each with the corpus files holding its content")
file__clecate("list_class_sha256_represented" ,"list_file_clecated" ,preview=True)
declare("list_prefix_clecated" ,"path" ,"the retired files clecated, older versions of corpus files")
file__clecate("list_class_prefix" ,"list_prefix_clecated" ,preview=True)
declare("list_archive_clecated" ,"path" ,"the archives clecated, or written again without what the corpus holds")
archive__thin("list_archive_retired" ,"list_class_sha256_member_represented" ,"list_archive_clecated" ,scratchpad={scratchpad} ,preview=True)
declare("list_distribution_retired" ,"path" ,"the releases, release archives and public clones on the retired archive, for the administrator to confirm")
ls_distribution("/mnt/Jizo/{retired}" ,"list_distribution_retired")
Archive.Variable.print("list_distribution_retired")
declare("list_distribution_clecated" ,"path" ,"the distributions clecated, for good, as their publishers keep them")
distribution__clecate("list_distribution_retired" ,"list_distribution_clecated" ,preview=True)
declare("list_temporary_clecated" ,"path" ,"the temporary nodes clecated, for good")
temporary__clecate("list_temporary_retired" ,"list_temporary_clecated" ,preview=True)
""".splitlines()

# --------------------------------------------------------------------------------
# the reductions, each of one kind, in Archive.Reduce: a reduction's own look
# and clecate steps. The procedure's steps call each, and it can be called alone
# once the variables it reads are made.

LIST__LINE_CLECATE_REPRESENTED_PROJECT_LOOK = """\
declare("list_git-project_represented" ,"path" ,"the subsumed retired projects a corpus project outside the trash and the caches holds, each with those representatives")
make__list__git_represented("list_git-project_subsumed" ,"list_ephemeral_corpus" ,"list_git-project_represented" ,"list_git-project_unrepresented")
Archive.Variable.print("list_git-project_unrepresented")
declare("list_git-project_clecated" ,"path" ,"the retired projects clecated, each with the corpus projects that held it")
git_project__clecate("list_git-project_represented" ,"list_git-project_clecated" ,preview=True)
""".splitlines()

LIST__LINE_CLECATE_REPRESENTED_PROJECT_CLECATE = """\
git_project__clecate("list_git-project_represented" ,"list_git-project_clecated")
""".splitlines()

LIST__LINE_CLECATE_HELD_PROJECT_LOOK = """\
declare("list_git-project_held" ,"path" ,"furthered and related retired projects whose every commit a corpus project holds, their working tree differing: each with those corpus projects")
declare("list_file-metadata_held" ,"path" ,"the files of the held projects' working trees that differ from their commits, untracked or ignored")
ls_git_difference("list_git-project_furthered" ,"list_ephemeral_corpus" ,"list_git-project_held" ,"list_file-metadata_held")
ls_git_difference("list_git-project_related" ,"list_ephemeral_corpus" ,"list_git-project_held" ,"list_file-metadata_held")
declare("list_class_length_held" ,"equivalence_class" ,"corpus files and the held projects' differing files of each length they share")
make__class__length("list_file-metadata_corpus" ,"list_file-metadata_held" ,"list_class_length_held" ,empty=True)
declare("list_class_sha256_held" ,"equivalence_class" ,"corpus files and the held projects' differing files of each content they share")
make__class__sha256("list_class_length_held" ,"list_class_sha256_held")
declare("list_class_sha256_held_represented" ,"equivalence_class" ,"the same, the corpus's trash and caches taken out")
make__class__exclude("list_class_sha256_held" ,"list_ephemeral_corpus" ,"list_class_sha256_held_represented")
declare("list_git-project_held_clecated" ,"path" ,"the held projects clecated, each with the corpus projects holding its commits, then each differing file with its representatives")
git_project__clecate_held("list_git-project_held" ,"list_class_sha256_held_represented" ,"list_git-project_held_clecated" ,preview=True)
""".splitlines()

LIST__LINE_CLECATE_HELD_PROJECT_CLECATE = """\
git_project__clecate_held("list_git-project_held" ,"list_class_sha256_held_represented" ,"list_git-project_held_clecated")
""".splitlines()

# name: (the variables it reads, its look lines, its clecate lines)
REDUCTION = {
  "clecate_represented_project": (["list_git-project_subsumed" ,"list_git-project_unrepresented" ,"list_ephemeral_corpus"]
                              ,LIST__LINE_CLECATE_REPRESENTED_PROJECT_LOOK ,LIST__LINE_CLECATE_REPRESENTED_PROJECT_CLECATE)
  ,"clecate_held_project": (["list_git-project_furthered" ,"list_git-project_related" ,"list_ephemeral_corpus" ,"list_file-metadata_corpus"]
                            ,LIST__LINE_CLECATE_HELD_PROJECT_LOOK ,LIST__LINE_CLECATE_HELD_PROJECT_CLECATE)
}

LIST__LINE_CLECATE = """\
archive__thin("list_archive_retired" ,"list_class_archive_expansion" ,"list_archive_expansion_clecated" ,scratchpad={scratchpad})
file__clecate("list_class_expansion_partial" ,"list_expansion_clecated")
clecate_represented_project("{corpus}" ,"{retired}" ,suffix={suffix})
clecate_held_project("{corpus}" ,"{retired}" ,suffix={suffix})
file__clecate("list_class_sha256_represented" ,"list_file_clecated")
declare("list_class_ephemeral" ,"equivalence_class" ,"retired files left whose content the corpus has in its trash alone: for the administrator")
make__class__exclude("list_class_sha256" ,"list_file_clecated" ,"list_class_ephemeral")
Archive.Variable.print("list_class_ephemeral")
file__clecate("list_class_prefix" ,"list_prefix_clecated")
archive__thin("list_archive_retired" ,"list_class_sha256_member_represented" ,"list_archive_clecated" ,scratchpad={scratchpad})
declare("list_distribution_confirmed" ,"path" ,"the distributions the administrator confirmed")
make__list__drop("list_distribution_retired" ,drop__distribution ,"list_distribution_confirmed")
distribution__clecate("list_distribution_confirmed" ,"list_distribution_clecated")
temporary__clecate("list_temporary_retired" ,"list_temporary_clecated")
declare("list_directory_clecated" ,"path" ,"the retired directories the clecates left empty, removed")
directory__clecate_empty(["list_archive_expansion_clecated" ,"list_expansion_clecated" ,"list_git-project_clecated" ,"list_git-project_held_clecated" ,"list_file_clecated" ,"list_prefix_clecated" ,"list_archive_clecated" ,"list_distribution_clecated" ,"list_temporary_clecated"] ,"list_directory_clecated" ,preview=True)
directory__clecate_empty(["list_archive_expansion_clecated" ,"list_expansion_clecated" ,"list_git-project_clecated" ,"list_git-project_held_clecated" ,"list_file_clecated" ,"list_prefix_clecated" ,"list_archive_clecated" ,"list_distribution_clecated" ,"list_temporary_clecated"] ,"list_directory_clecated")
""".splitlines()


def list__done(db ,retired ,suffix ,step):
  "the texts of the lines of the step finished, as a set"
  return {r[0] for r in db.rows("SELECT text FROM Jizo__procedure__line WHERE retired = ? AND suffix = ? AND step = ?"
                                " AND finished IS NOT NULL" ,(retired ,suffix ,step))}

def line__start(db ,retired ,suffix ,step ,position ,text):
  "record the line text of the step started, with the last operation's id, and where it stands in the step now"
  db.begin()
  db.execute("INSERT OR REPLACE INTO Jizo__procedure__line(retired ,suffix ,step ,text ,position ,operation__before ,started"
             " ,finished) VALUES(? ,? ,? ,? ,? ,(SELECT coalesce(max(id) ,0) FROM Jizo__operation) ,? ,NULL)"
             ,(retired ,suffix ,step ,text ,position ,now()))
  db.commit()

def line__done(db ,retired ,suffix ,step ,position ,text):
  "record the line text of the step finished"
  db.begin()
  db.execute("INSERT INTO Jizo__procedure__line(retired ,suffix ,step ,text ,position ,operation__before ,started ,finished)"
             " VALUES(? ,? ,? ,? ,? ,(SELECT coalesce(max(id) ,0) FROM Jizo__operation) ,? ,?)"
             " ON CONFLICT(retired ,suffix ,step ,text) DO UPDATE SET finished = excluded.finished ,position = excluded.position"
             ,(retired ,suffix ,step ,text ,position ,now() ,now()))
  db.commit()

PATTERN__CALL = re.compile(r"([A-Za-z_][\w.]*)\(")
PATTERN__DECLARE = re.compile(r'declare\("([^"]+)"')

def is__argument_of(db ,id ,line):
  """
  Whether every argument the operation id recorded is in the line: as a
  quoted string, or, for a word an operation records to mark a keyword
  argument, such as 'empty' for empty=True or 'corpus' before the names of
  exclude_corpus, as the end of a keyword's name.
  """
  for r in db.rows("SELECT value FROM Jizo__operation__argument WHERE operation = ?" ,(id,)):
    value = bytes(r["value"]).decode("utf-8" ,"surrogateescape")
    if f'"{value}"' in line or repr(value) in line: continue
    if re.fullmatch(r"\w+" ,value) and re.search(rf"\b\w*{re.escape(value)}=" ,line): continue
    return False
  return True

PATTERN__LIST = re.compile(r'"(list_[^"]+)"')

def is__operation_of(db ,id ,line):
  """
  Whether the operation id is the line's: each argument it recorded is in
  the line, as is__argument_of says, and each variable the line names is
  among those arguments, since an operation records every variable it is
  given. The second keeps a line given more than an earlier one from being
  taken for it: pass 46's make__class__length line, given exclude_corpus,
  holds every argument of pass 45's, which was not.
  """
  if not is__argument_of(db ,id ,line): return False
  set__value = {bytes(r["value"]).decode("utf-8" ,"surrogateescape")
                for r in db.rows("SELECT value FROM Jizo__operation__argument WHERE operation = ?" ,(id,))}
  return all(name in set__value for name in PATTERN__LIST.findall(line))

def is__committed(db ,retired ,suffix ,step ,line):
  """
  True when the line was started before, and its work was committed before
  it could be recorded finished: a declare whose variable is declared, or an
  operation of the line's function, with the line's arguments, started
  after the line was, complete.
  """
  row = db.row("SELECT operation__before FROM Jizo__procedure__line WHERE retired = ? AND suffix = ? AND step = ?"
               " AND text = ?" ,(retired ,suffix ,step ,line))
  if row is None: return False
  match = PATTERN__DECLARE.match(line)
  if match:
    return db.value("SELECT 1 FROM Jizo__variable WHERE name = ?" ,(match.group(1),)) is not None
  match = PATTERN__CALL.match(line)
  if match is None: return False
  return any(is__operation_of(db ,r["id"] ,line) for r in db.rows(
    "SELECT id FROM Jizo__operation WHERE id > ? AND function = ? AND state = 'complete'" ,(row[0] ,match.group(1))))

def work__found(db ,line):
  """
  For a line with no record under its text: ('declared' ,None) when it is a
  declare whose variable is declared; ('complete' ,id) when an operation of
  the line's function, with each of its arguments in the line's text and
  each variable the line names among its arguments, is complete; ('running' ,id) when one is left running; None otherwise. A
  line's text can change after it has run, as when a pass rewords a list's
  documentation, and the session's record keeps the text it ran under: the
  line's work is then found in the session, so it is neither run again,
  appending what it appended before, nor stopped by a declare refused.
  """
  match = PATTERN__DECLARE.match(line)
  if match:
    return ("declared" ,None) if db.value("SELECT 1 FROM Jizo__variable WHERE name = ?" ,(match.group(1),)) is not None else None
  match = PATTERN__CALL.match(line)
  if match is None: return None
  found = None
  for r in db.rows("SELECT id ,state FROM Jizo__operation WHERE function = ? ORDER BY id DESC" ,(match.group(1),)):
    if not is__operation_of(db ,r["id"] ,line): continue
    if r["state"] == "complete": return ("complete" ,r["id"])
    if found is None: found = ("running" ,r["id"])
  return found

def step__state(db ,retired ,suffix ,step ,list__line):
  "'none', 'part' or 'done': how much of the step, its lines list__line, is finished"
  count = len(list__done(db ,retired ,suffix ,step) & set(list__line))
  return "none" if count == 0 else "done" if count >= len(list__line) else "part"

def operation__before(db ,retired ,suffix ,step ,text):
  "the last operation's id when the line text was started, None when it has not been"
  return db.value("SELECT operation__before FROM Jizo__procedure__line WHERE retired = ? AND suffix = ? AND step = ?"
                  " AND text = ?" ,(retired ,suffix ,step ,text))

def list__running__since(db ,id__before):
  "(id ,function) of each operation left running that was started after the operation id__before, in order"
  return sorted({(id ,function) for id ,function ,_ in Operation.list__running(db) if id > id__before})

def is__reduction_line(line):
  "whether the line calls a reduction, which keeps its own steps"
  match = PATTERN__CALL.match(line)
  return match is not None and match.group(1) in REDUCTION

def step__run(db ,retired ,suffix ,step ,list__line ,namespace ,out=silent):
  """
  Run the lines of the step, as if typed at the prompt, each written through
  out first, passing over those finished before. A line's progress is kept by
  its text, not by its place, so a line put in among those a session has run
  takes nothing of theirs; a line whose text changed after it ran, having no
  record under its new text, is found done by its work, as work__found says,
  and recorded. The functions of namespace raise their errors, so
  the step stops at the first. Each line is recorded started, with the last
  operation's id, before it runs, so an operation started after that is the
  line's. One left running is carried on, and the line is then finished; an
  operation left running by anything else is no business of the step's. A
  line started whose work was committed, the interrupt landing before the
  line was recorded finished, is found finished and not run again. A line
  that calls a reduction is run again instead: the reduction carries its own
  steps on. A line is recorded finished once it has run and no operation of
  its is left running. Returns True when every line is finished; when it
  stops, says where, and how to carry it on.
  """
  set__done = list__done(db ,retired ,suffix ,step) & set(list__line)
  if set__done:
    out(f"procedure: {len(set__done)} of the {len(list__line)} lines of the {step} step finished before; passed over")

  def stop(position ,why):
    out(f"procedure: the {step} step stopped at its line {position + 1}: {why}")
    out("procedure: call it again as before to carry it on, from where it stopped")
    return False

  for position ,line in enumerate(list__line):
    if line in set__done: continue
    is__reduction = is__reduction_line(line)
    id__before = operation__before(db ,retired ,suffix ,step ,line)
    if id__before is not None and not is__reduction:
      list__running = list__running__since(db ,id__before)
      if list__running:
        for id ,function in list__running:
          out(f"procedure: carrying on {Operation.describe(db ,id)}")
          try:
            Operation.module__of(function).run(db ,id ,out=out)
          except KeyboardInterrupt:
            return stop(position ,"interrupted")
          except Exception as error:
            return stop(position ,f"error: {error}")
        if list__running__since(db ,id__before): return stop(position ,"interrupted")
        line__done(db ,retired ,suffix ,step ,position ,line)
        continue
      if is__committed(db ,retired ,suffix ,step ,line):
        out(f"procedure: line {position + 1} was done before it could be recorded; recorded now")
        line__done(db ,retired ,suffix ,step ,position ,line)
        continue
    if id__before is None and not is__reduction:
      found = work__found(db ,line)
      if found is not None and found[0] == "running":
        out(f"procedure: line {position + 1}, of no record under its text, has its operation left running; carrying on"
            f" {Operation.describe(db ,found[1])}")
        line__start(db ,retired ,suffix ,step ,position ,line)
        try:
          Operation.module__of(db.value("SELECT function FROM Jizo__operation WHERE id = ?" ,(found[1],))).run(db ,found[1] ,out=out)
        except KeyboardInterrupt:
          return stop(position ,"interrupted")
        except Exception as error:
          return stop(position ,f"error: {error}")
        if db.value("SELECT state FROM Jizo__operation WHERE id = ?" ,(found[1],)) != "complete":
          return stop(position ,"interrupted")
        line__done(db ,retired ,suffix ,step ,position ,line)
        continue
      if found is not None:
        out(f"procedure: line {position + 1} was done before under other text: "
            + ("its variable is declared" if found[0] == "declared" else f"{Operation.describe(db ,found[1])} is complete")
            + "; recorded now")
        line__done(db ,retired ,suffix ,step ,position ,line)
        continue
    out(f"procedure> {line}")
    try:
      line__start(db ,retired ,suffix ,step ,position ,line)
      id__before = operation__before(db ,retired ,suffix ,step ,line)
      exec(line ,namespace)
    except KeyboardInterrupt:
      return stop(position ,"interrupted")
    except Exception as error:
      return stop(position ,f"error: {error}")
    if list__running__since(db ,id__before): return stop(position ,"interrupted")
    line__done(db ,retired ,suffix ,step ,position ,line)
  return True

def is__read_only(retired):
  "whether the storage named retired is mounted read-only"
  return bool(os.statvfs(Place.dirpa__storage(retired)).f_flag & os.ST_RDONLY)

def text__of(list__line ,corpus ,retired ,suffix="" ,scratchpad=None):
  """The lines, for the storages named corpus and retired, each variable's name given suffix, and the scratchpad given."""
  found = []
  for line in list__line:
    line = (line.replace("{corpus}" ,corpus).replace("{retired}" ,retired)
            .replace("{scratchpad}" ,repr(scratchpad)).replace("{suffix}" ,repr(suffix)))
    if suffix: line = PATTERN__VARIABLE.sub(lambda m: f'"{m.group(1)}{suffix}"' ,line)
    found.append(line)
  return found
