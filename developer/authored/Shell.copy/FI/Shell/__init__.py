# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Shell - the shell's own symbol table, ['Shell'], in scope from the start.

  help          the shell's help; help(<table or address>) a table's tree, or a function's help
  SymbolTable   the symbol table tree: references, copy, and its structure
  Scope         the scope list
  Database      the session database
"""

import Shell

help = Shell.help
