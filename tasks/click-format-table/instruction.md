# Plain Text Table Formatter

Implement a new public function `click.format_table(rows, headers=None, padding=2)` that formats a list of rows into a plain text table string.

## Function Signature

```python
def format_table(
    rows: Iterable[Iterable[Any]],
    headers: Iterable[Any] | None = None,
    padding: int = 2,
) -> str:
```

## Behavior

- **Input rows**: An iterable of iterables (e.g., list of lists, list of tuples). Each inner iterable represents a row of cells.
- **Headers**: Optional iterable of header cells. If provided, the output starts with a header row followed by a separator line of dashes.
- **Padding**: Number of spaces between columns (default: 2).
- **Cell conversion**: Every cell is converted to string using `str(cell)`.
- **Column width**: Each column's width is the maximum `len(str(cell))` across all rows (and headers, if present) for that column.
- **Alignment**: All columns are left-aligned. Each cell is padded on the right with spaces to fill its column width.
- **Short rows**: If a row has fewer cells than the maximum column count, it is padded with empty strings (`""`).
- **Header separator**: When headers are given, a separator line is inserted after the header row. The separator consists of one run of dashes (`-`) per column, each run exactly as wide as the column (no extra padding). Columns in the separator are separated by the same `padding` spaces as data rows.
- **Output format**: Lines have no trailing whitespace. Lines are joined with `"\n"` (newline). The returned string has no trailing newline.
- **Empty input**: If `rows` is empty and `headers` is `None` (or empty), return an empty string `""`.
- **No ANSI/wide-char handling**: Do NOT use `term_len` or any ANSI-aware or wide-character (CJK) width calculation. Use plain `len(str(cell))` only.

## Exports

The function must be importable as `click.format_table` (add to `src/click/__init__.py`).

## Error Handling

- If `padding < 0`, raise `ValueError`.
- If `rows` or `headers` contain non-iterable items, normal Python `TypeError` will propagate (no custom handling required).

## Example

```python
>>> click.format_table([["a", "bb"], ["ccc", "d"]], headers=["Col1", "Col2"], padding=1)
'Col1 Col2\n---- ----\na    bb\nccc  d'
```

(Note: no trailing newline, columns padded to width, separator dashes match column widths exactly, lines have no trailing whitespace.)
