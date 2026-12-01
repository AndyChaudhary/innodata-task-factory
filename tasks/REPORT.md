# Validation report

| task | valid | attempts | feature tests | nop | oracle | flaky | files changed |
|---|---|---|---|---|---|---|---|
| click-byte-size | True | 1 | 26 | 0.0 | 1.0 | False | src/click/__init__.py, src/click/types.py |
| click-conflicts-with | True | 3 | 18 | 0.0 | 1.0 | False | src/click/core.py |
| click-duration | True | 5 | 49 | 0.0 | 1.0 | False | src/click/__init__.py, src/click/types.py |
| click-format-table | True | 5 | 23 | 0.0 | 1.0 | False | src/click/__init__.py, src/click/formatting.py |
| click-group-aliases | True | 4 | 12 | 0.0 | 1.0 | False | src/click/core.py |
| click-truncate-text | True | 2 | 13 | 0.0 | 1.0 | False | src/click/__init__.py, src/click/utils.py |

## Diversity: instruction word overlap (Jaccard, lower = more different)

- click-byte-size vs click-conflicts-with: 0.12
- click-byte-size vs click-duration: 0.23
- click-byte-size vs click-format-table: 0.1
- click-byte-size vs click-group-aliases: 0.1
- click-byte-size vs click-truncate-text: 0.12
- click-conflicts-with vs click-duration: 0.15
- click-conflicts-with vs click-format-table: 0.11
- click-conflicts-with vs click-group-aliases: 0.14
- click-conflicts-with vs click-truncate-text: 0.12
- click-duration vs click-format-table: 0.13
- click-duration vs click-group-aliases: 0.09
- click-duration vs click-truncate-text: 0.11
- click-format-table vs click-group-aliases: 0.09
- click-format-table vs click-truncate-text: 0.16
- click-group-aliases vs click-truncate-text: 0.14

**6 of 6 tasks passed all checks.**
