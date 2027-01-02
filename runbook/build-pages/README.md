# Build Runbook Pages Site

Builds a script-free static HTML site from the deterministic Markdown and immutable YAML history
validated by the Run Excellence Toolkit. Run `runbook/setup` first, then pass the returned CLI path
or rely on the command added to `PATH`.

Use this composite action when a repository already has a GitHub Pages pipeline and needs to merge
the runbook under an existing site directory. Repositories without a Pages pipeline use the same
action followed by the official Pages configuration, upload, and deployment actions.
The repository owns the runner, checkout, Pages permissions, concurrency, and deployment environment;
see the [complete workflow example](../README.md#github-pages).

```yaml
- uses: LedgerHQ/actions/runbook/setup@main
  id: runbook-toolkit
  with:
    toolkit-ref: v0.2.0

- uses: LedgerHQ/actions/runbook/build-pages@main
  with:
    runbook-command: ${{ steps.runbook-toolkit.outputs.runbook-command }}
    output-directory: ${{ runner.temp }}/runbook-site
```

For publication, pass `accepted-default-branch: main` to reject a checkout that is no longer the
current accepted commit. Use a full-history checkout with authenticated fetch access.
Omit that input only for local/PR previews that are not deployed as accepted documentation.
The output directory must be empty. `site-directory` returns the built site directory.
