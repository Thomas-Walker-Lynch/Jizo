# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Printer - the ways a variable's members are printed.

A variable is declared with one or more printers, by name; Variable.print
uses the first, or another of them named. A printer is named for how it
shows a member, not for what the member is, so one printer serves every
variable whose members it can show. A printer is given each member, its
index, its parts, each a list of node ids, the function of the operation
that appended it, and its key, for a class keyed by a value, or None; and
prints it. The printers are the functions
of ['Archive' ,'Printer'] at the prompt, by the same names.

  ls_l   each node as ls -l shows a file: its length, its modification time,
         and its path; a member of more than one node shows its first node,
         and the rest indented under it
  path   each node's path, with a / after a directory
  equivalence_class
         each member as an equivalence class. A class in two parts, as
         make__class__length and make__class__sha256 make, shows its key,
         the length or the digest and length its nodes share, then the
         corpus's nodes and the retired archive's, labelled. A class with a key,
         such as ls_group's, shows its key, then its nodes. A class in one
         part shows its first node, the class's name, with its length, then
         the other nodes indented under it.

A printer is added with one function here, one entry in MAP__PRINTER, and
its function in FI/Jizo/Printer.py. A printer's function is called with
(db ,index ,list__part ,function ,key ,out), and writes its lines through
out, as Log says.
"""

import os
from datetime import datetime ,timezone

import Place
from Log import silent


def node__row(db ,node):
  return db.row("SELECT s.name ,n.path ,m.length ,m.modified FROM Jizo__node n JOIN Jizo__storage s ON s.id = n.storage"
                " LEFT JOIN Jizo__file_metadata m ON m.node = n.id WHERE n.id = ?" ,(node,))

def index__text(index ,position):
  return f"{('[' + str(index) + ']') if position == 0 else '':>8}"


def member__print_ls_l(db ,index ,list__part ,function ,key=None ,out=silent):
  for position ,node in enumerate(n for part in list__part for n in part):
    r = node__row(db ,node)
    path = Place.path__display(r["name"] ,r["path"])
    if r["length"] is None:
      out(f"  {index__text(index ,position)}  {'':>12}  {'':20}  {path}")
      continue
    modified = datetime.fromtimestamp(r["modified"] / 1e9 ,timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out(f"  {index__text(index ,position)}  {r['length']:>12}  {modified}  {path}")

LIST__PART_LABEL = ("corpus" ,"retired")

def member__print_equivalence_class(db ,index ,list__part ,function ,key=None ,out=silent):
  if key is not None:
    out(f"  {index__text(index ,0)}  {key}")
    for node in (n for part in list__part for n in part):
      r = node__row(db ,node)
      out(f"  {'':>8}      {Place.path__display(r['name'] ,r['path'])}")
    return
  if len(list__part) == 1:
    member = list__part[0]
    head = node__row(db ,member[0])
    shared = f"  (length {head['length']})" if head["length"] is not None else ""
    out(f"  {index__text(index ,0)}  {Place.path__display(head['name'] ,head['path'])}{shared}")
    for node in member[1:]:
      r = node__row(db ,node)
      out(f"  {'':>8}      {Place.path__display(r['name'] ,r['path'])}")
    return
  head = node__row(db ,next(n for part in list__part for n in part))
  key = f"length {head['length']}"
  if function == "make__class__sha256":
    digest = db.value("SELECT value FROM Jizo__sha256 WHERE node = ?" ,(next(n for part in list__part for n in part),))
    key = f"sha256 {digest.hex()[:16]}...  {key}" if digest else key
  out(f"  {index__text(index ,0)}  {key}")
  for part ,list__node in enumerate(list__part):
    label = LIST__PART_LABEL[part] if part < len(LIST__PART_LABEL) else f"part {part}"
    for position ,node in enumerate(list__node):
      r = node__row(db ,node)
      out(f"  {'':>8}    {label if position == 0 else '':<12} {Place.path__display(r['name'] ,r['path'])}")

def member__print_path(db ,index ,list__part ,function ,key=None ,out=silent):
  for position ,node in enumerate(n for part in list__part for n in part):
    r = node__row(db ,node)
    is__directory = os.path.isdir(Place.fpa__node(r["name"] ,r["path"]))
    out(f"  {index__text(index ,position)}  {Place.path__display(r['name'] ,r['path'])}" + ("/" if is__directory else ""))


# name -> (the printer ,what it shows)
MAP__PRINTER = {
  "ls_l": (member__print_ls_l ,"each node as ls -l shows a file: length, modification time, path; the rest of a member indented")
  ,"path": (member__print_path ,"each node's path, with a / after a directory")
  ,"equivalence_class": (member__print_equivalence_class ,"each member as an equivalence class: its key, then the corpus's nodes and the retired archive's")
}


class PrinterError(Exception):
  pass


def list__name(printer):
  """printer, a printer's name or a list of names, as a list of names; refused when one is not a printer."""
  list__printer = [printer] if isinstance(printer ,str) else list(printer) if isinstance(printer ,(list ,tuple)) else None
  if not list__printer:
    raise PrinterError(f"give a printer's name, or a list of names, of the functions of Archive.Printer: {', '.join(MAP__PRINTER)}")
  for name in list__printer:
    if name not in MAP__PRINTER:
      raise PrinterError(f"there is no printer named {name!r}; the printers are the functions of Archive.Printer: {', '.join(MAP__PRINTER)}")
  if len(set(list__printer)) != len(list__printer):
    raise PrinterError(f"a printer is named twice in {list__printer}")
  return list__printer
