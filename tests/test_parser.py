import unittest
from pathlib import Path

from trello_parser import load_board

FIXTURE = Path(__file__).parent / 'fixtures' / 'sample_board.json'


class ParseBoardTest(unittest.TestCase):
    def setUp(self):
        self.board = load_board(FIXTURE)

    def test_lists_sorted_by_pos_and_closed_excluded(self):
        self.assertEqual([lst.id for lst in self.board.lists], ['L1', 'L2'])

    def test_cards_sorted_by_pos_and_closed_excluded(self):
        self.assertEqual([c.id for c in self.board.lists[0].cards], ['C2', 'C1'])

    def test_include_closed(self):
        board = load_board(FIXTURE, include_closed=True)
        self.assertEqual([lst.id for lst in board.lists], ['L1', 'L2', 'L3'])
        self.assertEqual([c.id for c in board.lists[0].cards], ['C2', 'C1', 'C3'])

    def test_empty_desc_is_none(self):
        card = self.board.lists[0].cards[1]
        self.assertIsNone(card.desc)

    def test_unnamed_label_dropped(self):
        card = self.board.lists[0].cards[1]
        self.assertEqual([(lb.name, lb.color) for lb in card.labels], [('重要', 'red')])

    def test_date_without_millis_converted_to_utc8(self):
        comment = self.board.lists[0].cards[0].comments[0]
        self.assertEqual(comment.date_str, '2026-01-06 07:30')

    def test_missing_comments_from_badge(self):
        missing = [(c.id, c.missing_comments) for c in self.board.cards_missing_comments]
        self.assertEqual(missing, [('C1', 2)])

    def test_actions_at_limit(self):
        self.assertFalse(self.board.actions_at_limit)


if __name__ == '__main__':
    unittest.main()
