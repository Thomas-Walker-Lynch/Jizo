# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
SymbolTable - the symbol table tree, ['Shell' ,'SymbolTable']. An address is
a list of symbol names from the root, such as ['Archive' ,'Storage' ,'mount'].
Where a function is given the address of a table, the table itself, such as
Archive.Storage, serves as well.
"""

import Shell

_reported = Shell.reported


@_reported
def reference(address):
  """A reference to the binding at address: r.read(), r.write(value), r.apply(argument ...)."""
  return Shell.Reference(address)

@_reported
def copy(address__read ,address__write):
  """Copy the binding at address__read to address__write."""
  Shell.copy(address__read ,address__write)

@_reported
def make(address):
  """Make an empty symbol table at address."""
  Shell.table__make(address)

@_reported
def delete(address):
  """Delete the binding, or the symbol table with everything below it, at address."""
  Shell.delete(address)

@_reported
def symbol(address=()):
  """The symbols bound in the table at address, the root when not given."""
  return Shell.symbol(address)

@_reported
def child(address=()):
  """The names of the child tables of the table at address, the root when not given."""
  return Shell.child(address)

@_reported
def print_tree(address=() ,depth=None):
  """Print the tree below the table at address, the root when not given, to depth levels, in 80 columns."""
  Shell.tree__print(address ,depth)

@_reported
def find(name):
  """The address of each binding or table named name."""
  return Shell.find(name)
