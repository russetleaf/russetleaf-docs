# Instructions for working in `russetleaf-wordpress`

This repo holds the custom WordPress image, its Helm chart, and the project's theme and plugins. These instructions apply to anyone working here, people and coding agents alike; `CLAUDE.md` imports this file so Claude Code reads it at the start of every session. The project's documentation is at [docs.russetleaf.dev](https://docs.russetleaf.dev/), from the [russetleaf-docs](https://github.com/russetleaf/russetleaf-docs) repo, which holds the plans, the architecture decisions (ADRs) and the shared tooling.

The rules shared by every RussetLeaf repo are in [russetleaf-docs' AGENTS.md](https://github.com/russetleaf/russetleaf-docs/blob/main/AGENTS.md); read them before working here.

## Where this repo's documents go

- This repo's `docs/` and READMEs hold what belongs with its code; `russetleaf-docs` holds the plans, ADRs, setup guides and runbooks. Deferred work goes in the [Phase 1 improvements list](https://docs.russetleaf.dev/phase-1-russetleaf-dev/improvements/) and decisions in the Phase 1 plan's [decision log](https://docs.russetleaf.dev/phase-1-russetleaf-dev/plan/#decision-log).
- An ADR or another page of the docs site is linked by its address on `docs.russetleaf.dev`; this repo's own documents by relative links.

## The image

The image is built as the Phase 1 plan's step 5.1 and the design's [image build pipeline](https://docs.russetleaf.dev/phase-1-russetleaf-dev/design/#image-build-pipeline-russetleaf-wordpress-russetleaf-llm-summarizer) set out:

- Built on the official `wordpress` image, pinned by digest; plugins and themes are pinned in `composer.json` through WPackagist, with `composer.lock` committed and installed with `composer install`, never `update`.
- WordPress code is kept in `/usr/src/wordpress` at build time and served read-only; the container runs Apache as UID 10033 on port 8080 with a read-only root filesystem, writing only to the `emptyDir` volumes the chart mounts.
- No download tools or package managers in the final image where practical; container-structure-test checks it.
- Settings come from environment variables, and the database password from a mounted file (`WORDPRESS_DB_PASSWORD_FILE`), never an environment variable.
- Accepted vulnerabilities go in OpenVEX statements in `.vex/`, each with its justification and review date; `.trivyignore` holds only secret and misconfiguration findings.

## The chart

As the design's [WordPress image and Helm chart](https://docs.russetleaf.dev/phase-1-russetleaf-dev/design/#wordpress-image-and-helm-chart) and the Phase 1 plan's step 5.1 set out:

- `chart/` is versioned and released with the image, signed with cosign, and pushed to GHCR by digest. `russetleaf-gitops` supplies only the values.
- The chart sets the pod security context the Kyverno policies require (non-root, read-only root filesystem, no privilege escalation, dropped capabilities, seccomp `RuntimeDefault`), readiness and liveness probes, the required labels (`app.kubernetes.io/name`, `app.kubernetes.io/part-of`, `env`), and CPU and memory requests with a memory limit and no CPU limit; credentials are mounted as files.

## PHP

As the design's [image build pipeline](https://docs.russetleaf.dev/phase-1-russetleaf-dev/design/#image-build-pipeline-russetleaf-wordpress-russetleaf-llm-summarizer) and the Phase 1 plan's step 5.1 set out:

- The must-use plugins (`mu-plugins/`) and the `db.php` drop-in pass PHP_CodeSniffer with the WordPress Coding Standards and PHPStan in CI; output is escaped, input sanitized, and forms carry nonces.
- `db.php` builds only the `password` mode of the chart setting `database.auth`; the `iam` mode waits for Phase 3 step 1.6.

## Theme and brand

- The `russetleaf` block theme lives in `themes/russetleaf/` as files, exported with Create Block Theme from a local Docker Compose WordPress; design data is never kept in the database, and the `lock-site-editor` must-use plugin stops template and global-style editing in production ([site design and branding](https://docs.russetleaf.dev/phase-1-russetleaf-dev/design/#site-design-and-branding), [ADR 1025](https://docs.russetleaf.dev/phase-1-russetleaf-dev/adr/1025-site-design-in-git/)).
- **The logo in the theme:** the Dockerfile copies the icons from `brand/` into the theme at build time, and the theme's templates and patterns refer to the logo file, so `git grep` finds the logo's SVG markup only under `brand/` ([ADR 1049](https://docs.russetleaf.dev/phase-1-russetleaf-dev/adr/1049-licensing/)).

## Privacy pages

- The privacy notice is a page of the `russetleaf` theme, linked from every footer and from the comment form (Phase 1 plan, step 5.12; [ADR 1036](https://docs.russetleaf.dev/phase-1-russetleaf-dev/adr/1036-compliance-frameworks-and-privacy/)).
- Anonymous views of the home page and a post set no cookies and load no third-party scripts. A Playwright check in CI and the staging gate that fails a change adding either is planned (Phase 1 plan, step 5.12), not yet in place.

## Copies of the shared tooling

- `scripts/lib/common.sh`, `scripts/lib/bats-helpers.bash`, `tools/check_bash_style.py`, `tools/claude_bash_hook.py`, the doc tools, `.vale.ini`, `.markdownlint-cli2.yaml` and the Vale vocabulary are identical copies of the ones in `russetleaf-docs`: change them only there, then copy them here. CI fails when a copy differs.
- **The Claude Code guard hook,** `tools/claude_guard_hook.py`, is a required copy of the one in `russetleaf-docs`, wired as a `PreToolUse` hook on Bash in `.claude/settings.json`: it refuses commands that send Git around the security keys (the GitHub CLI's token, an HTTPS address, a changed credential helper) or read credential caches. CI fails if the hook is missing, differs or is not wired ([risk register](https://docs.russetleaf.dev/security/risk-register/), R18).

## Checks before finishing

Run these, and fix anything they report:

```bash
pre-commit run --all-files
```

CI also runs markdownlint. Install the hooks once per clone with `pre-commit install`, and Vale's style package with `vale sync`.
