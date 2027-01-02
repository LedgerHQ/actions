# Check service runbook

Checks canonical YAML, deterministic Markdown, revision indexes, and immutable historical YAML.
Check out the service repository with `fetch-depth: 0` and run `runbook/setup` first.

```yaml
- uses: LedgerHQ/actions/runbook/check@main
  with:
    history-base-ref: ${{ github.event.pull_request.base.sha || '' }}
```

`history-base-ref` must be a full accepted commit SHA available in the checkout.
The action rejects changed or deleted accepted snapshots while allowing new snapshots.
`allow-missing: "true"` permits initial bootstrap only; it cannot bypass accepted history protection.
Optional `config-path` and `runbook-id` select a configured runbook; `runbook-command` selects an
already installed CLI (default `runbook`). No checkout, installation, or permissions are implicit.

See the [workflow examples](../README.md) for job permissions and checkout settings.
