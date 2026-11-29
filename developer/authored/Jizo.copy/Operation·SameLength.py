# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Operation·SameLength - for each accumulator file, the source files of its
length.

make__list__same_length(field ,accumulator ,source ,name) appends to the
variable name a member for each file of the variable accumulator whose
length is the length of some file of the variable source: the accumulator
file first, then each source file of that length, in path order. The
members are in the accumulator files' path order. Two files can hold the
same content only when they have the same length, so a member names every
source file that could be a copy of its accumulator file.

field names the metadata compared, as recorded by ls; 'length' is the one
there is.

It reads the metadata ls recorded, and no file, so it is quick, and it is
done in one transaction: an interruption leaves nothing appended, and
resuming it does the whole of it again.
"""

import Variable
import Operation
from Log import Log

FUNCTION = "make__list__same_length"
LIST__FIELD = ("length" ,)


def make(db ,field ,name__accumulator ,name__source ,name):
  """Record the call, appending to the variable name, then run it."""
  if field not in LIST__FIELD:
    raise Operation.OperationError(f"{FUNCTION} compares {', '.join(map(repr ,LIST__FIELD))}, not {field!r}")
  id__variable = Variable.id__of(db ,name)
  for each in (name__accumulator ,name__source):
    Variable.input__check(db ,each)
  db.begin()
  id = Operation.start(db ,FUNCTION ,id__variable ,[field ,name__accumulator ,name__source ,name])
  db.commit()
  run(db ,id)

def run(db ,id):
  """Carry out the operation id, from the start: what it had appended, uncommitted, is gone."""
  field ,name__accumulator ,name__source ,name = Operation.list__argument(db ,id)
  id__variable = Variable.id__of(db ,name)
  id__accumulator = Variable.input__check(db ,name__accumulator)
  id__source = Variable.input__check(db ,name__source)
  log = Log(f"{FUNCTION}  {field}  accumulator {name__accumulator}  source {name__source}  into {name}")

  def list__node_length(id__input):
    "(node ,length) of each file of the variable, in path order"
    return db.rows(f"SELECT DISTINCT v.node ,m.length FROM ({Variable.SQL__VALUE}) v"
                   " JOIN Jizo__node n ON n.id = v.node JOIN Jizo__file_metadata m ON m.node = v.node"
                   " ORDER BY n.storage ,n.path" ,(id__input,))

  by_length = {}
  for r in list__node_length(id__source):
    by_length.setdefault(r["length"] ,[]).append(r["node"])
  db.begin()
  try:
    db.execute("DELETE FROM Jizo__element WHERE operation = ?" ,(id,))
    member = Operation.member__next(db ,id__variable)
    count = {"accumulator": 0 ,"matched": 0 ,"source": set()}
    for r in list__node_length(id__accumulator):
      count["accumulator"] += 1
      list__source = [n for n in by_length.get(r["length"] ,()) if n != r["node"]]
      if not list__source: continue
      Operation.member__append(db ,id__variable ,member ,[r["node"]] + list__source ,id)
      member += 1
      count["matched"] += 1
      count["source"].update(list__source)
    Operation.complete(db ,id)
    db.commit()
  except KeyboardInterrupt:
    db.rollback()
    log.line("interrupted" ,f"{FUNCTION} into {name}" ,f"nothing appended; carry it on with Variable.resume({name!r})")
    log.summary()
    return
  except BaseException:
    db.rollback()
    raise
  log.summary([
    (count["accumulator"] ,f"accumulator files, in {name__accumulator}")
    ,(sum(len(v) for v in by_length.values()) ,f"source files, in {name__source}")
    ,(count["matched"] ,f"accumulator files with a source file of their length: members appended to {name}")
    ,(len(count["source"]) ,"source files of the length of some accumulator file")
  ])
