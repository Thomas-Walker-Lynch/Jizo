# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Clecate - the records of what was clecated, found by path, and undone one by
one, ['Archive' ,'Clecate'].

  find(text [,all])          print each clecate record whose path holds text
  undo(record [,scratchpad] [,preview])
                             undo the clecate a record names, or of each of
                             a list of records

Each clecate an operation makes is recorded before it is made, and a
clecate's log line names its record, '<operation>:<node>': the operation
that clecated, and the node it clecated. find prints the records of the
clecates standing; given all=True, those undone too, and by what. undo puts
the node back from its record and the corpus, as Archive.Record.restore
does, recording what it put back in the variable list_undone, declared the
first time. Archive.Record.restore undoes all of a variable's clecates, or
those under a path, at once.
"""

import Shell
import Session
import Variable as _Variable
import Record as _Record
import importlib as _importlib
from Log import out__print as _out

_restore = _importlib.import_module("Operation·Restore")

_reported = Shell.reported__make(Session.LIST__ERROR + (_Record.RecordError ,))

NAME__UNDONE = "list_undone"


def _size__text(n):
  if n is None: return ""
  for unit in ("bytes" ,"KiB" ,"MiB" ,"GiB" ,"TiB"):
    if n < 1024 or unit == "TiB":
      return f"{n} bytes" if unit == "bytes" else f"{n:.1f} {unit}"
    n /= 1024


@_reported
def find(text ,all=False):
  """Print each clecate record whose node's path, as /mnt/Jizo/<storage>/<path>, holds text: its name, to give to undo, its kind, when it was clecated, the bytes it held, its path, and the variable it is recorded in. With all=True, the clecates undone are printed too, saying by what."""
  db = Session.db__required()
  list__found = _Record.list__found(db ,text ,is__all=all)
  for r in list__found:
    _out(f"  {r['record']:<16}{r['kind']:<13}{r['when']}  {_size__text(r['length']):>10}  {r['path']}")
    _out(f"  {'':<16}in {r['variable']}" + ("" if r["restored"] is None else f"; undone by operation {r['restored']}"))
  _out(f"{len(list__found)} clecate record{'' if len(list__found) == 1 else 's'} whose path holds {text!r}"
       + ("" if all else ", not counting those undone"))
  if list__found:
    _out(f"undo one with: Archive.Record.undo({list__found[0]['record']!r}), or a list of them")

@_reported
def undo(record ,scratchpad=None ,preview=False):
  """Undo the clecate the record names, '<operation>:<node>' as find and a clecate's log line print it, or of each of a list of records: put the node back from its record and the corpus, recording it in list_undone. An archive is written again in the scratchpad, as archive__thin's. preview=True says what would be put back."""
  db = Session.db__required()
  list__record = [record] if isinstance(record ,str) else list(record)
  if not list__record:
    raise _Record.RecordError("give undo a record, '<operation>:<node>', or a list of them")
  list__clecated = sorted({_Record.variable__of_record(db ,*_Record.record__parse(r)) for r in list__record})
  if db.value("SELECT 1 FROM Jizo__variable WHERE name = ?" ,(NAME__UNDONE,)) is None:
    _Variable.declare(db ,NAME__UNDONE ,"path" ,"the nodes Archive.Record.undo put back, each a clecate undone")
  _restore.make(db ,list__clecated ,NAME__UNDONE ,scratchpad=scratchpad ,preview=preview ,record=list__record ,out=_out)

@_reported
def restore(clecated ,restored ,under=None ,scratchpad=None ,preview=False):
  """Undo the clecates recorded in clecated, a variable's name or a list of them, from the records and the corpus, recording each node restored in restored; under='<path>' undoes only those at or under the path; an archive is written again in the scratchpad, as archive__thin's; preview=True says what would be restored."""
  _restore.make(Session.db__required() ,clecated ,restored ,under ,scratchpad ,preview ,out=_out)
