# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Redundant - the structured redundant file list: the nodes of a source result
whose content is already in the accumulator.

redundant__make is given two complete walk results, the source and the
accumulator, and records a redundant result; redundant__run carries it out:

  1. The nodes to read are every node of the source, and each node of the
     accumulator whose length is the length of some source node. Only those
     can hold the same content as a source node.
  2. Each is read and its sha256 recorded, unless a digest recorded earlier
     is still current: the file has the length and modification time it had
     when that digest was read.
  3. Each source node with the sha256 of some accumulator node is added to
     the result, with one such accumulator node as its witness. A node is
     never its own witness, so where the two trees overlap, a file is not
     listed as redundant because of itself.

A node that has vanished, or is no longer a regular file, is recorded as a
problem, and its digest is deleted, so it matches nothing.

The work is resumable: digests are committed as they are read, and a resumed
result reads only the files whose digests are not current.
"""

import os ,stat

import Place
import Storage
import Result
import Characterization
from Log import Log


class RedundantError(Exception):
  pass


def walk__check(db ,id ,role):
  r = db.row("SELECT name ,kind ,state FROM Jizo__result WHERE id = ?" ,(id,))
  if r["kind"] != "walk":
    raise RedundantError(f"the {role} is result {r['name']}, a {r['kind']} result; give a walk result")
  if r["state"] != "complete":
    raise RedundantError(f"the {role}, result {r['name']}, is {r['state']}; resume it first")

def redundant__make(db ,name__result ,source ,accumulator ,documentation):
  """Record a redundant result named name__result for the source and accumulator results, given by name, then run it. Returns its id."""
  source = Result.id__of(db ,source)
  accumulator = Result.id__of(db ,accumulator)
  if source == accumulator:
    raise RedundantError("the source and the accumulator are the same result")
  walk__check(db ,source ,"source")
  walk__check(db ,accumulator ,"accumulator")
  db.begin()
  id = Result.make(db ,"redundant" ,name__result ,documentation)
  db.execute("INSERT INTO Jizo__result__redundant(result ,source ,accumulator) VALUES(? ,? ,?)" ,(id ,source ,accumulator))
  db.commit()
  redundant__run(db ,id)
  return id

# the nodes step 1 names
SELECT__NODE_TO_READ = (
  "SELECT node FROM Jizo__result__node WHERE result = :source"
  " UNION"
  " SELECT rn.node FROM Jizo__result__node rn JOIN Jizo__length l ON l.node = rn.node"
  " WHERE rn.result = :accumulator AND l.value IN"
  "   (SELECT l2.value FROM Jizo__result__node r2 JOIN Jizo__length l2 ON l2.node = r2.node WHERE r2.result = :source)"
)

def list__node_to_read(db ,source ,accumulator):
  """The nodes step 1 names, ordered by storage and path, so each storage is read in path order."""
  return [r[0] for r in db.rows(
    f"SELECT n.id FROM Jizo__node n JOIN Jizo__storage s ON s.id = n.storage WHERE n.id IN ({SELECT__NODE_TO_READ})"
    " ORDER BY s.name ,n.path" ,{"source": source ,"accumulator": accumulator})]

def redundant__run(db ,id):
  """Carry out, or carry on, the redundant result id. Returns True when it is complete."""
  d = db.row("SELECT * FROM Jizo__result__redundant WHERE result = ?" ,(id,))
  source ,accumulator = d["source"] ,d["accumulator"]
  name__result = Result.name__of(db ,id)
  log = Log(f"redundant  source {Result.name__of(db ,source)}  accumulator {Result.name__of(db ,accumulator)}  result {name__result}")
  list__node = list__node_to_read(db ,source ,accumulator)
  storage__name = {}
  for r in db.rows("SELECT DISTINCT n.storage FROM Jizo__result__node rn JOIN Jizo__node n ON n.id = rn.node WHERE rn.result IN (? ,?)"
                   ,(source ,accumulator)):
    storage__name[r[0]] = Storage.name__of(db ,r[0])
    Storage.sight(db ,storage__name[r[0]])
  byte__total = db.value(f"SELECT COALESCE(SUM(value) ,0) FROM Jizo__length WHERE node IN ({SELECT__NODE_TO_READ})"
                         ,{"source": source ,"accumulator": accumulator})
  byte__done = 0

  def problem(node ,path ,storage ,text):
    db.execute("DELETE FROM Jizo__sha256 WHERE node = ?" ,(node,))
    Result.problem__record(db ,id ,storage ,path ,text)
    log.error(Place.path__display(storage__name[storage] ,path) ,text)

  db.begin()
  try:
    for n ,node in enumerate(list__node ,1):
      r = db.row("SELECT n.storage ,n.path ,h.length AS h_length ,h.modified AS h_modified ,l.value AS length"
                 " FROM Jizo__node n LEFT JOIN Jizo__sha256 h ON h.node = n.id LEFT JOIN Jizo__length l ON l.node = n.id WHERE n.id = ?"
                 ,(node,))
      byte__done += r["length"] or 0
      fpa = Place.fpa__node(storage__name[r["storage"]] ,r["path"])
      try:
        st = os.lstat(fpa)
      except OSError as error:
        problem(node ,r["path"] ,r["storage"] ,f"cannot be found: {error.strerror}"); continue
      if not stat.S_ISREG(st.st_mode):
        problem(node ,r["path"] ,r["storage"] ,"no longer a regular file"); continue
      if (r["h_length"] ,r["h_modified"]) == (st.st_size ,st.st_mtime_ns):
        log.tally("digests current, not read again")
      else:
        try:
          digest ,length ,modified = Characterization.sha256__of(fpa)
        except (OSError ,Characterization.CharacterizationError) as error:
          problem(node ,r["path"] ,r["storage"] ,f"cannot be read: {getattr(error ,'strerror' ,None) or error}"); continue
        db.execute("INSERT INTO Jizo__sha256(node ,value ,length ,modified) VALUES(? ,? ,? ,?)"
                   " ON CONFLICT(node) DO UPDATE SET value = excluded.value ,length = excluded.length ,modified = excluded.modified"
                   ,(node ,digest ,length ,modified))
        log.tally("files read")
      if log.is__progress_due():
        log.progress(f"{n} of {len(list__node)} nodes, {byte__done / 2**30:.1f} of {byte__total / 2**30:.1f} GiB")
      db.commit__due()

    db.execute(
      "INSERT OR IGNORE INTO Jizo__redundant(result ,node ,witness)"
      " SELECT ? ,b.node ,MIN(a.node)"
      " FROM Jizo__result__node b JOIN Jizo__sha256 hb ON hb.node = b.node"
      " JOIN Jizo__sha256 ha ON ha.value = hb.value"
      " JOIN Jizo__result__node a ON a.node = ha.node AND a.result = ?"
      " WHERE b.result = ? AND a.node != b.node"
      " GROUP BY b.node" ,(id ,accumulator ,source))
    db.execute("INSERT OR IGNORE INTO Jizo__result__node(result ,node) SELECT result ,node FROM Jizo__redundant WHERE result = ?" ,(id,))
    Result.complete(db ,id)
    db.commit()
  except KeyboardInterrupt:
    db.commit()
    log.line("interrupted" ,f"result {name__result}" ,f"carry it on with resume({name__result!r})")
    log.summary()
    return False
  except BaseException:
    db.commit()
    raise
  count_of__empty = db.value("SELECT COUNT(*) FROM Jizo__redundant d JOIN Jizo__length l ON l.node = d.node WHERE d.result = ? AND l.value = 0" ,(id,))
  log.summary([
    (len(list__node) ,"nodes to read, source and accumulator"),
    (Result.count_of__node(db ,id) ,f"source nodes already in the accumulator, in result {name__result}"),
    (count_of__empty ,"of them empty files"),
  ])
  return True
