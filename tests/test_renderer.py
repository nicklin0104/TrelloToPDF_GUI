import re
import unittest
from pathlib import Path

from html_renderer import RenderOptions, render_html
from trello_parser import load_board

FIXTURE = Path(__file__).parent / 'fixtures' / 'sample_board.json'


class RenderHtmlTest(unittest.TestCase):
    def setUp(self):
        self.board = load_board(FIXTURE)
        self.html = render_html(self.board)

    def test_user_text_escaped(self):
        self.assertNotIn('<b>A & B</b>', self.html)
        self.assertIn('&lt;b&gt;A &amp; B&lt;/b&gt;', self.html)
        self.assertNotIn('測試看板 <script>', self.html)
        self.assertIn('第一個 &amp; 列表', self.html)

    def test_no_external_scripts(self):
        self.assertIsNone(re.search(r'<script[^>]+src=', self.html))
        self.assertIn('marked v15.0.12', self.html)

    def test_no_placeholder_left(self):
        self.assertIsNone(re.search(r'\{\{[A-Z_]+\}\}', self.html))

    def test_empty_desc_not_rendered(self):
        card_c1 = self.html.split('&lt;b&gt;A &amp; B&lt;/b&gt;')[1].split('</article>')[0]
        self.assertNotIn('📖 簡介', card_c1)

    def test_missing_comment_notice(self):
        self.assertIn('另有 2 則較舊留言未包含在匯出檔', self.html)
        self.assertIn('有 1 張卡片共 2 則較舊的留言不在匯出檔內', self.html)

    def test_empty_list_skipped(self):
        # L2 只有一張沒留言的卡，仍要輸出；選單只勾 L1 時 L2 不出現
        self.assertIn('第二個列表', self.html)
        only_l1 = render_html(self.board, selected_list_ids={'L1'})
        self.assertNotIn('第二個列表', only_l1)

    def test_options(self):
        out = render_html(self.board, options=RenderOptions(
            include_desc=False, include_labels=False, include_comments=False, page_break_per_list=False))
        self.assertNotIn('📖 簡介', out)
        self.assertNotIn('💡 心得筆記', out)
        self.assertNotIn('class="chip chip-filter"', out)
        self.assertIn('class="chip chip-filter"', self.html)
        self.assertNotIn('class="break-lists"', out)

    def test_newest_first(self):
        board = load_board(FIXTURE)
        card = board.lists[0].cards[0]
        card.comments.append(type(card.comments[0])('最新的一則', card.comments[0].dt.replace(year=2027)))
        out = render_html(board, options=RenderOptions(comments_newest_first=True))
        self.assertLess(out.index('最新的一則'), out.index('沒有毫秒的時間戳'))


if __name__ == '__main__':
    unittest.main()
