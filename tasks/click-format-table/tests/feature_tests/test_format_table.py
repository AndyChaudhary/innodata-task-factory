import pytest
import click


class TestFormatTable:
    def test_basic_table_no_headers(self):
        rows = [["a", "bb"], ["ccc", "d"]]
        result = click.format_table(rows, padding=1)
        # Col widths: 3, 2. Row0: "a  " + " " + "bb" = "a   bb". Row1: "ccc" + " " + "d " = "ccc d "
        assert result == "a   bb\nccc d"

    def test_table_with_headers(self):
        rows = [["a", "bb"], ["ccc", "d"]]
        result = click.format_table(rows, headers=["Col1", "Col2"], padding=1)
        # Col widths: 4, 4. Header: "Col1 Col2". Sep: "---- ----". Row0: "a   " + " " + "bb  " = "a    bb". Row1: "ccc " + " " + "d   " = "ccc  d"
        expected = "Col1 Col2\n---- ----\na    bb\nccc  d"
        assert result == expected

    def test_default_padding(self):
        rows = [["a", "b"], ["c", "d"]]
        result = click.format_table(rows)
        # Default padding is 2. Col widths: 1, 1. "a" + "  " + "b" = "a  b"
        assert result == "a  b\nc  d"

    def test_short_rows_padded_with_empty_cells(self):
        rows = [["a", "b", "c"], ["d", "e"], ["f"]]
        result = click.format_table(rows, padding=1)
        # Col widths: 1, 1, 1. Row0: "a b c". Row1: "d e " -> rstrip "d e". Row2: "f  " -> rstrip "f"
        assert result == "a b c\nd e\nf"

    def test_empty_rows_no_headers_returns_empty_string(self):
        result = click.format_table([])
        assert result == ""

    def test_empty_rows_with_headers(self):
        result = click.format_table([], headers=["A", "B"], padding=1)
        # Col widths: 1, 1. Header: "A B". Sep: "- -"
        assert result == "A B\n- -"

    def test_headers_only_no_rows(self):
        result = click.format_table([], headers=["Col1", "Col2"], padding=2)
        # Col widths: 4, 4. Header: "Col1  Col2". Sep: "----  ----"
        assert result == "Col1  Col2\n----  ----"

    def test_single_column(self):
        rows = [["a"], ["bb"], ["ccc"]]
        result = click.format_table(rows, headers=["Header"], padding=2)
        # Col width: 6. Header: "Header". Sep: "------". Rows: "a", "bb", "ccc" (rstripped)
        assert result == "Header\n------\na\nbb\nccc"

    def test_padding_zero(self):
        rows = [["a", "b"], ["c", "d"]]
        result = click.format_table(rows, padding=0)
        # Col widths: 1, 1. No padding between. "ab", "cd"
        assert result == "ab\ncd"

    def test_negative_padding_raises_value_error(self):
        with pytest.raises(ValueError, match=r"padding must be non-negative"):
            click.format_table([["a"]], padding=-1)

    def test_cells_converted_with_str(self):
        rows = [[1, 2.5], [True, None]]
        result = click.format_table(rows, padding=1)
        # Col widths: max(len("1"),len("True"))=4, max(len("2.5"),len("None"))=4
        # Row0: "1".ljust(4)="1   " + " " + "2.5".ljust(4)="2.5 " -> "1    2.5 " -> rstrip "1    2.5"
        # Row1: "True".ljust(4)="True" + " " + "None".ljust(4)="None" -> "True None"
        assert result == "1    2.5\nTrue None"

    def test_no_trailing_newline(self):
        rows = [["a", "b"]]
        result = click.format_table(rows)
        assert not result.endswith("\n")

    def test_no_trailing_whitespace_on_lines(self):
        rows = [["a", "b"], ["c", "d"]]
        result = click.format_table(rows, padding=2)
        for line in result.split("\n"):
            assert not line.endswith(" ")

    def test_header_separator_dashes_match_column_width(self):
        rows = [["a", "bb"], ["ccc", "d"]]
        result = click.format_table(rows, headers=["Col1", "Col2"], padding=2)
        lines = result.split("\n")
        # Col widths: 4, 4. Separator: "----" + "  " + "----" = "----  ----"
        assert lines[1] == "----  ----"

    def test_uneven_column_counts_across_rows(self):
        rows = [
            ["a"],
            ["b", "c", "d"],
            ["e", "f"],
        ]
        result = click.format_table(rows, padding=1)
        # Col widths: 1, 1, 1. Row0: "a  "->"a". Row1: "b c d". Row2: "e f "->"e f"
        assert result == "a\nb c d\ne f"

    def test_headers_longer_than_data(self):
        rows = [["a", "b"]]
        result = click.format_table(rows, headers=["VeryLongHeader", "Short"], padding=1)
        lines = result.split("\n")
        # Col widths: 14, 5. Header: "VeryLongHeader Short". Sep: 14 dashes + " " + 5 dashes.
        assert lines[0] == "VeryLongHeader Short"
        assert lines[1] == "-------------- -----"
        # Row: "a".ljust(14)="a             " + " " + "b".ljust(5)="b    " -> "a              b    " -> rstrip "a              b"
        assert lines[2] == "a              b"

    def test_data_longer_than_headers(self):
        rows = [["VeryLongData", "Short"]]
        result = click.format_table(rows, headers=["Header", "H"], padding=1)
        lines = result.split("\n")
        # Col widths: 12, 5. Header padded: "Header      " + " " + "H    " -> "Header       H". Sep: 12 dashes + " " + 5 dashes.
        assert lines[0] == "Header       H"
        assert lines[1] == "------------ -----"
        assert lines[2] == "VeryLongData Short"

    def test_iterable_rows_not_just_lists(self):
        rows = (tuple(row) for row in [["a", "b"], ["c", "d"]])
        result = click.format_table(rows, padding=1)
        # Col widths: 1, 1. "a b", "c d"
        assert result == "a b\nc d"

    def test_iterable_headers_not_just_lists(self):
        rows = [["a", "b"]]
        headers = (h for h in ["Col1", "Col2"])
        result = click.format_table(rows, headers=headers, padding=1)
        # Col widths: 4, 4. Header: "Col1 Col2". Sep: "---- ----". Row: "a   " + " " + "b   " -> "a    b"
        assert result == "Col1 Col2\n---- ----\na    b"

    def test_empty_headers_with_rows(self):
        rows = [["a", "b"]]
        result = click.format_table(rows, headers=[], padding=1)
        # Empty headers -> no header section. Col widths: 1, 1. "a b"
        assert result == "a b"

    def test_single_row_single_cell(self):
        rows = [["only"]]
        result = click.format_table(rows, headers=["Cell"], padding=2)
        # Col width: 4. Header: "Cell". Sep: "----". Row: "only"
        assert result == "Cell\n----\nonly"

    def test_multiple_rows_same_width(self):
        rows = [["aa", "bb"], ["cc", "dd"]]
        result = click.format_table(rows, padding=3)
        # Col widths: 2, 2. "aa   bb", "cc   dd"
        assert result == "aa   bb\ncc   dd"

    def test_all_empty_cells(self):
        rows = [["", ""], ["", ""]]
        result = click.format_table(rows, padding=1)
        # Col widths: 0, 0. Each row: "" + " " + "" = " " -> rstrip "". Two rows -> "\n"
        assert result == "\n"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
