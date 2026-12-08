# Local setup and development

## Install and run

Run commands from the repository root. CI uses Python 3.12.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
cp .env.example .env
```

`requirements-dev.txt` includes the application requirements plus pytest and
coverage tools. To install only application dependencies, use `requirements.txt`.
On Windows, activate the environment with `.venv\Scripts\Activate.ps1` in PowerShell.

Fill in the local `.env` using these names:

| Name | Purpose |
| --- | --- |
| `DB_URI` | MongoDB connection URI for the intended local/development database. |
| `DB_NAME` | Database name within that MongoDB deployment. |
| `ROCKY_URL` | Optional address of the AI server (`10.0.0.5:8000` or a full URL). Defaults to `https://rocky.cs.kent.edu`. |
| `ROCKY_MODEL` | Optional model name to request. Blank uses the first model `ROCKY_URL` lists at `/v1/models`. Set it for servers with many models; with `TEMP_OPENAI_KEY` set it defaults to `gpt-4.1-mini`. |
| `TEMP_OPENAI_KEY` | Temporary. When set, Rocky uses this OpenAI key and `https://api.openai.com` instead of `ROCKY_KEY` and the CS department server. Remove it to switch back. |
| `ROCKY_KEY` | Bearer token for the student Rocky assistant. Not needed to save ungraded homework. |

The database helper loads `.env` on first database access. The student Rocky
caller loads it before constructing the client. Environment values take
precedence over fallback values in Streamlit secrets. Do not put real credentials
in `.env.example` or documentation; `.env` is ignored by Git.

Streamlit deployments can supply the same keys through Streamlit secrets. If you
create a local `.streamlit/secrets.toml`, keep it out of Git; `.gitignore`
explicitly excludes that file and local environment variants.

```bash
python -m streamlit run app/app.py
```

Use the local URL printed by Streamlit. Launching `app/app.py` as an ordinary
Python script does not start the Streamlit application.

Application dependencies have version bounds, including an explicit `requests`
dependency for Rocky. Streamlit 1.63 or newer is required for the registered page
visibility and UI APIs used here. The theme lives in `.streamlit/config.toml` and
uses built-in fonts. A lockfile is not supplied yet.

## Accounts and database preparation

### Appearance and lists

Choose **Settings → Theme → Light / Dark / Use system setting** in Streamlit's
top-right menu. `.streamlit/config.toml` supplies both native variants, including
table, widget, and sidebar colors. The Account page explains where to switch;
**Log out** appears only in the sidebar.

The dashboard shows course cards and a short To do panel. Open a course for
Assignments, Grades, or professor People management. Assignment hubs show
searchable compact rows with one selected group. Lists show at most five entries;
**See more** opens a popup with five per page. Rosters and enrollment dialogs also
fetch five people per page. The assignment editor selects one question at a time;
student submission details select one attempt. Study plans and recent visits
remain available under collapsed sections rather than expanding the dashboard.

New/edited questions require content, a topic, a professor reference answer, and
positive points. `authored_problem`/`authored_problems` enforce this in database
write helpers and publication checks; UI handlers validate too. Blank partial-credit
guidance delegates scoring discretion to Rocky. The legacy normalization path
continues to support historical snapshots. The JSON Schema's `$defs.authored`
describes stricter authoring without invalidating old saved submissions.

### Background grading

The app starts one shared background grader per server process. Accepted answers
are the durable MongoDB queue, so students can keep working or leave the page.
For a host that suspends idle Streamlit processes, set
`HOMEWORK_GRADING_WORKER=external` in the Streamlit environment and run an
always-on worker with the same DB and Rocky configuration:

```bash
PYTHONPATH=app .venv/bin/python -m homework.worker
```

Use a process supervisor to restart it. Temporary Rocky outages retry
automatically; invalid scores/input require an explicit retry. Apply the updated
`docs/assignment-validation.js` to add retry, practice-suggestion, and professor
override validation and the queue index. Existing submissions require no backfill.

Rocky scores now remain tentative until a professor confirms them or saves an
override. The student course header shows confirmed points, unconfirmed Rocky
points, and a combined estimate in a small score bar, refreshed every five
seconds. The most recent professor decision wins per assignment; the same
assignment's Rocky result and other attempts cannot add duplicate points.
Existing professor overrides count as confirmed, while historical AI-only
results remain tentative. `professor_grade.source` records `rocky` or
`professor` for new confirmations; it is optional for legacy documents.

Public registration creates students. There is no public professor signup or
role-promotion screen. A development professor account must have
`permissions: "professor"` provisioned in MongoDB by someone managing that
database. Classes must reference that user's ObjectId in `instructor_id` for
ownership checks to work. The repository does not include a complete seed script.

Professors can enroll existing students into their own classes. Enrollment is
stored in `students` as a relationship between a user and a class. A student
without enrollments or posted homework will see an empty homework list.

For assignment/submission database validation, open `mongosh` against the intended
database, with the shell's working directory at the repository root, and run:

```javascript
load("docs/assignment-validation.js")
```

This script changes database validators and creates assignment/submission indexes;
it is a manual database setup action, not an app-startup step. It does not seed
users/classes, backfill old records, or check cross-collection relationships.
See [Assignments and submissions](assignments.md) before applying it.

## Tests

Install `requirements-dev.txt` and run from the repository root:

```bash
python -m pytest
python -m pytest -m unit
python -m pytest -m regression
```

The markers overlap: unit tests isolate functions and data contracts, while
regression tests protect current application rules and flows. Running the full
suite executes each test once. See the [README testing guide](../README.md#testing)
for coverage scope, adding tests, and the future Playwright/Chromium phase.

To run only the problem-format and submission-flow regressions:

```bash
python -m pytest tests/test_homework.py
```

To run the same coverage command as CI:

```bash
python -m pytest --cov=app --cov-report=term-missing --cov-report=xml --cov-report=html --junitxml=test-results.xml
```

`tests/conftest.py` exposes the `app/` import path and blocks live MongoDB and HTTP
access for the default test suite. Tests mock database operations; Rocky tests
mock HTTP requests. Existing Streamlit page regressions use `AppTest`. Running
the suite does not require `.env`, live credentials, an app server, or a browser.
Playwright is not installed in this phase; browser/behavioral tests are deferred.

CI runs on pushes, pull requests, merge groups, and manual dispatch, and uploads
coverage/test reports as the `test-reports` artifact. Passing these mocked tests
does not verify live database configuration or Rocky availability.

## Common setup issues

| Symptom | What to check |
| --- | --- |
| Missing database secrets or unavailable login | Supply both `DB_URI` and `DB_NAME`; check connectivity and database credentials. |
| No professor dashboard | Public signup always creates students; check the provisioned role and sign in again after changing it. |
| Professor cannot use a class | Check that `classes.instructor_id` is the professor's BSON ObjectId. |
| Student has no homework | Check enrollment, assignment status, and posted date. Date-only inputs become midnight UTC. |
| Rocky unavailable | Check `ROCKY_KEY`, endpoint connectivity, and server logs. Answers save first; grading failures leave a retryable attempt. Check professor reference answers and the submission validator as well. |
| Tests attempt to connect to MongoDB | Mock the relevant database helper; the test fixture intentionally rejects live connections. |
| Tests attempt a live HTTP request | Mock the HTTP call (for example, Rocky's `requests.get`/`requests.post`); the shared fixture intentionally blocks real requests. |

For changes to the grading contract, update [the AI guide](ai-grading.md),
[problem JSON Schema](homework-problem.schema.json), and normalization/tests
together. Keep implemented behavior distinct from planned grading features.

For issue #61 grading, run `python -m pytest tests/test_grading.py` and
`node tests/test_grading_migration.js`. The latter checks the validator upgrade
without MongoDB. Apply `docs/assignment-validation.js` to databases that still
enforce the old ungraded-only status enum before deploying the new grader.
