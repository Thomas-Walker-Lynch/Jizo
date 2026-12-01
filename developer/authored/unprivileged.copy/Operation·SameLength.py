# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Operation·SameLength - for each corpus file, the retired files of its
length.

make__list__same_length(field ,corpus ,retired ,name) appends to the
variable name a member for each file of the variable corpus whose
length is the length of some file of the variable retired: the corpus
file first, then each retired file of that length, in path order. The
members are in the corpus files' path order. Two files can hold the
same content only when they have the same length, so a member names every
retired file that could be a copy of its corpus file.

field names the metadata compared, as recorded by ls; 'length' is the one
there is.

It reads the metadata ls recorded, and no file, so it is quick, and it is
done in one transaction: an interruption leaves nothing appended, and
resuming it does the whole of it again.
"""

import Variable
import Operation
from Log import Log ,silent

FUNCTION = "make__list__same_length"
LIST__FIELD = ("length" ,)


def make(db ,field ,name__corpus ,name__retired ,name ,out=silent):
  """Record the call, appending to the variable name, then run it."""
  if field not in LIST__FIELD:
    raise Operation.OperationError(f"{FUNCTION} compares {', '.join(map(repr ,LIST__FIELD))}, not {field!r}")
  id__variable = Variable.id__of(db ,name)
  for each in (name__corpus ,name__retired):
    Variable.input__check(db ,each)
  db.begin()
  id = Operation.start(db ,FUNCTION ,id__variable ,[field ,name__corpus ,name__retired ,name])
  db.commit()
  run(db ,id ,out=out)

def run(db ,id ,out=silent):
  """Carry out the operation id, from the start: what it had appended, uncommitted, is gone."""
  field ,name__corpus ,name__retired ,name = Operation.list__argument(db ,id)
  id__variable = Variable.id__of(db ,name)
  id__corpus = Variable.input__check(db ,name__corpus)
  id__retired = Variable.input__check(db ,name__retired)
  log = Log(f"{FUNCTION}  {field}  corpus {name__corpus}  retired {name__retired}  into {name}" ,out=out)

  def list__node_length(id__input):
    "(node ,length) of each file of the variable, in path order"
    return db.rows(f"SELECT DISTINCT v.node ,m.length FROM ({Variable.SQL__VALUE}) v"
                   " JOIN Jizo__node n ON n.id = v.node JOIN Jizo__file_metadata m ON m.node = v.node"
                   " ORDER BY n.storage ,n.path" ,(id__input,))

  by_length = {}
  for r in list__node_length(id__retired):
    by_length.setdefault(r["length"] ,[]).append(r["node"])
  db.begin()
  try:
    db.execute("DELETE FROM Jizo__element WHERE operation = ?" ,(id,))
    member = Operation.member__next(db ,id__variable)
    count = {"corpus": 0 ,"matched": 0 ,"retired": set()}
    for r in list__node_length(id__corpus):
      count["corpus"] += 1
      list__retired = [n for n in by_length.get(r["length"] ,()) if n != r["node"]]
      if not list__retired: continue
      Operation.member__append(db ,id__variable ,member ,[r["node"]] + list__retired ,id)
      member += 1
      count["matched"] += 1
      count["retired"].update(list__retired)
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
    (count["corpus"] ,f"corpus files, in {name__corpus}")
    ,(sum(len(v) for v in by_length.values()) ,f"retired files, in {name__retired}")
    ,(count["matched"] ,f"corpus files with a retired file of their length: members appended to {name}")
    ,(len(count["retired"]) ,"retired files of the length of some corpus file")
  ])
