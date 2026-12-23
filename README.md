# OrbitArisan

OrbitArisan is a rotating savings (arisan / ROSCA) application on Stellar, built for Stellar Hacks — Full Orbit on DoraHacks.

## How it works

- **Provably fair draw:** a SHA-256 commitment to a seed is published first; the payout order is then derived deterministically from the seed, so anyone can recompute and verify the order.
- **Contributions:** members contribute to an escrow account, with each contribution tagged by a memo identifying the round and the member.
- **Payouts:** each round, the pot is paid out to the next member in the committed order.
- **Verifier:** a Horizon-based verifier checks the commitment, payout order, amounts, senders, and recipients against on-chain records.

## Proof on Stellar testnet (23 Dec 2026)

- 3 members, 10 XLM per member per round, 30 XLM pot per round
- 12 transactions completing the full cycle on testnet
- Horizon verification: **14/14 checks passed**
- Escrow account: `GDIIKF6U6NOS2BHXYQOEG26EY4YXFBSCAHT2QCRCZEWCSNS5YBZANZW2`
- Explorer: https://stellar.expert/explorer/testnet/account/GDIIKF6U6NOS2BHXYQOEG26EY4YXFBSCAHT2QCRCZEWCSNS5YBZANZW2

## Limitations

The escrow is not yet trustless: contributions are held by an escrow account rather than a smart contract.

## Roadmap

- Soroban smart-contract escrow for trustless custody
- USDC support via an anchor
- Wallet integration
