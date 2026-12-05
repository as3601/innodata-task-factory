# Command aliases for `click.Group`

Users want short aliases for subcommands, e.g. `cli ls` as an alias for `cli list`.
Add first-class alias support to `click.Group`.

## API
- `Group.add_command(cmd, name=None, aliases=None)`: new optional `aliases`, a sequence
  of strings registered as alternative names for the command being added.
- `@group.command(..., aliases=[...])` accepts the same argument and passes it through
  to `add_command` (it must not be forwarded to the `Command` constructor).
- New attribute `Group.command_aliases: dict[str, str]` mapping each alias to the
  canonical command name, in registration order. It is `{}` for a group without aliases.

## Validation (all checks happen before anything is registered)
- If `aliases` is a `str`, raise `TypeError("aliases must be a sequence of strings.")`.
- An alias equal to the command's own name, to any registered command name, to any
  existing alias, or repeated within the same `aliases` list raises
  `ValueError("Alias {alias!r} conflicts with an existing command or alias.")`.
- Registering a command whose name is an existing alias raises
  `ValueError("Command name {name!r} conflicts with an existing alias.")`.
- When validation fails, neither the command nor any of its aliases is registered.

## Resolution
- `Group.get_command(ctx, name)` returns the command for a canonical name or an alias,
  otherwise `None`.
- When a command is invoked through an alias, the **canonical** name is used from then
  on: `ctx.invoked_subcommand` is the canonical name and the subcommand's usage line
  shows it (`Usage: cli list [OPTIONS]` even when run as `cli ls --help`). This also
  works for chained groups.
- For an unknown command, the "did you mean" suggestions in `click.NoSuchCommand`
  (its `possibilities`) consider aliases as well as command names.

## Unchanged
- `list_commands()` and `to_info_dict()` list canonical names only.

## Help output
In the group's help "Commands" section, a command with aliases is shown as its name
followed by the aliases in parentheses, comma-separated, in registration order:
`list (ls, l)  List things.`. Commands without aliases are displayed exactly as before.

---
**Environment.** The `click` repository is checked out at `/app/click`
(version 8.5.1, commit `cf19179e8e2f`) and installed in editable mode.
Implement the feature in the library source code. Existing tests must keep passing; do not
modify or delete existing tests (any changes to `tests/` are discarded before grading).
