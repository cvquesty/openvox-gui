# Security Policy

## Supported Versions

We actively support security and operational updates for the latest stable and pre-release versions in the current major series.

| Version | Supported          |
| ------- | ------------------ |
| **3.15.x** stable (**3.15.0** — current; all-in-one, dedicated console, clustered) | :white_check_mark: |
| **3.14.x** stable (**3.14.2**) | :white_check_mark: (upgrade to 3.15.0 when you can) |
| **3.12.x** stable (**3.12.0**) | Upgrade to 3.15.0 when you can |
| **3.10.x** stable (**3.10.6**) | Upgrade to 3.15.0 when you can |
| 3.11.x betas | Prefer 3.15.0 |
| 3.9.x and older 3.x | Prefer upgrade to 3.15.0 |
| < 3.0   | :x: (end of life)  |

**Default recommendation:** run the latest **stable** (**[v3.15.0](https://github.com/cvquesty/openvox-gui/releases/tag/v3.15.0)**). Track [docs/STATUS.md](docs/STATUS.md).

**CI (every push/PR to `main`):** GitHub Actions workflow **CI** (`.github/workflows/ci.yml`) runs pytest (Python 3.11/3.12), ruff error-class rules, frontend typecheck + Vitest + Vite build, `bash -n` / ShellCheck, the Bolt ENC plugin tests, and VERSION lockstep. See [docs/TESTING.md](docs/TESTING.md).

**Dependency audits:** GitHub Actions workflow **Security audits** (`.github/workflows/security.yml`) runs on push/PR (path-filtered), weekly Mondays, and `workflow_dispatch`:

| Job | What |
|-----|------|
| **pip-audit** | `scripts/ci-pip-audit.sh` on Ubuntu, Python 3.11 + 3.12; installs `backend/requirements.txt` with `--only-binary=psycopg2-binary` (manylinux wheel, no `pg_config`), then `pip-audit --strict` on the full environment |
| **npm audit** | `npm ci` + `npm audit --audit-level=high` in `frontend/` |

Local: `./scripts/ci-pip-audit.sh` (needs a Python that has a `psycopg2-binary` wheel — typically Linux CI or macOS with 3.11–3.13, not always 3.14). Backend pin of note: `cryptography==50.0.0` (PYSEC-2026-3552/3553/3554).

## Reporting a Vulnerability

The safety of users' Puppet/OpenVox infrastructure is paramount. We appreciate responsible disclosure.

### Preferred Method (Private)

1. Navigate to the repository's [Security Advisories](https://github.com/cvquesty/openvox-gui/security/advisories) page.
2. Click **"Report a vulnerability"**.
3. Provide a detailed report including:
   - Affected version(s) and component (backend, ovox CLI, frontend, installer, etc.).
   - Steps to reproduce.
   - Potential impact (e.g., information disclosure, privilege escalation, symlink attacks).
   - Suggested fix or mitigation if known.

This uses GitHub's private vulnerability reporting system, creating a temporary private fork for discussion between the reporter and maintainers.

### Alternative Contact

For very sensitive reports or if the GitHub form is unavailable:
- Email: questy@gmail.com
- Include "SECURITY" in the subject.
- We will respond within 48 hours (business days).

**Do not** disclose vulnerabilities publicly (e.g., via GitHub issues, social media, or blog posts) until we have had a chance to investigate, patch, and coordinate a release. We follow a standard coordinated disclosure timeline (typically 90 days or less for critical issues, adjusted for severity and complexity).

## What to Expect

- **Acknowledgment**: Within 1-2 business days.
- **Initial Assessment**: We will confirm validity, severity (using CVSS where applicable), and affected components.
- **Fix Development**: We prioritize security fixes. For dependency issues (e.g. pydantic ecosystem), we update pins and test compatibility.
- **Release**: A patch release (or pre-release tag) will be issued. The advisory will be published on GitHub once the fix is available in a tagged release.
- **Credit**: Reporters are credited in the advisory and CHANGELOG unless they request anonymity.

## Security Update Process

- **Dependencies**: We use Dependabot for automated alerts on direct dependencies. Critical security updates (e.g., GHSA advisories) are reviewed and merged promptly.
  - Example: `pydantic-settings` 2.14.1 → 2.14.2 (this release) fixes GHSA-4xgf-cpjx-pc3j.
    - **Details**: The `NestedSecretsSettingsSource` (activated via `secrets_nested_subdir=True` or related configuration in pydantic-settings) could follow symbolic links outside the configured `secrets_dir`. This allowed reading files outside the intended directory tree and potentially bypassed `secrets_dir_max_size` limits. Affected: pydantic-settings >=2.12.0 and <2.14.2.
    - **Why it matters here**: The main `Settings` class (`backend/app/config.py`) inherits from `pydantic_settings.BaseSettings` and loads from `env_file`. While we do not currently enable `secrets_dir` / nested secrets in production config paths, transitive use, future features, or user extensions could trigger the vulnerable code path. Updating eliminates the risk proactively.
    - **Operational note**: This is both a security and operational update—keeping the pydantic ecosystem current ensures compatibility with FastAPI, type validation, and settings sources used across models, routers, and CLI config.
- **Code Audits**: Historical internal security audits are documented in `docs/audits/`. All high/critical findings from prior audits have been addressed (e.g., explicit role-based auth on privileged actions).
- **Ongoing**: We monitor for issues in:
  - Core: FastAPI, Uvicorn, Pydantic (core + settings), SQLAlchemy, Cryptography, PyJWT, etc.
  - CLI (ovox): Typer, Pydantic, Rich, HTTPX.
  - Frontend: Vite, React ecosystem (npm audit).
  - System: Installer scripts, sudoers rules, service units.
- Pins in `backend/requirements.txt` and `ovox/pyproject.toml` are the source of truth. The installer and packaging use these.

## Mitigations and Best Practices for Deployments

- Run behind a reverse proxy with TLS (see `docs/INSTALLER.md`, nginx/Apache configs).
- Use strong, unique values for `OPENVOX_GUI_SECRET_KEY`, admin passwords, and `deploy_webhook_secret`.
- Restrict network access to the service port (default 4567) and Puppet ports.
- Regularly run `sudo ./scripts/update_remote.sh --yes` (or equivalent) after reviewing release notes.
- For air-gapped or high-security environments: review vendored packages and consider vendoring the entire venv.
- Avoid running with `AUTH_BACKEND=none` in production (the app emits warnings and refuses in non-debug mode).
- Keep the underlying OS, Python, and system packages updated.

## Scope

This policy covers the openvox-gui repository, including:
- Backend (FastAPI app, config loading via pydantic-settings)
- ovox CLI and TUI
- Installer and update scripts (`install.sh`, `update_*.sh`, etc.)
- Frontend build and assets
- Supporting configs (systemd, Apache/nginx, sudoers)

It does **not** cover:
- Third-party Puppet/OpenVox modules or control repos you manage with the tool.
- The underlying Puppet Server, PuppetDB, or r10k (report those to their respective projects or Vox Pupuli).

## Questions?

Open a non-security GitHub issue or discussion, or contact the maintainer.

Thank you for helping keep OpenVox GUI and the broader infrastructure management ecosystem secure.

---

*Last updated: 2026-09-21 (3.14.0 stable; Dependabot PRs #80–#89 in the 3.13.0-rc train). See CHANGELOG.md for related dependency and hardening history.*