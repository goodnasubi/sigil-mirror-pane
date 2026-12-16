import os
import tempfile
import unittest
from pathlib import Path

from kagami import MAX_BYTES, ViewerError, layout
from viewer import read_link


class LinkTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "docs"
        (self.root / "sub").mkdir(parents=True)
        (self.root / "page.html").write_bytes(b"inside")
        (self.root.parent / "outside.html").write_bytes(b"outside")
        self.fd = os.open(self.root, os.O_PATH | os.O_DIRECTORY)
        self.addCleanup(os.close, self.fd)

    def test_normalize_and_limit(self):
        (self.root / "sub" / "big").write_bytes(b"x" * (MAX_BYTES + 10))
        data, directory = read_link(self.fd, [], "./sub//big")
        self.assertEqual(len(data), MAX_BYTES + 1)
        self.assertEqual(directory, ["sub"])
        self.assertEqual(read_link(self.fd, directory, "../page.html#top"), (b"inside", []))

    def test_block_paths(self):
        for path in ("../outside.html", "sub/../../outside.html", "../docs/page.html",
                     str(self.root / "page.html"), str(self.root.parent / "outside.html"),
                     "//host/page.html", "file:///page.html", "https://example.invalid",
                     "C:/page.html", r"..\outside.html", "sub"):
            with self.subTest(path=path), self.assertRaises((ViewerError, OSError)):
                read_link(self.fd, [], path)

    def test_block_symlinks(self):
        (self.root / "alias").symlink_to("page.html")
        (self.root / "escape").symlink_to("../outside.html")
        (self.root / "parent").symlink_to("..")
        (self.root / "child").symlink_to("sub")
        for path in ("alias", "escape", "parent/outside.html", "child/../page.html"):
            with self.subTest(path=path), self.assertRaises(OSError):
                read_link(self.fd, [], path)

    def test_link_cells(self):
        links = []
        rows = layout(b'<p> X <a href="a">AB  C</a><a href="b">D</a>E</p>',
                      48, links=links)
        self.assertEqual(links, ["a", "b"])
        self.assertEqual([(r["text"], r["links"]) for r in rows],
                         [("X A", [None, None, 0]), ("B C", [0, 0, 0]), ("DE", [1, None])])
