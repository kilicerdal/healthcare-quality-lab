# Dependency maintenance

## Automated proposals

[Dependabot configuration](../.github/dependabot.yml): pip requirements (`requirements.txt` and `requirements-dev.txt`) weekly; GitHub Actions monthly.

New configurations limit open version-update PRs to three per application ecosystem and two per monthly ecosystem. Security-update handling is separate from these version-update limits. Scheduling a check does not guarantee an update is available or that a hosted update job succeeds; inspect Dependabot logs and PRs on GitHub.

## Review before merging

1. Read upstream release notes, advisories, license changes and breaking changes. Check supported Node/Python versions and changes to install scripts.
2. Keep related manifest/lockfile changes together. Preserve third-party notices. A bot PR is a proposal, not approval to publish a new release.
3. Run the relevant checks below and investigate failures without weakening business assertions. Do not automatically accept generated visual baselines or rewrite historical passing evidence.
4. The scheduled Codex reviewer may approve and squash-merge only non-draft, independently authored documentation-only changes or patch/minor dependency updates after all applicable checks pass on the latest head and no unresolved review threads remain. Major upgrades and changes affecting behavior, claim or coverage decisions, security, release behavior or evidence require human review. If evidence is missing, stale or ambiguous, leave the PR open. Never bypass branch protections.
5. If behavior or dependencies changed, record fresh verification before a release. Keep old release evidence tied to its original commit.

```sh
python3 -m tools.bootstrap --browser
.venv/bin/python -m tools.verify
```

Use a fresh virtual environment when validating changed requirements. Check the independently calculated expectations, review invalidation, payment concurrency and rollback controls. Record live provider evaluations separately; they are not required for dependency PRs.

No repository-native automatic merge is configured by these files. The separate Codex schedule described above is external to GitHub Actions and follows the listed review gates. Never attach API keys, real customer data, local databases or raw sensitive traces to a PR. Dependency checks do not require paid model calls or production cloud access.
