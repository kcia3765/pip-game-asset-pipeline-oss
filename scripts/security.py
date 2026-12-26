# SPDX-License-Identifier: GPL-3.0-or-later
"""Fail-closed path and URL checks for a dedicated, trusted-writer workspace."""
import contextlib, os, pathlib, re, stat, tempfile, urllib.parse, urllib.request
HF_ROOTS = ("huggingface.co", "hf.co")
def validate_url(url, *, initial=False):
    u=urllib.parse.urlsplit(url)
    host=(u.hostname or "").lower()
    if u.scheme!="https" or u.username or u.password or u.port not in (None,443) or u.fragment:
        raise ValueError("HTTPS URL without credentials, fragment or custom port required")
    if initial and host!="huggingface.co":
        raise ValueError("initial request must use huggingface.co")
    if not any(host==d or host.endswith("."+d) for d in HF_ROOTS):
        raise ValueError("unapproved redirect host")
    return url
class ApprovedRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        validate_url(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)
def open_approved(url,timeout):
    validate_url(url,initial=True)
    opener=urllib.request.build_opener(ApprovedRedirect())
    return opener.open(urllib.request.Request(url,headers={"User-Agent":"PIPGameAssetPipeline/0.2"}),timeout=timeout)
def package_path(root,relative):
    """Reject absolute paths, drive paths, traversal and any existing symlink/junction."""
    if not isinstance(relative,str) or not relative or not re.fullmatch(r"[A-Za-z0-9._/ -]+",relative):
        raise ValueError("unsupported package path")
    parts=relative.split("/")
    if any(x in ("",".","..") or x.endswith((' ','.')) or re.fullmatch(r'(?i)(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?',x) for x in parts):
        raise ValueError("unsafe package path")
    root=pathlib.Path(root).absolute()
    # A dedicated filesystem path must not include symlinks/reparse points.
    current=pathlib.Path(root.anchor)
    for part in list(root.parts[1:])+parts:
        current=current/part
        try:
            st=current.lstat()
            if stat.S_ISLNK(st.st_mode) or getattr(st,"st_file_attributes",0)&0x400:
                raise ValueError("symbolic link/reparse point denied")
        except FileNotFoundError:
            pass
    if not current.resolve().is_relative_to(root.resolve()):
        raise ValueError("path outside workspace")
    return current.resolve()
@contextlib.contextmanager
def cache_lock(root):
    root=pathlib.Path(root).absolute()
    lock=package_path(root,".pipeline.lock")
    root.mkdir(parents=True,exist_ok=True)
    try:
        fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    except FileExistsError as e:
        raise RuntimeError("cache in use or stale lock; inspect before manual removal") from e
    try:
        os.close(fd)
        yield
    finally:
        lock.unlink(missing_ok=True)
@contextlib.contextmanager
def staged_file(target):
    """Unique temporary file and cleanup; caller verifies then replaces target."""
    target=pathlib.Path(target)
    target.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix=".stage-",dir=target.parent)
    os.close(fd)
    path=pathlib.Path(name)
    try:
        yield path
    finally:
        path.unlink(missing_ok=True)
