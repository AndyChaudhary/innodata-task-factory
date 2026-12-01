# Mutually Exclusive Options

Add support for mutually exclusive options via a new `conflicts_with` parameter on `click.Option`.

## Feature Specification

### New Parameter
- `Option.__init__` accepts a new keyword argument `conflicts_with: list[str] | None = None`
- `conflicts_with` is a list of option *names* (the `name` attribute of other `Option` objects, not their CLI flags)
- Example: `click.Option(["--foo"], conflicts_with=["bar"])` conflicts with the option named `"bar"`

### Behavior
- When two or more mutually exclusive options are **explicitly provided on the command line** (source `ParameterSource.COMMANDLINE`), raise a `click.UsageError` with a clear message.
- Options that receive their value from a default, environment variable, prompt, or default map do **not** count as "provided" for conflict purposes.
- The error message format: `"Error: Illegal usage: {opt1} is mutually exclusive with {opt2}."`
  - `{opt1}` and `{opt2}` are the *primary display names* of the conflicting options (first entry in `opts`, or the name if no opts).
  - If more than two conflict, the first detected pair is reported.
- Validation occurs during parameter processing in `Option.handle_parse_result`.

### Edge Cases
- If an option lists a non-existent name in `conflicts_with`, ignore it silently (no error at definition time).
- If option A conflicts with B, and B conflicts with A, only one error is raised (whichever is processed first).
- The feature works with `multiple=True` options: each occurrence on the command line counts as "provided".
- The feature works with `is_flag=True` options: presence of the flag on the command line counts as "provided".
- The feature works with `count=True` options: each occurrence increments the count; count > 0 from command line counts as "provided".
- For boolean flags with secondary options (e.g., `--foo/--no-foo`), only the primary flag (first in `opts`) counts as "provided" for conflict purposes. The secondary flag (e.g., `--no-foo`) does not trigger conflicts.

### Implementation Notes
- Store `conflicts_with` as a tuple of strings on the `Parameter` base class (default empty tuple) so all parameters have the attribute.
- In `Option.__init__`, override `conflicts_with` with the provided value.
- In `Option.handle_parse_result`, after consuming the value, if the source is `COMMANDLINE`, check the `opts` mapping (which contains all command-line provided parameters by name) for each conflicting name. If any conflicting option is also in `opts`, raise `UsageError`.
- For boolean flags with secondary options, skip the conflict check if the value is the secondary value (`False`).
- Use `self.opts[0]` for this option's display name. For the conflicting option, retrieve it from `ctx.command.get_params(ctx)` to find its `Option` object and get its primary display name (`opts[0]`).
- Do not modify `Argument`, `Command`, `Group`, or `Context` beyond what is necessary.
- Maintain backward compatibility: existing code without `conflicts_with` works unchanged.

### Public API
```python
@click.command()
@click.option("--foo", conflicts_with=["bar"])
@click.option("--bar")
def cli(foo, bar):
    pass
```
- `cli --foo --bar` → `UsageError: Error: Illegal usage: --foo is mutually exclusive with --bar.`
- `cli --foo` → OK
- `cli --bar` → OK
- `cli` → OK (neither provided)

## Tests to Pass
The test file will verify:
1. Basic mutual exclusion between two options
2. No error when only one option is provided
3. No error when neither option is provided
4. Conflict detection works with flags, values, multiple, count
5. Conflicts only trigger on COMMANDLINE source (not defaults, env vars, prompts)
6. Error message formatting matches specification
7. Non-existent conflict names are ignored
8. Multiple conflicting pairs work independently
9. Works in nested commands (subcommands)
10. Multiple occurrences of a `multiple` option count as provided
11. `count` option with count > 0 from command line counts as provided
12. Boolean flag secondary options (e.g., `--no-foo`) do not trigger conflicts

Use `click.testing.CliRunner` for all CLI tests.
