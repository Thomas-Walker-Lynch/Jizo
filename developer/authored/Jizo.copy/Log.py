# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Log - the log a Jizo command or FI function prints of what it did.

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
  "linked": "would link" ,"unlinked": "would unlink" ,"deleted": "would delete" ,"restored": "would restore",
}


class Log:

  def __init__(self ,heading ,preview=False):
    self.preview = preview
    self.count = {}
    self.count_of__error = 0
    self.progress__last = time.monotonic()
    print(heading)

  def line(self ,tag ,subject ,reason=None):
    self.count[tag] = self.count.get(tag ,0) + 1
    if self.preview: tag = PREVIEW_TAG.get(tag ,tag)
    text = f"  {tag:<{TAG_WIDTH}}" + ("  " if len(tag) >= TAG_WIDTH else "") + subject
    if reason: text += f"  ({reason})"
    print(text)

  def note(self ,tag ,text):
    """A line saying more of the action before it; not counted."""
    print(f"  {tag:<{TAG_WIDTH}}" + ("  " if len(tag) >= TAG_WIDTH else "") + text)

  def tally(self ,tag ,n=1):
    """Count an action that is not given a line of its own."""
    self.count[tag] = self.count.get(tag ,0) + n

  def error(self ,subject ,reason):
    self.count_of__error += 1
    print(f"  {'error':<{TAG_WIDTH}}{subject}  ({reason})")

  def is__progress_due(self):
    now = time.monotonic()
    if now - self.progress__last < PROGRESS__SECOND: return False
    self.progress__last = now
    return True

  def progress(self ,text):
    print(f"  {'...':<{TAG_WIDTH}}{text}" ,flush=True)

  def summary(self ,list__extra=()):
    """
    Print the summary; list__extra holds (count ,text) lines to print after
    the counts. Returns 1 when an error was logged, otherwise 0.
    """
    print("summary:")
    for tag ,n in sorted(self.count.items()):
      if self.preview: tag = PREVIEW_TAG.get(tag ,tag)
      print(f"  {n:>10}  {tag}")
    for n ,text in list__extra:
      print(f"  {n:>10}  {text}")
    if self.count_of__error:
      print(f"  {self.count_of__error:>10}  errors")
    if self.preview:
      print("preview only: nothing was changed.")
    return 1 if self.count_of__error else 0
