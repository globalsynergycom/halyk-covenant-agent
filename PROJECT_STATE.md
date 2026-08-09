# PROJECT_STATE — Halyk Covenant Agent

## CURRENT VERSION
`v0.1.1` — freeze-safe hotfix candidate.

## STABLE VERSION
`v0.1-crashfix` remains the rollback baseline.

Rollback assets:
- `versions/v0.1-crashfix/`
- `versions/halyk-covenant-agent-v0.1-crashfix.zip`
- `./USE_STABLE.sh`

`v0.1.1` is not promoted to stable by this step because MASTER explicitly prohibited a full benchmark for the hotfix.

## CURRENT STATUS
`HOTFIX_TESTED_SELECTIVE_NO_FULL_BENCHMARK`

The requested narrow hotfix is implemented and passes unit/selective/smoke tests. No architecture rebuild and no full public benchmark were performed.

## WHAT WORKS
- Existing ZIP/directory ingestion.
- Public dataset discovery and scenario/account mapping.
- Existing current-loan-agreement selection with obsolete/draft filtering.
- Existing Article 6 extraction and OpenAI-compatible LLM call path.
- Existing submission schema and public scorer.
- Per-covenant trace dump: `<submission>.traces/<scenario>/<covenant>.json`.
- Python operator engine for final status when `actual + operator + threshold` are already present.
- Backward compatibility: if `operator/threshold` are absent, existing LLM status is used.
- One deferred scenario-level retry after the primary pass.
- P1/P5 regression fixtures under `tests/` only.
- Hardcode guard for production source.
- Rollback to v0.1-crashfix snapshot.

## WHAT DOES NOT WORK / NOT CHANGED
- The existing prompt does not require `operator` or `threshold`; therefore Python status override activates only when those fields are already returned.
- Model/provider configuration was not changed.
- No secondary provider was added.
- No cache/resume subsystem was added.
- Existing version-resolution heuristics were not redesigned.
- Existing evidence logic was not redesigned.
- No full benchmark was run.

## PUBLIC BENCHMARK
No full public benchmark was run for v0.1.1 by explicit MASTER instruction.

Metrics for this hotfix remain:
- Status Accuracy: `NOT_MEASURED_IN_V0.1.1_HOTFIX`
- Actual Accuracy: `NOT_MEASURED_IN_V0.1.1_HOTFIX`
- Evidence Accuracy: `NOT_MEASURED_IN_V0.1.1_HOTFIX`
- Coverage: `NOT_MEASURED_IN_V0.1.1_HOTFIX`
- Full Runtime: `NOT_MEASURED_IN_V0.1.1_HOTFIX`

Smoke result:
- Public discovery: `PASS`

## TEST RESULTS
Pre-hotfix:
- `pytest -q`: `1 passed`
- public discovery smoke: `PASS`

Post-hotfix:
- full `pytest -q`: `13 passed in 0.49s` (includes retained evaluator/scoring tests from v0.1-evaluator-crashfix)
- selective P1/P5 + operator + deferred retry + hardcode guard: `6 passed in 0.39s`
- `python -m agent.hardcode_guard`: `PASS`
- public discovery smoke without API/benchmark: `PASS`
- rollback smoke in temporary copy: `PASS`
- `python -m compileall -q agent tests`: `PASS`

## API / MODEL CONFIGURATION
Unchanged from the supplied v0.1 code:
- one OpenAI-compatible endpoint configured through environment variables;
- `LLM_BASE_URL` unchanged;
- `LLM_API_KEY` unchanged/not included in archive;
- `LLM_MODEL` unchanged/not pinned in source;
- temperature: `0`;
- default request timeout: `180s`;
- default request retries: `3`.

No model/provider changes were made.

## KNOWN ERRORS / RISKS
- If a scenario still fails after its one deferred retry, the run fails instead of emitting a knowingly incomplete submission.
- Python operator override requires structured `operator` and `threshold` fields to be available.
- Existing document/version selection remains heuristic.
- Existing evidence validation remains limited to transaction-ID existence at validation time.
- Full-score impact of v0.1.1 is intentionally unknown until a later authorized benchmark.

## TOP ROOT CAUSES
No new ranking is claimed because no full benchmark was run.

Known structural risks retained from v0.1:
1. Semantic/calculation responsibility remains partly inside the LLM when deterministic fields are absent.
2. Version resolution is not a full clause-level amendment resolver.
3. Evidence validation is not yet full causal validation.

## DECISIONS MADE
- Implement only freeze-safe requested changes.
- Do not change model, provider, submission schema, Covenant DSL, dependencies, or prompts.
- Python operator status has precedence only when both operator and threshold are available.
- Deferred retry occurs exactly once after the primary scenario pass.
- Public P1/P5 values exist only in regression tests, never in production source.
- Hardcode guard scans production source for P1–P12 and TXN-Px literals.
- Preserve v0.1-crashfix as rollback baseline.

## CHANGES SINCE PREVIOUS VERSION
- Added `agent/operator_engine.py`.
- Added `agent/tracing.py`.
- Added `agent/hardcode_guard.py`.
- Updated `agent/validation.py`.
- Updated `agent/run.py`.
- Added `tests/test_operator_engine.py`.
- Added `tests/test_regression_p1_p5.py`.
- Added `tests/test_deferred_retry.py`.
- Added `tests/test_hardcode_guard.py`.
- Added `pytest.ini` to exclude rollback snapshots from test discovery.
- Added `USE_STABLE.sh`.
- Added rollback snapshot and original rollback ZIP under `versions/`.
- Updated README version/hotfix note.

## RECONSTRUCTION NOTE
This archive was reconstructed on 2026-08-09 from the verified `v0.1-evaluator-crashfix` package, then the previously recorded v0.1.1 freeze-safe hotfix was applied. The evaluator, scoring module, `RUN_PUBLIC_BASELINE.sh`, LLM configuration code, prompting, and dependencies were preserved byte-for-byte from the crashfix base. Rollback now restores that evaluator-crashfix baseline.

## NEXT STEP
Return v0.1.1 package and this state to MASTER. Do not run a full benchmark unless MASTER explicitly authorizes it. Next MASTER decision: accept v0.1.1 as hotfix candidate, then choose whether to run a narrowly scoped competition simulation or benchmark before promotion to stable.
