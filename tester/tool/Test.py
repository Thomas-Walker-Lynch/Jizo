# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
Test - what the tests of the tester role share: running the role's commands and
Jizo's shell, fresh faux devices with a test's own files added, reading a
variable from the session database, and the checks and command line of a
test. A test imports it from its own directory, tester/tool.
"""

import hashlib ,importlib.machinery ,importlib.util ,os ,re ,shutil ,sqlite3 ,stat ,subprocess ,sys
from pathlib import Path


class TestError(Exception):
  pass


def dirpa__tester():
  repo_home = os.environ.get("REPO_HOME")
  if not repo_home:
    raise TestError("REPO_HOME is not set; enter the tester role with ./setup tester")
  return Path(os.path.realpath(repo_home)) / "tester"

def procedure():
  "test_procedure, as a module: its shell lines, and its snapshot"
  path = str(dirpa__tester() / "tool" / "test_procedure")
  loader = importlib.machinery.SourceFileLoader("test_procedure" ,path)
  module = importlib.util.module_from_spec(importlib.util.spec_from_loader("test_procedure" ,loader))
  loader.exec_module(module)
  return module

def command(*argument ,input=None):
  "run a command of the tester role; its output; refused when it fails"
  result = subprocess.run(list(argument) ,input=input ,capture_output=True ,text=True ,cwd=dirpa__tester())
  if result.returncode != 0:
    raise TestError(f"{' '.join(argument)} failed:\n{result.stdout}{result.stderr}")
  return result.stdout + result.stderr

def shell(text):
  "run the lines of text at Jizo's shell prompt; the shell's output"
  return command("Jizo_start" ,input=text)

def db():
  "the session database, to read"
  return sqlite3.connect(dirpa__tester() / "data" / "mnt" / "Jizo" / "faux_corpus" / "home"
                         / "Jizo_archive-tool_data" / "session.sqlite3" ,timeout=30)

def is__clean(said):
  return "error:" not in said and "Traceback" not in said

def file__write(path ,content):
  path = Path(path)
  path.parent.mkdir(parents=True ,exist_ok=True)
  path.write_bytes(content)

def members(name):
  "the members of the variable, each a list of parts, each a list of (storage name ,path as text)"
  connection = sqlite3.connect(dirpa__tester() / "data" / "mnt" / "Jizo" / "faux_corpus" / "home"
                               / "Jizo_archive-tool_data" / "session.sqlite3")
  found = {}
  for member ,part ,storage ,path in connection.execute(
      "SELECT e.member ,e.part ,s.name ,n.path FROM Jizo__element e JOIN Jizo__node n ON n.id = e.node"
      " JOIN Jizo__storage s ON s.id = n.storage JOIN Jizo__variable v ON v.id = e.variable"
      " WHERE v.name = ? ORDER BY e.member ,e.position" ,(name,)):
    list__part = found.setdefault(member ,[])
    while len(list__part) <= part: list__part.append([])
    list__part[part].append((storage ,bytes(path).decode("utf-8" ,"backslashreplace")))
  connection.close()
  return [found[m] for m in sorted(found)]

def snapshot(dirpa ,skip=None):
  """
  Each node under dirpa, by its path relative to dirpa as bytes: a regular
  file's content digest, a symbolic link's target, or the kind of node.
  Symbolic links are not followed; a directory named skip is left out.
  """
  root = os.fsencode(dirpa)
  found = {}
  for d ,list__dir ,list__file ,fd in os.fwalk(root ,follow_symlinks=False):
    if skip is not None:
      list__dir[:] = [n for n in list__dir if n != os.fsencode(skip)]
    for name in list__dir + list__file:
      path = os.path.relpath(d + b"/" + name ,root)
      s = os.lstat(name ,dir_fd=fd)
      if stat.S_ISREG(s.st_mode):
        with open(os.open(name ,os.O_RDONLY ,dir_fd=fd) ,"rb") as f:
          found[path] = "file " + hashlib.sha256(f.read()).hexdigest()
      elif stat.S_ISLNK(s.st_mode): found[path] = "link " + os.fsdecode(os.readlink(name ,dir_fd=fd))
      elif stat.S_ISDIR(s.st_mode): found[path] = "directory"
      else: found[path] = "other"
  return found

# the commands a test runs by name, and the consumer directory each is to come from
LIST__COMMAND__CONSUMER = (("mount" ,"privileged") ,("unmount" ,"privileged") ,("Jizo" ,"unprivileged")
                           ,("session_Archive" ,"unprivileged"))

def PATH__check():
  """
  Raise TestError unless each command a test runs by name is found on PATH in
  the checkout's consumer directory. A shell entered in the tester role keeps
  the PATH its setup gave it; after the commands move, or with the role not
  entered, a name such as mount finds the system's command instead.
  """
  dirpa__consumer = dirpa__tester().parent / "consumer"
  for name ,dirname in LIST__COMMAND__CONSUMER:
    fpa__expected = dirpa__consumer / dirname / name
    found = shutil.which(name)
    if found is None or Path(os.path.realpath(found)) != fpa__expected:
      raise TestError(f"{name} on PATH is {found or 'not found'}, not {fpa__expected}; this shell's PATH"
                      " is not the tester role's as it is now: leave the shell, and enter the role again"
                      " with ./setup tester")

def setup(fixture ,large=False):
  """
  fresh faux devices, with a 2 GiB file in each when large, fixture(device
  directory) run on them before they are mounted, the retired archive read-only, and a
  session
  """
  command("data_clecate" ,"run")
  command("faux_device" ,"make" ,*(["large"] if large else []))
  fixture(dirpa__tester() / "data" / "dev" / "mapper")
  command("mount" ,"test" ,"faux_corpus")
  command("mount" ,"test" ,"faux_retired" ,"read-only")
  command("session_Archive" ,"test" ,"make" ,"/mnt/Jizo/faux_corpus")

def retired__read_write():
  command("unmount" ,"test" ,"faux_retired")
  command("mount" ,"test" ,"faux_retired")


class Check:
  def __init__(self):
    self.count = {"PASS": 0 ,"FAIL": 0}
  def __call__(self ,text ,is__true ,detail=""):
    result = "PASS" if is__true else "FAIL"
    self.count[result] += 1
    print(f"  {result}  {text}" + (f"\n        {detail}" if detail and not is__true else ""))
  def summary(self):
    print(f"summary: {self.count['PASS']} passed, {self.count['FAIL']} failed")
    return 0 if self.count["FAIL"] == 0 else 1


def CLI(name ,doc ,test ,argv=None):
  if argv is None: argv = sys.argv[1:]
  if not argv or argv[0] in ("help" ,"-h" ,"--help"):
    print(doc.strip())
    return 0
  if argv != ["run"]:
    print(f"Error: run {name} with no arguments for its usage" ,file=sys.stderr)
    return 2
  try:
    PATH__check()
    return test()
  except TestError as error:
    print(f"Error: {error}" ,file=sys.stderr)
    return 1
  finally:
    # the test data is clecated whatever happened, so no view is left mounted
    subprocess.run(["data_clecate" ,"run"] ,capture_output=True ,cwd=dirpa__tester())
