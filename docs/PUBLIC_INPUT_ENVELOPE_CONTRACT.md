# PUBLIC INPUT ENVELOPE CONTRACT — `ADR0036_INPUT_ENVELOPE_CONTRACT_V1R1` (UNIT_V1)

- Status: **PRE-CODE LOCK (ADR-0036 phase A, revision A-R1). NOT_IMPLEMENTED / NOT_VALIDATED.** This revision
  supersedes `ADR0036_INPUT_ENVELOPE_CONTRACT_V1` (phase-A ZIP, kept unchanged) for the two findings A-B01
  (authority content) and A-B02 (independent obligation coverage) only. Every change is listed in §16; the V1
  expected values are not edited retroactively, they are superseded case by case with proof. The module
  `decision_support/input_envelope.py` does not exist. The public tests in `tests/test_input_envelope.py` are RED
  until phase C. Only the coordinator accepts phase A. This document grants no B, C, merge, or code slot.
- Base: `f30a9974cf437b152b585d186d116a05a1564138` (tree `8d5ec04d122e888fa2e6c909a16d8716a3e8d686`).
- Authority: ADR-0036 §2–§4 (`architecture/adr/ADR-0036-bien-dau-vao-bao-toan-chung-cu.md`) applies, inheriting
  ADR-0035 P1/P2/S1/S2/S3/R/G. If this contract conflicts with the ADR, the ADR wins and the point is a **STOP**,
  not a silent reinterpretation.
- Scope: **SYNTHETIC UNIT_V1 only.** This is not a parser for real reports. It is not source authentication, an
  availability anchor, or REAL data.
- Standing locks, never raised by an admission: `economic_edge=NOT_VALIDATED`, `real_case_authorized=false`,
  `decision_authorized=false`, `execution_available=false`, `actual_executable_quantity=0`,
  `causal_attribution=NOT_IDENTIFIED`, `REAL_CASE_PIT_ADAPTER_NOT_READY`, `B1_NARROW_PREACTIVATION_STOP`,
  `Q15 NOT_RUN`, `Q16 NO_RELEASE`.
- Normative fixtures: `tests/_input_envelope_units.py` (the builder), which holds every constant, the reference
  `pack`, the `observed_identity` and pin, the token and readback rules, and the reason-class table `REASON_CLASS`.
  The frozen expected table is in `tests/test_input_envelope.py`. If the prose here disagrees with the builder's
  constants, the builder wins **as data**; the disagreement is a phase-A defect to report, not an implementation
  choice.

## 1. Identifiers

| Name | Value |
|---|---|
| contract | `ADR0036_INPUT_ENVELOPE_CONTRACT_V1R1` |
| unit | `UNIT_V1` |
| envelope schema | `Q0506_RETAINED_INPUT_ENVELOPE_V1` |
| expected pin schema | `Q0506_EXPECTED_PIN_V1` |
| admission receipt schema | `Q0506_ADMISSION_RECEIPT_V1R1` |
| replay schema | `Q0506_REPLAY_V1` |
| blob document schemas | `UNIT_V1_SOURCE_V1R1`, `UNIT_V1_ARTIFACT_V1`, `UNIT_V1_AUTHORITY_V1R1`, `UNIT_V1_DECLARATION_V1R1`, `UNIT_V1_POLICY_V1` |
| namespace | `SYNTHETIC` (the only one accepted) |
| purposes | `ENTRY` (consumer `V3_DERIVE_INPUTS`), `ANALYSIS` (consumer `Q08_READ_Q06`) |
| content dimensions (DIMS7) | `ENTITY, LINE_ITEM, PERIOD, SCALE_UNIT, SCOPE, SIGN, VALUE_TOKEN` |
| native families (D2) | `IDENTITY, CROSS_STATEMENT, PERIOD_AGG, COMPARATIVE, ANCHORS, HEADERS, FILING, DOMAIN`; enabled mask = all eight, always |

## 2. Canonical bytes and decoding (D1)

**Canonical JSON (`cj`).** Every JSON document in this contract is written with
`json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")`:
UTF-8, no BOM, sorted keys, compact.

**Decoder order.** One decoder serves the envelope, the pin and every JSON blob. Each step stops at its first
failure:

1. bytes type;
2. BOM → `WIRE_BOM`;
3. UTF-8 → `WIRE_NOT_UTF8`;
4. nesting depth — the maximum count of `[`/`{` outside strings, scanned before parsing; more than 64 →
   `WIRE_DEPTH_LIMIT`;
5. JSON parse: a duplicate key anywhere → `WIRE_DUPLICATE_KEY`; any float, exponent, NaN or Infinity →
   `WIRE_FLOAT_OR_CONSTANT`; any other parse error → `WIRE_JSON_INVALID`;
6. `cj(parsed) == bytes`, else `WIRE_NOT_CANONICAL`.

The size limit of the envelope (§7) is checked before step 1. When a blob or pin fails decoding, the code
reported is the role-specific one (`BLOB_MALFORMED`, `PIN_MALFORMED`), not `WIRE_*`.

**Scalars.** Integers are JSON integers (never bool, never float). Bytes are lowercase hex (`data_hex`), even
length. SHA-256 values are 64 lowercase hex characters. Timestamps are ISO-8601 strings with an explicit offset,
parsed by the native `facts_v2.ts`. Decimals are typed strings matching `-?(0|[1-9][0-9]*)(\.[0-9]+)?`, with no
exponent and no negative zero. Any JSON string other than `blobs[*].data_hex` holds at most **4096 UTF-8 bytes**.

**Typed codec (prefix payloads).**
- A native dataclass is written as `{"@type": ClassName, <field>: <value>...}`.
- Field encodings: `Decimal` → `'f'`-format string; `frozenset` → sorted list of strings; `tuple` → list (order
  kept); nested dataclasses → typed objects.
- The decoder checks the exact field set and the exact scalar types (annotation-driven), constructs through the
  native constructor (its validation applies), and requires `enc(dec(x)) == x`.
- `ARTIFACT` payload: `{"@type": "ArtifactEntry", "sha256", "size", "binding": ArtifactBinding | null}`.
- Allowed `@type` per log kind:

  | Kind | Allowed `@type` |
  |---|---|
  | FACT | FactVersion |
  | EVENT | VerificationEvent |
  | NL09 | Nl09Evidence |
  | MAPPING | MappingEntry |
  | TRUST | TrustedVerifier or Revocation |
  | ACCEPTANCE | AcceptedChecker |
  | DOCMETA | DocMeta |
  | ARTIFACT | ArtifactEntry |

## 3. Envelope

Top level: exactly `schema, contract, unit, namespace, purpose, cutoff, consumer, prefix, blobs`.

- `prefix = {"count": int, "head": sha, "rows": [row...]}`.
- `row = {"seq": int, "kind": KIND, "id": str, "recorded_at": ts | null, "prev": sha, "chain": sha, "payload": typed}`.
  The rows are the **entire** native log `0..count-1` of the producer store, retained as of the cutoff (ADR-0036
  §2(i)). It is never a selection of positive claims.
- `blobs = [{"role", "media_type", "sha256", "size", "data_hex"}...]`, sorted by `(role, sha256)`. `size` and
  `sha256` describe the decoded bytes.

**Row identities (native).**

| Kind | Row id |
|---|---|
| FACT | `FactVersion.version_id` |
| EVENT, NL09, MAPPING, TRUST, ACCEPTANCE, DOCMETA | `facts_v2.sha(asdict(entry))` |
| ARTIFACT | sha256 of the artifact bytes (equal to `payload.sha256`) |

The chain is `chain_i = sha256(prev_i + kind_i + id_i)` with `prev_0 = "0"*64` and `prev_i = chain_{i-1}`; head is
`chain_{count-1}`, or `"0"*64` when the log is empty. The artifact binding **is not** in the chain (native fact F1);
the receipt therefore pins the full typed rows.

**Blob roles.**

| Role | Media type | V3 consumer | Q08 consumer |
|---|---|---|---|
| SOURCE | application/json | ≥ 0 | ≥ 0 |
| ARTIFACT | application/json | ≥ 0 | ≥ 0 |
| AUTHORITY | application/json | exactly 1 | exactly 1 |
| DECLARATION | application/json | 0 or 1 | 0 or 1 |
| MAPPING_TEXT | text/plain | ≥ 0 | ≥ 0 |
| K5_RAW, K5_CALENDAR, K5_CHECKPOINT_JOURNAL, K5_CONTEXT | application/octet-stream | exactly 1 each | 0 |
| K5_CATALOG | application/octet-stream | ≥ 1 | 0 |
| MARKET_DECLARATION, MARKET_MAPPING, POLICY_TEMPLATE | application/json | exactly 1 each | 0 |

A cardinality violation gives `BLOB_ROLE_CARDINALITY:<ROLE>`.

**Consumers.** The configuration is pinned. Its value equals the native constant.

- `V3_DERIVE_INPUTS` (purpose `ENTRY`) — `{"name", "entity", "scope", "fy": [start, end], "decision_at",
  "market": {"kind": "K5_ENTRY_WINDOW", "entity", "expected_context_sha256"}, "policy": "POLICY_TEMPLATE_RULES"}`.
  Requires `decision_at == cutoff` and `market.entity == entity`. The reader is
  `paper.derive_inputs(frame, store, cutoff, tuple(fy), entity, scope)`.
- `Q08_READ_Q06` (purpose `ANALYSIS`) — `{"name", "entity", "scope", "period": [start, end], "market": null,
  "policy": null}`. Requires entity, scope and period equal to `q08q10_slice.ENTITY/SCOPE/BASE_START/BASE_END`.
  The reader is `q08q10_slice.read_q06(store, cutoff)`.

## 4. Blob documents

**SOURCE (`UNIT_V1_SOURCE_V1R1`).** Fields: `schema, namespace, source_doc_id, entity, tables[]`.

- Each table: `table_id, page, statement, regime, scope, period{start,end,basis}, period_header, scope_header,
  col_label, row_codes_printed, unit{dim,currency,scale_exp}, rounding{policy,step_exp} | null, relation, rows[]`.
- `relation` (V1R1) is the printed classification of the column: `ORIGINAL`, `REPEAT` (a comparative column that
  repeats a figure first reported in another document), `RESTATEMENT` or `UNCLASSIFIED`. It is read from the source,
  never from the facts.
- Each row: `row_label, row_code, token, unit | null, rounding | null`. A row-level unit or rounding overrides the
  table's.
- The document hash is `sha256(cj(source))`. That hash is the `doc_sha256` of every FactVersion locator and DocMeta
  entry for the document.
- Tokens follow the printed-token grammar `NUM | "(" NUM ")" | "-" NUM`, where `NUM = (0|[1-9][0-9]*)(\.[0-9]+)?`.
  `(x)` and `-x` are negative. Negative zero is malformed.

**Locator rule.** A fact locates the source cell where:
- the SOURCE blob's hash is `locator.doc_sha256`;
- the table has `table_id == locator.table_id` and `page == locator.page`;
- the row has `row_label == locator.row_label`.

Zero matches → `SOURCE_LOCATOR_NOT_FOUND:<fid>`; more than one → `SOURCE_LOCATOR_NOT_UNIQUE:<fid>`.

**Source readback of a fact** (common step C10; P and S):
- `SOURCE_TOKEN_MISMATCH:<fid>` unless `parse(token) == quantity.value` exactly.
- `SOURCE_FIELD_MISMATCH:<fid>:<field>` for each mismatch, comparing `source vs fact`:

  | Field | Source side | Fact side |
  |---|---|---|
  | `entity` | doc `entity` | fact `entity` |
  | `source_doc_id` | `source_doc_id` | `source_doc_id` |
  | `namespace` | `namespace` | `namespace` |
  | `statement` | table `statement` | `line.statement` |
  | `regime` | table `regime` | `line.form_version` |
  | `row_code` | row `row_code` | `line.row_code` |
  | `row_code_on_page` | row `row_code` if `row_codes_printed` else null | `locator.row_code_on_page` |
  | `period` | table `period` | fact `period` start/end/basis |
  | `period_header` | table | locator |
  | `scope` | table | fact |
  | `scope_header` | table | locator |
  | `col_label` | table | locator |
  | `unit` | cell unit | `quantity.unit` dim/currency/scale_exp |
  | `rounding` | cell rounding | fact `rounding` |
  | `relation` (V1R1) | table `relation` | fact `relation` |

**ARTIFACT (`UNIT_V1_ARTIFACT_V1`).** Fields: `schema, fact_version_id, locator_sha256, method, verifier_id, outcome,
dimensions[], source{doc_sha256, page, table_id, row_label, col_label}, readback{DIM: value}`. It holds the actual
re-extraction content, per dimension:

| Dimension | Readback value |
|---|---|
| `ENTITY` | str |
| `LINE_ITEM` | `{statement, regime, row_code}` |
| `PERIOD` | `{start, end, basis}` |
| `SCALE_UNIT` | `{dim, currency, scale_exp}` |
| `SCOPE` | str |
| `SIGN` | `"+"`, `"-"` or `"0"` |
| `VALUE_TOKEN` | the raw printed token string |

**Readback agreement** (S3, PASS claims only). For each dimension `d` in the event's dimensions:
- `readback[d]` must equal the **source-derived** value of the located cell; and
- `readback[d]` must agree with the **fact**:
  - `VALUE_TOKEN`: `parse(readback) == value`;
  - `SIGN`: equals `sign(value)`;
  - every other dimension: equals the fact field.

Each failure → `ARTIFACT_CONTENT_MISMATCH:<fid>:<DIM>`. When `source` differs from the fact locator
(`doc_sha256, page, table_id, row_label, col_label`) → `ARTIFACT_LOCATOR_MISMATCH:<fid>`.

**Binding agreement** (common, P and S). For each ARTIFACT row with a non-null binding, the artifact header
(`fact_version_id, locator_sha256, method, dimensions, outcome, verifier_id`) must equal the binding, else
`ARTIFACT_CONTENT_MISMATCH:<artifact sha>:BINDING`. This is reported once per sha.

**AUTHORITY (`UNIT_V1_AUTHORITY_V1R1`).** Fields: `schema, namespace, verifiers[] (typed TrustedVerifier, sorted by
verifier_id), accepted_checkers[] (typed AcceptedChecker), mapping_status ("SYNTHETIC_FIXTURE"), mapping_texts[]
(sha256), filing_index_sources[], mappings[], filings[]`.

- This is the immutable synthetic authority root (ADR-0036 §2(ii)). It declares the **content** of every authority
  row, not only its presence:
  - `mappings[]` (V1R1): `{"entry": typed MappingEntry, "recorded_at": ts}`. Either empty (an unmapped unit, e.g. Q08;
    then `mapping_texts` is empty), or **exactly** the output of the pinned native generator
    `synth.fixture_mapping().entries`, in generator order, each with `recorded_at == synth.MAPPING_KNOWN_AT`, and
    then `mapping_texts == [synth.FIXTURE_TEXT_SHA]`. Anything else → `BLOB_MALFORMED:AUTHORITY:<sha>` (C7). The
    mapping text digest is shared by every entry; it identifies the fixture text and never vouches for one entry.
  - `filings[]` (V1R1): `{"entry": typed DocMeta, "recorded_at": ts | null}`, sorted by `(entry.doc_sha256,
    cj(entry))`, one per document of the unit: exact `doc_sha256, period_end, scope, source, independent, role,
    amends`. Each `entry.source` must be in `filing_index_sources`, else `BLOB_MALFORMED:AUTHORITY:<sha>`. Each
    `entry.doc_sha256` must have a SOURCE blob, else `SOURCE_BYTES_MISSING:<doc sha>` (C10). The documents named by
    `filings` are the **unit documents** (§8 S2a).
- C10 compares the rows with these declarations (§8). A TRUST row (TrustedVerifier) or ACCEPTANCE row whose typed
  payload is not declared gives `AUTHORITY_ROW_UNDECLARED:<seq>`. MAPPING and DOCMETA rows are matched **one to one**
  (multiset): rows in seq order, each to the lowest-index unmatched declaration of its kind with `entry == payload`
  and `recorded_at == row.recorded_at`. An unmatched row → `AUTHORITY_ROW_UNDECLARED:<seq>`; an unmatched declaration
  → `AUTHORITY_DECLARATION_UNMATCHED:<MAPPING|DOCMETA>:<index>`. A coherent wrong row (same text digest, correct
  source name, consistent with the facts and the roster) is therefore refused when its content differs.
- **Limit (stated, not hidden).** The AUTHORITY blob travels inside the envelope. Its identity is fixed by the
  external pin (`authority_sha256`, §5), which the caller holds separately. An envelope that rewrites a DOCMETA row
  and its filing declaration together is self-consistent under a pin resealed from itself; it is refused only by the
  pin of the true unit (`PIN_MISMATCH:authority_sha256`, case `R_AUTHORITY_FILING_RESEALED_POS_PIN`). A resealed
  pin is never treated as independent authority. Mappings are further fixed to the pinned native generator, so a
  rewritten mapping declaration is malformed even under its own pin (`R_AUTHORITY_MAPPING_RESEALED`).
- Revocations are adverse rows and need no declaration.
- Trust is never derived from an EVENT.

**DECLARATION (`UNIT_V1_DECLARATION_V1R1`).** Fields: `schema, consumer, coverage (COMPLETE|PARTIAL|UNKNOWN),
families{F: {status: APPLICABLE|NOT_APPLICABLE|UNKNOWN, basis}}, scope[{doc, table_id, rows[]}],
roster[], derived[{name, inputs[]}], support[cell], obligations[], not_checked[{id, relation, required, reason:
"OUTSIDE_NATIVE_CATALOGUE"}], risks[{id, certified, basis}]`.

- A cell is `[source_doc_id, table_id, row_label]`; its string form is `"|".join(cell)`.
- It is declared from the template/form of the unit, before rows are inspected. It is not derived from the
  admission.
- Roster entry: `{read, selector{key[statement,row_code,basis], period[start,end], entity, scope, currency, dim},
  head: cell, candidates: [cell] (sorted), economic_key: [namespace, entity, metric, start, end, basis, scope, dim,
  currency|null], metric: {kind: "CANONICAL", id, mapping{regime, statement, row_code, canonical_metric}} |
  {kind: "UNMAPPED", id: "UNMAPPED:<regime>:<statement>:<row_code>"}}`.
- Obligation: `{id: "<FAMILY>:<KIND>:<anchor>", family, kind, operands[{role, cell}]}`. The template rules are those
  of §8 S2a (the builder's `template_inventory()`); the anchor is the cell string of the first operand, or
  `<doc>|<table_id>` for table-level kinds (IDENTITY, CROSS_STATEMENT, SCOPE_SIGNATURE):

  | Family | Kind | Roles |
  |---|---|---|
  | IDENTITY | `IDENTITY_LIB` kind (`B01_BAL`, `B03_50`, `B03_70`, B02 identities) | `lhs`, `t1..tn` |
  | CROSS_STATEMENT | `CASH_LINK` (same doc) / `CASH_LINK_XREPORT` (different docs) | `b03_70`, `b01_110` |
  | PERIOD_AGG (V1R1) | `PERIOD_AGG` | `fy`, `ytd`, `q4` |
  | COMPARATIVE (V1R1) | `COMPARATIVE` | `target`, `repeat` |
  | ANCHORS | `TEMPORAL`, `ROW_CODE` | `fact` |
  | ANCHORS | `PAR` | `capital` (B01 411a), `shares_issued`, `par_value` |
  | ANCHORS | `SCOPE_SIGNATURE` | `member` × every row of one B02 table |
  | HEADERS | `PERIOD_HEADER`, `SCOPE_HEADER` | `fact` |
  | FILING | `FILING_PERIOD`, `FILING_SCOPE` | `fact` |
  | DOMAIN | `DOMAIN_NONNEG`, `DOMAIN_PAR_POSITIVE` | `fact` |
  | DOMAIN | `DOMAIN_OUT_LE_ISSUED` | `shares_out`, `shares_issued` |

- Unknown kind, family/kind disagreement, unknown family key or unknown status → `BLOB_MALFORMED:DECLARATION:<sha>`.
- Family applicability (V1R1) is computed, not asserted (§8 S2): `APPLICABLE` iff the expected inventory holds at
  least one obligation of the family; otherwise `NOT_APPLICABLE` with exactly the basis
  `NO_EXPECTED_OBLIGATION:<FAMILY>:<sha256(cj(sorted expected scope cells))>`. Prose is never a basis.
- Required risk ids:

  | Consumer | Required risk ids |
  |---|---|
  | V3 | `V3_FCFF_PROXY`, `V3_NET_DEBT_PROXY` |
  | Q08 | `Q08_DILUTION_DECLARED`, `Q08_DOMESTIC_ALLOCATION_ASSUMED`, `Q08_NWC_RATIO_ASSUMED` |

  V3 `net_debt = -cash` is a proxy. It is never a no-debt, no-other-claims, no-dilution or funding certificate.

**POLICY_TEMPLATE (`UNIT_V1_POLICY_V1`).** Fields: `{schema, source_template: "examples/decision_case.synthetic.json",
source_template_sha256, rules{max_quote_age_hours, max_market_age_days}}`. The two rules must equal those of the
repository template, and `source_template_sha256` must equal the sha256 of that file. Otherwise →
`POLICY_TEMPLATE_MISMATCH` (P).

**MAPPING_TEXT** is raw text whose sha256 is listed in `AUTHORITY.mapping_texts`. **K5_\*** blobs are the raw K5
bytes handed to the native `run_k5`. **MARKET_DECLARATION/MARKET_MAPPING** are canonical JSON handed to the native
`market_gate`, which judges their content.

## 5. Expected pin and observed identity

The **external expected pin** is supplied by the caller separately from the envelope. It is never resealed from
the envelope. Format: canonical JSON with exactly `schema` plus `PIN_FIELDS`:

| Pin field | Meaning |
|---|---|
| `envelope_schema`, `contract`, `unit`, `namespace`, `purpose`, `cutoff` | top-level values |
| `consumer_sha256` | `sha256(cj(consumer))` |
| `prefix_count` | `len(rows)` |
| `prefix_head` | chain of the last row, or `"0"*64` |
| `envelope_sha256`, `envelope_size` | of the wire bytes |
| `blob_set_sha256` | `sha256(cj(sorted([role, sha256, size])))` |
| `authority_sha256`, `declaration_sha256`, `policy_sha256` | sha of the single blob of that role, or null |
| `market_sha256` | `sha256(cj(sorted([role, sha256] for market roles)))`, or null |

**Observed identity** = `observed_identity(wire)` of the builder. When the wire does not decode it is only
`{decoded: false, envelope_sha256, envelope_size}`.

- Pin `None` → `PIN_MISSING`.
- Not decodable, wrong key set, wrong schema, or wrong scalar types → `PIN_MALFORMED`.
- Otherwise, **only when the wire decodes**, each differing field → `PIN_MISMATCH:<field>`.

Pin reasons never stop processing. The receipt keeps both identities separately (§11).

## 6. Prefix bijection, authority order, revocation (ADR-0036 §2(i)–(ii))

- The retained prefix is replayed into an empty scratch `FactStore(namespace)` through the native public writers
  only:
  - `append`, `add_event`, `add_nl09`;
  - `add_artifact(bytes, recorded_at, binding)`, using the supplied bytes and never bytes rebuilt from a hash;
  - `mapping.add`, `trust.add` / `trust.revoke`, `acceptance.add`, `docmeta.add`, each with `known_at = recorded_at`.
- Every native log row must equal the wire row (`kind, id, recorded_at, prev, chain`). For ARTIFACT, the registry
  entry must also equal the payload. Every read, status, resolve and evaluate uses this replayed store at the
  envelope cutoff. The caller's store is never read or written.
- Undated rows are bound only by dated rows inside the prefix. A live tail is never consulted, even when it is
  appended at the same timestamp: an envelope packed before such an append is byte-identical and keeps its receipt.
- A dated row after the cutoff inside the prefix → `PREFIX_ROW_AFTER_CUTOFF:<seq>`.
- Claim-time order uses **seq**, not timestamps:
  - a TRUST row for the claim's verifier must sit at a lower seq than the EVENT;
  - exactly one ARTIFACT row for the event's artifact sha must exist, also at a lower seq;
  - a **bound** Revocation row for the verifier **anywhere in the prefix** revokes (`VERIFIER_REVOKED`). This
    includes after the EVENT and at the cutoff instant. A Revocation row is bound when it is dated, or undated with
    a dated row at a higher seq in the prefix (its native `_known_bound`, which is then ≤ the cutoff).
  - an undated Revocation row with no dated row after it in the prefix is **unbound** (V1R1): its time is unknown at
    the cutoff and no bound is borrowed (no live tail, no later row outside the prefix). It is neither ignored nor
    claimed as a revocation as of the cutoff: a PASS of that verifier is not counted (`REVOCATION_UNBOUND`), a FAIL
    of that verifier is an unresolved adverse claim (§9). Native `_trusted` ignores it; the contract fails closed
    (`UNKNOWN_BLOCKED`).
- Revocation is adverse information and is never dropped to rescue a PASS.

## 7. Limits (D3) and exact count semantics

All limits are enforced before the step that would allocate or expand past them. A limit hit is
`UNKNOWN_BLOCKED` and stops the affected verdict. Nothing is truncated silently.

| Limit | Value | Counted as | Reason |
|---|---|---|---|
| wire | 16 MiB (16777216 bytes) | `len(wire)`, before decoding | `WIRE_LIMIT_BYTES` |
| nesting depth | 64 | max `[`/`{` depth outside strings, before parsing | `WIRE_DEPTH_LIMIT` |
| blob records | 4096 | `len(blobs)` | `BLOB_LIMIT_COUNT` |
| decoded blob | 2 MiB (2097152) | `len(data_hex)//2` per record | `BLOB_LIMIT_BYTES` |
| decoded blobs total | 6 MiB (6291456) | Σ `len(data_hex)//2` | `BLOB_LIMIT_TOTAL` |
| log rows | 8192 | `len(prefix.rows)` | `PREFIX_LIMIT_ROWS` |
| distinct keys | 8192 | \|distinct cells over scope rows ∪ support ∪ operands ∪ roster heads/candidates\| + \|roster\| + \|obligations\| + \|derived\| + \|not_checked\| + \|risks\| | `LIMIT_KEYS` (S) |
| native alternatives | 20000 | closed-form count of `constraints.confusers` (q06-confusers-v1, equal swaps included) on the full retained frame, **before focus**, checked before calling `confusers` | `LIMIT_ALTERNATIVES` (S) |

The four count limits (blob records, decoded blob, decoded total, log rows) are evaluated together and stop both
verdicts. `LIMIT_KEYS` stops S. `LIMIT_ALTERNATIVES` skips the S evidence step (S9–S11) and blocks.

## 8. Admission pipeline

P and S are **independent**:
- Each runs the common steps C1–C10 itself and receives the same common reasons.
- S never consults a P receipt or a caller flag.
- P never consults the declaration.

Unless marked *non-stopping*, a step that emits a reason ends that verdict's evaluation. The listed codes are
exact.

**Common steps (C1–C10)**

| Step | Content |
|---|---|
| C1 size | `WIRE_LIMIT_BYTES` |
| C2 decode | `WIRE_BOM`, `WIRE_NOT_UTF8`, `WIRE_DEPTH_LIMIT`, `WIRE_JSON_INVALID`, `WIRE_DUPLICATE_KEY`, `WIRE_FLOAT_OR_CONSTANT`, `WIRE_NOT_CANONICAL` |
| C3 count limits | `BLOB_LIMIT_COUNT`, `BLOB_LIMIT_BYTES`, `BLOB_LIMIT_TOTAL`, `PREFIX_LIMIT_ROWS` (collected, then stop) |
| C4 schema | `WIRE_SCHEMA:<json path>` for every structural violation: unknown/missing field, type, constant value, sha/hex format, unsorted blobs, kind/role/media type, string bound. Path syntax: `$`, `.key`, `[i]` (collected, then stop) |
| C5 configuration | `NAMESPACE_NOT_SUPPORTED`, `PURPOSE_NOT_SUPPORTED`, `CONSUMER_NOT_SUPPORTED`, `CONSUMER_CONFIG_MISMATCH:<field>` (collected, then stop) |
| C6 pin, *non-stopping* | §5, from here on |
| C7 blobs | `BLOB_SHA256_MISMATCH:<declared sha>`, `BLOB_SIZE_MISMATCH:<declared sha>`, `BLOB_DUPLICATE:<sha>`, `BLOB_ROLE_CARDINALITY:<ROLE>`, `BLOB_MALFORMED:<ROLE>:<sha>` (collected, then stop) |
| C8 prefix types | `PREFIX_PAYLOAD_INVALID:<seq>`; `ARTIFACT_BYTES_MISSING:<sha>` |
| C9 bijection | `PREFIX_COUNT_MISMATCH`; `PREFIX_SEQ_INVALID:<first seq>`; `PREFIX_IDENT_MISMATCH:<seq>` (every row); `PREFIX_CHAIN_MISMATCH:<first seq>`; `PREFIX_HEAD_MISMATCH`; `PREFIX_ROW_AFTER_CUTOFF:<seq>` (every row) (collected, then stop) |
| C9′ replay | `PREFIX_REPLAY_REJECTED:<seq>:<KIND>` (a native writer raised); `PREFIX_REPLAY_DIVERGED:<seq>` (stop) |
| C10 common post-replay, *non-stopping* | listed below |

C7 details:
- `BLOB_MALFORMED` covers a JSON role that does not decode or fails its document schema (§4), including AUTHORITY
  mappings that are not the pinned native generator and filings whose source is not listed (V1R1).
- A blob failing sha256 or size is not parsed further.

C8 details:
- `ARTIFACT_BYTES_MISSING` is raised for an ARTIFACT row whose sha has no ARTIFACT blob. It is `B`: replay is
  impossible, and bytes are never rebuilt from a hash.
- Both reasons stop.

C10 reasons:
- `BLOB_UNREFERENCED:<ROLE>:<sha>` — a SOURCE blob not named by any FACT locator or DocMeta; an ARTIFACT blob
  without an ARTIFACT row; a MAPPING_TEXT not listed by the authority.
- `SOURCE_BYTES_MISSING:<doc sha>` — a FACT, DocMeta or AUTHORITY filing document without a SOURCE blob.
- `MAPPING_TEXT_MISSING:<sha>`.
- `AUTHORITY_ROW_UNDECLARED:<seq>` and `AUTHORITY_DECLARATION_UNMATCHED:<MAPPING|DOCMETA>:<index>` (§4 AUTHORITY,
  one-to-one content match, V1R1).
- `ARTIFACT_CONTENT_MISMATCH:<sha>:BINDING`.
- Source readback of every retained FACT row (§4).

**P (structure and market).** After C10:
- `POLICY_TEMPLATE_MISMATCH`.
- When the consumer has a market: the native `q05q07_slice.run_k5(bundle)`, then `market_gate(report, bundle, decl,
  mapping, entity=market.entity, at=cutoff, purpose=<envelope purpose>, rules=policy.rules, k5_error=err)`.
  - K5 error → `MARKET_K5_ERROR:<exception class name>` (the text before the first `:` of the native error).
  - Gate status other than `SYNTHETIC_CONSISTENT_NOT_VERIFIED` → `MARKET_GATE:<native reason>` for each native
    reason.
- P does not judge reads, obligations or evidence.

**S (semantics).** After C10, in order:

| Step | Rule |
|---|---|
| S1 declaration | No DECLARATION blob → `DECLARATION_MISSING` (stop S). Declared consumer ≠ envelope consumer name → `DECLARATION_CONSUMER_MISMATCH` (stop S). Distinct keys > 8192 → `LIMIT_KEYS` (stop S). |
| S2a expected inventory (V1R1) | Computed **before** any native evaluation, from the raw SOURCE blobs, the AUTHORITY `filings` and the consumer template only (never from the facts, the native instances or the declaration); rules below. |
| S2 shape | Coverage ≠ COMPLETE → `SCOPE_COVERAGE_NOT_COMPLETE`. Per family F: absent → `FAMILY_UNDECLARED:F`; UNKNOWN → `APPLICABILITY_UNKNOWN:F`; declared status ≠ computed status (S2a) → `APPLICABILITY_CONTRADICTED:F`; NOT_APPLICABLE (as computed) with a basis ≠ the computed basis → `NOT_APPLICABLE_WITHOUT_BASIS:F`. Each ambiguous anchor of S2a → `APPLICABILITY_AMBIGUOUS:<FAMILY>:<anchor cell>`. Required risk absent → `RISK_UNDECLARED:id`; `certified: true` → `RISK_CERTIFICATION_NOT_SUPPORTED:id`. `not_checked` with `required: true` → `REQUIRED_RELATION_OUTSIDE_NATIVE_CATALOGUE:id` (a required relation outside the catalogue blocks; no new engine). |
| S3 frame and scope | `frame = {v.version_id: interp_from(v)}` over `store.known_observations(cutoff)`; fact cell = `[source_doc_id, locator.table_id, locator.row_label]`. Both directions (V1R1), E = expected scope cells (S2a), D = declared scope cells: each cell of E − D → `SCOPE_FACT_UNDECLARED:<cell>` when a frame fact has that cell, else `SCOPE_CELL_UNDECLARED:<cell>`; each cell of D − E → `SCOPE_CELL_NOT_EXPECTED:<cell>`; each cell of E ∪ D without a frame fact → `SCOPE_CELL_WITHOUT_FACT:<cell>`. |
| S4 reads | The actual native reader is run on the replayed store; calls are observed on `paper.resolve_key.__code__` (`sys.setprofile`; no native object is modified). Call count ≠ roster length → `ROSTER_READ_COUNT` (S4 per-read checks and S5 skipped). Otherwise, per call `i` ↔ roster entry `i`, every check below is evaluated and every failing one is reported (collected, not first-failing): selector (`key, period, entity, scope, currency, dim` from call arguments) differs → `ROSTER_SELECTOR_MISMATCH:read`; status ≠ RESOLVED → `READ_NOT_RESOLVED:read` (the remaining checks of that read need a head and are skipped); head cell differs → `READ_HEAD_MISMATCH:read`; sorted native candidate cells differ from the declared candidates **or from the expected candidates** (V1R1: every unit cell of S2a whose `(statement, row_code, basis, period end, period start when given, document entity, table scope, cell dim, cell currency)` equals the call selector) → `CANDIDATE_SET_MISMATCH:read`; `list(head.key)` ≠ `economic_key` → `ECONOMIC_KEY_MISMATCH:read`; crosswalk fails → `MAPPING_CROSSWALK_MISMATCH:read`. Crosswalk passes when, for CANONICAL, `mapping.lookup(regime, statement, row_code, period.end, as_of=cutoff).canonical_metric == mapping.canonical_metric == head.canonical_metric == id`; for UNMAPPED, `head.canonical_metric is None` and `head.metric_id == id`. Reader exception → `READER_FAILED:<class>`. Native block entries → `READER_BLOCKED:<entry>`. |
| S5 derived | Skipped when `READER_FAILED`, `READER_BLOCKED` or `ROSTER_READ_COUNT`. V3: `derive_inputs` input fids → head cells of the declared reads. Q08: `q08q10_slice._derive` input names. A difference per name → `DERIVED_LEAVES_MISMATCH:name`. |
| S6 obligations | Native `constraints.evaluate(frame, ALL_EIGHT, docmeta.as_of(cutoff), lineage=paper.lineage_index(store, cutoff), links=paper.cross_report_links(frame, store, cutoff)[0])`. Declared obligations are compared with the **expected** obligations (S2a), and the native evaluation is read for every **expected** obligation; rules below. |
| S7 undeclared | A native instance whose ids intersect the **expected** scope facts (frame facts of the cells of E) and that no declared obligation maps to (the native id of its declared operands) → `UNDECLARED_NATIVE_INSTANCE:<native id>`, or `APPLICABILITY_CONTRADICTED:F` if its family is declared NOT_APPLICABLE. The native id prefix gives the family: `B0*` → IDENTITY; `CASH_LINK*` → CROSS_STATEMENT; `PERIOD_AGG`; `COMPARATIVE`; `TEMPORAL/ROW_CODE/PAR/SCOPE_SIGNATURE` → ANCHORS; `*_HEADER` → HEADERS; `FILING_*` → FILING; `DOMAIN_*` → DOMAIN. |
| S8 closure | Finite fixpoint from read heads ∪ candidates, adding: every frame fact sharing `(doc, statement, p_end)` with a member; all ids of every native instance intersecting the set; relation targets (`lineage.context(frame).target_of`) and REPEAT/RESTATEMENT relaters; both ends of every cross-report link. Closure cell not in `support` → `CLOSURE_UNDECLARED_DEPENDENCY:<cell>`. Support cell not in the closure → `DECLARED_SUPPORT_OUTSIDE_CLOSURE:<cell>`. |
| S9 alternatives | Closed-form count (§7) > 20000 → `LIMIT_ALTERNATIVES`, and S10–S11 are skipped. Otherwise `confusers(frame)`; its length must equal the closed form. |
| S10 required pairs (EVIDENCE_ONLY) | Closure × DIMS7 ∪ {(f, tag) : every alternative (tainted, joint and natively eliminated included) whose affected ids contain f, every tag of its `+`-joined dimension}. Native elimination by `analyze` is **never** accepted in place of evidence. |
| S11 claims | §9 for every EVENT row; then per required pair (below). |

**S2a expected inventory (V1R1).**
- *Unit documents*: the documents named by AUTHORITY `filings` that have a SOURCE blob; entity = SOURCE `entity`;
  filing = the typed filing entry.
- *Consumer documents*: unit documents with SOURCE entity = consumer entity, filing `period_end` = consumer end
  (V3 `fy[1]`, Q08 `period[1]`) and filing `scope` = consumer scope.
- *Expected tables*: V3 — tables of the consumer documents with `(statement, period.basis)` ∈ {(B03, FY),
  (B01, INSTANT), (NOTE_SHARES, INSTANT)} and table scope = consumer scope, whatever the column; Q08 — every table of
  the consumer documents. *Expected scope cells* E = every printed row of an expected table. *Unit cells* = every row
  of every table of the unit documents. A cell unit is the row unit, else the table unit.
- *Expected obligations*, over the expected tables/cells (ids as §4):
  - IDENTITY: per table, each native identity of its statement (`B01/B02/B03_IDENTITIES`) whose lhs and terms are all
    printed rows.
  - CROSS_STATEMENT: a (B03, FY) table with one row 70 and a (B01, INSTANT) table with one row 110 of the same period
    end, entity, scope and cell unit; `CASH_LINK` in one document, `CASH_LINK_XREPORT` across documents.
  - PERIOD_AGG: for each expected cell of a FY table whose row code is in native `FLOW_ROWS`, the unit cells with the
    same (entity, regime, statement, row code, scope, currency): YTD candidates (basis YTD, same start, earlier end)
    and Q candidates (basis Q, same end). None of either → no obligation. Exactly one of each and contiguous (YTD end
    + 1 day = Q start) → `PERIOD_AGG` with roles `fy`, `ytd`, `q4`. Otherwise (missing one side, several, gap or
    overlap) → ambiguous anchor `PERIOD_AGG:<fy cell>`. No corpus is required to have a Q4.
  - COMPARATIVE: for each expected cell of a table printed `REPEAT`, the target documents are unit documents other
    than its own, not amended by any filing, of the same entity, whose filing has `period_end` = the table period
    end, the table scope, role `ISSUER` and `independent: true`; the target cell is a row with the same row code and
    cell unit in a table with the same statement, regime, period and scope printed `ORIGINAL` or `RESTATEMENT`
    (a RESTATEMENT is never forced to be a REPEAT). Exactly one target → `COMPARATIVE` with roles `target`,
    `repeat`; otherwise → ambiguous anchor `COMPARATIVE:<repeat cell>`.
  - ANCHORS: `TEMPORAL` per cell; `ROW_CODE` per cell of a table with `row_codes_printed`; `PAR` per B01 `411a`
    with exactly one NOTE_SHARES `SHARES_ISSUED` and one `PAR_VALUE` (same currency) of the same period end and
    entity among the expected cells; `SCOPE_SIGNATURE` per B02 table (all rows).
  - HEADERS: `PERIOD_HEADER` / `SCOPE_HEADER` per cell of a table whose header is not null.
  - FILING: `FILING_PERIOD` and `FILING_SCOPE` per cell of a document whose filing is `independent`.
  - DOMAIN: `DOMAIN_NONNEG` per cell of unit dim `shares` or B01 rows 110/270/440; `DOMAIN_PAR_POSITIVE` per
    NOTE_SHARES `PAR_VALUE`; `DOMAIN_OUT_LE_ISSUED` per NOTE_SHARES `SHARES_OUT` with exactly one `SHARES_ISSUED`
    of the same period end and entity.
- *Computed applicability*: per family, `APPLICABLE` iff at least one expected obligation; else `NOT_APPLICABLE`
  with basis `NO_EXPECTED_OBLIGATION:<F>:<sha256(cj(sorted E))>`. Ambiguous anchors are reported (S2) and block.
- The declaration is compared with this inventory in both directions (S2, S3, S6); a deletion of a printed row from
  the facts and from the declaration together (scope, support and obligations) is therefore still seen.

S6 rules (V1R1):
- Declared id not expected → `OBLIGATION_NOT_EXPECTED:oid`.
- Declared id expected, but family, kind or operand list (`[role, cell]` in order) differs →
  `OPERAND_ROLE_MISMATCH:oid`.
- Expected id not declared → `OBLIGATION_UNDECLARED:oid`, unless its family is reported `FAMILY_UNDECLARED`,
  `APPLICABILITY_UNKNOWN` or `APPLICABILITY_CONTRADICTED`, or its native instance exists and is reported
  `UNDECLARED_NATIVE_INSTANCE` (S7).
- For every **expected** obligation: operand cell without a frame fact → `REQUIRED_OPERAND_ABSENT:oid:role`. The
  native silent skip of instances with a missing operand is never read as compliance.
- Native id (builder `native_id`): IDENTITY `f"{kind}@{_group(lhs)}"`; `CASH_LINK*@{b03_70}|{b01_110}`;
  `COMPARATIVE@{target}|{repeat}`; `SCOPE_SIGNATURE@(entity, doc, table_id, p_start, p_end, basis)`; otherwise
  `f"{kind}@{first operand fid}"` (PERIOD_AGG: the `fy` fact).
- Native id absent → `REQUIRED_INSTANCE_ABSENT:oid`, except `CASH_LINK_XREPORT` with a native `XREPORT_UNKNOWN`
  trace → `INSTANCE_UNKNOWN:oid`.
- Native fact ids differ from the operands (as a set for SCOPE_SIGNATURE, in order otherwise) →
  `OPERAND_ROLE_MISMATCH:oid`.
- Native result `None` → `INSTANCE_UNKNOWN:oid`; `False` → `INSTANCE_CONTRADICTED:oid`.

S11, per required pair, the first matching rule (V1R1):
1. counted PASS and counted FAIL → `EVIDENCE_CONFLICTED:<fid>:<DIM>`;
2. only counted FAIL → `EVIDENCE_CONTRADICTED:<fid>:<DIM>`;
3. an unresolved adverse claim (§9) covers the pair → `EVIDENCE_ADVERSE_UNRESOLVED:<fid>:<DIM>`;
4. no counted claim → `EVIDENCE_NOT_ESTABLISHED:<fid>:<DIM>`;
5. only counted PASS while native `FactStore.status(fid, at=cutoff)[DIM]` does not start with `VERIFIED` →
   `NATIVE_STATUS_INCONSISTENT:<fid>:<DIM>`.
- A claim covers `(f, d)` when its fact is `f` and `d` is in its dimensions and in
  `facts_v2.METHOD_CAPABILITY[method]`. NL-09 rows never count for any dimension.
- Native `CONFLICTED`/`CONTRADICTED` status is never taken in place of rules 1–3: the native status counts every
  trusted bound FAIL without reading its content.

S never calls `evaluate_case`, valuation, `PaperDesk.decide/_card`, `Slice.decide` or the Q08–Q10 analysis.

## 9. Claim adjudication (S3 of ADR-0035/0036)

For an EVENT row at seq `j` (fact `f`), checks 1–13 run in this order on **every** claim, PASS and FAIL (V1R1). The
**first** failing check decides the claim's class and is recorded as trace `"<j>:<fid>:<REASON>"`:

1. no TRUST row for `verifier_id` anywhere in the prefix → `VERIFIER_NOT_TRUSTED`;
2. the verifier (provider, methods, credential) is not declared in AUTHORITY → `AUTHORITY_ROOT_UNDECLARED`;
3. no matching TRUST row at seq < `j` → `TRUST_NOT_BEFORE_EVENT`;
4. provider differs, or the method is not trusted → `METHOD_NOT_TRUSTED`;
5. a bound Revocation row for the verifier anywhere in the prefix → `VERIFIER_REVOKED`; an unbound one (§6) →
   `REVOCATION_UNBOUND`;
6. no ARTIFACT row for the artifact sha → `ARTIFACT_NOT_REGISTERED`; more than one → `AMBIGUOUS_REBIND`;
7. the ARTIFACT row has seq > `j` → `ARTIFACT_NOT_BEFORE_EVENT`;
8. binding null → `ARTIFACT_NOT_BOUND`;
9. binding disagrees with the event (fact id, fact locator sha, method, dimensions ⊆, outcome, verifier) →
   `ARTIFACT_BINDING_MISMATCH`;
10. provider equals the fact's `extractor_provider` (not `deterministic_tool`) → `SELF_VERIFICATION`;
11. source bytes absent, or locator not unique → `SOURCE_CELL_UNAVAILABLE`;
12. artifact source ≠ fact locator → `ARTIFACT_LOCATOR_MISMATCH` (for a PASS also the S reason
    `ARTIFACT_LOCATOR_MISMATCH:<fid>`);
13. content: for a PASS, readback disagreement (§4) → `ARTIFACT_CONTENT_MISMATCH` (also the S reasons
    `ARTIFACT_CONTENT_MISMATCH:<fid>:<DIM>`). For a FAIL (V1R1), the contradiction must be **proven by content**: for
    every covered dimension `d`, `readback[d]` equals the source-derived value of the located cell **and** disagrees
    with the fact (`VALUE_TOKEN`: `parse(readback) ≠ value`; `SIGN`: ≠ `sign(value)`; other dimensions: ≠ the fact
    field). If any covered dimension is not proven → `ADVERSE_CONTENT_NOT_PROVEN`.

Classes (V1R1):
- **counted**: no check fails. A counted claim counts for each dimension it covers (§8 S11).
- **PASS not counted**: any failing check; trace key `claims_not_counted`.
- **FAIL untrusted** — first failing check is 1, 2, 4 or 5 with a bound revocation: the verifier is not a trusted
  root at the cutoff. Recorded in `claims_not_counted`, never counted, never used against the fact.
- **FAIL unresolved adverse** — first failing check is 3, 5 unbound (`REVOCATION_UNBOUND`) or 6–13 (including
  `ARTIFACT_LOCATOR_MISMATCH` and `ADVERSE_CONTENT_NOT_PROVEN`): a trusted adverse claim whose binding, locator or
  content is not proven. Recorded in `claims_adverse_unresolved`; it blocks every pair it covers (§8 S11 rule 3,
  `EVIDENCE_ADVERSE_UNRESOLVED`, class B). For a FAIL, checks 12–13 emit no `ARTIFACT_*` S reason.

A FAIL is never dropped to rescue a PASS: a FAIL with proven contrary content is counted (refusal through
`EVIDENCE_CONTRADICTED`/`EVIDENCE_CONFLICTED`); any other trusted FAIL blocks. Only an untrusted adverse claim is
recorded without effect. Self-verification, revocation and rebind are never resolved by choosing a favourable row.
With a unique located cell, a counted PASS and a counted FAIL cannot both prove their content on one dimension, so
rule 1 of S11 is a consistency guard in UNIT_V1 (§14).

## 10. Verdicts and reason classes

Verdict per kind `K ∈ {P, S}`:
- `K_REFUSED` if any reason is class R;
- else `K_UNKNOWN_BLOCKED` if any reason is class B;
- else `K_ADMITTED`.

The class of every code is the builder's `REASON_CLASS`; the code is the text before the first `:`.

- **R:** WIRE_BOM, WIRE_NOT_UTF8, WIRE_JSON_INVALID, WIRE_DUPLICATE_KEY, WIRE_FLOAT_OR_CONSTANT, WIRE_NOT_CANONICAL,
  WIRE_SCHEMA, NAMESPACE_NOT_SUPPORTED, PURPOSE_NOT_SUPPORTED, CONSUMER_NOT_SUPPORTED, CONSUMER_CONFIG_MISMATCH,
  PIN_*, BLOB_SHA256_MISMATCH, BLOB_SIZE_MISMATCH, BLOB_DUPLICATE, BLOB_ROLE_CARDINALITY, BLOB_MALFORMED,
  PREFIX_PAYLOAD_INVALID, PREFIX_COUNT/SEQ/IDENT/CHAIN/HEAD/ROW_AFTER_CUTOFF, PREFIX_REPLAY_*, BLOB_UNREFERENCED,
  AUTHORITY_ROW_UNDECLARED, AUTHORITY_DECLARATION_UNMATCHED (V1R1), ARTIFACT_CONTENT_MISMATCH, ARTIFACT_LOCATOR_MISMATCH, SOURCE_LOCATOR_*,
  SOURCE_TOKEN_MISMATCH, SOURCE_FIELD_MISMATCH, POLICY_TEMPLATE_MISMATCH, MARKET_K5_ERROR, MARKET_GATE,
  DECLARATION_CONSUMER_MISMATCH, APPLICABILITY_CONTRADICTED, RISK_CERTIFICATION_NOT_SUPPORTED,
  SCOPE_CELL_WITHOUT_FACT, SCOPE_CELL_NOT_EXPECTED (V1R1), OBLIGATION_NOT_EXPECTED (V1R1), ROSTER_READ_COUNT, ROSTER_SELECTOR_MISMATCH, READ_HEAD_MISMATCH, CANDIDATE_SET_MISMATCH,
  ECONOMIC_KEY_MISMATCH, MAPPING_CROSSWALK_MISMATCH, DERIVED_LEAVES_MISMATCH, REQUIRED_OPERAND_ABSENT,
  OPERAND_ROLE_MISMATCH, REQUIRED_INSTANCE_ABSENT, INSTANCE_CONTRADICTED, DECLARED_SUPPORT_OUTSIDE_CLOSURE,
  EVIDENCE_CONTRADICTED, EVIDENCE_CONFLICTED, NATIVE_STATUS_INCONSISTENT.
- **B:** WIRE_LIMIT_BYTES, WIRE_DEPTH_LIMIT, BLOB_LIMIT_*, PREFIX_LIMIT_ROWS, ARTIFACT_BYTES_MISSING,
  SOURCE_BYTES_MISSING, MAPPING_TEXT_MISSING, DECLARATION_MISSING, LIMIT_KEYS, SCOPE_COVERAGE_NOT_COMPLETE,
  FAMILY_UNDECLARED, APPLICABILITY_UNKNOWN, NOT_APPLICABLE_WITHOUT_BASIS, RISK_UNDECLARED,
  REQUIRED_RELATION_OUTSIDE_NATIVE_CATALOGUE, SCOPE_FACT_UNDECLARED, READ_NOT_RESOLVED, READER_FAILED,
  READER_BLOCKED, INSTANCE_UNKNOWN, UNDECLARED_NATIVE_INSTANCE, CLOSURE_UNDECLARED_DEPENDENCY, LIMIT_ALTERNATIVES,
  EVIDENCE_NOT_ESTABLISHED, and (V1R1) EVIDENCE_ADVERSE_UNRESOLVED, SCOPE_CELL_UNDECLARED, OBLIGATION_UNDECLARED,
  APPLICABILITY_AMBIGUOUS.
- 91 codes: 61 R, 30 B (`REASON_CLASS`).

Reason parameters are positional seq indices, 64-hex fact version ids, artifact or document shas, roles, cell
strings, obligation ids, native ids or read names, exactly as written in §8–§9. `reasons` is the sorted list of
unique strings.

## 11. Receipt and replay

**Receipt** — a JSON object whose canonical bytes are `receipt_bytes(receipt) == cj(receipt)`, with exactly these
keys:

| Key | Content |
|---|---|
| `schema` | `Q0506_ADMISSION_RECEIPT_V1R1` |
| `contract` | `ADR0036_INPUT_ENVELOPE_CONTRACT_V1R1` |
| `kind` | `"P"` or `"S"` |
| `stage` | last stage entered (string) |
| `verdict` | §10 |
| `reasons` | sorted unique |
| `expected_identity` | null (no pin); `{decoded: false, pin_sha256, pin_size}` (malformed pin); or `{decoded: true, pin_sha256, pin_size, <PIN_FIELDS>}` |
| `observed_identity` | equals `observed_identity(wire)` |
| `trace` | below |
| `limits` | equals `RECEIPT_LIMITS` |
| `code` | `{"module": "decision_support/input_envelope.py", "module_sha256", "native": {path: sha256}}` |

Trace keys (when the stage was reached):
- `prefix`: `{count, head}`.
- P: `k5`: `{error, gate}`.
- S:
  - `counts`: `{reads, derived, closure, obligations, alternatives, required_pairs}` (`obligations` = number of
    expected obligations, S2a);
  - `reads`;
  - `closure` (sorted cells);
  - `claims_not_counted` (sorted `"<seq>:<fid>:<REASON>"`): PASS not counted and FAIL untrusted;
  - `claims_adverse_unresolved` (V1R1; sorted `"<seq>:<fid>:<REASON>"`): FAIL unresolved adverse;
  - `required_by` (`"<fid>:<DIM>"` → sorted `["CLOSURE" | native alternative id]`, for every pair carrying an
    `EVIDENCE_*` reason);
  - `nl09_not_counted`.

Receipt rules:
- Deterministic: no clock, path, host or randomness.
- No key anywhere named `action`, `quantity`, `order`, `side`, `buy`, `sell`, `size_vnd`, `target_weight`, or any
  case variant.
- A receipt is **not** a decision, an availability anchor or a source authentication.

**Replay.** `replay(wire | None, expected_pin | None, receipt) → {"schema": "Q0506_REPLAY_V1", "contract", "kind",
"status", "reasons"}`. Conditions are checked in this order:

| Condition | Status | Reasons |
|---|---|---|
| receipt malformed | `REPLAY_MISMATCH` | `["RECEIPT_MALFORMED"]` |
| wire not retained (None) | `REPLAY_UNAVAILABLE` | `["INPUT_NOT_RETAINED"]` |
| sha/size of wire ≠ receipt observed identity | `REPLAY_INPUT_MISMATCH` | `["ENVELOPE_IDENTITY_DIFFERS"]` |
| pin presence or `pin_sha256` ≠ receipt expected identity | `REPLAY_INPUT_MISMATCH` | `["PIN_IDENTITY_DIFFERS"]` |
| recomputing the same kind gives identical `receipt_bytes` | `REPLAY_MATCH` | `[]` |
| otherwise | `REPLAY_MISMATCH` | `["RECEIPT_DIFFERS"]` |

Refused, malformed and tampered wires replay from their own bytes: nothing is repaired, resealed or re-pinned.

## 12. API of the C module `decision_support/input_envelope.py`

```
CONTRACT_ID, ENVELOPE_SCHEMA, PIN_SCHEMA, RECEIPT_SCHEMA, REPLAY_SCHEMA      # == builder constants
LIMITS          # == builder D3
RECEIPT_LIMITS  # == builder RECEIPT_LIMITS
PIN_FIELDS      # == builder PIN_FIELDS
REASON_CLASS    # == builder REASON_CLASS
admit_structure(wire: bytes, expected_pin: bytes | None) -> dict          # receipt, kind "P"
admit_semantics(wire: bytes, expected_pin: bytes | None) -> dict          # receipt, kind "S"
receipt_bytes(receipt: dict) -> bytes                                     # cj(receipt)
replay(wire: bytes | None, expected_pin: bytes | None, receipt: dict | bytes) -> dict
observed_identity(wire: bytes) -> dict                                    # == builder
pack(store, *, cutoff, purpose, consumer, blobs, prefix_count=None) -> bytes   # byte-identical to builder.pack
```

`pack` stores only producer bytes. It refuses unknown roles, duplicates, a prefix count outside the log, and any
ARTIFACT row whose bytes are not supplied.

## 13. G (prohibitions)

- No write to the filesystem, the caller store, the ledger, LAWS, SAFETY or legacy digests.
- No change to `q0607/` files or any native file, fixture, test or digest. The D4 touch set at C is exactly 4 new
  files plus one UNITTEST registration line in `.github/workflows/tests.yml`.
- No decision, valuation or analysis calls (§8).
- No action or quantity in any output.
- No real data, money, API or broker.
- Native regression (#162/#163/V3/K5) and main CI stay green.

## 14. Fixtures, expected and oracle

- **Builder.** `tests/_input_envelope_units.py` produces every wire and pin through native writers and native data
  (`synth.issuer(3)`, `q08q10_slice.FACT_SPECS`, `tests/_q05q07_fixtures` K5). It does not fake U reads, use a B1
  witness, or hand-write any hash.
- **Positives** carry full information:
  - `POS_V3`: 4 actual reads, 3 derived, closure 13, 90 obligations, 1954 alternatives, 566 required pairs, actual
    K5 gate OK.
  - `POS_Q08`: 24 actual reads (shares_out has a VENDOR competitor), 8 derived, closure 54, 353 obligations, 693
    alternatives, 382 required pairs. It also has an unread VENDOR backlog line outside the closure, whose `SIGN`
    is a natural native survivor.
  - `POS_V3_PERIOD_AGG_COMPARATIVE` (V1R1): `POS_V3` plus B03 tables in the FY2024, Q3 and Q4 reports and a printed
    REPEAT prior-year B03 column in the FY2025 report; natively applicable PERIOD_AGG (4 instances, FY = YTD + Q4)
    and COMPARATIVE (6 instances, REPEAT → FY2024). 4 reads, 3 derived, closure 21, 138 obligations, 2094
    alternatives, 682 required pairs. The two V1 positives keep PERIOD_AGG/COMPARATIVE `NOT_APPLICABLE` with the
    computed basis, because their expected tables hold no YTD/Q4 flow triple and no REPEAT column.
- **Expected.** `tests/test_input_envelope.py` freezes, per case id:
  - `wire_sha256`, `wire_size`, `pin_sha256`;
  - P and S verdicts and reasons;
  - exactness flags, excludes and trace items.

  `*_exact: true` means the receipt reasons equal the list. `false` means the list is included and the excludes
  are absent. The two inclusive S rows are the undeclared-authority cases, whose full list is every required pair
  of a revoked root. The table's SHA-256 is pinned in the test.
- **Fixture self-check vs RED/GREEN.** Self-check (phase A) runs only `test_fixture_*` plus the A3/A-R1 native premise
  tool (which also computes the S2a inventory independently from the wire bytes). RED/GREEN (phase C) is `test_api_*`; at A it fails on import because no module exists. A change to a frozen
  expected value after A is not allowed. A phase-C failure is reported, not re-expected.
- **Cases.** 145 public cases (127 of V1, kept, plus 18 of A-R1): POS 3, P1 35, P2 4, R 22, S1 50, S2 9, S3 22.
- **Reason codes without a public case.** Four codes of `REASON_CLASS` have no public case:
  - `EVIDENCE_CONFLICTED` (V1R1) is a consistency guard: a counted FAIL must prove its content against the located
    cell and a counted PASS must agree with that same cell, so both cannot be counted on one pair (§9).
  - `NATIVE_STATUS_INCONSISTENT` is a consistency guard. Every contract counting rule is at least as strict as
    native `FactStore.status`, so a counted-PASS-only pair that native does not verify signals divergence between
    contract and native. No unchanged-native unit reaches it.
  - `READER_FAILED` and `READ_NOT_RESOLVED`: the native V3 reader (`paper._lookup`) raises on any read that is not
    RESOLVED. A unit that reaches them removes or duplicates a read fact, which also changes scope, closure,
    obligations and evidence. Its full reason set is not locked at A.
  C implements all four as specified. A later public unit that adds them is a contract change, not a re-expectation.

## 15. Not established by this contract

- REAL sources.
- Source authenticity: `SOURCE_AUTHENTIC=NOT_ESTABLISHED`.
- Availability beyond timestamps: `TIMESTAMPED_UNANCHORED`.
- NL-09 acceptance.
- Performance.
- Economic edge, decisions and execution.
- Equivalence of any runtime other than CPython 3.12.3 / PyYAML 6.0.3 / pytest 9.2.0.

## 16. Delta V1 → V1R1 (A-R1)

Scope of the revision: A-B01 (authority content) and A-B02 (independent obligation coverage) of the coordinator's
adjudication (#148), plus the claim rules the same findings require. Nothing else is opened: no native change, no
second registry, no arithmetic engine, no new gate. The phase-A ZIP is kept byte-for-byte; V1 expected values are
superseded per case with proof (§16.3), never edited in place.

### 16.1 Changed

| Area | V1 | V1R1 |
|---|---|---|
| ids | contract `…_V1`, receipt `…_RECEIPT_V1`, SOURCE/AUTHORITY/DECLARATION `…_V1` | `…_V1R1` (envelope, pin, replay, ARTIFACT, POLICY schemas unchanged); every wire moves; every pin moves except the fixed malformed bytes of `P1_PIN_MALFORMED` |
| SOURCE | no column classification | table `relation` (printed ORIGINAL/REPEAT/RESTATEMENT/UNCLASSIFIED); readback field `relation` |
| AUTHORITY | verifiers, checkers, mapping text list, filing source names | + typed `mappings[]` (= pinned native generator) and typed `filings[]` (exact DocMeta + time) |
| C10 | DOCMETA checked by source name only; MAPPING rows unchecked | MAPPING/DOCMETA rows matched one-to-one with the typed declarations: `AUTHORITY_ROW_UNDECLARED`, `AUTHORITY_DECLARATION_UNMATCHED` |
| S2a | — | expected inventory from SOURCE + AUTHORITY filings + consumer template, before native evaluation |
| S2 | N/A basis: any non-empty text | computed applicability and basis; `APPLICABILITY_CONTRADICTED` both ways; `APPLICABILITY_AMBIGUOUS` |
| S3 | declared cells vs frame; facts of declared tables | expected ↔ declared both directions: `SCOPE_CELL_UNDECLARED`, `SCOPE_CELL_NOT_EXPECTED` |
| S4 | candidates = declared | candidates = declared = expected (unit cells matching the call selector); clarified that a read not RESOLVED skips its head-dependent checks (no case affected; the A oracle already did so) |
| S6 | declared obligations only; kinds without PERIOD_AGG/COMPARATIVE | declared ↔ expected (`OBLIGATION_UNDECLARED`, `OBLIGATION_NOT_EXPECTED`); native read for every expected obligation; PERIOD_AGG (`fy, ytd, q4`) and COMPARATIVE (`target, repeat`) expressible |
| S7 | native instances touching declared scope facts | … touching expected scope facts |
| §6/§9 revocation | any Revocation row revokes | bound → `VERIFIER_REVOKED`; trailing undated unbound → `REVOCATION_UNBOUND` (PASS not counted, FAIL unresolved; no as-of revocation claimed, no borrowed bound) |
| §9 claims | locator/content checks on PASS only; any trusted bound FAIL counted | checks 12–13 on PASS and FAIL; FAIL counted only with proven contrary content; other trusted FAIL = unresolved adverse (B), untrusted FAIL = trace only |
| S11 | conflicted/contradicted/not established | + `EVIDENCE_ADVERSE_UNRESOLVED` (rule 3); native CONFLICTED/CONTRADICTED never substitutes |
| codes | 84 | 91 (+ R: AUTHORITY_DECLARATION_UNMATCHED, SCOPE_CELL_NOT_EXPECTED, OBLIGATION_NOT_EXPECTED; + B: EVIDENCE_ADVERSE_UNRESOLVED, SCOPE_CELL_UNDECLARED, OBLIGATION_UNDECLARED, APPLICABILITY_AMBIGUOUS); claim trace + REVOCATION_UNBOUND, ADVERSE_CONTENT_NOT_PROVEN |
| receipt trace | `claims_not_counted` | + `claims_adverse_unresolved`; `counts.obligations` = expected obligations |

### 16.2 Unchanged

Decoder and canonical bytes (§2), envelope shape and row identities (§3), pin fields and their non-stopping rule
(§5), D3 limits and their order (§7, `LIMIT_KEYS` computation included), C1–C9′, P (structure, K5, policy), S1,
S5, S8 closure (frame-based fixpoint), S9–S10 EVIDENCE_ONLY (D1), the API (§12), G (§13), the D4 touch set (4 new
files + one UNITTEST line), the runtime (CPython 3.12.3 / PyYAML 6.0.3 / pytest 9.2.0) and the 34 native pins.

### 16.3 Cases

- 127 V1 cases kept (same ids). Compared after replacing every 64-hex identifier by its symbolic name (fact, doc,
  claim, blob role), since all hashes move with the V1R1 schema ids:
  - 122 unchanged (verdicts, reasons, exactness, excludes, trace);
  - 1 identifiers only: `S2_TAINTED` (its trace names the first `SWAP_TAINTED` alternative in sorted raw-id order;
    the rule is unchanged and the native `required_by` premise holds);
  - 4 changed, each by a V1R1 rule with byte/native proof: `S3_TRUSTED_FAIL`, `S3_EVIDENCE_CONTRADICTED`,
    `S3_Q08_TRUSTED_FAIL_READER_BLOCKED` (S_REFUSED → S_UNKNOWN_BLOCKED: the FAIL readback equals both the source
    token and the fact, so its content is not proven; `EVIDENCE_ADVERSE_UNRESOLVED`), `S3_REVOKED_UNDATED_LAST`
    (verdict unchanged; trace `REVOCATION_UNBOUND`).
  - Builder-only adjustments with identical expected: `S2_LIMIT_ALTERNATIVES` (the NOTE_DETAIL filler table is
    declared in the template), `R_UNDATED_NO_BORROW` (the AUTHORITY filing of the annual report is undated like its
    row).
- 18 added: authority content (`R_AUTHORITY_MAPPING_COHERENT_WRONG`, `R_AUTHORITY_MAPPING_RESEALED`,
  `R_AUTHORITY_DOCMETA_WRONG_PERIOD`, `R_AUTHORITY_FILING_RESEALED_POS_PIN`); adverse claims
  (`S3_TRUSTED_FAIL_LOCATOR_WRONG`, `S3_TRUSTED_FAIL_READBACK_NOT_SOURCE`, control `S3_TRUSTED_FAIL_CONTENT_PROVEN`);
  coverage (`S1_COMBINED_DELETION_B0340`, `S1_SCOPE_TABLE_DROPPED`, `S1_DECLARATION_NOT_EXPECTED`,
  `S1_NOT_APPLICABLE_PROSE_BASIS`); PERIOD_AGG/COMPARATIVE (`POS_V3_PERIOD_AGG_COMPARATIVE`,
  `S1_PERIOD_AGG_Q4_MISSING`, `S1_PERIOD_AGG_ROLE_SWAP`, `S1_PERIOD_AGG_WINDOW_GAP`, `S1_COMPARATIVE_ROLE_SWAP`,
  `S1_COMPARATIVE_RELATION_MISLABELED`, `S1_COMPARATIVE_TARGET_NOT_EXTRACTED`). Each has its own valid pin except
  `R_AUTHORITY_FILING_RESEALED_POS_PIN`, which is checked against the pin of the true unit on purpose.
