# Releasing

The library publishes to PyPI from GitHub Actions when a tag `vX.Y.Z` is pushed: the tag runs
`publish.yml`. No token is stored: PyPI trusts this repository's workflow through OpenID Connect
("trusted publishing"), and each release carries attestations that link it to the run.

The publish workflow refuses a tag whose commit is not on `main`, and a tag that does not match
the package version. It runs every check, builds once, and publishes exactly those files from a
second job that never installs the code's dependencies.

## One-time setup

### 1. The GitHub repository

- Create it public, with `main` as the default branch, and push this folder to it.
- Protect `main`: pull requests only, with the checks from `ci.yml` required.
- Settings → Environments: create `pypi`. In it:
  - Required reviewers: at least one maintainer, so every publish waits for a click.
  - Deployment branches and tags → Selected: add a tag rule, `v*`.
- Optional: a tag ruleset so only maintainers can create `v*` tags.

### 2. PyPI (the project does not exist yet; PyPI handles that)

1. Log in to pypi.org with two-factor authentication on.
2. Your account → Publishing → "Add a new pending publisher" → GitHub:
   - PyPI project name: `nexavoxa`
   - Owner: the GitHub organisation or user that owns the repository
   - Repository name: the repository's name
   - Workflow name: `publish.yml`
   - Environment name: `pypi`
3. The first `v*` tag creates the project. Then add the other maintainers to it.

## Each release

1. On a branch, set the new version: `__version__` in `src/nexavoxa/_version.py`.
2. Add the release to `CHANGELOG.md`.
3. Open a pull request to `main`. Merge it once the checks pass.
4. Tag the merge commit on `main` and push the tag:

   ```sh
   git switch main && git pull
   git tag vX.Y.Z
   git push origin vX.Y.Z
   ```

5. In the Actions tab, open the publish run. The `build` job runs every check. Approve the
   `publish` job when it asks (that is the environment's reviewer step).
6. Check the package page: the new version, and its provenance (PyPI shows "Verified details"
   and the attestations).

A published version can never be replaced on PyPI. If a release is wrong, fix it and release the
next patch version.

## When the API changes

`spec/openapi.json` is a copy of the API's public OpenAPI document. It is the same file as
`docs-site/openapi.public.json` in the API repository, and the API serves it at
`/v1/openapi.public.json`. The contract test (`tests/test_contract.py`) fails when the document
has an operation the library does not cover, so a new API operation cannot ship without a
library update.

1. Replace `spec/openapi.json` with the current document.
2. Run the tests. When the contract test fails, add the missing operation to the library, with
   tests, before releasing.
3. The Node.js library ([`nexavoxa` on npm](https://www.npmjs.com/package/nexavoxa)) and the .NET
   library ([`NexaVoxa` on NuGet](https://www.nuget.org/packages/NexaVoxa)) keep their own copies
   of the document: update them there too.

Every day, `.github/workflows/spec-drift.yml` compares `spec/openapi.json` with the document the
live API serves. When they differ, it opens one issue, "The live API's spec differs from
spec/openapi.json", that lists the operations and schemas that changed. It updates that issue
each day, and closes it when the copies match again. GitHub switches scheduled workflows off after
60 days without activity in a public repository; if that happens, switch it back on in the Actions
tab. Run it by hand there too ("Run workflow") after an API release.
