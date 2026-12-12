# Capture bundle publication — 12 December 2026

## Scope and result

Implemented [the publisher](../../sentinel/bundle.py) and [35 focused tests](../../tests/test_bundle.py) for the new ledger-to-capture bridge. The publisher accepts **already validated bytes** from its caller. It does not verify a ledger, interpret the provenance sidecar, establish that data is synthetic, or authenticate a source.

Final focused result: **35 tests passed in 0.033 seconds**, zero failures, errors or skips, on **Python 3.12.16, Linux 6.18.64 x86_64/glibc 2.41**. These are synthetic filesystem checks, not performance or crash-durability measurements. No Git writes, production source, live collector or paid runtime was used in this work stream.

## API and bounded inventory

```python
from sentinel.bundle import BundleError, publish_bundle

result = publish_bundle(new_directory, already_validated_member_bytes)
```

`already_validated_member_bytes` must be a mapping containing exactly these keys and immutable `bytes` values:

| Member | Maximum bytes |
|---|---:|
| `manifest.json` | 65,536 |
| `measurements.jsonl` | 1,048,576 |
| `provenance.json` | 16,777,216 |
| `assessment.json` | 1,048,576 |

The combined member-byte guard is 20 MiB. A fixed, small completion inventory is added separately. An empty `measurements.jsonl` is allowed as an explicitly present empty sample; semantic validation remains the bridge caller's responsibility. Unknown members, missing members, path-like keys, mutable buffers, text values and over-limit bytes are rejected before any destination is created. Input references are detached before filesystem writes; immutable byte values are retained unchanged.

The parent directory must already exist and is an operator-trusted choice. The function never creates parent chains. Existing destinations are refused, including empty directories, ordinary files, FIFOs and dangling symlinks. It reserves a fresh output directory with exclusive `mkdir`, requests private creation modes, and sets exact 0700/0600 modes on the tested POSIX host. A restrictive-umask test also observed those exact modes.

## Completion contract

The output directory appears before its files are finished. **Directory existence is not a completion signal.** Consumers must require `completion.json`, validate its exact inventory and then perform the relevant semantic/provenance verification. This work adds a writer, not a standalone trusted-bundle reader.

The publication sequence is:

1. Validate the complete bounded member mapping and calculate its hashes before reserving any destination.
2. Reserve one new private directory, recording its device/inode identity.
3. Create each member exclusively, retain its device/inode identity, write all bytes and `fsync` the open file descriptor. Short writes are completed; zero progress or a write/sync error fails the publication.
4. Write and sync a private `.completion.pending` file containing the exact member inventory.
5. Publish that already complete marker as `completion.json` with a hard link that cannot replace an existing name. There is no rename/replace fallback on an unsupported filesystem.
6. Remove the private pending name and attempt to sync the bundle directory and its parent. Report housekeeping/directory-sync problems without deleting a completed bundle.

Completion schema 1 has the exact fields `schema_version`, `bundle_format`, `status`, `members`, `total_member_bytes` and `byte_inventory_only`. The fixed values are `1`, `sentinel-capture-bridge`, `complete` and `true` respectively; `members` maps all four filenames to exact `bytes` and `sha256` values. There is no local source pathname or current wall clock in the marker. It is deterministic for the same four byte inputs.

The returned result has `status: published`, the completion filename/SHA-256, member inventory and total bytes, plus `staging_removed`, `directory_synced`, `parent_directory_synced` and a warnings list. Possible warning codes are:

| Code | Meaning |
|---|---|
| `completion_link_status_recovered` | The link call reported an error, but the owned synced marker inode was observed under the final completion name; the completed bundle was retained |
| `completion_staging_cleanup_failed` | The completed result remains, but the private pending name could not be removed safely |
| `bundle_directory_sync_unavailable` | The completed result remains; syncing its directory did not succeed or is unsupported |
| `parent_directory_sync_unavailable` | The completed result remains; syncing its existing parent did not succeed or is unsupported |

Python documents existing-directory refusal for `mkdir`, descriptor syncing through `fsync`, and hard-link creation through `os.link`. The Linux system-call manual documents that an existing link destination is preserved. These interfaces support the implementation choice; they do not establish platform-independent crash durability. [Python 3.12 `os` reference](https://docs.python.org/3.12/library/os.html), [Linux `link(2)` manual](https://man7.org/linux/man-pages/man2/link.2.html).

## Failure cleanup and concurrent names

A pre-completion error raises `BundleError`, a `ValueError` subtype, with `cleanup_complete`. Cleanup uses only recorded names/device/inode identities in the reserved directory. It never recursively deletes a directory. A changed file or replacement directory is preserved. If a competing publisher won the initial directory reservation, no content from that destination is treated as owned.

When an owned directory cannot be re-identified, a file could not be removed, or unrelated content prevents `rmdir`, the exception reports incomplete cleanup and the remaining directory has to be inspected. No completion marker created by this writer is deliberately left with its referenced files removed. A foreign completion name is preserved as foreign content; consumers must not trust that marker or any directory without checking the inventory.

An interrupt before marker publication cleans owned output and remains an interrupt. If the function catches an interrupt while it can observe its own final marker, it preserves the completed files and re-raises with `bundle_published = True`. Interrupts during later housekeeping likewise retain the completed result and carry that attribute. Uncatchable termination or hardware failure is outside these guarantees; inspect any surviving output rather than inferring success from a directory name.

This is **marker publication**, not atomic publication of the whole directory. Ownership checks reduce accidental cleanup of competing content; they are not protection against a hostile filesystem owner changing paths or inodes between checks. Caller-selected parent directories remain trusted. Source authentication, signed custody, network-filesystem behavior, Windows execution and power-loss durability remain unverified.

## Executed tests and unsuccessful experiment

Initial focused execution:

```text
python3 -m unittest discover -s tests -p test_bundle.py -v

Ran 32 tests in 0.043s

OK
```

The initial suite checked exact byte inventories, bounds before writing, empty samples, immutable input snapshots, real symlinks/FIFO destinations, private modes under restrictive umask, missing/file parents, existing empty/nonempty directories, short/zero/partial writes, file-sync failure, failure before every member/marker write, unsupported hard-link publication, competing names, replaced file/directory preservation, cleanup failure, marker-last ordering and post-publication cleanup/sync warnings.

Further source review identified a concrete ambiguity: the Linux manual notes that an NFS server can create a hard link and then fail before reporting success. An interrupt can also arrive immediately after local marker creation. A failed return from `link` is therefore not sufficient evidence that the marker does not exist. The code had previously used the reported return path alone to decide whether member cleanup was safe. [Linux `link(2)` notes](https://man7.org/linux/man-pages/man2/link.2.html#BUGS).

Two new injected cases reproduced that boundary: call the real local `os.link`, then raise an `OSError` or `KeyboardInterrupt`. The first run with those regressions failed:

```text
python3 -m unittest discover -s tests -p test_bundle.py

ERROR: test_link_error_after_actual_creation_keeps_completed_result_with_warning
sentinel.bundle.BundleError: bundle requires safe no-replacement completion publication;
incomplete output remains and requires inspection

FAIL: test_interrupt_after_actual_marker_creation_preserves_complete_files
AssertionError: False is not true

Ran 34 tests in 0.026s

FAILED (failures=1, errors=1)
```

The correction checks whether the completed marker is observably the same regular-file inode as this call's already synced pending marker inside its owned directory. If so, it preserves all members. A reported link error becomes a published result with `completion_link_status_recovered`; an interrupt preserves the original exception and marks `bundle_published`. A distinct competing marker remains a refusal, with competing content preserved.

The corrected 34-test run passed in 0.042 seconds. An additional housekeeping-interrupt case verified the same status boundary after marker creation. Final execution:

```text
python3 -m unittest discover -s tests -p test_bundle.py -v
git diff --check

Ran 35 tests in 0.033s

OK
```

Both final commands exited 0. The focused final run has zero failures/errors/skips. No actual NFS server, filesystem crash, power loss or Windows runtime was exercised; the ambiguous-return behavior was reproduced with local injected failures. The planned Open Group POSIX URL (`https://pubs.opengroup.org/onlinepubs/9799919799/functions/link.html`) could not be opened by the available web tool, and a targeted search returned no result. The Python reference and primary Linux manual were successfully read instead. This access limitation is not a test result or an implementation failure.

## Frozen focused-test inputs

| File | Bytes | SHA-256 |
|---|---:|---|
| `sentinel/bundle.py` | 10,159 | `e0b0eeacc1fc34cd2531220db0d2bbe38ee10d6ab62dbd5004a229c64402514d` |
| `tests/test_bundle.py` | 20,733 | `cfed6a7fd974a407626c80e2ee6d9da595b5b26626a963798cbf390425d064b0` |

The root work stream owns bridge integration, current full-suite results, installed-package validation and private GitHub publication. These focused tests do not substitute for those integration checks.
