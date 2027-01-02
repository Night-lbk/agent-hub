# Security Policy

## Supported Versions

| Version | Supported |
|---|---|
| `1.3.x` | Yes |
| `< 1.3` | No |

## Built-In Security Hardening

- **Cross-platform path traversal guards**: `safe_resolve_under()` and `hub_root` validation reject absolute paths, drive letters, and backslash/slash `..` segments on both POSIX and Windows.
- **NUL-safe Git path parsing**: `check_ownership.py` uses `-z` output and dotfile-preserving normalization (preserving `.github`, `.env`, and trailing spaces).
- **Safe WSL browser launch**: `open_in_browser()` escapes `cmd.exe` metacharacters (`^`, `&`, `|`, `<`, `>`, `%`) when invoking the Windows browser from WSL.
- **HTML escaping**: `generate_dashboard.py` escapes rendered user/CR fields to prevent XSS in offline dashboards.

## Reporting a Vulnerability

If you discover a security issue (for example, path traversal in ownership globs, command injection in git helpers, or XSS in generated HTML dashboards):

1. **Do not** open a public issue with exploit details.
2. Report privately via GitHub Security Advisories or contact the repository maintainer directly.
3. Include a minimal reproduction script, affected file paths, and expected vs actual behavior.

We aim to acknowledge reports promptly and ship a minimal fix with a regression test.
