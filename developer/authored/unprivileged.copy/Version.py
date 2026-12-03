# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Version - Jizo's version, and the number of the last pass applied to it.

Jizo is changed in numbered passes, each a patch and a program, pass_<N>
and pass_<N>.patch. Each pass's patch sets PASS to its own number, so the
installed Jizo says which pass it is: v<VERSION>.<PASS>, such as v0.1.48,
for the version 0.1 with pass 48 applied. The shell prints it when it
starts, version() prints it at the prompt, install compares the checkout's
with the installed one, and shared/tool/version reads it from the checkout.
VERSION changes when Jizo is released.
"""

VERSION = "0.1"
PASS = 51

def text():
  "Jizo's version with its pass number, as v0.1.48"
  return f"v{VERSION}.{PASS}"
