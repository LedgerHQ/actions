# Set up Run Excellence Toolkit

Installs an exact toolkit tag into an isolated environment without depending on the consuming
repository's language or package manager. It also validates `.runbook.yaml` by default.

```yaml
- uses: LedgerHQ/actions/runbook/setup@main
  with:
    toolkit-ref: v0.2.0
    github-token: ${{ secrets.CI_BOT_TOKEN }}
```

`github-token` only needs read access to `LedgerHQ/run-excellence-toolkit`. The default
`github.token` is sufficient when that repository grants access to the caller; otherwise pass the
organization's read-only bot token.
