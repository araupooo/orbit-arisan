# OrbitArisan

**Rotating savings (arisan / ROSCA) with a commit-reveal verifiable draw
and every contribution and payout independently checkable on Stellar.**

Built for [Stellar Hacks: Full Orbit](https://dorahacks.io/hackathon/stellar-hacks-full-orbit/detail)
(December 2026). Runs on **Stellar testnet** today; no mainnet funds involved.

## The problem

Arisan in Indonesia, chit funds in India, tanda in Mexico, susu in West
Africa: rotating savings and credit associations (ROSCAs) are a common way
for people underserved by banks to save in a group. The model is simple
and trusted socially: every member contributes the same amount each round,
and one member takes the whole pot, rotating until everyone has received
it once.

The weak point is the organiser. One person holds the cash, runs the draw
("kocok arisan"), and keeps the notebook. Members cannot independently
check who paid, whether the draw was rigged, or where the pot went. When
an organiser disappears, the group has no evidence and no recourse.

A spreadsheet plus bank transfers does not fix this: the spreadsheet is
still the organiser's private record, editable after the fact, and the
transfers carry no round/member structure anyone else can audit.
OrbitArisan puts the record itself on a public ledger: contributions and
payouts are Stellar transactions with round/member memos, and the draw
order is bound to a commitment published before round 1, so any member
can re-derive the schedule and re-check every payment without trusting
the organiser's notebook.

## What OrbitArisan does

- **Commit-reveal verifiable draw.** Before round 1 the organiser
  publishes a SHA-256 commitment of a secret seed. The payout order is
  derived deterministically from that seed, so after the seed is revealed
  anyone can recompute the order and confirm it matches the commitment.
  The draw cannot be re-rolled mid-cycle. Honest limit: this proves the
  revealed seed matches the earlier commitment; it does not by itself
  stop an organiser from trying many seeds before publishing the
  commitment and picking a favourable order (seed-selection bias). A
  bias-resistant version needs member-contributed entropy or a public
  randomness beacon, which is roadmap item 2 below. We therefore say
  "commit-reveal verifiable", not "provably fair".
- **On-chain contributions and payouts.** Every contribution goes to a
  dedicated escrow account with a round/member memo; every pot payout
  leaves the same account. The full cycle is public on Horizon and any
  Stellar explorer.
- **Independent audit in one command.** `verify` re-reads Horizon, checks
  the seed against the commitment, reproduces the payout order, and
  confirms every contribution and payout amount, sender, recipient and
  memo. It trusts nothing in the evidence file except the account IDs
  and tx hashes to look up.
- **Browser payment viewer.** `web/index.html` is a dependency-free page
  that reads Horizon directly: paste an escrow account and see its
  payments with real transaction memos and explorer links. It is a
  viewer, not a full audit: it does not validate rounds, winners or
  totals against a schedule. The `verify` command is the audit.
  Deep-linkable via `?escrow=G...`.

Why Stellar: sub-cent fees and ~5 second finality make small, frequent
group contributions practical; anchors and stablecoins (USDC on Stellar)
are the natural path for members to cash in/out locally, which is exactly
the corridor ROSCAs already serve informally.

## Architecture

```
 organiser                         Stellar testnet (Horizon)
     |                                      ^
     | 1. publish SHA-256(seed) commitment  |
     |    (before round 1, off-chain)       |
     v                                      |
 members --contribution + memo OA:c:r<n>:<member>--> escrow account
     ^                                      |
     |    pot payout + memo OA:p:r<n>:<winner>      |
     +--------------------------------------+
     |
     | 2. seed revealed after the cycle
     v
 anyone:  verify  ->  re-reads Horizon, recomputes draw order from seed,
                      checks all 14 items below, exit 0 only if all pass
 anyone:  web/index.html?escrow=G...  ->  live payment viewer from Horizon
```

- `src/orbit_arisan/core.py` — pure ROSCA logic: draw, plan, memos.
  No network, fully unit-tested offline.
- `src/orbit_arisan/stellar_client.py` — testnet-only Horizon/Friendbot
  layer. Network passphrase and Horizon URL are fixed constants; this
  code cannot talk to mainnet.
- `src/orbit_arisan/cli.py` — `demo` runs a full cycle and writes
  evidence; `verify` re-checks evidence against Horizon. The check logic
  (`check_evidence`) is a pure function, so tamper cases are tested
  offline in `tests/test_verify.py`.
- `web/index.html` — dependency-free Horizon payment viewer (memos fetched per transaction; no schedule validation).
- `evidence/` — the published 23 Dec 2026 testnet run: machine-readable
  evidence plus demo/verify logs.

## Proof it runs (testnet, 23 Dec 2026)

A complete 3-member cycle, 10 XLM per member per round, 30 XLM pot,
executed on Stellar testnet on 2026-12-23. Full machine-readable
evidence: [`evidence/testnet-run.json`](evidence/testnet-run.json), logs
in [`evidence/demo-log.txt`](evidence/demo-log.txt) and
[`evidence/verify-log.txt`](evidence/verify-log.txt) (14/14 checks PASS,
re-verified against live Horizon after the verifier gained memo checks).

- Escrow account: [`GDIIKF6U6NOS2BHXYQOEG26EY4YXFBSCAHT2QCRCZEWCSNS5YBZANZW2`](https://stellar.expert/explorer/testnet/account/GDIIKF6U6NOS2BHXYQOEG26EY4YXFBSCAHT2QCRCZEWCSNS5YBZANZW2)
- Draw commitment: `84f1d64ab618490dd796ff879ab5e2b77b366616d9f6771a9a363413c8d20b8f`
- Revealed seed: `ab32dcabb60a8790c2613395a25776f6` → payout order member-2, member-3, member-1
- Members: member-1 `GCRNSIS6LWDHJQY7SM6QNB5EUNC2J6OI7MKDVT64QZQXRYQ5Y6QM6HH5`,
  member-2 `GD57JP5W2LDNBN3YT5LOQQS4HWFEO3EJYVNRPSIHNM2NL3Q76N7EUDBD`,
  member-3 `GDPCLTG7U2EHUXISQUST7V5O7F3RVNZVDQ7BMJO32SAHTUWUQPINGGB3`

All 12 transactions (full hashes in evidence file, explorer links here):

| Round | Type | From → To | Amount | Tx |
|---|---|---|---|---|
| 1 | contribution | member-1 → escrow | 10 XLM | [`c3b0c8e0…6ba7`](https://stellar.expert/explorer/testnet/tx/c3b0c8e0f8a80def9fa62c97f932ee40f87b56c47530a1d4494d3bfa84156ba7) |
| 1 | contribution | member-2 → escrow | 10 XLM | [`4821063a…6d07`](https://stellar.expert/explorer/testnet/tx/4821063a89784aac772eacd4f1013273837a50910a88bcf607dde3d8ad846d07) |
| 1 | contribution | member-3 → escrow | 10 XLM | [`c5919be5…450b`](https://stellar.expert/explorer/testnet/tx/c5919be5e36494d0190e64ea813fdf937f3fb0950c5b7f3f58d8dbc34711450b) |
| 1 | pot payout | escrow → member-2 | 30 XLM | [`4f7f3c82…d419`](https://stellar.expert/explorer/testnet/tx/4f7f3c828c3d573085fa7a1508be1497e962c033f7f824b36c648f8d9ff8d419) |
| 2 | contribution | member-1 → escrow | 10 XLM | [`e113b27d…481f`](https://stellar.expert/explorer/testnet/tx/e113b27d3ddd1e8443ff73449c6f12538fc6fdac8f0f1ab14ac8e761f0cd481f) |
| 2 | contribution | member-2 → escrow | 10 XLM | [`7bfa19c9…4814`](https://stellar.expert/explorer/testnet/tx/7bfa19c921d35c4feb26ce4ba09a8465dae6aa0c447fced5b95ff1a35bd14814) |
| 2 | contribution | member-3 → escrow | 10 XLM | [`88c9a952…7d67`](https://stellar.expert/explorer/testnet/tx/88c9a952694e3d95dafb7356f614daa354e2d48853a65f2aefe3034d95de7d67) |
| 2 | pot payout | escrow → member-3 | 30 XLM | [`48350492…12e1`](https://stellar.expert/explorer/testnet/tx/48350492b6ffc6a3186e506280a191b17230d8ca66b594f9343c40f758b712e1) |
| 3 | contribution | member-1 → escrow | 10 XLM | [`6cf65fbe…79f2`](https://stellar.expert/explorer/testnet/tx/6cf65fbe76def7cf8767f255fda4929f880e49e5a8796faeeeaae0ff77e279f2) |
| 3 | contribution | member-2 → escrow | 10 XLM | [`e6e98425…dfbe`](https://stellar.expert/explorer/testnet/tx/e6e98425168841af830591696d5322e35d73586bc8b883dd979538baf0cedfbe) |
| 3 | contribution | member-3 → escrow | 10 XLM | [`10fe69c2…6008`](https://stellar.expert/explorer/testnet/tx/10fe69c2f282e6b6fb6f61c5283780160aeba365441eecfe3b5f582353966008) |
| 3 | pot payout | escrow → member-1 | 30 XLM | [`8ea58be3…f1c2`](https://stellar.expert/explorer/testnet/tx/8ea58be36b6c2367468def1ffc004d6786282b814fef8383fe0a31b6f85bf1c2) |

Secret keys for the demo accounts were generated in memory and never
written to disk; only public keys and tx hashes are published.

## What the 14 checks are

`verify` performs exactly `2 + N*N + N` checks for an N-member cycle
(14 for N=3). Each check prints PASS/FAIL with an explorer link, and the
command exits non-zero if any check fails:

1. **Seed ↔ commitment:** SHA-256 of the revealed seed equals the
   commitment published before round 1.
2. **Order reproduction:** sorting members by `sha256(seed:member_id)`
   reproduces the claimed payout order exactly.
3. **9 contribution checks** (3 rounds × 3 members): the claimed tx hash
   exists among the escrow account's Horizon payments, with sender =
   that member's account, recipient = escrow, amount = contribution,
   memo = `OA:c:r<round>:<member>`.
4. **3 pot payout checks** (one per round): the claimed tx hash exists
   with sender = escrow, recipient = the scheduled winner for that
   round, amount = pot, memo = `OA:p:r<round>:<winner>`.

What verify does **not** check: extra unrelated payments touching the
escrow account, whether the commitment was really published before
round 1 (that timestamp lives off-chain in v0.1), and seed-selection
bias (see threat model). Tamper behaviour is unit-tested offline:
commitment mismatch, swapped payout order, wrong recipient, wrong
amount, missing transaction and wrong memo each fail exactly their own
check (`tests/test_verify.py`).

Sample output (full log in `evidence/verify-log.txt`):

```
[PASS] draw seed matches published commitment
[PASS] payout order reproduced from seed: ['member-2', 'member-3', 'member-1']
[PASS] round 1 contribution from member-1  https://stellar.expert/explorer/testnet/tx/c3b0c8e0...
...
[PASS] round 3 pot 30 XLM -> member-1  https://stellar.expert/explorer/testnet/tx/8ea58be3...

14/14 checks passed
VERDICT: ALL CHECKS PASS
```

## Custody and threat model (read this before trusting it)

This is a hackathon v0.1. The transparency layer is real; custody is
not yet trustless, and here is exactly where trust remains:

- **Who controls the escrow key?** One single keypair. In the demo it is
  generated in memory by whoever runs `demo`; in a real group it would
  be held by the organiser. There is **no multisig and no threshold
  authorisation** in v0.1.
- **Can the key holder move funds without member approval?** Yes. The
  escrow key holder can send the pot anywhere at any time. What
  OrbitArisan changes is that doing so is immediately and permanently
  visible: the payout would not match the scheduled winner/amount/memo,
  and `verify` (or any member opening the explorer) would catch it.
  Detection is guaranteed; prevention is not, until the Soroban escrow
  lands.
- **What if the organiser stops operating?** Contributions already in
  escrow stay there until the key holder pays them out. In the published
  demo run the secret keys were never saved, so that escrow's remaining
  Friendbot balance is permanently inaccessible (testnet only, no real
  funds). A production version must not work this way; that is what the
  Soroban release rules are for.
- **Draw bias:** as stated above, commit-reveal binds the organiser to
  one seed but does not stop seed shopping before the commitment is
  published. Members should treat the order as tamper-evident, not yet
  bias-proof.
- **Member default:** v0.1 assumes every member contributes every
  round. Late payment, member replacement and default handling are
  social mechanics the roadmap still has to encode.
- **What is already trustless:** the audit trail. Nobody, including the
  organiser, can rewrite Horizon history, forge a contribution from
  another member's account, or change the payout order after the
  commitment without detection.

## How to run (judge flow, clean checkout)

Requires Python 3.10+. No secrets or environment variables needed; the
demo creates and funds its own testnet accounts via Friendbot.

```bash
git clone https://github.com/araupooo/orbit-arisan
cd orbit-arisan
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# 1. Offline unit tests, no network (13 tests: core logic + verifier tamper cases)
.venv/bin/python tests/test_core.py
PYTHONPATH=src .venv/bin/python tests/test_verify.py

# 2. Independently verify the published 23 Dec run against live Horizon
PYTHONPATH=src .venv/bin/python -m orbit_arisan verify --evidence evidence/testnet-run.json
# expected: 14 [PASS] lines, "14/14 checks passed", exit code 0

# 3. Run your own full arisan cycle on Stellar testnet (~1-2 minutes)
PYTHONPATH=src .venv/bin/python -m orbit_arisan demo --members 3 --contribution 10 --out evidence/my-run.json

# 4. Browser payment viewer (any static server)
python3 -m http.server --directory web 8000
# open http://localhost:8000/?escrow=GDIIKF6U6NOS2BHXYQOEG26EY4YXFBSCAHT2QCRCZEWCSNS5YBZANZW2
```

## Roadmap, in priority order

1. **Soroban escrow contract** holding the pot with release rules (all
   contributions in → payout only to the scheduled winner), removing
   single-key custody. Interim option: multisig escrow with member
   co-signers.
2. **Bias-resistant draw:** seed derived from all members' commit-reveal
   contributions, or a public randomness beacon, so no single party can
   shop for a favourable order.
3. **USDC contributions with local anchor on/off-ramp**, where Stellar
   fits ROSCA users best. Today: testnet XLM only.
4. **Member-facing app:** wallet connect (Freighter), group creation and
   invites, contribution reminders, late-payment and member-replacement
   rules. Today members are generated accounts in the demo.

## License

MIT. See [LICENSE](LICENSE).
