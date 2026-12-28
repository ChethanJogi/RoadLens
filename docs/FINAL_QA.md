# RoadLens final refinement and QA

## Usability and performance

- Navigation retains its accessible names when the sidebar is collapsed. The current page is announced, and a keyboard shortcut at the start of the focus order skips navigation. Scrollable tables have labelled keyboard-focusable regions. Explorer column sorting uses buttons, retains focus and announces the sort direction.
- Map markers have accessible names. The heat layer reuses its canvas and batches redraws to one animation frame. Existing station clusters and mixed-period labels retain their stated coverage. The page still permits normal wheel scrolling around the embedded map.
- Analytics chart images load lazily. Chart previews move focus to the close button, handle Escape and restore the previous focus. Backend report previews can directly download a PDF. Tables wrap within the PDF page width. Offline printing remains available.
- Frequently read API aggregates are cached in process and invalidated after model operations. Concurrent identical prediction and explanation requests share the same in-flight result. Explorer pagination reuses the current filtered and sorted result.
- The Assistant supports grounded historical follow-ups using the selected or most recently resolved district, with a retry action after a failed request. Provider calls were disabled for QA.

## Admin and persistence

Backend administrators can validate an uploaded CSV, view jobs, request a training run, and restore the baseline when the registry requires it. Training, promotion and rollback are explicit. Staged upload files are written atomically under a content-based filename, separately from public records. Upload checks and staging do not publish data. Submission, job transitions and registry history remain available for review.

The workflow tests used the existing verified model evaluation behind a controlled training worker. They covered queueing, completion and preserved forecast selection without rerunning training on unchanged data. Separate API tests use isolated SQLite and registry fixtures to exercise promotion, rejected candidate activation and rollback. A restart test verifies both session persistence and recovery of an interrupted job. Run one API worker when using the in-process training coordinator. A restart marks abandoned jobs failed and does not reschedule them. Review artifacts before retrying an interrupted run.

Logout verifies CSRF before removing a session. A temporary network failure leaves sign-out retryable. User role changes remain serialized within SQLite transactions. Server validation responses omit submitted values and training failures provide a generic explanation in the job panel, with exception details in the local server log.

## Staging newer station records

Run the import check with an authorized local source CSV. Run it without `--output` to inspect the schema and summary, or give it a new output path to create a staging file.

```powershell
.venv\Scripts\python.exe -m data_pipeline.station_import path\to\btp_2025_station_wise.csv --year 2025
.venv\Scripts\python.exe -m data_pipeline.station_import path\to\btp_2025_station_wise.csv --year 2025 --output path\to\btp_2025_staged.csv
```

The importer recognizes the cataloged 2023–2025 formats. It checks required columns, non-negative whole counts, unique station names, crash arithmetic and reconciliation to a publisher aggregate row when present. Missing person counts stay blank. It does not overwrite an existing file or publish results. Review station jurisdictions and comparable coverage before merging across years. The official source downloads remain unavailable in this environment, so verification used clearly labelled test fixtures and no newer rows were added. [Candidate sources and access results](DEVELOPMENT_VERIFICATION.md)

## Remaining limitations

- The deployed data still covers Karnataka district units through 2024 and Bengaluru stations through 2022. A comparable 2025 district/unit table is needed to validate the statewide 2025 forecast. The original severity project and labeled crash data remain unavailable.
- The Docker Compose definition parsed locally. Docker’s engine pipe was unavailable, so a container build and startup could not be verified.

## Verification results

| Check | Result |
|---|---|
| Python regression suite | 33 passed on Windows with the existing virtual environment |
| Chrome browser acceptance | 56 backend-mode and 47 offline checks passed |
| Layout and axe | 62 scans with no detected violations or document overflow. All 15 signed-in views at 1440 px and 390 px in both themes, plus dark-theme login at both widths. |
| Reports | All seven report kinds produced PDFs with valid headers and end-of-file markers. Browser acceptance downloaded the explanation PDF and the filtered station CSV. |
| Static archive | 23 entries verified against the source site. |
| Environment | Frontend JavaScript syntax checks, Python compilation, `pip check`, and `docker compose config --quiet` passed. |

Automated axe results cover the scanned page states and WCAG rule set. They do not establish full accessibility conformance or replace a manual assistive technology review.
