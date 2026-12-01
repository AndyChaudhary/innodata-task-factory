import pytest
import click
from click.utils import truncate_text


class TestTruncateTextBasic:
    def test_no_truncation_needed(self):
        assert truncate_text("hello", 10) == "hello"
        assert truncate_text("", 5) == ""
        assert truncate_text("exact", 5) == "exact"

    def test_truncation_with_default_placeholder(self):
        result = truncate_text("hello world", 8)
        assert result == "hello..."
        assert len(result) == 8

    def test_truncation_with_custom_placeholder(self):
        result = truncate_text("hello world", 9, ">>")
        assert result == "hello w>>"
        assert len(result) == 9

    def test_empty_placeholder(self):
        result = truncate_text("hello world", 5, "")
        assert result == "hello"
        assert len(result) == 5

    def test_unicode_characters(self):
        text = "héllo wörld"
        result = truncate_text(text, 8)
        assert result == "héllo..."
        assert len(result) == 8

    def test_newlines_and_special_chars_not_handled_specially(self):
        text = "hello\nworld"
        result = truncate_text(text, 8)
        assert result == "hello..."
        assert len(result) == 8

    def test_ansi_codes_not_handled_specially(self):
        text = "\x1b[31mred\x1b[0m"
        result = truncate_text(text, 10)
        assert result == "\x1b[31mre..."
        assert len(result) == 10


class TestTruncateTextErrors:
    def test_width_smaller_than_placeholder_raises(self):
        with pytest.raises(ValueError, match=r"width must be >= len\(placeholder\)"):
            truncate_text("hello", 2)

    def test_width_equal_to_placeholder_works(self):
        result = truncate_text("hello", 3)
        assert result == "..."
        assert len(result) == 3

    def test_negative_width_raises(self):
        with pytest.raises(ValueError, match=r"width must be >= len\(placeholder\)"):
            truncate_text("hello", -1)

    def test_custom_placeholder_too_long_raises(self):
        with pytest.raises(ValueError, match=r"width must be >= len\(placeholder\)"):
            truncate_text("hello", 5, "toolong")


class TestTruncateTextExportedFromClick:
    def test_available_via_click_module(self):
        assert hasattr(click, "truncate_text")
        assert click.truncate_text is truncate_text

    def test_available_via_click_utils(self):
        from click.utils import truncate_text as utils_truncate_text
        assert utils_truncate_text is truncate_text
