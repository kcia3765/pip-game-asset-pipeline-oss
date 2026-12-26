# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline boundary regression tests. No downloaded or private assets required."""
import pathlib, sys, tempfile, unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
from security import validate_url, package_path, cache_lock, staged_file
class BoundaryTests(unittest.TestCase):
    def test_url_allowlist(self):
        self.assertEqual(validate_url("https://huggingface.co/api",initial=True),"https://huggingface.co/api")
        validate_url("https://cas-bridge.xethub.hf.co/file")
        for url in ("http://huggingface.co/api","https://example.invalid/file","https://huggingface.co.example.invalid/file","https://user@huggingface.co/","https://huggingface.co:444/"):
            with self.subTest(url=url),self.assertRaises(ValueError):validate_url(url)
    def test_local_paths(self):
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td).resolve()
            package_path(root,"asset/.metadata/LICENSE.txt")
            for path in ("../outside","/outside","C:/outside","a//b","a/../b","CON.txt","data."):
                with self.subTest(path=path),self.assertRaises(ValueError):package_path(root,path)
    def test_symlink(self):
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td).resolve()
            (root/"real").mkdir()
            try:(root/"sym").symlink_to(root/"real",target_is_directory=True)
            except OSError:self.skipTest("symlink privilege unavailable")
            with self.assertRaises(ValueError):package_path(root,"sym/file")
    def test_exclusive_lock(self):
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td).resolve()
            with cache_lock(root):
                self.assertTrue((root/".pipeline.lock").exists())
                with self.assertRaises(RuntimeError):
                    with cache_lock(root):pass
            self.assertFalse((root/".pipeline.lock").exists())
    def test_interrupted_write(self):
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td).resolve()
            with self.assertRaises(RuntimeError):
                with staged_file(root/"output") as temp:
                    temp.write_bytes(b"test")
                    raise RuntimeError("technical fixture: aborted")
            self.assertFalse(list(root.glob(".stage-*")))
            self.assertFalse((root/"output").exists())
if __name__=="__main__":unittest.main()
