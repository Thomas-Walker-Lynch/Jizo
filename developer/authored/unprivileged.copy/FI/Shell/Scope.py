# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Scope - the scope list, ['Shell' ,'Scope']: the symbol tables whose entries
are seen at the prompt by their bare names, searched in order after local.
"""

import builtins

import Shell

_reported = Shell.reported


@_reported
def insert(position ,address):
  """Put the table at address, a list of symbol names such as ['Archive' ,'Storage'], or the table itself, on the scope list at position; -1 puts it last."""
  Shell.scope__insert(position ,address)

@_reported
def delete(address):
  """Take the table at address, a list of symbol names or the table itself, off the scope list."""
  Shell.scope__delete(address)

@_reported
def list():
  """The scope list, as a list of addresses, searched first to last after local."""
  return Shell.scope__list()

@_reported
def print():
  """Print the scope list, local first."""
  Shell.scope__print()
