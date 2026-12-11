# Lattice — screenshots to collect (for pitch/report)

Folder: `docs/screenshots/` (create the PNG/JPG files here with these exact names)

| # | Filename (suggested) | What to capture | Where in the app (local) | Where in the app (live) |
|---|----------------------|-----------------|---------------------------|--------------------------|
| 1 | `01-shor-simulation.png` | Shor simulation / period-finding result (factors + circuit/metrics shown by the UI/API demo you use) | Backend/engine demo: call `POST /quantum/shor/factor` (e.g. `{ "number": 15, "shots": 1024 }`) in Swagger `http://localhost:8000/docs#/quantum/shor_factor_quantum_shor_factor_post` and screenshot the response (factors, method, shots). If there is a frontend page that visualizes Shor, capture that page. | Same endpoints on `https://lattice-api-kl55.onrender.com/docs` (Swagger). Frontend live: `https://lattice-black.vercel.app` (use whichever UI shows Shor if added). |
| 2 | `02-grover-simulation-output.png` | Grover simulation/calibration output | Swagger: `GET /quantum/grover?shots=2048` at `http://localhost:8000/docs#/quantum/grover_grover_quantum_grover_get` → screenshot JSON/table output. Optional: `GET /quantum/status` also shows `grover_calibration_cached`. | `https://lattice-api-kl55.onrender.com/docs` → Grover endpoint. |
| 3 | `03-algorithm-risk-assessment-effective-security.png` | Algorithm risk assessment + effective security strength (quantum verdicts / effective bits context) | Open a **completed scan Results** page: `http://localhost:3000/results/<scanId>` (after running a scan in `/scan/wizard`). Capture the section that shows quantum assessment, flags (Shor/Grover context), and any “effective security / quantum vulnerable” details in the findings table. Also useful: `GET /results/{scanId}` in Swagger showing `quantum_vulnerable`, `break_year_estimate`, enriched fields (`algo_family`, `pqc_status`, `algo_gaps`). | `https://lattice-black.vercel.app/results/<scanId>` (use a real completed scan). |
| 4 | `04-risk-categories-critical-high-medium-low.png` | Critical, High, Medium, Low (and Safe) risk categories | Results page: severity breakdown cards (Critical/High/Medium/Low/Safe) on `.../results/<scanId>`. Also Dashboard: `http://localhost:3000/dashboard` shows risk distribution / severity counts. | `https://lattice-black.vercel.app/dashboard` and/or a Results page. |
| 5 | `05-cbom-or-cyclonedx.png` | CBOM output or exported CycloneDX file/view | Results page: click **Download CBOM** (or open API `GET /results/{scanId}/cbom` in Swagger / browser with auth) and screenshot the JSON/response or the downloaded file opened in an editor. | `https://lattice-black.vercel.app/results/<scanId>` → Download CBOM, or API docs. |
| 6 | `06-generated-pdf-report.png` | Generated PDF report | Results page: **Download PDF** button → open the downloaded PDF and screenshot page 1 (cover/executive summary) and/or a findings page. API: `GET /reports/{scanId}/pdf`. | `https://lattice-black.vercel.app/results/<scanId>` → Download PDF. |
| 7 | `07-key-management-module.png` | Key management module | Layer KMS page: `http://localhost:3000/layer/keys` (Lattice KMS UI). Capture key list/create/sign/rotate/revoke UI as available. | `https://lattice-black.vercel.app/layer/keys` |
| 8 | `08-certificate-management-interface.png` | Certificate management interface | Layer CA page: `http://localhost:3000/layer/certs` (Lattice CA). Capture issuance/list/attestation UI. | `https://lattice-black.vercel.app/layer/certs` |
| 9 | `09-migration-planning-interface.png` | Migration planning interface | Layer Agility page: `http://localhost:3000/layer/agility` (migration sequencing / policy plane). | `https://lattice-black.vercel.app/layer/agility` |

## Tips (fast)
- Use a consistent browser window size (e.g. 1440×900) and hide personal data if needed.
- For Swagger screenshots, expand the relevant endpoint and show the response panel.
- If a live scan has no findings, run a quick scan against a reachable host (e.g. `expired.badssl.com`) with Network/TLS + Certificates on to populate Results (so #3–#6 look good).

## Suggested file names to drop in this folder
- `01-shor-simulation.png`
- `02-grover-simulation-output.png`
- `03-algorithm-risk-assessment-effective-security.png`
- `04-risk-categories-critical-high-medium-low.png`
- `05-cbom-or-cyclonedx.png`
- `06-generated-pdf-report.png`
- `07-key-management-module.png`
- `08-certificate-management-interface.png`
- `09-migration-planning-interface.png`
