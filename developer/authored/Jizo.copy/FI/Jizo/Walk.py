# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Walk - walking a tree on a storage, and the characterizing functions a walk
is given, ['Jizo' ,'Walk'].
"""

import Shell
import Characterization
import Result
import Session
import Walk

_reported = Shell.reported__make(Session.LIST__ERROR)

length = Characterization.length


@_reported
def length_in(result):
  """Characterization: the regular files whose length is the length of some node of the result named result."""
  return Characterization.length_in(Result.id__of(Session.db__required() ,result))

@_reported
def walk(name ,tree ,characterization ,documentation):
  """Make the result name: walk the tree, such as '/mnt/Jizo/Raisinette', keeping each regular file characterization keeps."""
  Walk.walk__make(Session.db__required() ,name ,tree ,characterization ,documentation)
  return name
