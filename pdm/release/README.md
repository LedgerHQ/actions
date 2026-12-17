# Release

Bump version and publish release assets

For JFrog Artifactory, repository needs to be authorized on Artifactory.
Calling workflow need to have OIDC permissions:

```yaml
  permissions:
    id-token: write
```

## Usage

```yaml
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: LedgerHQ/actions/pdm/release@main
```

### Subpackage releases

To release a package from a subdirectory (e.g. `packages/<name>`), set `working-directory` to that path. All steps (build, publish, docker, docs, release) will run from there.

## Testing checklist

- Root release (current usage): run with default `working-directory: .` and confirm behavior is unchanged.
- Subpackage release: run with `working-directory: packages/<name>` and confirm:
  - Tag uses commitizen `tag_format` if configured
  - `body.md`, `dist/*`, `CHANGELOG.md`, and docs paths are resolved from the subdirectory
- Safety mode: disable publishing in a staging run by keeping `public: 'false'` and leaving `JFROG_REPOSITORY` unset.

## Controlling publications and builds

- **PyPI publish**: set `public: 'true'` and provide `pypi-token`. If `public` is `false`, PyPI publish is skipped.
- **JFrog publish**: set `JFROG_REPOSITORY` in the environment. If unset, JFrog publish is skipped.
- **Docker build/publish**: runs only if a `Dockerfile` exists in `working-directory`. Extra docker image runs only if `extra-docker` is set.
- **Docs build/publish**: runs only if the project exposes `doc`/`doc:openapi` commands (detected by `pdm run --json`).

## Dev builds

Set `increment: DEV` to publish a temporary build to test changes from a branch, without releasing.

- Version: `<next>.dev<branch hash>` (e.g. `1.4.0.dev482913`), where `<next>` is the version commitizen would bump to
  and the hash is derived from the branch name. It is a PEP 440 dev release (not an `rc`): it sorts before `<next>`
  and is ignored by `pip`/`pdm` unless pre-releases are allowed.
- Published: the Python package on JFrog (if `JFROG_REPOSITORY` is set) and the Docker image(s) (if `JFROG_DOCKER_REPOSITORY` is set).
- Not done: bump commit, tag, changelog, documentation, PyPI, GitHub release. `contents: read` is enough.
  The `url`, `tag` and `documentation` outputs are empty, `version` is the dev version.
- Forbidden on the default branch.
- Running it again on the same branch **overwrites** the same version (the previous package and image are deleted first).
  Consumers must re-lock (`pdm update <package>`) and refresh their caches after each rebuild.
  The delete happens before the publish: a failed dev build leaves no dev package or image for that branch, re-run to restore it.
- Dev builds are published to the same repositories as releases and are not cleaned up automatically.

```yaml
- uses: LedgerHQ/actions/pdm/release@main
  with:
    increment: DEV
    github-token: ${{ secrets.CI_BOT_TOKEN }}
```

## Permissions

This action interacts with the GitHub API using the GitHub token and requires the following permissions:

```yaml
contents: read       # Checkout
id-token: write      # JFrog Artifactory authentication
attestations: write  # Attestation permission
packages: write      # Docker image publication on ghcr
```

See [the shared documentation on JFrog Artifactory](https://github.com/LedgerHQ/actions/tree/main/pdm#jfrog-artifactory)

## Inputs

| Input | Description | Default | Required |
| ----- | ----------- | ------- | -------- |
| `working-directory` | Working directory for the project (relative to repo root) | `.` | `false` |
| `kind` | DEPRECATED (Set `tool.pdm.distribution=true` on libraries) | `""` | `false` |
| `pypi-token` | A Token to publish on PyPI (private or public) | `""` | `false` |
| `github-token` | A Github token with proper permissions | `""` | `true` |
| `increment` | Kind of increment (optional: `MAJOR\|MINOR\|PATCH\|DEV`, see [Dev builds](#dev-builds)) | `""` | `false` |
| `group` | Dependency group(s) to install | `docs` | `false` |
| `exclude-group` | Dependency group(s) to exclude from install | `""` | `false` |
| `public` | Is it a public library ? | `false` | `false` |
| `dgoss-args` | `dgoss` extra docker parameters | `""` | `false` |
| `artifactory-repository` | DEPRECATED (Use `JFROG_REPOSITORY` environment variable) | `""` | `false` |
| `docker-name` | Optionally override the docker image name (default to the repository name) | `""` | `false` |
| `extra-docker` | An optional extra docker image to build | `""` | `false` |
| `python-version` | Python version used to build | `""` | `false` |

## Environment variables

| Variable | Description |
| ------ | ----------- |
| `JFROG_REPOSITORY` | JFrog repository to publish libraries on (triggers authentication and publication) |
| `JFROG_DOCKER_REPOSITORY` | JFrog repository to publish images to (triggers authentication and publication) |

## Outputs

| Output | Description |
| ------ | ----------- |
| `url` | The generated Github Release URL |
| `version` | The released version |
| `tag` | The released tag (may include prefix) |
| `documentation` | The released documentation URL |
| `docker` | The released docker image URL |
| `extra-docker` | The released additional docker image URL |
