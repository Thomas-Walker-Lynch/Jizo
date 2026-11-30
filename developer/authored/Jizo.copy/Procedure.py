# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Procedure - the procedure for clearing a source storage of what the
accumulator holds, as lines of the shell, so a test and a real drive run the
same lines.

The procedure is in two steps, each a list of shell lines:

  LIST__LINE_LOOK    with the source mounted read-only: find the groups, sort
                     the git projects, list the files, make the classes, look
                     into the archives, find the older versions, the
                     distributions and the temporary nodes; print what is
                     for the administrator; and preview every deletion
  LIST__LINE_DELETE  with the source mounted read-write: delete, in order,
                     what the previews said, then the directories that
                     leaves empty

Every variable the lines declare is named list_<...>; text__of gives each
the suffix given, such as _Raisinette, so the session on the accumulator can
hold the variables of more than one source. In the lines, {accumulator} and
{source} stand for the two storages' names. The distributions the
administrator does not confirm are given to the delete step as
drop__distribution, a list of paths.
"""

import re

PATTERN__VARIABLE = re.compile(r'"(list_[A-Za-z0-9_-]+)"')

LIST__LINE_LOOK = """\
declare("list_group_accumulator" ,"equivalence_class" ,"the groups on the accumulator, by type")
ls_group("/mnt/Jizo/{accumulator}" ,"list_group_accumulator")
declare("list_group_source" ,"equivalence_class" ,"the groups on the source, by type")
ls_group("/mnt/Jizo/{source}" ,"list_group_source")
declare("list_git-project_accumulator" ,"path" ,"the git projects on the accumulator")
make__list__group("list_group_accumulator" ,["git" ,"git-bare"] ,"list_git-project_accumulator")
declare("list_git-project_source" ,"path" ,"the git projects on the source")
make__list__group("list_group_source" ,["git" ,"git-bare"] ,"list_git-project_source")
declare("list_git-project_subsumed" ,"path" ,"source projects the accumulator has all of")
declare("list_git-project_subsuming" ,"path" ,"source projects that hold all of an accumulator project, and more")
declare("list_git-project_related" ,"path" ,"source projects that have diverged from the accumulator's")
declare("list_git-project_new" ,"path" ,"source projects that share no history with the accumulator's")
make__list__git_relation("list_git-project_accumulator" ,"list_git-project_source" ,"list_git-project_subsumed" ,"list_git-project_subsuming" ,"list_git-project_related" ,"list_git-project_new")
declare("list_hg_source" ,"path" ,"the hg repositories on the source")
make__list__group("list_group_source" ,"hg" ,"list_hg_source")
declare("list_makefile_source" ,"path" ,"the makefile groups on the source")
make__list__group("list_group_source" ,"makefile" ,"list_makefile_source")
Jizo.Variable.print("list_git-project_subsuming")
Jizo.Variable.print("list_git-project_related")
Jizo.Variable.print("list_git-project_new")
Jizo.Variable.print("list_hg_source")
Jizo.Variable.print("list_makefile_source")
declare("list_special_accumulator" ,"path" ,"Jizo's data and Account-Tree's files on the accumulator")
ls_Jizo_special("/mnt/Jizo/{accumulator}" ,"list_special_accumulator")
ls_AccountTree_special("/mnt/Jizo/{accumulator}" ,"list_special_accumulator")
declare("list_trash_accumulator" ,"path" ,"the trash directories on the accumulator: a file in one is no witness")
ls_Trash_special("/mnt/Jizo/{accumulator}" ,"list_trash_accumulator")
declare("list_special_source" ,"path" ,"Jizo's data and every group on the source")
ls_Jizo_special("/mnt/Jizo/{source}" ,"list_special_source")
make__list__group("list_group_source" ,["git" ,"git-bare" ,"hg" ,"makefile"] ,"list_special_source")
declare("list_file-metadata_accumulator" ,"ls_l" ,"every file on the accumulator, but its special files")
ls("/mnt/Jizo/{accumulator}" ,"list_file-metadata_accumulator" ,exclude="list_special_accumulator")
declare("list_file-metadata_source" ,"ls_l" ,"every file on the source outside the groups, but its special files")
ls("/mnt/Jizo/{source}" ,"list_file-metadata_source" ,exclude="list_special_source")
declare("list_class_length" ,"equivalence_class" ,"accumulator and source files of each length they share, empty files among them")
make__class__length("list_file-metadata_accumulator" ,"list_file-metadata_source" ,"list_class_length" ,empty=True)
declare("list_class_sha256" ,"equivalence_class" ,"accumulator and source files of each content they share")
make__class__sha256("list_class_length" ,"list_class_sha256")
declare("list_class_sha256_witness" ,"equivalence_class" ,"the digest classes, the accumulator's trash taken out")
make__class__exclude("list_class_sha256" ,"list_trash_accumulator" ,"list_class_sha256_witness")
declare("list_class_prefix" ,"equivalence_class" ,"source files whose content starts a longer accumulator file of their name")
make__class__prefix("list_file-metadata_accumulator" ,"list_file-metadata_source" ,"list_class_prefix" ,exclude="list_class_sha256_witness" ,exclude_accumulator="list_trash_accumulator")
declare("list_archive_source" ,"path" ,"the zip and tar files on the source, but those deleted whole: each, then its file members")
declare("list_file-metadata_member" ,"ls_l" ,"the file members of the source's archives, as <archive>//<member>")
ls_archive("list_file-metadata_source" ,"list_archive_source" ,"list_file-metadata_member" ,exclude="list_class_sha256_witness")
declare("list_class_archive_expansion" ,"equivalence_class" ,"each archive member its expansion on the source holds as it is: the expansion's file, then the member")
declare("list_class_expansion_partial" ,"equivalence_class" ,"each file of an archive's expansion in part: the archive's member, then the file")
declare("list_archive_expansion_unclear" ,"path" ,"archives with an expansion on the source neither whole nor in part: the archive, then the expansion; for the administrator")
make__class__archive_expansion("list_archive_source" ,"list_file-metadata_source" ,"list_class_archive_expansion" ,"list_class_expansion_partial" ,"list_archive_expansion_unclear")
Jizo.Variable.print("list_archive_expansion_unclear")
declare("list_archive_expansion_deleted" ,"path" ,"the archives deleted, or kept holding what was changed alone, as their expansion holds them")
archive__thin("list_archive_source" ,"list_class_archive_expansion" ,"list_archive_expansion_deleted" ,preview=True)
declare("list_expansion_deleted" ,"path" ,"the files of expansions in part deleted, each with the archive's member")
file__delete("list_class_expansion_partial" ,"list_expansion_deleted" ,preview=True)
declare("list_class_length_member" ,"equivalence_class" ,"accumulator files and archive members of each length they share")
make__class__length("list_file-metadata_accumulator" ,"list_file-metadata_member" ,"list_class_length_member" ,empty=True)
declare("list_class_sha256_member" ,"equivalence_class" ,"accumulator files and archive members of each content they share")
make__class__sha256("list_class_length_member" ,"list_class_sha256_member")
declare("list_class_sha256_member_witness" ,"equivalence_class" ,"the same, the accumulator's trash taken out")
make__class__exclude("list_class_sha256_member" ,"list_trash_accumulator" ,"list_class_sha256_member_witness")
declare("list_temporary_source" ,"path" ,"the caches, lock files and object files on the source, outside the groups")
ls_temporary("/mnt/Jizo/{source}" ,"list_temporary_source" ,exclude="list_special_source")
declare("list_git-project_deleted" ,"path" ,"the source projects deleted, each with the accumulator project that held it")
git_project__delete("list_git-project_subsumed" ,"list_git-project_deleted" ,preview=True)
declare("list_file_deleted" ,"path" ,"the source files deleted, each with the accumulator files holding its content")
file__delete("list_class_sha256_witness" ,"list_file_deleted" ,preview=True)
declare("list_prefix_deleted" ,"path" ,"the source files deleted, older versions of accumulator files")
file__delete("list_class_prefix" ,"list_prefix_deleted" ,preview=True)
declare("list_archive_deleted" ,"path" ,"the archives deleted, or written again without what the accumulator holds")
archive__thin("list_archive_source" ,"list_class_sha256_member_witness" ,"list_archive_deleted" ,preview=True)
declare("list_distribution_source" ,"path" ,"the releases, release archives and public clones on the source, for the administrator to confirm")
ls_distribution("/mnt/Jizo/{source}" ,"list_distribution_source")
Jizo.Variable.print("list_distribution_source")
declare("list_distribution_deleted" ,"path" ,"the distributions deleted, for good, as their publishers keep them")
distribution__delete("list_distribution_source" ,"list_distribution_deleted" ,preview=True)
declare("list_temporary_deleted" ,"path" ,"the temporary nodes deleted, for good")
temporary__delete("list_temporary_source" ,"list_temporary_deleted" ,preview=True)
""".splitlines()

LIST__LINE_DELETE = """\
archive__thin("list_archive_source" ,"list_class_archive_expansion" ,"list_archive_expansion_deleted")
file__delete("list_class_expansion_partial" ,"list_expansion_deleted")
git_project__delete("list_git-project_subsumed" ,"list_git-project_deleted")
file__delete("list_class_sha256_witness" ,"list_file_deleted")
declare("list_class_trash" ,"equivalence_class" ,"source files left whose content the accumulator has in its trash alone: for the administrator")
make__class__exclude("list_class_sha256" ,"list_file_deleted" ,"list_class_trash")
Jizo.Variable.print("list_class_trash")
file__delete("list_class_prefix" ,"list_prefix_deleted")
archive__thin("list_archive_source" ,"list_class_sha256_member_witness" ,"list_archive_deleted")
declare("list_distribution_confirmed" ,"path" ,"the distributions the administrator confirmed")
make__list__drop("list_distribution_source" ,drop__distribution ,"list_distribution_confirmed")
distribution__delete("list_distribution_confirmed" ,"list_distribution_deleted")
temporary__delete("list_temporary_source" ,"list_temporary_deleted")
declare("list_directory_deleted" ,"path" ,"the source directories the deletions left empty, removed")
directory__delete_empty(["list_archive_expansion_deleted" ,"list_expansion_deleted" ,"list_git-project_deleted" ,"list_file_deleted" ,"list_prefix_deleted" ,"list_archive_deleted" ,"list_distribution_deleted" ,"list_temporary_deleted"] ,"list_directory_deleted" ,preview=True)
directory__delete_empty(["list_archive_expansion_deleted" ,"list_expansion_deleted" ,"list_git-project_deleted" ,"list_file_deleted" ,"list_prefix_deleted" ,"list_archive_deleted" ,"list_distribution_deleted" ,"list_temporary_deleted"] ,"list_directory_deleted")
""".splitlines()


def text__of(list__line ,accumulator ,source ,suffix=""):
  """The lines, for the storages named accumulator and source, each variable's name given suffix."""
  found = []
  for line in list__line:
    line = line.replace("{accumulator}" ,accumulator).replace("{source}" ,source)
    if suffix: line = PATTERN__VARIABLE.sub(lambda m: f'"{m.group(1)}{suffix}"' ,line)
    found.append(line)
  return found
