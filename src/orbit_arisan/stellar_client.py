"""Stellar testnet layer: Friendbot funding, payments, Horizon audit.

Testnet only. This module refuses to talk to mainnet: the network
passphrase and Horizon URL are fixed constants, not configuration.
"""
from __future__ import annotations

import time
from decimal import Decimal

import requests
from stellar_sdk import Asset, Keypair, Network, Server, TransactionBuilder
from stellar_sdk.client.requests_client import RequestsClient
from stellar_sdk.exceptions import ConnectionError as StellarConnectionError

HORIZON_TESTNET = "https://horizon-testnet.stellar.org"
FRIENDBOT = "https://friendbot.stellar.org"
EXPLORER_TX = "https://stellar.expert/explorer/testnet/tx/{hash}"
EXPLORER_ACCOUNT = "https://stellar.expert/explorer/testnet/account/{account}"


class StellarTestnet:
    def __init__(self) -> None:
        # Horizon testnet can be slow to confirm; give submissions room.
        client = RequestsClient(num_retries=2, request_timeout=30, post_timeout=90)
        self.server = Server(HORIZON_TESTNET, client=client)

    def create_funded_account(self) -> Keypair:
        """New keypair funded with testnet XLM by Friendbot (free, testnet only)."""
        keypair = Keypair.random()
        for attempt in range(4):
            try:
                resp = requests.get(FRIENDBOT, params={"addr": keypair.public_key}, timeout=60)
                resp.raise_for_status()
                break
            except requests.RequestException:
                if attempt == 3:
                    raise
                time.sleep(5 * (attempt + 1))
        self._wait_for_account(keypair.public_key)
        return keypair

    def _wait_for_account(self, public_key: str, attempts: int = 15) -> None:
        for _ in range(attempts):
            try:
                self.server.accounts().account_id(public_key).call()
                return
            except Exception:
                time.sleep(2)
        raise TimeoutError(f"account {public_key} not visible on Horizon yet")

    def balance_xlm(self, public_key: str) -> Decimal:
        account = self.server.accounts().account_id(public_key).call()
        for balance in account["balances"]:
            if balance["asset_type"] == "native":
                return Decimal(balance["balance"])
        return Decimal(0)

    def pay(self, sender: Keypair, destination: str, amount_xlm: Decimal, memo: str) -> str:
        """Send a native XLM payment with a text memo; returns the tx hash."""
        source = self.server.load_account(sender.public_key)
        tx = (
            TransactionBuilder(
                source_account=source,
                network_passphrase=Network.TESTNET_NETWORK_PASSPHRASE,
                base_fee=100,
            )
            .append_payment_op(
                destination=destination,
                asset=Asset.native(),
                amount=str(amount_xlm),
            )
            .add_text_memo(memo)
            .set_timeout(60)
            .build()
        )
        tx.sign(sender)
        tx_hash = tx.hash().hex()
        # A submission timeout does not mean failure: the transaction may
        # already be in a ledger. Resubmitting the identical envelope is
        # idempotent (same sequence number), and polling by hash tells us
        # the truth before we retry.
        for attempt in range(5):
            try:
                result = self.server.submit_transaction(tx)
                return result["hash"]
            except StellarConnectionError:
                if self._tx_exists(tx_hash):
                    return tx_hash
                time.sleep(5 * (attempt + 1))
                if self._tx_exists(tx_hash):
                    return tx_hash
        raise TimeoutError(f"transaction {tx_hash} not confirmed after retries")

    def _tx_exists(self, tx_hash: str) -> bool:
        try:
            self.server.transactions().transaction(tx_hash).call()
            return True
        except Exception:
            return False

    def payments_for_account(self, public_key: str, limit: int = 100) -> list[dict]:
        """All payments touching an account, oldest first, with memos.

        Horizon payment records do not carry the memo, so each record is
        joined with its transaction to recover it.
        """
        records = (
            self.server.payments()
            .for_account(public_key)
            .order(desc=False)
            .limit(limit)
            .call()["_embedded"]["records"]
        )
        payments = []
        for record in records:
            if record["type"] != "payment":
                continue
            tx = self.server.transactions().transaction(record["transaction_hash"]).call()
            payments.append(
                {
                    "hash": record["transaction_hash"],
                    "from": record["from"],
                    "to": record["to"],
                    "amount": record["amount"],
                    "memo": tx.get("memo", ""),
                    "created_at": record["created_at"],
                }
            )
        return payments
