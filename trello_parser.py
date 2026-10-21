"""把 Trello 匯出的 JSON 整理成看板 / 列表 / 卡片 / 留言的資料結構（不碰 UI 與 HTML）。"""
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta

# 台灣時區 (UTC+8)
TZ_TW = timezone(timedelta(hours=8))

COMMENT_ACTION_TYPES = ('commentCard', 'copyCommentCard')

# Trello 一次匯出最多只帶這麼多筆 actions，留言就存在 actions 裡
TRELLO_ACTIONS_EXPORT_LIMIT = 1000


@dataclass
class Label:
    name: str
    color: str | None


@dataclass
class Comment:
    text: str
    dt: datetime

    @property
    def date_str(self):
        return self.dt.strftime("%Y-%m-%d %H:%M")


@dataclass
class Card:
    id: str
    name: str
    desc: str | None
    labels: list[Label]
    pos: float
    closed: bool
    # Trello 記錄的留言總數（badges.comments），不受匯出 1000 筆的限制
    expected_comments: int
    comments: list[Comment] = field(default_factory=list)

    @property
    def missing_comments(self):
        """匯出檔裡少掉的留言數（被 1000 筆上限截掉的舊留言）。"""
        return max(0, self.expected_comments - len(self.comments))


@dataclass
class TrelloList:
    id: str
    name: str
    pos: float
    closed: bool
    cards: list[Card] = field(default_factory=list)


@dataclass
class Board:
    name: str
    lists: list[TrelloList]
    actions_count: int

    @property
    def cards(self):
        return [card for lst in self.lists for card in lst.cards]

    @property
    def cards_missing_comments(self):
        return [card for card in self.cards if card.missing_comments]

    @property
    def actions_at_limit(self):
        return self.actions_count >= TRELLO_ACTIONS_EXPORT_LIMIT


def parse_trello_date(date_str):
    """Trello 時間戳（UTC，可能有或沒有毫秒）轉成台灣時間。"""
    dt = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(TZ_TW)


def parse_board(data, include_closed=False):
    labels = {
        lb['id']: Label(lb['name'], lb.get('color'))
        for lb in data.get('labels', []) if lb.get('name')
    }

    lists = {}
    for lst in data.get('lists', []):
        if lst.get('closed') and not include_closed:
            continue
        lists[lst['id']] = TrelloList(lst['id'], lst['name'], lst.get('pos', 0), bool(lst.get('closed')))

    cards = {}
    for c in data.get('cards', []):
        if c.get('closed') and not include_closed:
            continue
        if c.get('idList') not in lists:
            continue
        desc = c.get('desc') or None
        cards[c['id']] = Card(
            id=c['id'],
            name=c.get('name', ''),
            desc=desc,
            labels=[labels[l_id] for l_id in c.get('idLabels', []) if l_id in labels],
            pos=c.get('pos', 0),
            closed=bool(c.get('closed')),
            expected_comments=(c.get('badges') or {}).get('comments', 0) or 0,
        )
        lists[c['idList']].cards.append(cards[c['id']])

    # 提取留言
    actions = data.get('actions', [])
    for action in actions:
        if action.get('type') not in COMMENT_ACTION_TYPES:
            continue
        card_id = action.get('data', {}).get('card', {}).get('id')
        if card_id in cards:
            cards[card_id].comments.append(Comment(
                text=action['data'].get('text', ''),
                dt=parse_trello_date(action['date']),
            ))

    for card in cards.values():
        card.comments.sort(key=lambda cm: cm.dt)
    sorted_lists = sorted(lists.values(), key=lambda lst: lst.pos)
    for lst in sorted_lists:
        lst.cards.sort(key=lambda card: card.pos)

    return Board(
        name=data.get('name') or 'Trello 匯出看板',
        lists=sorted_lists,
        actions_count=len(actions),
    )


def load_board(path, include_closed=False):
    with open(path, 'r', encoding='utf-8') as f:
        return parse_board(json.load(f), include_closed)
