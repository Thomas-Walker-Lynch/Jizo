# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Shell - a Python prompt on a symbol table tree and a session database.

The shell builds a symbol table tree, opens a session, runs the init
functions, and gives the person a Python prompt. Nothing here knows of any
one program.

The tree. Its root holds a child table for each program loaded: Shell, the
shell's own functions, always first; Unix, the Unix commands as functions,
a place held for them for now; then each program named with an FI argument,
built from its package or module (see Shell·SymbolTable), such as Archive. A symbol
is addressed by a list of symbols from the root, ['Archive' ,'Storage' ,'mount'].

Scope. The prompt searches its names in this order:

  1. local, the prompt's own table: what the person binds at the prompt.
     It is not kept: everything that must survive an interruption is in
     the session database.
  2. each symbol table on the scope list, in order; at the start the list
     holds ['Shell'], then the root, [], so each program's table is seen by
     its name: Archive.Storage.mount(...).
  3. Python's builtins.

A table on the scope list has its bindings, and its child tables, visible at
the prompt by their bare names. Python's dot is the namespace operator at
the prompt, so a child table appears there as an object whose entries are
reached with it: Scope.insert(...). Changing the scope list updates what the
prompt sees; a name the person has bound in local is left as they bound it.

The session. The shell's first argument is the session directory, made with
the session command. Each loaded module with an init function has it called
with the connection to the session database, in the order the modules were
loaded, so a program adds and checks its tables; the init functions named
on the command line are run after them, then the prompt starts.
"""

import builtins ,code ,difflib ,functools ,inspect ,os ,pydoc ,sys ,textwrap ,traceback

import Shell·SymbolTable as ST
import Shell·Session as SS
import Version

DIRPA__FI_SHELL = os.path.join(os.path.dirname(os.path.realpath(__file__)) ,"FI" ,"Shell")
FPA__FI_UNIX = os.path.join(os.path.dirname(os.path.realpath(__file__)) ,"FI" ,"Unix.py")


class ShellError(Exception):
  pass

class EntryError(ShellError ,AttributeError):
  """A table has no entry by the name looked up. It is an AttributeError too, so Python's getattr and hasattr work on a table."""
  pass

LIST__ERROR = (ShellError ,ST.SymbolTableError ,SS.SessionError ,TypeError ,ValueError ,OSError)


def reported__make(list__error):
  """
  A decorator that prints an error of the kinds in list__error as one line,
  in place of a traceback, and returns None.
  """
  def reported(function):
    @functools.wraps(function)
    def call(*argument ,**keyword):
      try:
        return function(*argument ,**keyword)
      except list__error as error:
        builtins.print(f"error: {error}")
        return None
    return call
  return reported

reported = reported__make(LIST__ERROR)


# --------------------------------------------------------------------------------
# the state of the running shell

root = ST.SymbolTable("")
local = {"__builtins__": builtins ,"__name__": "__shell__"}
list__scope = []
# each name the scope put in local, and the value it put there
projected = {}
session = None


# --------------------------------------------------------------------------------
# what a table looks like at the prompt

class TableView:
  """A symbol table as the prompt sees it: its bindings and child tables are reached with Python's dot."""

  __slots__ = ("_table",)

  def __init__(self ,table):
    object.__setattr__(self ,"_table" ,table)

  def __getattr__(self ,name):
    table = object.__getattribute__(self ,"_table")
    if name in table.binding: return table.binding[name]
    child = table.child__of(name)
    if child is not None: return TableView(child)
    if name.startswith("__"):
      # Python's own look-ups, such as help's and readline's, ask for these; a table has none
      raise AttributeError(name)
    list__entry = sorted(list(table.binding) + [c.name for c in table.child])
    near = difflib.get_close_matches(name ,list__entry ,n=1)
    raise EntryError(f"{table.address__text()} has no entry {name}" + (f" (nearest: {near[0]})" if near else "")
                     + f"; its entries: {', '.join(list__entry)}")

  def __setattr__(self ,name ,value):
    raise ShellError(f"bind through a reference: reference({object.__getattribute__(self ,'_table').address() + [name]}).write(...)")

  def __dir__(self):
    table = object.__getattribute__(self ,"_table")
    return sorted(list(table.binding) + [c.name for c in table.child])

  def __repr__(self):
    return f"<symbol table {object.__getattribute__(self ,'_table').address__text()}>"

  def __address__(self):
    "the table's address: how a function given the table, in place of an address, finds it"
    return object.__getattribute__(self ,"_table").address()


def project():
  """
  Make local show the tables on the scope list: take out what the scope put
  there before, and put in each table's bindings and child tables, the
  first table on the list taking a name before later ones. A name the
  person has bound in local is not touched. Returns the names left alone.
  """
  for name ,value in projected.items():
    if local.get(name) is value: del local[name]
  projected.clear()
  skipped = []
  for address in list__scope:
    table = ST.table__at(root ,address)
    entry = list(table.binding.items()) + [(c.name ,TableView(c)) for c in table.child]
    for name ,value in entry:
      if name in projected: continue
      if name in local:
        skipped.append(name)
        continue
      local[name] = value
      projected[name] = value
  return skipped


# --------------------------------------------------------------------------------
# scope

def scope__insert(position ,address):
  """
  Put the table at address on the scope list at position, counted from 0;
  a negative position counts from the end of the list it makes, so -1 puts
  it last.
  """
  address = ST.address__check(address)
  ST.table__at(root ,address)
  if address in list__scope:
    raise ShellError(f"{ST.address__text(address)} is in scope already")
  position = int(position)
  if position < 0: position = len(list__scope) + 1 + position
  if not 0 <= position <= len(list__scope):
    raise ShellError(f"position {position} is outside the scope list, which has {len(list__scope)} entries")
  list__scope.insert(position ,address)
  skipped = project()
  table = ST.table__at(root ,address)
  name__table = list(table.binding) + [c.name for c in table.child]
  hidden = [n for n in name__table if hasattr(builtins ,n) and projected.get(n) is not None]
  builtins.print(f"in scope: {ST.address__text(address)}, at position {position}")
  skipped = sorted(set(skipped) & set(name__table))
  if skipped:
    builtins.print(f"  bound in local, left as bound: {', '.join(skipped)}")
  if hidden:
    builtins.print(f"  these now hide Python's builtins of the same name: {', '.join(hidden)}")

def scope__delete(address):
  """Take the table at address off the scope list."""
  address = ST.address__check(address)
  if address not in list__scope:
    raise ShellError(f"{ST.address__text(address)} is not in scope")
  list__scope.remove(address)
  project()
  builtins.print(f"out of scope: {ST.address__text(address)}")

def scope__list():
  """The scope list, searched first to last, after local."""
  return [list(a) for a in list__scope]

def scope__print():
  builtins.print("  local     the prompt's own table")
  for position ,address in enumerate(list__scope):
    builtins.print(f"  {position:<8}  {ST.address__text(address)}")


# --------------------------------------------------------------------------------
# references, and copy

class Reference:
  """
  A reference to the binding at an address. Its read end copies the bound
  value out, its write end copies a value in, and apply calls the function
  bound there.
  """

  def __init__(self ,address):
    self.address = ST.address__check(address)
    if not self.address:
      raise ShellError("the root is not a binding; give the address of a symbol")
    ST.table__at(root ,self.address[:-1])

  def read(self):
    kind ,table ,symbol = ST.entry__at(root ,self.address)
    return table.binding[symbol] if kind == "binding" else TableView(table)

  def write(self ,value):
    table = ST.table__at(root ,self.address[:-1])
    symbol = self.address[-1]
    if table.child__of(symbol) is not None:
      raise ShellError(f"{ST.address__text(self.address)} is a symbol table; a binding cannot replace it")
    table.binding[symbol] = value
    project()

  def apply(self ,*argument ,**keyword):
    value = self.read()
    if not callable(value):
      raise ShellError(f"{ST.address__text(self.address)} is not bound to a function")
    return value(*argument ,**keyword)

  def __repr__(self):
    return f"reference({self.address!r})"

def copy(address__read ,address__write):
  """Copy the binding at address__read to address__write."""
  kind ,_ ,_ = ST.entry__at(root ,address__read)
  if kind != "binding":
    raise ShellError(f"{ST.address__text(address__read)} is a symbol table; copy copies a binding")
  Reference(address__write).write(Reference(address__read).read())


# --------------------------------------------------------------------------------
# the tree's structure

def table__make(address):
  """Make an empty symbol table at address."""
  address = ST.address__check(address)
  if not address:
    raise ShellError("the root exists already")
  parent = ST.table__at(root ,address[:-1])
  parent.child__add(ST.SymbolTable(address[-1]))
  project()

def delete(address):
  """Delete the binding, or the symbol table with everything below it, at address."""
  address = ST.address__check(address)
  kind ,table ,symbol = ST.entry__at(root ,address)
  if kind == "binding":
    del table.binding[symbol]
  else:
    if table is root:
      raise ShellError("the root cannot be deleted")
    table.parent.child.remove(table)
    for a in [a for a in list__scope if a[:len(address)] == address]:
      list__scope.remove(a)
  project()

def symbol(address=()):
  """The symbols bound in the table at address, the root when not given."""
  return sorted(ST.table__at(root ,address).binding)

def child(address=()):
  """The names of the child tables of the table at address, the root when not given."""
  return [c.name for c in ST.table__at(root ,address).child]

def summary(value):
  "a function's first paragraph of help, as one line; a value's text, cut short"
  if callable(value):
    doc = getattr(value ,"__doc__" ,None)
    if not doc or not doc.strip(): return ""
    return " ".join(doc.strip().split("\n\n")[0].split())
  text = repr(value)
  return text if len(text) <= 60 else text[:57] + "..."

def signature__text(value):
  "a function's arguments, as they are written in a call: (position ,address); '' when they cannot be found"
  try:
    text = str(inspect.signature(value))
  except (TypeError ,ValueError):
    return ""
  return text.replace(", " ," ,")

WIDTH__TREE = 80     # the columns the tree is printed in
COLUMN__SUMMARY = 26 # where each entry's summary begins

def label__lines(indent ,name ,signature):
  """
  The lines of an entry's name and arguments, starting at indent: one, or,
  when it is wider than the tree, broken after an argument, each line after
  the first indented under the first argument.
  """
  if len(indent) + len(name) + len(signature) <= WIDTH__TREE or not signature:
    return [indent + name + signature]
  continuation = " " * (len(indent) + len(name) + 1)
  part = signature.split(" ,")
  lines ,current = [] ,indent + name + part[0]
  for p in part[1:]:
    # room for the part, and for the ' ,' that ends the line when another part follows
    if len(current) + 2 + len(p) + 2 > WIDTH__TREE:
      lines.append(current + " ,")
      current = continuation + p
    else:
      current += " ," + p
  lines.append(current)
  return lines

def entry__lines(indent ,label ,text):
  """
  An entry: its label lines, then text wrapped to the tree's width in the
  summary column, starting on the label's last line when that leaves room.
  """
  lines = list(label)
  if not text: return lines
  wrapped = textwrap.wrap(text ,WIDTH__TREE - COLUMN__SUMMARY) or [""]
  if len(lines[-1]) + 2 <= COLUMN__SUMMARY:
    lines[-1] = f"{lines[-1]:<{COLUMN__SUMMARY}}{wrapped[0]}"
    wrapped = wrapped[1:]
  lines += [" " * COLUMN__SUMMARY + w for w in wrapped]
  return lines

def tree__print(address=() ,depth=None ,out=builtins.print):
  """
  Write, through out, the tree below the table at address, the root when not
  given, to depth levels: each function with its arguments, and its help's
  first paragraph, in 80 columns, wrapped lines indented under their entry.
  """
  table = ST.table__at(root ,address)
  out(table.address__text())
  def walk(table ,level):
    indent = "  " * level
    for name ,value in sorted(table.binding.items()):
      label = label__lines(indent ,name ,signature__text(value) if callable(value) else "")
      for l in entry__lines(indent ,label ,summary(value)): out(l)
    for c in table.child:
      out(f"{indent}{c.name}  (table)")
      if depth is None or level < depth: walk(c ,level + 1)
  walk(table ,1)

def find(name):
  """The address of each binding or table named name."""
  found = []
  def walk(table):
    if name in table.binding: found.append(table.address() + [name])
    for c in table.child:
      if c.name == name: found.append(c.address())
      walk(c)
  walk(root)
  return found


# --------------------------------------------------------------------------------
# help

TEXT__HELP = """\
The shell: a Python prompt on a symbol table tree and a session database.

  SymbolTable.print_tree()    print the symbol table tree
  SymbolTable.print_tree(['Archive'] ,1)
                              print the tree below Archive, one level deep
  Scope.print()               print the scope list; local is searched first
  Scope.insert(-1 ,['Archive' ,'Storage'])
                              put Archive's Storage table in scope, last; its
                              functions are then called by their bare names
  Scope.delete(['Archive' ,'Storage'])
                              take it out of scope
  SymbolTable.reference(['Archive' ,'Storage' ,'mount']).apply(...)
                              call a function through its address
  Database.list()             the tables of the session database
  Database.print('Jizo__variable')
                              print a table of the session database
  version()                   Jizo's version and the last pass applied, as v0.1.48
  help(<object>)              Python's help on an object, such as a function
  help(['Shell' ,'Scope' ,'insert'])
                              help on what is at an address: a function's help,
                              or a table's tree, as help(Shell.Scope) gives too

What you bind at the prompt is kept in local, and lost when the shell ends;
everything that must survive an interruption is in the session database.
"""

def version():
  """Print Jizo's version and the number of the last pass applied, as v0.1.48: the version 0.1, with pass 48."""
  builtins.print(f"Jizo {Version.text()}")

def help(value=None):
  """
  Print the shell's help. Given a table, or the address of one, print its
  tree, each function with its arguments; given the address of a binding,
  Python's help on what is bound there; given anything else, Python's help on it.
  """
  if value is None:
    builtins.print(TEXT__HELP ,end="")
    return
  if isinstance(value ,TableView):
    tree__print(value ,1)
    return
  if isinstance(value ,(list ,tuple)) and value and all(isinstance(s ,str) for s in value):
    kind ,table ,symbol = ST.entry__at(root ,value)
    if kind == "table": tree__print(value ,1)
    else: pydoc.help(table.binding[symbol])
    return
  pydoc.help(value)


# --------------------------------------------------------------------------------
# starting

# the modules that come with the shell, in the FI directory beside this file
DIRPA__FI = os.path.join(os.path.dirname(os.path.realpath(__file__)) ,"FI")

def dirpa__fi_path():
  """The directories of FI_PATH, in order, then the FI directory that comes with the shell."""
  list__dirpa = [p for p in os.environ.get("FI_PATH" ,"").split(":") if p]
  return list__dirpa + ([DIRPA__FI] if DIRPA__FI not in list__dirpa else [])

def start(dirp__session ,list__fi ,list__init):
  """
  Build the tree, open the session, run the init functions, and put Shell in
  scope. list__fi holds names, searched on FI_PATH, or paths of a package
  directory or module file; list__init holds dotted addresses, Mine.start.
  Raises ShellError when the shell cannot start.
  """
  global session
  list__module = []
  ST.tree__build("Shell" ,DIRPA__FI_SHELL ,root ,list__module)
  ST.tree__build("Unix" ,FPA__FI_UNIX ,root ,list__module)
  for each in list__fi:
    if "/" in each:
      path = os.path.realpath(each)
      if not os.path.exists(path):
        raise ShellError(f"FI {each}: no such package or module")
      name = os.path.basename(path.rstrip("/"))
      if name.endswith(".py"): name = name[:-3]
    else:
      path = ST.source__find(each ,dirpa__fi_path())
      if path is None:
        raise ShellError(f"FI {each}: no package {each} or module {each}.py on FI_PATH, nor in {DIRPA__FI}")
      name = each
    ST.tree__build(name ,path ,root ,list__module)
  session = SS.Session(dirp__session)
  try:
    session.check()
    for table ,module in list__module:
      init = vars(module).get("init")
      if callable(init): init(session.connection)
    for each in list__init:
      Reference(each.split(".")).apply()
  except BaseException:
    session.close()
    session = None
    raise
  list__scope.append(["Shell"])
  list__scope.append([])
  project()

def stop():
  global session
  if session is not None:
    session.close()
    session = None

def name__hint(name):
  "where a name not defined at the prompt is in the tree, as a hint, or ''"
  list__address = find(name)
  if not list__address: return ""
  text = " or ".join(ST.address__text(a) for a in list__address)
  return f"; it is at {text}: reach it through its table, or put the table in scope"

class Console(code.InteractiveConsole):
  """
  The prompt. An error of the shell's own, such as an entry a table does not
  have, is one line; so is an error in the line typed itself, whose
  traceback would show nothing but that line. An error from inside a
  function keeps its traceback, as it is a fault in the code.
  """

  def showtraceback(self):
    _ ,error ,tb = sys.exc_info()
    if isinstance(error ,(ShellError ,ST.SymbolTableError)):
      builtins.print(f"error: {error}")
      return
    list__frame = [f for f in traceback.extract_tb(tb) if f.filename != code.__file__]
    if list__frame and all(f.filename == "<console>" for f in list__frame):
      hint = name__hint(error.name) if isinstance(error ,NameError) and getattr(error ,"name" ,None) else ""
      builtins.print(f"error: {type(error).__name__}: {error}{hint}")
      return
    super().showtraceback()

def prompt__run():
  """Run the prompt until it is left."""
  try:
    import readline  # line editing and history at the prompt
  except ImportError:
    pass
  builtins.print(f"Jizo {Version.text()}, shell on the session {session.dirpa}; help() for help")
  Console(locals=local).interact(banner="" ,exitmsg="shell closed")
