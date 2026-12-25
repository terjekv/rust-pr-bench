# Changelog

All notable changes to Rust PR Bench will be documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.5.1] - 2026-12-26

### Security

- Update the bundled cache transport to fast-xml-parser 5.12.2, semver 7.8.6 and
  Undici 6.29.2. Restrict cache requests to literal directory paths.
- Limit pull request write access to the reusable workflow's report job, disable
  credential persistence on checkout, and pass matrix inputs through environment variables.
- Only read history from and manage reports published by the GitHub Actions bot.
- Update the sample lockfile to serde_json 1.0.157.

### Fixed

- Compare matching Callgrind cases when the base and head Cargo targets have different names.
- Isolate measurement directories from the checkout and ignore stale measurements.
- Support the exact IAI-Callgrind 0.16.2 runner alongside 0.16.1.

### Changed

- Refresh pinned GitHub Actions and the cache bundler. Use Python 3.15 in the
  composite action and CI, and Node.js 26 for the CI build.
- Test with Gungraun 0.20.2 and PostgreSQL 19.0.

## [1.5.0] - 2026-12-05

### Added

- Publish each comparison and its effective threshold in the backend summaries.
  Final workflow publishers can reuse the comment renderer across benchmark lanes.

### Changed

- Lead PR comments with the benchmark verdict or **Performance · No benchmarks selected**
  for an empty selection. Show missing measurements, total runner time, and the slowest job.
  Link to the complete evidence archive with detailed reports, per-metric comparisons,
  cache observations, and compilation times.

## [1.4.1] - 2026-10-31

### Added

- Allow reusable-workflow callers to select a runner image with `runs_on`. Compilation and
  execution use the same image; the default remains `ubuntu-latest`. This lets callers select
  a newer profiler when the default image cannot read symbols in their Rust executables.

### Changed

- Update the pinned installer, Python/Node setup, and artifact-transfer actions.
- Refresh the sample application to Gungraun 0.20.0 while retaining legacy runner coverage.
- Upgrade the bundled cache transport to `@actions/cache` 6.3.0 and regenerate its license notices.

### Security

- Update the bundled Undici dependency to 6.29.1 for its security fixes.

## [1.4.0] - 2026-10-31

### Added

- Add caller-defined target tags and execution profiles to both interfaces, with
  target/tag selection before compilation and retained selection evidence.
- Reuse executable bundles when selected targets are a verified subset of an exact
  warmed catalog, keeping measurements fresh and profile histories separate.
- Add independent build/executable cache-write controls and versioned operation IDs.
- Report setup, readiness, benchmark-command, and teardown execution durations.

### Fixed

- Mark lane timing snapshots provisional and distinguish elapsed spans, aggregate
  runner work, artifact transfers, and unavailable queue measurements accurately.

## [1.3.0] - 2026-09-10

### Added

- Cache Cargo downloads, compiled build outputs, and exact-version Gungraun/IAI runners in both
  interfaces, with `cache`, `cache_namespace`, and `cache_save` controls and explicit writer selection.
- Add opt-in executable reuse with `cache_binaries`, `binary_cache_key`, and `binary_cache_paths`.
  Exact source/build matches restore verified runtime bundles and skip Cargo compilation, linking,
  and dependency-cache transfers while running fresh benchmark measurements.
- Add `compile_only` for main-branch cache warming and document compatible sharing with caller CI.
- Report cache outcomes, restore/save timings, sizes, Cargo fresh/rebuilt counts, executable reuse,
  and available job and artifact-transfer timings. Expose `performance_path` in the composite action.
- Verify cold/warm caches through both public interfaces, including exact executable hits and
  expected invalidation when hosted runner images change.

### Changed

- Compile compatible composite-action cases together by revision while retaining separate
  measurements and setup/readiness/teardown lifecycles.
- Preserve embedded runtime paths with stable private worktrees when executable reuse is enabled.
- Bundle Cargo-reported helper binaries, shared libraries, build-script outputs, and declared assets;
  verify their identity and complete file manifest before executing restored benchmarks.

### Fixed

- Replace generated runtime directories and declared asset snapshots before each revision runs,
  removing files that exist only in the other revision.
- Fall back to Cargo for incomplete or incompatible executable bundles and exclude native-CPU
  compiled outputs from persistent reuse, including target-specific Rust flags.
- Report competing cache reservations as `contended`, with key-component diagnostics for misses.

## [1.2.0] - 2026-08-30

### Added

- Add isolated setup, readiness, and guaranteed teardown hooks for each head and base benchmark
  execution, with environment-file handoff and captured lifecycle logs.
- Exercise both public interfaces against a real PostgreSQL container with a `SELECT 1` smoke
  benchmark in the pull-request self-test workflow.

### Changed

- Update `taiki-e/install-action` and refresh the sample application's transitive Rust dependencies.

## [1.1.1] - 2026-08-30

### Fixed

- Compare target-level totals using only metric identities present in both revisions, so adding or
  removing an independent Criterion function is reported as an unknown metric instead of a false
  aggregate performance regression.

## [1.1.0] - 2026-08-29

### Added

- Read Cargo benchmark target `required-features` during autodiscovery and enable them only for
  the target that declares them.
- Allow explicit benchmark specifications to declare `required_features` as a string or array.

### Changed

- Clarify why composite-action examples quote boolean and numeric inputs while reusable-workflow
  examples use typed YAML values.

### Fixed

- Prevent workspace benchmark targets from being skipped when another package's benchmark needs
  an opt-in Cargo feature.

## [1.0.0] - 2026-08-16

### Added

- License the project under the MIT License.
- Add a stable CI verification gate and a private vulnerability reporting policy.
- Add a root composite action for sequential Gungraun and Criterion base-versus-head comparisons.
- Add a parallel reusable workflow with precompiled benchmark artifacts and dynamic fan-out.
- Add sticky PR reports, regression outputs, configurable gates, and label-approved exceptions.
- Preserve exact runner interoperability with an `iai-callgrind 0.16.1` benchmark on an older
  revision without exposing legacy backend aliases in the new API.

### Changed

- Establish `terjekv/rust-pr-bench` as the new canonical project identity.
- Start a clean `v1` public API using only `gungraun`, `criterion`, and `all` backend values.
- Make pull-request comment updates best-effort when fork token permissions are read-only.

### Security

- Pin every external GitHub Action and CI container to an immutable commit or image digest.

### Fixed

- Resolve reusable-workflow helper checkouts from the called workflow's repository and commit,
  rather than from the consuming repository's pull-request revision.

### Removed

- Remove the deprecated `iai-callgrind`, `iai`, and `callgrind` public backend aliases.
- Remove `regression_threshold_pct_iai_callgrind` and the legacy compatibility workflow path.

## Project history

Rust PR Bench originated in
[`terjekv/github-action-iai-callgrind`](https://github.com/terjekv/github-action-iai-callgrind).
That repository retains the historical changelog and existing `v1`–`v3` compatibility releases.

[Unreleased]: https://github.com/terjekv/rust-pr-bench/compare/v1.5.0...HEAD
[1.5.0]: https://github.com/terjekv/rust-pr-bench/compare/v1.4.1...v1.5.0
[1.4.1]: https://github.com/terjekv/rust-pr-bench/compare/v1.4.0...v1.4.1
[1.4.0]: https://github.com/terjekv/rust-pr-bench/compare/v1.3.0...v1.4.0
[1.3.0]: https://github.com/terjekv/rust-pr-bench/compare/v1.2.0...v1.3.0
[1.2.0]: https://github.com/terjekv/rust-pr-bench/compare/v1.1.1...v1.2.0
[1.1.1]: https://github.com/terjekv/rust-pr-bench/compare/v1.1.0...v1.1.1
[1.1.0]: https://github.com/terjekv/rust-pr-bench/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/terjekv/rust-pr-bench/releases/tag/v1.0.0
