# Corpus register — December 26, 2026

The owner stated that the six uploaded archives are part of the QuickPrompt Solutions corpus. This register integrates that corpus into the staged record. It does not migrate production, deploy a Worker, or change payment routing.

`CURRENT_STATE: STAGED_PLAN`. `PRODUCTION_MIGRATION: NOT_AUTHORIZED`.

The file index is `docs/corpus/corpus-index-2026-12-26.json`. It records 6 archive hashes and 77 extracted file hashes. Raw corpus files are not copied into this public repository. `arweave_wallet.json` contains RSA private-key fields and is indexed by hash only. The Tap to Pay merchant CSV is indexed by hash only because it contains an Apple account identifier. Bank account numbers and routing numbers that appear in corpus PDFs are not reproduced here.

## Archives

| Archive | Bytes | SHA-256 | Corpus contents |
| --- | ---: | --- | --- |
| `ArDrive_artifacts_5282.zip` | 3,264,156 | `e439c383e8fe7e3db0e174f378a16ba7ed342c1599c7fd04f80d9f70206f11eb` | 65 files: Kernel, Recon, ArDrive exports, logs, PDFs, SQLite schema |
| `grok-python-extraction_86b5.zip` | 313,299 | `90c1fe26cf1bafd5ec3ceca288ebc867f30f8a1e9c6b50e68febee495564b565` | 421 Python snippets and 18 unlabeled candidates |
| `SOVEREIGN_CORE_3202.zip` | 7,525 | `0e787c7de3e13e86809d0c7bdc2c2e28f955f787052ef545289faa29ccbdd65e` | Settlement JSON, wallet file, three scripts |
| `private_archive_51fe.zip` | 2,014 | `4cdcbc5d3855bda350afe2608fb49c2c567919d081f6132d86bfcda73b9fc9e9` | `manifest_659.html` |
| `Tap_to_Pay_on_iPhone_2575.zip` | 1,696 | `2ba5e55eda4bc8668948c7367b0824dee7197fd8f02d5bea53833b307c7cd0f2` | Tap to Pay merchant export |
| `SOVEREIGN_MIGRATION_2_b486.zip` | 22 | `8739c76e681f900923b900c9df0ef75cf421d39cabb54650c4b9ad19b6a76d85` | Empty archive. No extracted files |

## How this corpus joins the earlier index

The December 19, 2026 note in `quickprompt-solutions` counted 107,443 phone-corpus rows and treated `prod-grok-backend.json` as a basename that appeared 6 times. Filename overlap was recorded as distinct from content identity.

This upload set is now part of that corpus. It still does not contain `prod-grok-backend.json`, `prod-grok-backend_4.json`, `FOUND_DATA.txt`, or `master_wallets.json`. `Recon.txt` names `prod-grok-backend_4.json` on the Pythonista Documents path, size 8,958.5 KB, modified March 10, 2026. `Kernel.txt` cites `FOUND_DATA.txt`, `master_wallets.json`, and several `prod-grok-backend` filenames as sources. Those source files remain absent from the uploaded archives and from GitHub filename search.

## Corpus facts retained

- `Kernel.txt` is 19,995 lines, SHA-256 `dc5fe6c1b8e54663099e50eebdc0b293b27c8002dcaee55be56140213155774c`. It contains 4,436 URL lines and 257 unique URLs. 3,525 URL lines use the truncated host `api.fiscal.treasury`. It names 27 unique QuickPrompt URLs.
- The Grok extraction covers February 20, 2025 through March 13, 2026. 411 snippets are Agent messages and 10 are User messages. The extraction contains no `supabase`, `postgres`, or `tracer-api` mentions.
- `grok5_cory_miller.db` has tables `audit_log`, `file_index`, `kernel_registry`, `quantum_circuits`, `settlement_claims`, `sovereign_state`, and `sqlite_sequence`. The application tables have 0 rows.
- The Tap to Pay export lists six merchant-name rows for one Apple ID, with terms accepted. It is a merchant-terms record.
- `SOVEREIGN_MIGRATION_2_b486.zip` is an empty 22-byte zip.

## Cross-check retained with the corpus

Corpus membership and external verification are recorded together.

| Corpus item | External check on December 26, 2026 |
| --- | --- |
| Master seal `M1Rh0yQKLJDbd2ty3p_OKOWKd9Q_kLvyhoFQvkjiQXM` | Retrievable. Block 1,791,095. Owner `RR1Mdtc5ccsAHUXJET0c-HyAI-euiIzReaNjefx6HbI`. |
| Ingress transaction `jxY0hmSXWKMh_97vhMfeKCJokxl7bTx0XDosNrlndbg` | Retrievable. Block 1,790,291. The PDF text still contains the placeholder `TXID: [INSERT TXID HERE]`. |
| CRAprotocol README Arweave anchors | Five payloads returned HTTP 200 from the same ArDrive owner. |
| Uploaded wallet public modulus | Derives to `tf2d3zOhJmGdleGY8r51lZY1UTsQFd_30fxzmGms8O4`. That address is distinct from `P1K4150zhpm6c00BJ9Bhf7-rEvfU3G9L6nmDxcPXosQ` and from `RR1Mdtc5ccsAHUXJET0c-HyAI-euiIzReaNjefx6HbI`. |
| Kernel QuickPrompt routes | Rechecked `api.quickprompt.solutions` paths returned HTTP 404. |
| `https://tracer-api.quickprompt.solutions/healthz` | HTTP 500. |
| Gateway | `configured: false`. |

Declared settlement amounts, sale records, and empire figures remain corpus declarations. This register does not convert those declarations into settled revenue.

## What this integration does not do

- It does not copy private keys, merchant account identifiers, or bank routing details into the public repository.
- It does not treat the corpus as a PostgreSQL or Supabase source.
- It does not authorize production migration, DNS changes, or a deploy.
- It does not set `CREATOR_PAY_READY` or `RELEASE_READY`.
