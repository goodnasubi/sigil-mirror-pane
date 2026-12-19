"""段6ai。全称、エスケープ、兄弟、属性演算子を隔離配置で確認する。"""

import unittest

import test_stage6ah
from kagami import MAX_BYTES, selectors


RED, BLUE, BLACK = "#ff0000", "#0000ff", "#000000"


class SelectorTests(unittest.TestCase):
    colors = test_stage6ah.SelectorTests.colors

    def test_universal_and_priority(self):
        # 段6aj 以降、F の div にも暗黙の body があり * > * が一致する。
        self.colors(b"""<style>
            #a{color:red} main > *.x.x{color:blue}
            .x{color:red} *.x{color:blue} .x{color:red}
            p{color:blue} *{color:green} * > *{color:red}
            </style><main><p id=a class=x>A</p><p class=x>B</p>
            <p id=a class=x style="color:green">C</p><p>D</p><div>E</div></main>
            <div>F</div>""", [RED, BLUE, "#008000", BLUE, RED, RED])
        self.colors(b'<style>*.x{color:red}.x{color:blue}</style><p class=x>A</p>', [BLUE])

    def test_escape(self):
        self.colors(br"""<style>
            \70 .a\:b#x\2c y[d\61 ta-v='a\27 b']{color:red}
            [data-v=a\3A b]{color:blue}
            p, .bad\0 {display:none} p, .bad\110000{display:none}
            p, .bad\
            x{display:none}
            </style><p class="a:b" id="x,y" data-v="a'b">A</p>
            <p data-v="a:b">B</p><p>C</p>""", [RED, BLUE, BLACK])
        self.assertEqual(selectors("p, .bad\\"), [])

    def test_siblings(self):
        self.colors(b"""<style>
            main > h2 ~ p{color:blue}
            main > *#x.n[data-a] + p{color:red}
            main h2 ~ section > p{color:red}
            </style><main><p>A</p><h2 id=x class=n data-a hidden>X</h2>
            <!-- gap --><p>B</p><p>C</p><section><p>D</p></section></main>
            <p>E</p>""", [BLACK, RED, BLUE, RED, BLACK])
        self.colors(b"""<style>h2+p{color:red}img+p{color:blue}
            [off]{display:none}[hide]{visibility:hidden}</style>
            <h2 off>X</h2><p>A</p><h2 hide>X</h2><img><p>B</p>
            <h2 hide>X</h2><p>C</p>""", [RED, BLUE, RED])

    def test_head_siblings(self):
        for start, end in [("<head>", "</head>"), ("", ""), ("<head>", "")]:
            with self.subTest(start=start, end=end):
                page = f"""<html>{start}<style>
                    meta+body, title~body, style~body {{display:none}}
                    head+body > p {{color:red}} head~body > div {{color:blue}}
                    </style><title>T</title><meta charset=utf-8>{end}
                    <body><p>A</p><div>B</div></body></html>"""
                self.colors(page.encode(), [RED, BLUE])

    def test_obsolete_siblings(self):
        for tag in ("basefont", "bgsound", "frame", "keygen"):
            with self.subTest(tag=tag):
                page = f"""<style>h2+p{{display:none}} {tag}+p{{color:red}}
                    h2~div{{color:blue}}</style>
                    <h2 hidden>X</h2><{tag}><p>A</p><div>B</div>"""
                self.colors(page.encode(), [RED, BLUE])

    def test_operators(self):
        for op, yes, no in [("*=", "xAby", "axb"), ("^=", "Abc", "xab"),
                            ("$=", "xAb", "abx"), ("~=", "x\tAb y", "xab"),
                            ("|=", "Ab-c", "abc"), ("=", "Ab", "abc")]:
            with self.subTest(op=op):
                page = f"""<style>[v{op}ab i]{{color:red}}[v{op}'ab' s]{{color:blue}}
                    [v{op}"ab" z],p{{display:none}} [v!={op}ab],p{{display:none}}
                    </style><p v="{yes}">A</p><p v="{no}">B</p><p v=ab>C</p>"""
                self.colors(page.encode(), [RED, BLACK, BLUE])
        self.colors(b"""<style>[v*=""],[v^=''],[v$=""],[v~=""],[v~="a b"]{display:none}
            [v|="a"]{color:red}</style><p v="a b">A</p><p v="">B</p><p v=a>C</p>""",
                    [BLACK, BLACK, RED])

    def test_many_siblings(self):
        page = (b'<style>' + b'i~' * 1000 + b'p{color:red}' +
                b''.join(b'i~.c%d{color:blue}' % i for i in range(900)) +
                b'</style>' + b'<i></i>' * 6000 + b'<p>A</p>')
        self.assertLessEqual(len(page), MAX_BYTES)
        self.colors(page, [RED])
