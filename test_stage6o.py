"""段6o。実際のクリップボードには書き込まない。"""

import tkinter as tk
import unittest
from unittest.mock import Mock, call

from kagami import layout
from test_stage6g import receive
from viewer import Viewer, document_text


class CopyTests(unittest.TestCase):
    def setUp(self):
        self.view = Viewer.__new__(Viewer)
        self.view.root = Mock()
        self.view.canvas = Mock()
        self.view.copy_status = Mock()

    def test_local_and_https(self):
        page = ('<h1>題</h1><p>A<strong>B</strong><br><a href="/url">Link</a><img alt="Pic"></p>'
                '<script>secret</script><form><input type=hidden value="secret">'
                '<input value="ok"></form><video src="abc"></video>'
                '<table><tr><th rowspan=2 colspan=2>A<td>B<tr><td>C'
                '<tr><td>D<td>E<td>F</table>').encode()
        for data in (page, receive(page)):
            v = self.view
            v.root.reset_mock()
            v.rows = layout(data, 320)
            self.assertEqual(v.root.method_calls, [])
            v.copy_document()
            self.assertEqual(v.root.method_calls, [
                call.clipboard_clear(),
                call.clipboard_append("題\nAB\nLinkPic\n[text value=ok]\n[video]\nA│B\n│C\nD│E│F")])
            v.copy_status.configure.assert_called_with(text="コピーしました")

    def test_wrap(self):
        self.assertEqual(document_text(layout(b"<p>abcdef</p>", 48)), "abc\ndef")

    def test_empty(self):
        self.view.rows = []
        self.view.copy_document()
        self.assertEqual(self.view.root.method_calls, [])
        self.view.copy_status.configure.assert_called_with(text="本文がありません")

    def test_unavailable(self):
        v = self.view
        v.rows = layout(b"<p>abc</p>", 320)
        for method in (v.root.clipboard_clear, v.root.clipboard_append):
            method.side_effect = tk.TclError()
            v.copy_document()
            v.copy_status.configure.assert_called_with(text="コピーできませんでした")
            self.assertEqual(document_text(v.rows), "abc")
            method.side_effect = None
