"""Bounded page iteration. Fetchers are injected; this module never does I/O."""

from core.providers import normalize
from core.providers.base import RemotePage
from core.providers.errors import LimitError, ProtocolError

MAX_LIMIT = 1000
MAX_PAGES = 100
MAX_PAGE_SIZE = 100


def _number(value, *, low, high):
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError
    return value


def _provider(value):
    return normalize.remote_id(value)


def _checked_page(value):
    if not isinstance(value, RemotePage):
        raise ProtocolError()
    return value


def _identity(item):
    remote_id = getattr(item, "remote_id", None)
    if not isinstance(remote_id, str) or not remote_id:
        raise ProtocolError()
    return remote_id


def _take(items, provider, seen, produced, limit):
    """Yield unseen items up to the remaining budget; return the new count."""
    for item in items:
        key = (provider, _identity(item))
        if key in seen:
            continue
        seen.add(key)
        if produced >= limit:
            return produced
        produced += 1
        yield item
    return produced


def paginate(fetch, *, provider, limit=100, max_pages=20):
    """Iterate cursor pages, deduplicating `(provider, remote_id)`."""
    if not callable(fetch):
        raise TypeError
    provider = _provider(provider)
    limit = _number(limit, low=0, high=MAX_LIMIT)
    max_pages = _number(max_pages, low=1, high=MAX_PAGES)
    if limit == 0:
        return
    seen = set()
    cursors = {None}
    cursor = None
    produced = 0
    for _ in range(max_pages):
        if produced >= limit:
            return
        page = _checked_page(fetch(cursor))
        if not page.items:
            return
        produced = yield from _take(page.items, provider, seen, produced, limit)
        if page.next_cursor is None:
            return
        if page.next_cursor in cursors:
            raise ProtocolError()
        cursors.add(page.next_cursor)
        cursor = page.next_cursor
    if produced >= limit:
        return
    raise LimitError()


def paginate_offset(fetch, *, provider, limit=100, page_size=50, max_pages=20, start=0):
    """Iterate offset pages until a short/empty page or the budget is spent."""
    if not callable(fetch):
        raise TypeError
    provider = _provider(provider)
    limit = _number(limit, low=0, high=MAX_LIMIT)
    page_size = _number(page_size, low=1, high=MAX_PAGE_SIZE)
    max_pages = _number(max_pages, low=1, high=MAX_PAGES)
    start = _number(start, low=0, high=10**9)
    if limit == 0:
        return
    seen = set()
    produced = 0
    offset = start
    for _ in range(max_pages):
        if produced >= limit:
            return
        page = _checked_page(fetch(offset))
        if not page.items:
            return
        produced = yield from _take(page.items, provider, seen, produced, limit)
        if len(page.items) < page_size:
            return
        offset += len(page.items)
    if produced >= limit:
        return
    raise LimitError()
