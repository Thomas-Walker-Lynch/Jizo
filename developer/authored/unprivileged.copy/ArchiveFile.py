# -*- mode: python; coding: utf-8; python-indent-offset: 2; indent-tabs-mode: nil -*-
"""
ArchiveFile - reading and writing the archive files Jizo looks into: zip,
and tar, plain or compressed with gzip, bzip2 or xz.

An archive is known by its file name's suffix, LIST__SUFFIX, and must open
as that format. A document that is a zip inside, such as .docx, .odt, .epub
or .jar, is not an archive here: its parts mean nothing apart.

A member is described by a Member: its name, as the bytes the archive
holds, its type, 'file', 'directory', 'link' (symbolic), 'hardlink' or
'other', its mode bits and modification time, its length, and what each
format keeps besides: zip's date and time, external attributes and
compression, tar's owner. list__member yields each member with a stream of
its content, for a file. Writing gives a member the same description, so an
archive written again from its members holds the same names, content and
metadata, though not, in general, the same bytes: the compression differs.

A member's node is the archive's node path, then '//', then the member's
name: '//' is in no path a file system gives, so the node of a member is
never taken for a file's.
"""

import calendar ,os ,posixpath ,stat ,tarfile ,time ,zipfile

MARK__MEMBER = b"//"

# suffix -> format, longest first
LIST__SUFFIX = [
  (b".tar.gz" ,"tar.gz") ,(b".tar.bz2" ,"tar.bz2") ,(b".tar.xz" ,"tar.xz")
  ,(b".tgz" ,"tar.gz") ,(b".tbz2" ,"tar.bz2") ,(b".tbz" ,"tar.bz2") ,(b".txz" ,"tar.xz")
  ,(b".tar" ,"tar") ,(b".zip" ,"zip")
]
MODE__TAR_WRITE = {"tar": "w" ,"tar.gz": "w:gz" ,"tar.bz2": "w:bz2" ,"tar.xz": "w:xz"}
BYTE__CHUNK = 1 << 20


class ArchiveError(Exception):
  pass


class Member:
  def __init__(self ,name ,type ,mode ,modified ,length ,linkname=None ,zip__date_time=None ,zip__external_attr=None
               ,zip__compression=None ,tar__uid=None ,tar__gid=None ,tar__uname=None ,tar__gname=None ,tar__type=None):
    self.name ,self.type ,self.mode ,self.modified ,self.length = name ,type ,mode ,modified ,length
    self.linkname = linkname
    self.zip__date_time ,self.zip__external_attr ,self.zip__compression = zip__date_time ,zip__external_attr ,zip__compression
    self.tar__uid ,self.tar__gid ,self.tar__uname ,self.tar__gname = tar__uid ,tar__gid ,tar__uname ,tar__gname
    self.tar__type = tar__type

  def path(self):
    "the member's name as a path below the archive: no leading / or ./, no empty or . components; none for one that climbs out"
    part = [p for p in self.name.split(b"/") if p not in (b"" ,b".")]
    if b".." in part: return None
    return b"/".join(part) or None


def format__of(name):
  "the archive format of the file name (bytes), or None"
  lower = name.lower()
  for suffix ,format in LIST__SUFFIX:
    if lower.endswith(suffix) and len(lower) > len(suffix): return format
  return None


# --------------------------------------------------------------------------------
# zip

def zip__name_bytes(info):
  return info.filename.encode("utf-8" if info.flag_bits & 0x800 else "cp437" ,"surrogateescape")

def zip__date_time_int(date_time):
  y ,mo ,d ,h ,mi ,s = date_time
  return ((((y * 100 + mo) * 100 + d) * 100 + h) * 100 + mi) * 100 + s

def zip__date_time_tuple(n):
  s ,n = n % 100 ,n // 100
  mi ,n = n % 100 ,n // 100
  h ,n = n % 100 ,n // 100
  d ,n = n % 100 ,n // 100
  mo ,y = n % 100 ,n // 100
  return (y ,mo ,d ,h ,mi ,s)

def zip__member(info):
  attr = info.external_attr >> 16
  is__unix = info.create_system == 3 and attr != 0
  # a zip may give the permission bits with no file type, as Python's zipfile does: that is a regular file
  is__typed = is__unix and stat.S_IFMT(attr) != 0
  if info.is_dir(): type = "directory"
  elif is__typed and stat.S_ISLNK(attr): type = "link"
  elif is__typed and not stat.S_ISREG(attr): type = "other"
  else: type = "file"
  mode = stat.S_IMODE(attr) if is__unix else (0o755 if type == "directory" else 0o644)
  try:
    modified = int(time.mktime(info.date_time + (0 ,0 ,-1))) * 1_000_000_000
  except (OverflowError ,ValueError):
    modified = 0
  return Member(zip__name_bytes(info) ,type ,mode ,modified ,info.file_size ,zip__date_time=zip__date_time_int(info.date_time)
                ,zip__external_attr=info.external_attr ,zip__compression=info.compress_type)


# --------------------------------------------------------------------------------
# tar

def tar__member(ti):
  if ti.isreg(): type = "file"
  elif ti.isdir(): type = "directory"
  elif ti.issym(): type = "link"
  elif ti.islnk(): type = "hardlink"
  else: type = "other"
  return Member(os.fsencode(ti.name) ,type ,ti.mode ,int(ti.mtime) * 1_000_000_000 ,ti.size if ti.isreg() else 0
                ,linkname=os.fsencode(ti.linkname) if ti.linkname else None
                ,tar__uid=ti.uid ,tar__gid=ti.gid ,tar__uname=ti.uname ,tar__gname=ti.gname ,tar__type=ti.type)


# --------------------------------------------------------------------------------
# reading

def list__member(fpa ,format):
  """
  Yield (Member ,stream) for each member of the archive at fpa, in the
  archive's order: stream a readable binary file of a file member's content,
  to be read before the next member is asked for, otherwise None. A link's
  target, in zip its content, is in Member.linkname. Refused with
  ArchiveError when the archive cannot be read.
  """
  try:
    if format == "zip":
      with open(fpa ,"rb") as f ,zipfile.ZipFile(f) as archive:
        for info in archive.infolist():
          member = zip__member(info)
          if member.type == "link":
            member.linkname = archive.read(info)
            yield member ,None
          elif member.type == "file":
            with archive.open(info) as stream:
              yield member ,stream
          else:
            yield member ,None
    else:
      with open(fpa ,"rb") as f ,tarfile.open(fileobj=f ,mode="r|*") as archive:
        for ti in archive:
          member = tar__member(ti)
          if member.type == "file":
            stream = archive.extractfile(ti)
            yield member ,stream
          else:
            yield member ,None
  except (zipfile.BadZipFile ,zipfile.LargeZipFile ,tarfile.TarError ,EOFError ,RuntimeError ,NotImplementedError ,ValueError) as error:
    # RuntimeError: an encrypted zip member; NotImplementedError: a compression this Python lacks
    raise ArchiveError(f"it cannot be read as {format}: {error}")


# --------------------------------------------------------------------------------
# writing

class Writer:
  """An archive of format being written to fpa; member__add adds each member, in order, then close."""

  def __init__(self ,fpa ,format):
    self.format = format
    self.file = open(fpa ,"wb")
    try:
      if format == "zip":
        self.archive = zipfile.ZipFile(self.file ,"w" ,allowZip64=True)
      else:
        self.archive = tarfile.open(fileobj=self.file ,mode=MODE__TAR_WRITE[format] ,format=tarfile.PAX_FORMAT)
    except BaseException:
      self.file.close()
      raise

  def member__add(self ,member ,stream=None):
    "add member, reading a file's content, member.length bytes, from stream"
    if self.format == "zip":
      name = member.name.decode("utf-8" ,"surrogateescape")
      info = zipfile.ZipInfo(name ,date_time=zip__date_time_tuple(member.zip__date_time)
                             if member.zip__date_time else time.localtime(member.modified // 1_000_000_000)[:6])
      info.external_attr = member.zip__external_attr if member.zip__external_attr is not None else (member.mode << 16)
      info.compress_type = member.zip__compression if member.zip__compression is not None else zipfile.ZIP_DEFLATED
      if member.type == "link":
        info.create_system = 3
        self.archive.writestr(info ,member.linkname or b"")
      elif member.type == "file":
        with self.archive.open(info ,"w" ,force_zip64=member.length >= zipfile.ZIP64_LIMIT) as target:
          copy(stream ,target ,member.length)
      else:
        self.archive.writestr(info ,b"")
    else:
      ti = tarfile.TarInfo(os.fsdecode(member.name))
      ti.mode = member.mode
      ti.mtime = member.modified // 1_000_000_000
      ti.uid ,ti.gid = member.tar__uid or 0 ,member.tar__gid or 0
      ti.uname ,ti.gname = member.tar__uname or "" ,member.tar__gname or ""
      ti.type = member.tar__type or {"file": tarfile.REGTYPE ,"directory": tarfile.DIRTYPE ,"link": tarfile.SYMTYPE
                                     ,"hardlink": tarfile.LNKTYPE}.get(member.type ,tarfile.REGTYPE)
      if member.linkname is not None: ti.linkname = os.fsdecode(member.linkname)
      if member.type == "file":
        ti.size = member.length
        self.archive.addfile(ti ,stream)
      else:
        ti.size = 0
        self.archive.addfile(ti)

  def close(self):
    try:
      self.archive.close()
    finally:
      self.file.close()

def copy(source ,target ,length):
  "copy length bytes from source to target; refused when source holds fewer"
  left = length
  while left > 0:
    chunk = source.read(min(left ,BYTE__CHUNK))
    if not chunk: raise ArchiveError("a member's content is shorter than its length")
    target.write(chunk)
    left -= len(chunk)
