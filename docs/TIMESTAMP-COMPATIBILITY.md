# Windows source-time compatibility — 0.0.6 decision

Decision recorded on 12 December 2026, before changing the parser. The baseline
is private commit `fac2928ed9e4c1b55daa936e586a3c856124a48d` (0.0.5), with 331
passing tests. Implementation and observed validation are recorded separately
in the current test report and timestamp review.

## Accepted boundary

Extend only the `collection` Wazuh input path to accept a source `systemTime`
with eight or nine ASCII fractional digits **when every digit after the seventh
is zero**. Normalize that spelling to seven digits before passing it to the
unchanged legacy Wazuh parser. This preserves the existing canonical UTC time,
seventh 100 ns tick and collector event identity. It does not round finer
precision or widen the core event timestamp schema.

For example, `.0730815Z`, `.07308150Z` and `.073081500Z` describe the same
supported instant. `.073081501Z` is outside the supported precision and remains
rejected. More than nine fractional digits, non-ASCII digits, invalid dates,
invalid offsets and trailing characters remain unsupported. The existing
zero-to-seven-digit behavior stays unchanged.

The transformation copies only the affected object path. It does not mutate
caller input or the original file bytes. Full-input and line SHA-256 values
continue to describe the exact original source bytes. Different textual
spellings can therefore retain different delivery/batch fingerprints while
sharing one original observation and canonical collector event identity.

Unsupported event kinds retain their existing skip-before-time-validation
behavior. The normalized-v2 input path, upstream wrapper receipt timestamps,
the core timestamp parser and top-level legacy adapters keep their current
profiles. In particular, a nine-digit wrapper receipt is not accepted merely
because a nine-digit original source time is supported.

## Version and historical-data decision

Keep `ADAPTER_VERSION`, `COLLECTION_VERSION`, detector/rule versions and existing
database/envelope schemas unchanged. These constants participate in stored
identity and consistency checks. The change expands source-spelling acceptance;
it does not reinterpret an already accepted record or change an existing
canonical identity. The distribution version advances to 0.0.6.

The frozen schema-1 journal and the legacy adapter remain byte-identical to the
baseline. Existing attempts, including rejected padded timestamps, are not
reparsed or rewritten when a ledger is read or upgraded. A deliberate new
import may now accept input that was previously rejected, but it adds a new
receipt and retains the earlier failure. The input/configuration fingerprint
can be the same for those attempts; outcome and counts belong to each retained
attempt. Existing successful-batch identity and source retry memory must remain
unchanged. The current receipt format does not record a separate parser-build
fingerprint; this additive compatibility decision and executed source hashes
are retained in repository validation evidence, not invented in old receipts.

## Evidence and limits

The pinned Wazuh decoder copies XML `TimeCreated/@SystemTime` into the JSON
`systemTime` field. Microsoft logon-event examples contain nine fractional
digits with trailing zero padding. Exact upstream commits/blob hashes and the
original failing synthetic probe are preserved in the dated
[Wazuh collection-contract note](research/WAZUH-COLLECTION-CONTRACT-2026-12-12.md).

This is a source-profile correction. It does not establish clock accuracy,
ordering within a tied detector microsecond, full telemetry coverage, live
Wazuh interoperability or automatic log-reset/generation detection. Source and
receipt times remain separate, and all coverage values remain unknown.
