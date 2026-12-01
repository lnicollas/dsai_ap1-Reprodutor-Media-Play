import unittest

from core.providers.base import RemotePage, RemoteTrack
from core.providers.errors import LimitError, ProtocolError
from core.providers.pagination import paginate, paginate_offset


def track(number):
    return RemoteTrack(remote_id=str(number), title=f"Track {number}")


def page(numbers, next_cursor=None):
    return RemotePage(items=[track(number) for number in numbers], next_cursor=next_cursor)


def ids(items):
    return [item.remote_id for item in items]


class CursorPaginationTests(unittest.TestCase):
    def test_cursor_iteration_terminates_and_deduplicates(self):
        pages = {None: page([1, 2], "a"), "a": page([2, 3])}
        calls = []

        def fetch(cursor):
            calls.append(cursor)
            return pages[cursor]

        self.assertEqual(ids(paginate(fetch, provider="fake", limit=10)), ["1", "2", "3"])
        self.assertEqual(calls, [None, "a"])

    def test_full_page_without_total_or_cursor_stops(self):
        self.assertEqual(ids(paginate(lambda cursor: page([1, 2]), provider="fake")), ["1", "2"])

    def test_item_limit_stops_before_next_fetch(self):
        calls = []

        def fetch(cursor):
            calls.append(cursor)
            return page([1, 2, 3], "next")

        self.assertEqual(ids(paginate(fetch, provider="fake", limit=2)), ["1", "2"])
        self.assertEqual(calls, [None])

    def test_repeated_cursor_is_rejected(self):
        chain = {None: page([1], "a"), "a": page([2], "b"), "b": page([3], "a")}
        with self.assertRaises(ProtocolError):
            list(paginate(lambda cursor: chain[cursor], provider="fake", limit=10))
        loop = {None: page([1], "a"), "a": page([2], "a")}
        with self.assertRaises(ProtocolError):
            list(paginate(lambda cursor: loop[cursor], provider="fake", limit=10))

    def test_page_budget_raises_instead_of_looping_forever(self):
        def fetch(cursor):
            number = 0 if cursor is None else int(cursor)
            return page([number], str(number + 1))

        with self.assertRaises(LimitError):
            list(paginate(fetch, provider="fake", limit=100, max_pages=2))

    def test_reaching_item_limit_on_last_allowed_page_is_success(self):
        self.assertEqual(ids(paginate(lambda cursor: page([1], "a"), provider="fake", limit=1, max_pages=1)), ["1"])
        self.assertEqual(ids(paginate(lambda cursor: page([1], None), provider="fake", limit=1, max_pages=1)), ["1"])

    def test_empty_page_terminates(self):
        self.assertEqual(list(paginate(lambda cursor: page([]), provider="fake")), [])

    def test_invalid_pages_and_items_raise_protocol_error(self):
        for fetcher in (lambda cursor: {}, lambda cursor: RemotePage(items=[object()])):
            with self.subTest(fetcher=fetcher), self.assertRaises(ProtocolError):
                list(paginate(fetcher, provider="fake"))

    def test_arguments_are_validated_before_any_fetch(self):
        for kwargs in (
            {"provider": ""},
            {"provider": "a b"},
            {"provider": None},
            {"provider": "fake", "limit": -1},
            {"provider": "fake", "limit": 1001},
            {"provider": "fake", "limit": True},
            {"provider": "fake", "max_pages": 0},
            {"provider": "fake", "max_pages": 101},
            {"provider": "fake", "max_pages": True},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                list(paginate(lambda cursor: page([1]), **kwargs))
        with self.assertRaises(TypeError):
            list(paginate("not-callable", provider="fake"))

    def test_zero_limit_never_fetches(self):
        def fetch(cursor):
            raise AssertionError("must not fetch")

        self.assertEqual(list(paginate(fetch, provider="fake", limit=0)), [])


class OffsetPaginationTests(unittest.TestCase):
    def test_short_page_terminates_and_offsets_advance(self):
        pages = {0: page([1, 2, 3]), 3: page([4, 5])}
        calls = []

        def fetch(offset):
            calls.append(offset)
            return pages[offset]

        self.assertEqual(ids(paginate_offset(fetch, provider="fake", page_size=3, limit=10)), ["1", "2", "3", "4", "5"])
        self.assertEqual(calls, [0, 3])

    def test_start_offset_and_deduplication(self):
        pages = {10: page([2, 3]), 12: page([3, 4]), 14: page([5])}
        self.assertEqual(
            ids(paginate_offset(lambda offset: pages[offset], provider="fake", page_size=2, limit=10, start=10)),
            ["2", "3", "4", "5"],
        )

    def test_full_pages_without_short_page_hit_the_page_budget(self):
        def fetch(offset):
            return page([offset, offset + 1])

        with self.assertRaises(LimitError):
            list(paginate_offset(fetch, provider="fake", page_size=2, limit=100, max_pages=2))

    def test_item_limit_returns_without_extra_fetch(self):
        calls = []

        def fetch(offset):
            calls.append(offset)
            return page([1, 2, 3])

        self.assertEqual(ids(paginate_offset(fetch, provider="fake", page_size=3, limit=2)), ["1", "2"])
        self.assertEqual(calls, [0])

    def test_offset_arguments_are_validated(self):
        for kwargs in (
            {"page_size": 0},
            {"page_size": 101},
            {"page_size": True},
            {"start": -1},
            {"start": True},
            {"limit": 1001},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                list(paginate_offset(lambda offset: page([1]), provider="fake", **kwargs))


if __name__ == "__main__":
    unittest.main()
