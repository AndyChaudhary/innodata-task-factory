# Duration Parameter Type for Click

Implement a `Duration` parameter type for Click that parses human-readable duration strings into seconds.

## Public API

- **Class**: `click.DurationParamType` (in `click.types` and re-exported in `click.__init__`)
- **Instance**: `click.DURATION` (pre-instantiated)
- **Inherits from**: `click.ParamType[int]`
- **Name attribute**: `"duration"`

## Behavior

The `Duration` type converts strings like `'90s'`, `'1h30m'`, `'2d'` into an integer number of seconds.

### Supported Units

| Unit | Suffix | Multiplier |
|------|--------|------------|
| seconds | `s` | 1 |
| minutes | `m` | 60 |
| hours | `h` | 3600 |
| days | `d` | 86400 |
| weeks | `w` | 604800 |

### Parsing Rules

1. Input is a string consisting of one or more `<number><unit>` pairs, e.g. `'1h30m'`, `'2d5h'`.
2. Numbers can be integers or decimals (e.g. `'1.5h'` = 5400 seconds).
3. Units are case-insensitive (`'1H30M'` works).
4. Whitespace around and between components is ignored (`' 1h 30m '`, `'1h\t30m'` work).
5. The same unit may not appear more than once.
6. Components may appear in any order (`'30m1h'` == `'1h30m'`).
7. An already-converted `int` or `float` value is returned as `int` (truncated toward zero).
8. `None` input returns `None` (handled by base class).

### Error Handling

On invalid input, `convert()` calls `self.fail()` with a descriptive message, raising `click.BadParameter`. Invalid inputs include:
- Empty string or whitespace-only
- No unit suffix on a number
- Unknown unit suffix (e.g. `'5x'`)
- Duplicate units (e.g. `'1h2h'`)
- Non-numeric prefix (e.g. `'abc'`)
- Invalid number format (e.g. `'1.2.3h'`)

Error message format: `"{value!r} is not a valid duration."` (matches existing Click style).

### Representation

`repr(DurationParamType())` returns `'DURATION'`.

## Integration

- Add the `DurationParamType` class to `src/click/types.py`
- Export `DurationParamType` and a `DURATION` instance in `src/click/__init__.py`
- Follow existing patterns for `ParamType` subclasses (see `IntParamType`, `FloatParamType`, etc.)

## Compatibility

- Python 3.12+
- No external dependencies
- Must not break any existing Click functionality

## Example Usage

```python
@click.command()
@click.option('--timeout', type=click.DURATION, default='30s')
def cmd(timeout):
    # timeout is an int (seconds)
    pass
```
