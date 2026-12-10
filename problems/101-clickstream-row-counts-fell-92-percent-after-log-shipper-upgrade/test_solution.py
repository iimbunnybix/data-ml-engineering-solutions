import gzip
import unittest

from solution import CorruptFile, load, naive_load

ROWS_PER_FLUSH = 500
FLUSHES_PER_HOUR = 12  # the upgraded shipper flushes every 5 minutes


def event_rows(flush_number: int) -> list[str]:
    """Rows written in one flush, with unique ids so loss is easy to count."""
    rows = []
    for index in range(ROWS_PER_FLUSH):
        rows.append(f'{{"event_id": "f{flush_number}-{index}", "type": "click"}}')
    return rows


def gzip_member(rows: list[str]) -> bytes:
    """One gzip member, as one shipper flush writes it (mtime fixed for determinism)."""
    return gzip.compress(("\n".join(rows) + "\n").encode(), mtime=0)


def hourly_file(flushes: int) -> tuple[bytes, list[str]]:
    """Concatenate one member per flush, like the upgraded shipper does."""
    data = b""
    all_rows = []
    for flush_number in range(flushes):
        rows = event_rows(flush_number)
        data += gzip_member(rows)
        all_rows.extend(rows)
    return data, all_rows


class ReproduceProblem(unittest.TestCase):
    def test_single_member_file_loads_fully(self):
        data, rows = hourly_file(1)
        self.assertEqual(naive_load(data), rows)

    def test_multi_member_file_keeps_only_the_first_flush(self):
        data, rows = hourly_file(FLUSHES_PER_HOUR)
        loaded = naive_load(data)
        self.assertEqual(len(rows), 6000)
        self.assertEqual(len(loaded), 500)

    def test_truncated_file_is_silently_accepted(self):
        data, _ = hourly_file(1)
        loaded = naive_load(data[: len(data) // 2])
        self.assertLess(len(loaded), ROWS_PER_FLUSH)


class FixLoad(unittest.TestCase):
    def test_multi_member_file_loads_every_row_in_order(self):
        data, rows = hourly_file(FLUSHES_PER_HOUR)
        result = load(data)
        self.assertEqual(result.rows, rows)
        self.assertEqual(result.members, FLUSHES_PER_HOUR)

    def test_result_matches_python_gzip_module(self):
        data, _ = hourly_file(3)
        self.assertEqual(load(data).rows, gzip.decompress(data).decode().splitlines())

    def test_truncated_last_member_raises(self):
        data, _ = hourly_file(3)
        with self.assertRaisesRegex(CorruptFile, "truncated"):
            load(data[:-10])

    def test_garbage_after_last_member_raises(self):
        data, _ = hourly_file(2)
        with self.assertRaisesRegex(CorruptFile, "not a gzip member"):
            load(data + b"oops")

    def test_corrupted_bytes_raise_instead_of_partial_rows(self):
        data = bytearray(hourly_file(1)[0])
        data[-5] ^= 0xFF  # flip bits in the stored length: trailer check fails
        with self.assertRaises(CorruptFile):
            load(bytes(data))

    def test_empty_file_raises(self):
        with self.assertRaises(CorruptFile):
            load(b"")

    def test_member_with_no_rows_is_counted_but_adds_nothing(self):
        data = gzip_member(["a"]) + gzip.compress(b"", mtime=0) + gzip_member(["b"])
        result = load(data)
        self.assertEqual(result.rows, ["a", "b"])
        self.assertEqual(result.members, 3)


if __name__ == "__main__":
    unittest.main()
