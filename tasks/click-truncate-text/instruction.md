# click.truncate_text: Text Truncation Helper

## Public API

Two new public names are added:
- `click.utils.truncate_text`
- `click.truncate_text` (re-exported from `click.utils`)

## Signature

```python
def truncate_text(text: str, width: int, placeholder: str = "...") -> str:
```

## Behavior

1. If `len(text) <= width`: return `text` unchanged.
2. If `len(text) > width`:
   - Let `available = width - len(placeholder)`.
   - Return `text[:available] + placeholder`.
   - The returned string has exactly `width` characters.
3. If `width < len(placeholder)`: raise `ValueError` with the exact message:
   `"width must be >= len(placeholder)"`.

## Edge Cases & Constraints

- `text` must be a `str`; no implicit conversion is performed.
- `placeholder` defaults to `"..."` but can be any string (including empty string).
- The function does **not** treat newlines, tabs, or ANSI escape codes specially; it counts raw Unicode code points via `len()`.
- `width` must be a non-negative integer (negative values naturally satisfy `width < len(placeholder)` and raise `ValueError`).
- No other exceptions are raised by this function.

## Integration Points

- The function is defined in `src/click/utils.py`.
- It is re-exported in `src/click/__init__.py` alongside other `utils` functions (`echo`, `format_filename`, `get_app_dir`, `open_file`).
- No changes to existing functions, classes, or tests are required.

## What Is Deliberately Not Handled

- No ANSI-aware or wide-character (e.g., CJK) width calculation.
- No word-boundary or grapheme-cluster awareness.
- No handling of `None` or non-string `text`; callers must ensure `str` input.

## Example

```python
>>> truncate_text("hello world", 8)
'hello...'
>>> truncate_text("hi", 5)
'hi'
>>> truncate_text("hello", 3, "..")
Traceback (most recent call last):
    ...
ValueError: width must be >= len(placeholder)
```
