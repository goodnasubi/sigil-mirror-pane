"""段6l。ローカルと模擬 HTTPS で同じ表示を確認する。"""

import unittest

from kagami import MAX_BYTES, layout
from test_stage6g import receive


class FormTests(unittest.TestCase):
    def check_page(self, page, expected):
        data = page.encode()
        for body in (data, receive(data)):
            links, controls = [], []
            rows = layout(body, 320, links=links, controls=controls)
            self.assertEqual("".join(row["text"] for row in rows), expected)
            self.assertEqual((links, controls), ([], []))

    def test_labels_and_values(self):
        self.check_page(
            '<form action="/post"><fieldset><legend>登録</legend>'
            '<label for="user">氏名</label><input id="user" name="u" placeholder="例" value="鏡">'
            '<label>通知<input type=checkbox checked value=yes></label><input type=radio>'
            '<textarea name=m>A&amp;B\n  C</textarea><button>登録する</button>'
            '<output>完了</output></fieldset></form>',
            '登録[for=user]氏名[text id=user name=u placeholder=例 value=鏡]'
            '通知[checkbox 選択中 value=yes][radio 未選択][textarea name=m]A&B  C'
            '[submit]登録する[output]完了')

    def test_types_and_private_values(self):
        self.check_page(
            '<input type=PASSWORD type=text value=secret><input type=hidden value=secret>'
            '<input type=file value=secret><input type=bad><input type>'
            '<input type=image alt=画像><input type=submit value=送信>'
            '<input type=reset><button type=button>確認</button>',
            '[password 非表示][file][text][text][image 画像][submit value=送信][reset][button]確認')
        types = 'search email url tel number date time month week datetime-local color range'.split()
        self.check_page(''.join(f'<input type={kind} value=x>' for kind in types),
                        ''.join(f'[{kind} value=x]' for kind in types))

    def test_options(self):
        self.check_page(
            '<select><optgroup label="地方"><option selected>A<option selected>B</select>'
            '<select multiple><option selected>C<option>D<option selected>E</select>'
            '<input list=x><datalist id=x><option label=候補 value=F></datalist>'
            '<select><optgroup disabled><option>G<optgroup><option>H',
            '[select][地方][ ]A[選択中]B[select][選択中]C[ ]D[選択中]E'
            '[text list=x][datalist id=x][候補][label=候補][value=F]'
            '[select][optgroup][ ]G[optgroup][選択中]H')

    def test_colors_and_heading(self):
        tags = 'form fieldset legend label input select optgroup option textarea button datalist output'.split()
        rules = ''.join(f'{tag}{{color:#{i:06x}}}' for i, tag in enumerate(tags, 1))
        data = ('<form>A<fieldset>B<legend>C</legend><label>D<input></label>'
                '<select><optgroup><option>E</select><textarea>F</textarea><button>G</button>'
                '<datalist></datalist><output>H</output></fieldset></form>'
                f'<style>{rules}</style><h2><a href="#x"><input type=password value=secret></a></h2>').encode()
        for body in (data, receive(data)):
            headings, links = [], []
            rows = layout(body, 2048, headings=headings, links=links)
            self.assertEqual([r["color"] for r in rows[:-1]], [f"#{i:06x}" for i in range(1, 13)])
            self.assertEqual(headings[0][1], "[password 非表示]")
            self.assertEqual(links, ["#x"])
            self.assertEqual(rows[-1]["links"], [0] * len(headings[0][1]))

    def test_limits(self):
        for unit in (b'<form>', b'<label>', b'<input>', b'<select>', b'<option>', b'<select><option>x</select>'):
            body = (unit * ((MAX_BYTES - 1) // len(unit))).ljust(MAX_BYTES, b'x')
            self.assertTrue(layout(body, 320))
