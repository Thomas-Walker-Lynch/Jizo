# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
CommandLine - what the Jizo commands share in reading their arguments.

Each command takes the prefix words preview and test, in either order,
before its arguments:

  preview   print the log of what the command would do, change nothing
  test      work below $REPO_HOME/tester/data in place of /

A command given no arguments prints its help message, and so does one given
help, -h or --help.
"""

import sys

import Place

SET__HELP = {"help" ,"-h" ,"--help"}


def is__help(argv):
  return not argv or argv[0] in SET__HELP

def prefix__parse(argv ,set__allowed=("preview" ,"test")):
  """
  Read the prefix words from argv. Returns (preview ,test ,rest), or None
  after printing an error. Sets the system root for test.
  """
  preview = test = False
  while argv and argv[0] in ("preview" ,"test"):
    if argv[0] not in set__allowed:
      error(f"this command does not take {argv[0]}")
      return None
    if argv[0] == "preview": preview = True
    else: test = True
    argv = argv[1:]
  try:
    Place.root__set(test)
  except Place.PlaceError as e:
    error(str(e))
    return None
  return preview ,test ,argv

def error(text):
  print(f"Error: {text}" ,file=sys.stderr)

def unknown(argv ,doc):
  error(f"unknown arguments: {' '.join(argv) or '(none after the prefix words)'}")
  print(doc.strip())
  return 1
