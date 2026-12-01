# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Shell·SymbolTable - the symbol table tree: its structure, and building it
from Python modules and packages.

A symbol table is a structure with these members:

  name      the table's symbol in its parent
  binding   each symbol of the table, bound to its value: a function or a variable
  child     the child symbol tables, each with a name of its own
  python    what Python put in the module the table was built from, and the
            modules it imported: kept with the table, and not its contents
  parent    the table above it; None for the root

A table's symbols and its children's names are distinct: a table never has a
binding and a child of the same name. A symbol is addressed by a list of
symbols from the root, ['Archive' ,'Storage' ,'mount']; the root's address is
[]. A person at the prompt sees a table's contents through the functions of
Shell.SymbolTable, never the structure itself.

A module, a .py file, is built into a table of its bindings; a package, a
directory, into a table whose children are its modules and packages, and
whose bindings come from its __init__.py when it has one. A name starting
with '_', or bound to a module, goes to the table's python member: these are
Python's working, not the table's contents.
"""

import importlib.util ,os ,sys ,types


class SymbolTableError(Exception):
  pass


class SymbolTable:

  def __init__(self ,name ,parent=None):
    self.name = name
    self.binding = {}
    self.child = []
    self.python = {}
    self.parent = parent

  def child__of(self ,name):
    for table in self.child:
      if table.name == name: return table
    return None

  def child__add(self ,table):
    if table.name in self.binding or self.child__of(table.name) is not None:
      raise SymbolTableError(f"{self.address__text()} has an entry {table.name} already")
    table.parent = self
    self.child.append(table)
    return table

  def address(self):
    """The address of this table, as a list of symbols from the root."""
    found = []
    table = self
    while table.parent is not None:
      found.append(table.name)
      table = table.parent
    return list(reversed(found))

  def address__text(self):
    return address__text(self.address())


def address__text(address):
  return "[" + " ,".join(repr(s) for s in address) + "]" if address else "the root"

def address__check(address):
  """
  An address as a list of symbols; a single symbol given as a string is the
  list of it, and a table, as the prompt shows it, is given by its own address.
  """
  of_table = getattr(type(address) ,"__address__" ,None)
  if of_table is not None: return of_table(address)
  if isinstance(address ,str): address = [address]
  try:
    address = list(address)
  except TypeError:
    raise SymbolTableError(f"{address!r} is not an address: give a list of symbol names, such as ['Archive' ,'Storage'],"
                           " or the table itself, such as Archive.Storage")
  for symbol in address:
    if not isinstance(symbol ,str) or not symbol:
      raise SymbolTableError(f"{address!r} is not an address: each symbol is a non-empty string")
  return address


# --------------------------------------------------------------------------------
# finding what an address names

def table__at(root ,address):
  """The symbol table at address."""
  table = root
  for depth ,symbol in enumerate(address__check(address)):
    child = table.child__of(symbol)
    if child is None:
      raise SymbolTableError(f"there is no symbol table at {address__text(address[:depth + 1])}")
    table = child
  return table

def entry__at(root ,address):
  """
  What address names: ('binding' ,table ,symbol) for a binding, or
  ('table' ,table ,None) for a symbol table.
  """
  address = address__check(address)
  if not address: return "table" ,root ,None
  table = table__at(root ,address[:-1])
  symbol = address[-1]
  if symbol in table.binding: return "binding" ,table ,symbol
  child = table.child__of(symbol)
  if child is not None: return "table" ,child ,None
  raise SymbolTableError(f"nothing is bound at {address__text(address)}")


# --------------------------------------------------------------------------------
# building tables from Python modules and packages

def is__python_working(name ,value):
  return name.startswith("_") or isinstance(value ,types.ModuleType)

def table__fill(table ,module):
  """Put a loaded module's names into table: its contents as bindings, Python's working in python."""
  for name ,value in vars(module).items():
    if is__python_working(name ,value):
      table.python[name] = value
    elif table.child__of(name) is not None:
      raise SymbolTableError(f"{table.address__text()}: {name} names both a binding and a child table")
    else:
      table.binding[name] = value

def module__load(fpa ,address):
  """Load the Python file fpa under a module name made from address, unique to the tree."""
  name = "FI·" + "·".join(address)
  spec = importlib.util.spec_from_file_location(name ,fpa)
  if spec is None:
    raise SymbolTableError(f"cannot load {fpa}")
  module = importlib.util.module_from_spec(spec)
  sys.modules[name] = module
  try:
    spec.loader.exec_module(module)
  except BaseException:
    del sys.modules[name]
    raise
  return module

def is__module_name(name):
  return name.isidentifier()

def tree__build(name ,path ,parent ,list__module):
  """
  Build the table for the module file or package directory at path, named
  name, and add it to parent. Each loaded module is appended to
  list__module, in the order loaded, so their init functions can be run.
  """
  table = SymbolTable(name)
  parent.child__add(table)
  address = table.address()
  if os.path.isdir(path):
    fpa__init = os.path.join(path ,"__init__.py")
    if os.path.isfile(fpa__init):
      # loaded first, so a package can prepare what its modules need
      module = module__load(fpa__init ,address)
      list__module.append((table ,module))
      init__module = module
    else:
      init__module = None
    for entry in sorted(os.listdir(path)):
      fpa = os.path.join(path ,entry)
      if entry.endswith(".py") and entry != "__init__.py" and os.path.isfile(fpa) and is__module_name(entry[:-3]):
        tree__build(entry[:-3] ,fpa ,table ,list__module)
      elif os.path.isdir(fpa) and is__module_name(entry) and entry != "__pycache__":
        tree__build(entry ,fpa ,table ,list__module)
    if init__module is not None:
      table__fill(table ,init__module)
  else:
    module = module__load(path ,address)
    list__module.append((table ,module))
    table__fill(table ,module)
  return table

def source__find(name ,list__dirpa):
  """
  The package directory <name> or module file <name>.py first found in the
  directories of list__dirpa, in order; a directory is taken before a file
  of the same name in one directory.
  """
  for dirpa in list__dirpa:
    for candidate in (os.path.join(dirpa ,name) ,os.path.join(dirpa ,name + ".py")):
      if os.path.isdir(candidate) or os.path.isfile(candidate):
        return candidate
  return None
