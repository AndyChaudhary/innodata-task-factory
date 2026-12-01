# Command Aliases for Groups

Implement command aliases for `click.core.Group`. An alias is an alternative name for an already-registered subcommand. Invoking the alias must run the target command.

## Required Changes

1. **Add `aliases` storage** to `Group.__init__`: a `dict[str, str]` mapping alias → target command name.

2. **Implement `Group.add_alias(alias: str, command_name: str) -> None`**:
   - Raise `ValueError("Command {command_name!r} is not registered.")` if `command_name` is not a key in `self.commands`.
   - Raise `ValueError("Alias {alias!r} is already used.")` if `alias` is already a key in `self.commands` **or** in `self.aliases`.
   - Otherwise store `self.aliases[alias] = command_name`.

3. **Modify `Group.get_command`** to resolve aliases:
   - First check `self.commands` for `cmd_name`. If found, return it.
   - If not found, check `self.aliases`. If `cmd_name` is an alias, return the target command from `self.commands`.
   - Return `None` if neither matches.
   - This ensures a command added after an alias takes precedence over the alias.

4. **No changes to `list_commands` or help output** — they must continue to show only real commands (the existing implementation already does this because it iterates `self.commands`).

5. **Do not modify** `Command` constructor, command decorators (`@group.command`, `@group.group`), or any other classes.

## Behaviour Details

- Aliases are resolved in `get_command`, so they work with `resolve_command`, shell completion, and any other code path that calls `get_command`.
- Aliases are **not** listed by `list_commands` (returns only `self.commands` keys).
- Aliases are **not** shown in help output (`format_commands` uses `list_commands`).
- Adding a command with a name that matches an existing alias is allowed (the command takes precedence in `get_command` because `self.commands` is checked first).
- Adding an alias that matches an existing command name raises `ValueError`.
- The `ValueError` messages must match exactly the wording above (including quotes and punctuation).

## Edge Cases

- `add_alias` with a non-existent `command_name` → `ValueError`.
- `add_alias` where `alias` equals an existing command name → `ValueError`.
- `add_alias` where `alias` equals an existing alias → `ValueError`.
- `get_command` with an alias that points to a command that was later removed → returns `None` (no special handling required).
- Token normalization (`ctx.token_normalize_func`) is applied **after** alias resolution in `resolve_command`; no changes needed there.
