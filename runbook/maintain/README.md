# Maintain service runbook

Asks Cairn to verify the existing runbook and open a draft PR only when operational guidance changed.
If the runbook is absent, Cairn bootstraps it from repository evidence. The action labels a newly
created draft PR and asks Cairn to notify the owning team through its existing Slack integration.
An unchanged runbook or an already-open PR produces no new-PR notification.

Check out `main` (or `default-branch`) with full history and run `runbook/setup` with `id: toolkit` first:

```yaml
- uses: LedgerHQ/actions/runbook/maintain@main
  with:
    target-ref: ${{ github.event.release.tag_name || inputs.ref || 'main' }}
    toolkit-root: ${{ steps.toolkit.outputs.toolkit-root }}
    toolkit-ref: v0.2.0
    cairn-url: ${{ vars.CAIRN_URL }}
    cairn-token: ${{ secrets.CAIRN_TOKEN }}
    slack-channel-id: ${{ vars.RUNBOOK_SLACK_CHANNEL_ID }}
```

The repository owns release/manual triggers, runner selection, concurrency, and job permissions
(`contents: write`, `issues: write`, `pull-requests: write`). The `runbook` label must already exist;
`pull-request-label` can select another existing label. No Slack token or Confluence credential is used.
`github-token` defaults to the job token for GitHub metadata and labeling, not toolkit installation.
If overridden, it needs the equivalent repository access.

Use the same `toolkit-ref` and `toolkit-repository` as setup. Optional `config-path` selects the
repository configuration. The action exposes `pull-request-created`, `pull-request-number`, and
`pull-request-url` outputs for repository-specific follow-up steps.

See the [workflow examples](../README.md) for the complete job.
