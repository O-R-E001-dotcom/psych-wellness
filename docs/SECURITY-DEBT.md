# Security debt register

The dependency scan job in CI is **reporting only** until this list is cleared.
Each item needs a coordinated upgrade and a manual regression pass; do not
silently bump major versions.

## Open items

| ID | Ecosystem | Finding | Owner | Exit criteria |
| --- | --- | --- | --- | --- |
| SD-1 | npm | `npm audit` reports high/critical advisories in transitive packages pulled by `jspdf`, `html2canvas` and `recharts` (26 advisories: 2 critical, 15 high at the last run) | Frontend | `npm audit --audit-level=high` exits 0 |
| SD-2 | pip | `pip-audit -r requirements.txt` flags advisories in pinned transitive packages (`transformers`, `torch`, and their dependencies) | Backend | `pip-audit --strict` exits 0 |
| SD-3 | CI | Dependency scan job has `continue-on-error: true` | Platform | Remove the flag once SD-1 and SD-2 are closed |
| SD-4 | Infra | Images are rebuilt on deploy but not on a schedule | Platform | Weekly rebuild workflow with scan gate |

## Procedure

1. Reproduce locally:

   ```bash
   cd psych-chatbot-frontend && npm audit
   cd backend && pip-audit -r requirements.txt
   ```

2. Read the advisory. Confirm the vulnerable path is actually reachable (for
   example, PDF export is only used client-side on demand).
3. Upgrade the smallest set of packages. Prefer patch/minor. For a major bump,
   check the changelog and the affected call sites in this repo.
4. Run the full local gate: `ruff check .`, `pytest`, `npm run lint`,
   `npm run build`.
5. Flip the CI job to blocking only after both audits are clean for a full
   release cycle.

## Temporary compensating controls

- No `eval`, no remote script loading; the CSP forbids inline and third-party
  scripts.
- PDF/export libraries run entirely in the browser on user-initiated actions
  and never receive server credentials.
- The backend never imports frontend packages, so an npm-only advisory cannot
  reach the API process.
