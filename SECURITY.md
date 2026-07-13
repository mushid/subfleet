# Security policy

## Reporting

Please report vulnerabilities privately via GitHub Security Advisories on
https://github.com/mushid/subfleet/security/advisories (do not open public
issues for exploitable problems).

## Scope notes

subfleet's safety promises — worth attacking:

- The tool must never write to remotes (zero-push discipline).
- Write commands must be inert without `--apply`.
- `manifest/repos.yaml` and `.gitmodules` paths must not escape the workspace
  (absolute, `~`, or `..` paths are refused fail-closed).
- The manifest parser is fail-closed: unknown constructs must exit 2, never be
  silently skipped.

A reproduction against any of these is a security bug, not a feature request.
