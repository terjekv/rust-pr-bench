# Rust PR Bench

Rust PR Bench compares Rust benchmark results between a base and head revision using
[Gungraun](https://gungraun.github.io/gungraun/),
[Criterion](https://bheisler.github.io/criterion.rs/book/), or both. It produces a job summary,
can maintain a sticky pull-request report, and can fail CI when a regression exceeds a configured
threshold.

This repository is the successor to
[`terjekv/github-action-iai-callgrind`](https://github.com/terjekv/github-action-iai-callgrind).
The original repository remains available for existing `v1`–`v3` reusable-workflow consumers.

[v1.5.1](https://github.com/terjekv/rust-pr-bench/releases/tag/v1.5.1) (2026-12-26)
updates the bundled cache dependencies, restricts workflow permissions, and fixes
comparisons across renamed Callgrind benchmark targets. If you pin an exact version,
update both the action and the reusable workflow to pick up the security fixes.

## Choose an interface

Rust PR Bench provides two interfaces backed by the same comparison and reporting code:

- The root action is the simplest interface and is suitable for GitHub Marketplace. It runs all
  selected benchmark cases sequentially in one caller-owned job.
- The reusable workflow precompiles and fans benchmark cases out across a dynamic job matrix. Use
  it for larger suites where parallel execution is worth the additional jobs and artifacts.

Input syntax differs between the interfaces:

- Root composite-action inputs are strings. Quote booleans and numbers, such as `"true"` and
  `"3"`.
- Reusable-workflow inputs use the types declared by `workflow_call`. Write booleans and numbers
  without quotes, such as `true` and `3`.

Both interfaces compile and run code from the selected revisions, including Cargo build scripts.
Use `pull_request` for PR benchmarks, keep secrets out of the job, and use a fresh runner for
untrusted changes. Keep command inputs and helper repository overrides under maintainer control.
The [GitHub Actions security guide](https://docs.github.com/en/actions/reference/security/secure-use)
explains how to limit token access.

## Root action

The action requires an Ubuntu runner and a full checkout so both revisions are available. The
caller controls job permissions; `pull-requests: write` is needed only when PR comments are enabled.
Comment updates are best-effort: fork pull requests normally receive a read-only token, so the
report remains available in the job summary when GitHub does not permit the action to update the PR.

```yaml
name: Rust PR Bench

on:
  pull_request:

permissions:
  contents: read
  pull-requests: write

jobs:
  bench:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
        with:
          persist-credentials: false
          fetch-depth: 0

      - name: Compare benchmarks
        id: bench
        uses: terjekv/rust-pr-bench@v1
        with:
          # Composite-action inputs are strings.
          backend: all
          auto_discover: "true"
          regression_threshold_pct_gungraun: "3"
          regression_threshold_pct_criterion: "10"
          fail_on_regression: "true"
```

## Parallel reusable workflow

Call the reusable workflow directly from a job. The workflow owns its Ubuntu jobs, matrix,
precompiled benchmark artifacts, report artifact, and PR comment.

```yaml
name: Rust PR Bench

on:
  pull_request:

permissions:
  contents: read
  pull-requests: write

jobs:
  bench:
    uses: terjekv/rust-pr-bench/.github/workflows/rust-pr-bench.yml@v1
    with:
      # Reusable-workflow booleans and numbers are typed values.
      backend: all
      auto_discover: true
      feature_sets_json: >-
        [
          {"name":"default","features":""},
          {"name":"simd","features":"simd"}
        ]
      regression_threshold_pct_gungraun: 3
      regression_threshold_pct_criterion: 10
      fail_on_regression: true
```

## Features

- Compares pull-request head and base revisions using isolated Git worktrees.
- Supports Gungraun instruction/event counts, Criterion wall-clock measurements, or both.
- Discovers standalone and workspace benchmark targets or accepts explicit commands.
- Tests multiple Cargo feature sets and honors benchmark target `required-features`.
- Forms target-level deltas only from metric identities present in both revisions; added or removed
  benchmark functions remain visible as unknown metrics without skewing the aggregate.
- Manages per-execution setup, readiness, and guaranteed teardown for service-backed benchmarks.
- Supports benchmarks moved between workspace members.
- Selects the exact Gungraun runner required by each benchmark executable.
- Can run legacy `iai-callgrind` benchmarks using version 0.16.1 or 0.16.2 during migration.
- Publishes Markdown summaries and sticky PR comments with bounded history.
- Exposes raw and unaccepted regression signals separately.
- Supports label-approved, auditable exceptions for intentional regressions.

The reusable workflow also accepts `runs_on` (default: `ubuntu-latest`). Set, for example,
`runs_on: ubuntu-26.04` to choose the OS image for every workflow job, including both
compilation and measurements. This keeps precompiled executables compatible with the
measurement runners and permits selecting a newer Valgrind when an older image cannot
load a Rust executable's symbols. The composite action uses its caller's runner instead.

## Inputs

The action and reusable workflow share the inputs below. As noted above, action values are strings;
reusable-workflow booleans and numbers use their native YAML types.

| Input | Default | Description |
| --- | --- | --- |
| `backend` | `gungraun` | `gungraun`, `criterion`, or `all` |
| `benchmarks_json` | `[]` | Explicit benchmark specifications |
| `benchmark_config_json` | `{}` | Versioned target metadata and execution profiles |
| `select_tags_json` | `[]` | Include targets with any selected tag |
| `select_targets_json` | `[]` | Include explicit `backend:manifest:target` IDs alongside tag matches |
| `profile` | empty | Execution profile defined in `benchmark_config_json` |
| `auto_discover` | `true` | Discover `benches/*.rs` when no explicit specifications are supplied |
| `auto_detect_moved_benchmarks` | `false` | Pair uniquely moved workspace benchmarks across revisions |
| `feature_sets_json` | default feature set | Feature combinations to test |
| `working_directory` | `.` | Cargo project or workspace directory |
| `toolchain` | `stable` | Rust toolchain |
| `cargo_args` | empty | Extra Cargo arguments |
| `cache` | `true` | Enable persistent Cargo and runner caches |
| `cache_save` | `true` | Allow elected writers to save; false restores only |
| `cache_save_build` | `true` | Allow saving Cargo build caches when `cache_save` is enabled |
| `cache_save_executables` | `true` | Allow saving executable bundles when `cache_save` is enabled |
| `cache_namespace` | `default` | Namespace for compatible CI/benchmark caches |
| `cache_binaries` | `false` | Reuse exact executables across runs for reproducible builds |
| `binary_cache_key` | empty | Version external build inputs and custom environment |
| `binary_cache_paths` | `[]` | Additional repository-relative runtime files/directories to bundle |
| `compile_only` | `false` | Warm head build caches without measurements or lifecycle hooks |
| `setup_command` | empty | Runtime setup run separately for head and base |
| `readiness_command` | empty | Readiness probe retried after setup |
| `teardown_command` | empty | Cleanup always attempted after each execution |
| `readiness_timeout_seconds` | `60` | Per-execution readiness timeout |
| `criterion_cli_args` | `--noplot` | Criterion bench-binary arguments |
| `criterion_statistic` | `mean` | `mean` or `median` |
| `base_sha` | PR base SHA | Explicit base revision |
| `head_sha` | PR head SHA | Root-action-only explicit head revision |
| `regression_threshold_pct` | `3` | Generic regression threshold |
| `regression_threshold_pct_gungraun` | `-1` | Gungraun override; `-1` uses the generic threshold |
| `regression_threshold_pct_criterion` | `-1` | Criterion override; `-1` uses the generic threshold |
| `fail_on_regression` | `false` | Fail for an unaccepted regression above its threshold |
| `regression_override_label` | empty | Label required to approve PR-body exceptions |
| `comment_mode` | `always` | `always`, `on-regression`, or `never` |

The reusable workflow resolves its helper scripts from the exact called-workflow commit. It also
exposes `action_repository` and `action_ref` overrides for testing a fork or pull-request revision
of the workflow implementation. These overrides also select the report code. Only the report
job requests pull request write access. All reusable workflow checkouts disable credential
persistence, so builds that need private dependencies must arrange access separately.

## Build caching

Both interfaces cache Cargo downloads, build outputs, and exact-version runner
installations. The composite action groups compilation by revision and keeps
measurements isolated. Reports show cache outcomes, timings, and Cargo fresh/rebuilt
artifact counts. Set `cache_binaries: true` to skip compilation and linking on an
exact executable hit while still measuring both revisions. This opt-in requires
reproducible builds and declarations for external inputs and extra runtime files.

Use `compile_only: true` in a main-branch workflow to populate caches that later PRs
can restore. [Cache configuration and diagnostics](docs/caching.md) covers namespace
compatibility, writer selection, native CPU tuning, and examples for existing CI.

## Service lifecycle hooks

Service-backed benchmarks can use runtime lifecycle commands without putting Docker or process
management in the benchmark binary:

```yaml
setup_command: |
  NAME="bench-postgres-${RUST_PR_BENCH_EXECUTION_ID}"
  printf 'PG_CONTAINER=%s\n' "$NAME" >> "$RUST_PR_BENCH_ENV_FILE"
  docker run --detach --name "$NAME" --publish 127.0.0.1::5432 \
    --env POSTGRES_PASSWORD=bench \
    postgres:19.0-alpine3.25@sha256:6b82e2d3451fb17269ec8993e3aaad8e02f8d729c8c207a0a3cb83a3e938b6b8
  PORT="$(docker port "$NAME" 5432/tcp | sed 's/.*://')"
  printf 'DATABASE_URL=postgres://postgres:bench@127.0.0.1:%s/postgres\n' "$PORT" \
    >> "$RUST_PR_BENCH_ENV_FILE"
readiness_command: |
  # The image briefly starts a temporary server while initializing. Wait until
  # the final PostgreSQL server has replaced the entrypoint as PID 1.
  docker exec "$PG_CONTAINER" sh -ceu \
    'test "$(cat /proc/1/comm)" = postgres'
  docker exec "$PG_CONTAINER" pg_isready --username postgres
teardown_command: |
  docker rm --force "$PG_CONTAINER"
readiness_timeout_seconds: 90
```

The lifecycle is `setup` → `readiness` → benchmark → `teardown` for head, followed by the same
fresh sequence for base. Each command runs from `working_directory` after the relevant revision is
checked out. Readiness is retried once per second until it succeeds or its timeout expires. Teardown
is attempted even when setup, readiness, compilation, or measurement fails; only runner termination
or job cancellation can prevent it.

The reusable workflow runs every benchmark/feature/backend matrix case in its own job. The root
action runs cases sequentially, but still gives every head and base execution a separate lifecycle.
Rust PR Bench does not carry lifecycle environment state between executions. Use
`RUST_PR_BENCH_EXECUTION_ID` for unique container, database, network, or volume names when matrix
jobs may run concurrently. A caller that deliberately wants shared state must make its commands
connect to a caller-managed external service explicitly.

Lifecycle commands receive these environment variables:

- `RUST_PR_BENCH_SIDE`: `head` or `base`.
- `RUST_PR_BENCH_EXECUTION_ID`: unique, shell-safe identifier for this execution.
- `RUST_PR_BENCH_ENV_FILE`: fresh per-execution file for passing values to later stages.
- `RUST_PR_BENCH_REPOSITORY`: absolute caller-repository checkout path.
- `RUST_PR_BENCH_WORKING_DIRECTORY`: absolute command working directory.
- `CARGO_TARGET_DIR`: isolated target directory used by the benchmark.

The setup command can append `NAME=value` lines to `RUST_PR_BENCH_ENV_FILE`. An optional `export`
prefix followed by a space is accepted; values are treated literally, without shell evaluation. These values are loaded
for readiness, the benchmark, and teardown, then the file is deleted. `CARGO_TARGET_DIR` and
`RUST_PR_BENCH_*` variables cannot be overridden through the file. Do not print secrets: command
output is captured in lifecycle logs.

The reusable workflow uploads `head.setup.log`, `head.readiness.log`, `head.teardown.log`, and their
base equivalents with the case result whenever the corresponding commands are configured. Failed
stage output is also included in the benchmark error diagnostics and report stage label.

## Outputs

Both interfaces publish a compact PR comment with threshold verdicts, expandable
base/head comparisons, and a **Complete evidence** link to the full report and
build and cache observations. The footer links to the workflow and slowest job.
Timings shown while the workflow is running are provisional. An explicitly empty
plan (`benchmarks_json: '[]'` with `auto_discover: false`) displays
**Performance · No benchmarks selected**. Missing selected measurements display
**Performance · Results incomplete**. Existing comment modes and regression gates
still apply.

Callers that publish after a workflow finishes can reuse the same renderer.
Run `python3 scripts/compact_report.py --final` with a JSON object on stdin.
Supply the GitHub `run` and `jobs`, raw benchmark `results`, and one entry in
`lanes` per report artifact. Each lane maps its `summary-<backend>.json`
filenames to decoded objects. For older artifacts also supply the corresponding
`report-<backend>.md` text. Set `expected` to an array of `[backend, benchmark_name]`
pairs, an empty array for confirmed empty selection, or `null` for a missing plan.
Optional `scope_states` maps caller-defined scopes to their outcomes (use
`passed` for success). Optional `problems` lists unavailable evidence. The
renderer returns JSON with `comment` and `problems`. Append the evidence upload’s
artifact URL to the footer before publishing.

Both interfaces expose:

- `has_regressions`: at least one measurement exceeded its configured threshold, including an
  accepted regression.
- `has_unaccepted_regressions`: at least one threshold regression lacked an approved exception.

The root action additionally exposes:

- `had_errors`: at least one benchmark command failed.
- `report_path`: absolute path to the generated Markdown report for later workflow steps.
- `performance_path`: JSON file with cache outcomes, keys and build observations.
- `selection_path`: JSON file with selected cases, skipped targets, tags, and profile.

## Benchmark configuration

When `benchmarks_json` is empty and `auto_discover` is enabled, benchmark filenames route cases:

- A name containing `gungraun`, `iai_callgrind`, or `callgrind`, but not `criterion`, selects
  Gungraun.
- A name containing `criterion`, but no Callgrind-family marker, selects Criterion.
- Other names run for every selected backend.

Explicit entries may be strings or objects:

```yaml
benchmarks_json: >-
  [
    {"name":"parser-events","bench":"parser_gungraun","backend":"gungraun"},
    {
      "name":"parser-time",
      "bench":"parser_criterion",
      "backend":"criterion",
      "criterion_args":"--noplot --sample-size 80 --measurement-time 6"
    }
  ]
```

Object fields include:

- `name`: report label.
- `bench`: Cargo benchmark target.
- `backend`: `gungraun` or `criterion`.
- `command`: complete command override.
- `manifest_path`, `package`, and `args`: Cargo command helpers.
- `required_features`: benchmark-specific Cargo features that are always enabled.
- `criterion_args`: per-benchmark Criterion arguments.
- `head`, `base`, `head_command`, and `base_command`: explicit mappings when a benchmark moved or
  changed names.

For example, a Gungraun benchmark can compare against an older IAI-Callgrind target without making
IAI-Callgrind part of the new public backend API:

```json
[
  {
    "name": "parser-migration",
    "bench": "parser_gungraun",
    "backend": "gungraun",
    "base": {"bench": "parser_iai_callgrind"}
  }
]
```

## Target tags and execution profiles

Tags and profiles are optional caller-owned configuration. Rust PR Bench does not
define repository scopes, tag names, profile names, path policies, or GitHub label
mappings. Existing callers keep their current selection and execution settings.

`select_tags_json` and `select_targets_json` select their union before creating
compilation and execution matrices. Target selectors use the canonical
`backend:manifest_path:bench` identity, where the default manifest is `Cargo.toml`
relative to `working_directory`. Unknown explicit selectors are errors.

Specifications in `benchmarks_json` may contain `tags` and per-target `profiles`.
For autodiscovery, optional metadata references discovered target identities:

```yaml
benchmark_config_json: >-
  {
    "version": 1,
    "targets": {
      "criterion:Cargo.toml:sample_criterion_bench": {"tags": ["arithmetic"]}
    },
    "profiles": {
      "interactive": {"criterion_args": "--noplot --sample-size 10 --measurement-time 1"},
      "laboratory": {"criterion_args": "--noplot --sample-size 100 --measurement-time 10"}
    }
  }
select_tags_json: '["arithmetic"]'
profile: interactive
```

Profiles accept `criterion_args` and `gungraun_args`, including backend-native case
filters. Per-target profile settings override defaults. A profile changes execution
arguments, never Cargo settings; custom command overrides manage their own settings
instead of using profiles. Both revisions receive the same profile arguments,
including moved targets. Callers own any legacy per-group overrides or incompatible
cases in their benchmark binaries.

Profiles have separate feature/history labels while retaining compatible executable
identities. Selection evidence records targets, tags, profile, effective arguments,
and selected/skipped reasons. The composite action exposes `selection_path`; the
reusable workflow retains `selection.json` artifacts.

Full catalogs support exact verified subset restores from warmed executable
bundles. Missing or incompatible bundles compile only the selected targets.
Runtime-only profile changes do not invalidate executable caches; measurements
always run fresh.

`cache_save_build` and `cache_save_executables` independently control elected writers
and default to `true`. The existing `cache_save` switch remains the master control.
Callers can restore large build caches without writing PR duplicates while keeping
useful executable bundles.

Build/cache JSONL records include versioned operation IDs for deduplicating artifact
copies. Execution evidence separates setup, readiness, benchmark command, teardown,
and total duration. Benchmark-command time includes compilation on Cargo fallback.
Lane reports are provisional snapshots of completed jobs: elapsed spans include gaps
and dependency waits, and queue time is unavailable. Callers combining lanes should
publish final aggregates only after selected work terminates.

## Feature sets

`feature_sets_json` is an array of names or objects:

```json
[
  {"name":"default","features":""},
  {"name":"simd","features":"simd"},
  {"name":"minimal","features":"serde","no_default_features":true}
]
```

Autodiscovery reads `required-features` from each Cargo `[[bench]]` target and combines them with
the selected feature set. Declare target-specific requirements there instead of placing them in a
global feature set, which applies to every discovered benchmark. Workspace members without those
target requirements are then left unchanged. Explicit benchmark objects can provide the equivalent
`required_features` string or array.

## Intentional regression exceptions

Set `regression_override_label` to require an explicit approval label. A PR can then declare
bounded exceptions in one fenced block:

````markdown
```rust-pr-bench
{
  "accept_regressions": [
    {
      "benchmark": "verify_password",
      "backend": "gungraun",
      "feature": "constant-time",
      "max_regression_pct": 25,
      "reason": "Constant-time verification"
    }
  ]
}
```
````

The approval label must have been applied after the most recent PR-body edit. Editing the directive
invalidates an older approval. Reports always show the measured regression; approval only changes
whether it is considered unaccepted by the CI gate.

## Migrating from `github-action-iai-callgrind`

Existing callers may remain on the original repository and its `v1`–`v3` tags. Migration is
explicit because GitHub Actions does not follow repository-rename redirects.

For the parallel workflow, change only the repository and major version first:

```diff
- uses: terjekv/github-action-iai-callgrind/.github/workflows/rust-pr-bench.yml@v3
+ uses: terjekv/rust-pr-bench/.github/workflows/rust-pr-bench.yml@v1
```

Then replace deprecated public values:

- `backend: iai-callgrind`, `iai`, or `callgrind` → `backend: gungraun`
- `regression_threshold_pct_iai_callgrind` → `regression_threshold_pct_gungraun`

The original compatibility workflow path does not exist in this repository. Use
`.github/workflows/rust-pr-bench.yml` or migrate to the root action.

## Development

The cache transport bundles GitHub's official `@actions/cache` toolkit. After
changing its source or npm dependencies, run `npm ci --ignore-scripts`, `npm run build`,
and `npm test`; commit `package-lock.json` and `dist/cache` together. Consumers use
the checked-in bundle and do not install npm packages.

Run the local tests with:

```bash
actionlint
python3 -m unittest discover -s tests -v
npm test
cargo clippy --manifest-path examples/sample-rust-app/Cargo.toml \
  --all-targets --all-features -- -D warnings
```

The sample CI workflow exercises Gungraun, Criterion, mixed runner versions, both public interfaces,
regression outputs, and the service lifecycle hooks against a real PostgreSQL `SELECT 1` query.

## License

Rust PR Bench is licensed under the [MIT License](LICENSE).
