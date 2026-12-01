# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Log - the log a Jizo command or FI function prints of what it did, and the
out functions output goes through.

A work function prints nothing itself. Its output goes to out, a function
its caller gives that takes a line of text: out__print, which prints it, is
what a command's CLI and an FI function, those a person calls, give; silent,
which drops it, is the default. So a work function called by another work
function is quiet, unless that caller passes its own out on, and the same
function called from the shell or a command line says what it does. A Log
writes each of its lines through the out it is given.

The first line names the command and the place it works on. Each action is
one line: a fixed-width tag in the past tense, then the subject, then the
reason in parentheses when there is one. In a preview the tags read 'would
make', 'would mount', and so on. A summary of counts ends the log.

Long work prints a progress line now and then, so a person watching knows
it is still going, and where.
"""

import time

TAG_WIDTH = 16
PROGRESS__SECOND = 10

PREVIEW_TAG = {
  "made": "would make" ,"wrote": "would write" ,"mounted": "would mount" ,"unmounted": "would unmount",
  "linked": "would link" ,"unlinked": "would unlink" ,"clecated": "would clecate" ,"restored": "would restore",
}


def silent(text=""):
  "an out that drops each line: the default, for a work function called by another"
  pass

def out__print(text=""):
  "an out that prints each line as it comes: what a CLI or an FI function gives"
  print(text ,flush=True)


class Log:

  def __init__(self ,heading ,preview=False ,out=silent):
    self.preview = preview
    self.out = out
    self.count = {}
    self.count_of__error = 0
    self.progress__last = time.monotonic()
    out(heading)

  def line(self ,tag ,subject ,reason=None):
    self.count[tag] = self.count.get(tag ,0) + 1
    if self.preview: tag = PREVIEW_TAG.get(tag ,tag)
    text = f"  {tag:<{TAG_WIDTH}}" + ("  " if len(tag) >= TAG_WIDTH else "") + subject
    if reason: text += f"  ({reason})"
    self.out(text)

  def note(self ,tag ,text):
    """A line saying more of the action before it; not counted."""
    self.out(f"  {tag:<{TAG_WIDTH}}" + ("  " if len(tag) >= TAG_WIDTH else "") + text)

  def tally(self ,tag ,n=1):
    """Count an action that is not given a line of its own."""
    self.count[tag] = self.count.get(tag ,0) + n

  def error(self ,subject ,reason):
    self.count_of__error += 1
    self.out(f"  {'error':<{TAG_WIDTH}}{subject}  ({reason})")

  def say(self ,text):
    """A line of its own, such as how to undo what was done."""
    self.out(text)

  def is__progress_due(self):
    now = time.monotonic()
    if now - self.progress__last < PROGRESS__SECOND: return False
    self.progress__last = now
    return True

  def progress(self ,text):
    self.out(f"  {'...':<{TAG_WIDTH}}{text}")

  def summary(self ,list__extra=()):
    """
    Print the summary; list__extra holds (count ,text) lines to print after
    the counts. Returns 1 when an error was logged, otherwise 0.
    """
    self.out("summary:")
    for tag ,n in sorted(self.count.items()):
      if self.preview: tag = PREVIEW_TAG.get(tag ,tag)
      self.out(f"  {n:>10}  {tag}")
    for n ,text in list__extra:
      self.out(f"  {n:>10}  {text}")
    if self.count_of__error:
      self.out(f"  {self.count_of__error:>10}  errors")
    if self.preview:
      self.out("preview only: nothing was changed.")
    return 1 if self.count_of__error else 0
