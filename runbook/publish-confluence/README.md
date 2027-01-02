# Publish accepted service runbook to Confluence

Validates the accepted checkout, renders deterministic ADF, publishes through the Confluence API,
and reads the page back to verify it. This action preserves stale-revision rejection and the
toolkit's freshness check immediately before the external write.

Check out an accepted commit with full history and authenticated fetch access, then run `runbook/setup` first:

```yaml
- uses: LedgerHQ/actions/runbook/publish-confluence@main
  with:
    publication-destination: ${{ vars.RUNBOOK_CONFLUENCE_DESTINATION }}
    confluence-cloud-id: ${{ vars.CONFLUENCE_CLOUD_ID }}
    confluence-email: ${{ vars.CONFLUENCE_EMAIL }}
    confluence-api-token: ${{ secrets.CONFLUENCE_API_TOKEN }}
```

The repository must run this job from the default branch and serialize publications for each
runbook/destination with a stable concurrency group and `cancel-in-progress: false`.
These are job settings, not capabilities a composite action can declare.
The job needs only `contents: read`; the API token is mapped to the publisher process environment
only in the API-write step, never passed to Cairn or included in artifacts.

Optional inputs are `default-branch` (default `main`), `config-path`, `runbook-id`, and
`runbook-command` (default `runbook`). The checked-out `HEAD` is the source commit; the action does
not perform checkout or installation. YAML metadata cannot redirect the explicit destination.

Outputs are `status` (`created`, `updated`, `unchanged`, or `reconciled`), `page-url`, `version`,
and `source-commit`. Publication inputs and the verified result are uploaded as artifacts;
the job summary links to the resulting page. Equal content creates no extra Confluence version.

See the [workflow examples](../README.md) and [toolkit publication guide][publication] for
credentials, scopes, destinations, and failure handling.

[publication]: https://github.com/LedgerHQ/run-excellence-toolkit/blob/v0.2.0/docs/publication-payload.md
