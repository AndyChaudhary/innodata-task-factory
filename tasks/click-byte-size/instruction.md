# Add a `ByteSize` parameter type

Click can convert option and argument values to ints, floats, paths and more, but it has no built-in way to accept human-readable sizes such as `512`, `10k` or `1.5GiB`. Add one.

## Requirements

Add a public parameter type `click.ByteSize`. It must be a subclass of `click.ParamType`, defined in `click/types.py` and importable as `click.ByteSize` from the top-level package.

- Its `name` attribute is `"byte_size"`.
- `convert()` returns an `int`: the number of bytes.
- If the value is already an `int` (but not a `bool`) and is not negative, return it unchanged. Negative ints are invalid.
- Otherwise the value is parsed as a string: a number followed by an optional unit. The number is one or more digits with an optional decimal fraction (`1.5`). No sign and no exponent. Whitespace around the number and around the unit is allowed.
- Units are case-insensitive:

| Unit | Multiplier |
|------|-----------|
| (none), `b` | 1 |
| `k`, `kib` | 1024 |
| `m`, `mib` | 1024^2 |
| `g`, `gib` | 1024^3 |
| `t`, `tib` | 1024^4 |
| `kb` | 1000 |
| `mb` | 1000^2 |
| `gb` | 1000^3 |
| `tb` | 1000^4 |

- Any fractional part of the final byte count is dropped (`"1.5b"` gives `1`). Use exact decimal arithmetic, so `"1.1kb"` gives exactly `1100`.
- Invalid input (unknown unit, malformed number, empty string, negative number, a unit with no number) must be reported with `self.fail(...)`, so it raises `click.BadParameter` (exit code 2 on the command line). The message must contain `is not a valid size` and the offending value.
- It must work as `type=click.ByteSize()` on options and arguments, including defaults such as `default="1MiB"`.
- Do not change existing behaviour. All existing tests must keep passing. Do not add network access.
