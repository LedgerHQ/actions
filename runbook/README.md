# Service runbook automation

Run Excellence composite actions give any Ledger repository the same evidence-based runbook
lifecycle, independent of its implementation language or package manager.

Each consuming repository owns its workflows: triggers, checkout, runners, permissions, concurrency,
environments, and secret references. These actions run as steps inside those jobs; there are no
shared runbook workflows to call.

## Actions

- [`runbook/setup`](setup/README.md): install a pinned toolkit and validate repository configuration.
- [`runbook/check`](check/README.md): check deterministic artifacts and immutable accepted YAML history.
- [`runbook/maintain`](maintain/README.md): maintain through Cairn, label a new draft PR, and notify Slack.
- [`runbook/publish-confluence`](publish-confluence/README.md): publish and verify the latest accepted runbook.
- [`runbook/build-pages`](build-pages/README.md): build checked documentation for a new or existing Pages site.

Run `setup` after checking out the service repository. All actions require a Linux runner with
Bash and Git; setup also uses `gh` and `uv`, and maintenance/publication use `gh` and/or `jq`.
The toolkit is installed independently of the service's language and package manager.
Pin the actions to an approved tag or full commit SHA according to repository policy; examples use
`@main` to match the existing `LedgerHQ/actions/pdm/*` examples. Pin the toolkit separately.

## Release maintenance

```yaml
name: 📘 Maintain Service Runbook

on:
  release:
    types: [published]
  workflow_dispatch:
    inputs:
      ref:
        description: Release tag, branch, or commit to verify
        required: false
        type: string
        default: main

concurrency:
  group: runbook-maintainer-${{ github.event.release.tag_name || inputs.ref || github.run_id }}
  cancel-in-progress: false

jobs:
  maintain-runbook:
    runs-on: ledgerhq-shared-small
    permissions:
      contents: write
      issues: write
      pull-requests: write
    steps:
      - name: Checkout runbook source
        uses: actions/checkout@v7
        with:
          ref: main
          fetch-depth: 0
          filter: blob:none

      - name: Set up Run Excellence Toolkit
        id: toolkit
        uses: LedgerHQ/actions/runbook/setup@main
        with:
          toolkit-ref: v0.2.0
          github-token: ${{ secrets.CI_BOT_TOKEN }}

      - name: Maintain runbook and notify the team for a new PR
        uses: LedgerHQ/actions/runbook/maintain@main
        with:
          target-ref: ${{ github.event.release.tag_name || inputs.ref || 'main' }}
          toolkit-root: ${{ steps.toolkit.outputs.toolkit-root }}
          toolkit-ref: v0.2.0
          cairn-url: ${{ vars.CAIRN_URL }}
          cairn-token: ${{ secrets.CAIRN_TOKEN }}
          slack-channel-id: ${{ vars.RUNBOOK_SLACK_CHANNEL_ID }}
```

Cairn reads the existing runbook and opens a draft PR only for evidence-backed operational changes;
it bootstraps the YAML when absent. The action applies the existing `runbook` label and asks Cairn
to notify the configured Slack channel only when a new draft PR was actually created.
No Slack token is needed. The maintenance agent receives no Confluence token.

## Pull-request validation

```yaml
name: 📖 Check Service Runbook

on:
  pull_request:
    paths:
      - .runbook.yaml
      - docs/runbook/**
  workflow_dispatch:

jobs:
  check-runbook:
    runs-on: ledgerhq-shared-small
    permissions:
      contents: read
    steps:
      - name: Checkout runbook source
        uses: actions/checkout@v7
        with:
          ref: ${{ github.event.pull_request.head.sha || github.sha }}
          fetch-depth: 0
          filter: blob:none
          persist-credentials: false

      - name: Set up Run Excellence Toolkit
        id: toolkit
        uses: LedgerHQ/actions/runbook/setup@main
        with:
          toolkit-ref: v0.2.0
          github-token: ${{ secrets.CI_BOT_TOKEN }}

      - name: Validate runbook and accepted history
        uses: LedgerHQ/actions/runbook/check@main
        with:
          history-base-ref: ${{ github.event.pull_request.base.sha || '' }}
          runbook-command: ${{ steps.toolkit.outputs.runbook-command }}
```

For initial bootstrap, pass `allow-missing: "true"` to `runbook/check`.
The toolkit still rejects deletion of an already accepted canonical runbook or historical YAML.
The full-history checkout makes the PR base commit available for the immutability comparison.

## Confluence API publication

```yaml
name: 📗 Publish Accepted Service Runbook to Confluence

on:
  push:
    branches: [main]
    paths:
      - .runbook.yaml
      - docs/runbook/**
  workflow_dispatch:
    inputs:
      publication_destination:
        description: "page:<URL/ID> or parent:<URL/ID> (overrides repository variable)"
        required: false
        type: string

jobs:
  publish-confluence:
    if: github.ref == 'refs/heads/main'
    runs-on: ledgerhq-shared-small
    permissions:
      contents: read
    concurrency:
      group: runbook-publication-default
      cancel-in-progress: false
    steps:
      - name: Checkout runbook source
        uses: actions/checkout@v7
        with:
          ref: ${{ github.event_name == 'push' && github.sha || 'main' }}
          fetch-depth: 0
          filter: blob:none

      - name: Set up Run Excellence Toolkit
        id: toolkit
        uses: LedgerHQ/actions/runbook/setup@main
        with:
          toolkit-ref: v0.2.0
          github-token: ${{ secrets.CI_BOT_TOKEN }}

      - name: Publish latest accepted runbook to Confluence
        uses: LedgerHQ/actions/runbook/publish-confluence@main
        with:
          publication-destination: ${{ inputs.publication_destination || vars.RUNBOOK_CONFLUENCE_DESTINATION }}
          confluence-cloud-id: ${{ vars.CONFLUENCE_CLOUD_ID }}
          confluence-email: ${{ vars.CONFLUENCE_EMAIL }}
          confluence-api-token: ${{ secrets.CONFLUENCE_API_TOKEN }}
          runbook-command: ${{ steps.toolkit.outputs.runbook-command }}
```

The repository must serialize writes for a given runbook/destination with
`cancel-in-progress: false`, run publication only from the default branch, and check out an
accepted revision with full history and authenticated fetch access. Keep the concurrency group
stable across manual dispatches and pushes, including retries of older runs.
For multiple runbooks, use a distinct group per runbook and pass the same `runbook-id` to each action.

The action rejects unaccepted or stale revisions and uploads the integrity-bound payload,
canonical YAML, deterministic ADF, and repository Markdown before the API write.
The toolkit rebuilds and verifies the artifacts and rechecks freshness immediately before writing.
Equal content is a no-op; successful publication is read back and linked in the job summary.

Use `page:<URL/ID>` for an existing page or `parent:<URL/ID>` to create/update the unique exact-title
runbook directly beneath that parent. Confluence retains only the standard company-template
sections; the summary and appendices remain Markdown-only.

The token needs `read:page:confluence` and `write:page:confluence`, plus
`read:hierarchical-content:confluence` for `parent:` destinations.
The account must have the corresponding destination permissions. Assign a token owner and rotate
before expiry. See the [toolkit publication guide][publication-guide] for full setup and failure handling.

## GitHub Pages

For a repository without an existing Pages site:

```yaml
name: 📚 Publish Service Runbook Documentation

on:
  push:
    branches: [main]
    paths:
      - .runbook.yaml
      - docs/runbook/**
  workflow_dispatch:

jobs:
  publish-runbook:
    if: github.ref == 'refs/heads/main'
    runs-on: ledgerhq-shared-small
    permissions:
      contents: read
      pages: write
      id-token: write
    concurrency:
      group: runbook-pages-${{ github.repository }}-default
      cancel-in-progress: false
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    steps:
      - name: Checkout runbook source
        uses: actions/checkout@v7
        with:
          ref: ${{ github.event_name == 'push' && github.sha || 'main' }}
          fetch-depth: 0
          filter: blob:none

      - name: Set up Run Excellence Toolkit
        id: toolkit
        uses: LedgerHQ/actions/runbook/setup@main
        with:
          toolkit-ref: v0.2.0
          github-token: ${{ secrets.CI_BOT_TOKEN }}

      - name: Build accepted runbook site
        uses: LedgerHQ/actions/runbook/build-pages@main
        with:
          accepted-default-branch: main
          output-directory: ${{ runner.temp }}/runbook-pages-site
          runbook-command: ${{ steps.toolkit.outputs.runbook-command }}

      - name: Configure GitHub Pages
        uses: actions/configure-pages@v6

      - name: Upload GitHub Pages artifact
        uses: actions/upload-pages-artifact@v5
        with:
          path: ${{ runner.temp }}/runbook-pages-site

      - name: Deploy GitHub Pages
        id: deployment
        uses: actions/deploy-pages@v5
```

The repository owns deployment permissions, the `github-pages` environment, and Pages concurrency.
`accepted-default-branch: main` rejects a checkout that is no longer the current accepted commit.
For an existing documentation site, stage the runbook in its existing pipeline instead of creating
a competing deployment; see [`runbook/build-pages`](build-pages/README.md).

## Repository configuration

Create the `runbook` label. Configure `CAIRN_URL` and `RUNBOOK_SLACK_CHANNEL_ID` variables and
the `CAIRN_TOKEN` secret for maintenance. Confluence publication requires `CONFLUENCE_CLOUD_ID`,
`CONFLUENCE_EMAIL`, and `RUNBOOK_CONFLUENCE_DESTINATION` variables plus the
`CONFLUENCE_API_TOKEN` secret, passed only to the publication action.
The setup action's `github-token` needs read access to a private toolkit repository; examples use
`CI_BOT_TOKEN`. The maintenance action uses the job's `github.token` by default for PR metadata.

## Local checks

With PyYAML installed, run the composite-action regression tests without contacting GitHub,
Cairn, Slack, or Confluence:

```bash
python3 -m unittest discover -s runbook/tests -v
```

[publication-guide]: https://github.com/LedgerHQ/run-excellence-toolkit/blob/v0.2.0/docs/publication-payload.md
