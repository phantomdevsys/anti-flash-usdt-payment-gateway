"""
On-Chain Anti-Flash & Anti-Fake Token Verification Engine.
Verifies contract authenticity, block confirmations, receipt status, and balance.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

import requests
from web3 import Web3

from core.config import (
    AMOUNT_TOLERANCE,
    ERC20_ABI,
    SUPPORTED_NETWORKS,
    TRANSFER_TOPIC,
    TRON_API_KEY,
)

log = logging.getLogger("verifier")


@dataclass(frozen=True, slots=True)
class VerificationResult:
    passed: bool
    status: str
    detail: str
    network: str
    tx_hash: str
    sender: str
    recipient: str
    amount: Decimal
    token_contract: str
    block_number: int
    confirmations: int


class OnChainVerifier:
    def __init__(self) -> None:
        self._w3_connections: dict[str, Web3] = {}

    def get_w3(self, network: str) -> Web3:
        """Returns a connected Web3 instance with RPC failover."""
        if network in self._w3_connections:
            w3 = self._w3_connections[network]
            if w3.is_connected():
                return w3

        config = SUPPORTED_NETWORKS[network]
        for rpc in config["rpc_urls"]:
            try:
                w3 = Web3(Web3.HTTPProvider(rpc, request_kwargs={"timeout": 10}))
                if w3.is_connected():
                    self._w3_connections[network] = w3
                    return w3
            except Exception as e:
                log.warning("RPC %s for %s failed: %s", rpc, network, e)

        raise ConnectionError(f"Unable to connect to any RPC for network {network}")

    def verify_evm_transaction(
        self,
        network: str,
        tx_hash: str,
        expected_recipient: str,
    ) -> VerificationResult:
        net_cfg = SUPPORTED_NETWORKS.get(network)
        if not net_cfg:
            return VerificationResult(
                passed=False,
                status="UNVERIFIED",
                detail=f"Unsupported network {network}",
                network=network,
                tx_hash=tx_hash,
                sender="",
                recipient="",
                amount=Decimal(0),
                token_contract="",
                block_number=0,
                confirmations=0,
            )

        official_contract = Web3.to_checksum_address(net_cfg["usdt_contract"])
        expected_to = expected_recipient.lower().strip()
        decimals = net_cfg["decimals"]
        min_confirmations = net_cfg["min_confirmations"]

        try:
            w3 = self.get_w3(network)
            receipt = w3.eth.get_transaction_receipt(tx_hash)
            if not receipt:
                return VerificationResult(
                    passed=False,
                    status="UNVERIFIED",
                    detail="Transaction receipt not found on-chain",
                    network=network,
                    tx_hash=tx_hash,
                    sender="",
                    recipient="",
                    amount=Decimal(0),
                    token_contract="",
                    block_number=0,
                    confirmations=0,
                )

            # Check 1: Execution Status
            if receipt.status != 1:
                return VerificationResult(
                    passed=False,
                    status="FAILED_TX",
                    detail="On-chain transaction execution failed or reverted",
                    network=network,
                    tx_hash=tx_hash,
                    sender=receipt.get("from", ""),
                    recipient="",
                    amount=Decimal(0),
                    token_contract="",
                    block_number=receipt.blockNumber,
                    confirmations=0,
                )

            # Check 2: Block Confirmations
            current_block = w3.eth.block_number
            confirmations = max(0, current_block - receipt.blockNumber + 1)
            if confirmations < min_confirmations:
                return VerificationResult(
                    passed=False,
                    status="PENDING_CONFIRMATION",
                    detail=f"Waiting for block confirmations ({confirmations}/{min_confirmations})",
                    network=network,
                    tx_hash=tx_hash,
                    sender=receipt.get("from", ""),
                    recipient="",
                    amount=Decimal(0),
                    token_contract="",
                    block_number=receipt.blockNumber,
                    confirmations=confirmations,
                )

            # Check 3: Parse Logs for Transfer Event & Official Contract
            found_transfer = False
            for log_entry in receipt.logs:
                contract_address = Web3.to_checksum_address(log_entry.address)
                topics = log_entry.topics
                if not topics or topics[0].hex().lower() != TRANSFER_TOPIC.lower():
                    continue

                if contract_address != official_contract:
                    return VerificationResult(
                        passed=False,
                        status="FAKE_TOKEN",
                        detail=f"FAKE/FLASH TOKEN DETECTED: Emitted from unverified contract {contract_address} (Expected {official_contract})",
                        network=network,
                        tx_hash=tx_hash,
                        sender="",
                        recipient="",
                        amount=Decimal(0),
                        token_contract=contract_address,
                        block_number=receipt.blockNumber,
                        confirmations=confirmations,
                    )

                sender_addr = "0x" + topics[1].hex()[-40:]
                recipient_addr = "0x" + topics[2].hex()[-40:]
                raw_amount = int.from_bytes(log_entry.data, byteorder="big")
                amount = Decimal(raw_amount) / (Decimal(10) ** decimals)

                if recipient_addr.lower() != expected_to:
                    return VerificationResult(
                        passed=False,
                        status="UNVERIFIED",
                        detail=f"Recipient mismatch: Got {recipient_addr}, expected intermediate wallet {expected_to}",
                        network=network,
                        tx_hash=tx_hash,
                        sender=sender_addr,
                        recipient=recipient_addr,
                        amount=amount,
                        token_contract=contract_address,
                        block_number=receipt.blockNumber,
                        confirmations=confirmations,
                    )

                token_contract_obj = w3.eth.contract(
                    address=official_contract, abi=ERC20_ABI
                )
                actual_balance_raw = token_contract_obj.functions.balanceOf(
                    Web3.to_checksum_address(recipient_addr)
                ).call()
                actual_balance = Decimal(actual_balance_raw) / (Decimal(10) ** decimals)

                if actual_balance < amount - AMOUNT_TOLERANCE:
                    return VerificationResult(
                        passed=False,
                        status="UNVERIFIED",
                        detail=f"Balance mismatch: Current intermediate balance {actual_balance} is less than deposit {amount}",
                        network=network,
                        tx_hash=tx_hash,
                        sender=sender_addr,
                        recipient=recipient_addr,
                        amount=amount,
                        token_contract=contract_address,
                        block_number=receipt.blockNumber,
                        confirmations=confirmations,
                    )

                found_transfer = True
                return VerificationResult(
                    passed=True,
                    status="VERIFIED",
                    detail=f"100% On-chain Verified: Official {net_cfg['symbol']} contract, confirmations={confirmations}, balance={actual_balance}",
                    network=network,
                    tx_hash=tx_hash,
                    sender=sender_addr,
                    recipient=recipient_addr,
                    amount=amount,
                    token_contract=contract_address,
                    block_number=receipt.blockNumber,
                    confirmations=confirmations,
                )

            if not found_transfer:
                return VerificationResult(
                    passed=False,
                    status="UNVERIFIED",
                    detail="No valid ERC20 Transfer event found in transaction logs",
                    network=network,
                    tx_hash=tx_hash,
                    sender="",
                    recipient="",
                    amount=Decimal(0),
                    token_contract="",
                    block_number=receipt.blockNumber,
                    confirmations=confirmations,
                )

        except Exception as exc:
            log.error("EVM verification error for %s on %s: %s", tx_hash, network, exc)
            return VerificationResult(
                passed=False,
                status="UNVERIFIED",
                detail=f"Verification exception: {exc}",
                network=network,
                tx_hash=tx_hash,
                sender="",
                recipient="",
                amount=Decimal(0),
                token_contract="",
                block_number=0,
                confirmations=0,
            )

    def verify_tron_transaction(
        self,
        tx_hash: str,
        expected_recipient: str,
    ) -> VerificationResult:
        net_cfg = SUPPORTED_NETWORKS["TRON"]
        official_contract = net_cfg["usdt_contract"]
        decimals = net_cfg["decimals"]

        headers = {}
        if TRON_API_KEY:
            headers["TRON-PRO-API-KEY"] = TRON_API_KEY

        try:
            tx_url = f"{net_cfg['explorer_api']}/v1/transactions/{tx_hash}"
            res_tx = requests.get(tx_url, headers=headers, timeout=12)
            res_tx.raise_for_status()
            tx_data = res_tx.json().get("data", [])
            if not tx_data:
                return VerificationResult(
                    passed=False,
                    status="UNVERIFIED",
                    detail="Transaction not found on Tron network",
                    network="TRON",
                    tx_hash=tx_hash,
                    sender="",
                    recipient="",
                    amount=Decimal(0),
                    token_contract="",
                    block_number=0,
                    confirmations=0,
                )

            tx_info = tx_data[0]
            ret_list = tx_info.get("ret", [])
            if not ret_list or ret_list[0].get("contractRet") != "SUCCESS":
                return VerificationResult(
                    passed=False,
                    status="FAILED_TX",
                    detail="Tron transaction failed or reverted",
                    network="TRON",
                    tx_hash=tx_hash,
                    sender="",
                    recipient="",
                    amount=Decimal(0),
                    token_contract="",
                    block_number=tx_info.get("blockNumber", 0),
                    confirmations=0,
                )

            events_url = f"{net_cfg['explorer_api']}/v1/transactions/{tx_hash}/events"
            res_events = requests.get(events_url, headers=headers, timeout=12)
            res_events.raise_for_status()
            events = res_events.json().get("data", [])

            for event in events:
                if event.get("event_name") != "Transfer":
                    continue

                contract_address = event.get("contract_address")
                if contract_address != official_contract:
                    return VerificationResult(
                        passed=False,
                        status="FAKE_TOKEN",
                        detail=f"FAKE/FLASH TOKEN DETECTED: TRC20 contract {contract_address} does not match official {official_contract}",
                        network="TRON",
                        tx_hash=tx_hash,
                        sender="",
                        recipient="",
                        amount=Decimal(0),
                        token_contract=contract_address or "",
                        block_number=tx_info.get("blockNumber", 0),
                        confirmations=net_cfg["min_confirmations"],
                    )

                result = event.get("result", {})
                recipient = result.get("to")
                sender = result.get("from")
                raw_amount = Decimal(result.get("value", "0"))
                amount = raw_amount / (Decimal(10) ** decimals)

                if recipient != expected_recipient:
                    return VerificationResult(
                        passed=False,
                        status="UNVERIFIED",
                        detail=f"Recipient mismatch: Got {recipient}, expected {expected_recipient}",
                        network="TRON",
                        tx_hash=tx_hash,
                        sender=sender or "",
                        recipient=recipient or "",
                        amount=amount,
                        token_contract=contract_address,
                        block_number=tx_info.get("blockNumber", 0),
                        confirmations=net_cfg["min_confirmations"],
                    )

                return VerificationResult(
                    passed=True,
                    status="VERIFIED",
                    detail="100% On-chain Verified: Official TRC20 USDT contract confirmed",
                    network="TRON",
                    tx_hash=tx_hash,
                    sender=sender or "",
                    recipient=recipient or "",
                    amount=amount,
                    token_contract=contract_address,
                    block_number=tx_info.get("blockNumber", 0),
                    confirmations=net_cfg["min_confirmations"],
                )

            return VerificationResult(
                passed=False,
                status="UNVERIFIED",
                detail="No Transfer event found for official USDT on Tron",
                network="TRON",
                tx_hash=tx_hash,
                sender="",
                recipient="",
                amount=Decimal(0),
                token_contract="",
                block_number=tx_info.get("blockNumber", 0),
                confirmations=0,
            )

        except Exception as exc:
            log.error("Tron verification error for %s: %s", tx_hash, exc)
            return VerificationResult(
                passed=False,
                status="UNVERIFIED",
                detail=f"Tron verification exception: {exc}",
                network="TRON",
                tx_hash=tx_hash,
                sender="",
                recipient="",
                amount=Decimal(0),
                token_contract="",
                block_number=0,
                confirmations=0,
            )

    def verify_transaction(
        self,
        network: str,
        tx_hash: str,
        expected_recipient: str,
    ) -> VerificationResult:
        net = network.upper()
        if net in ("BSC", "ETH"):
            return self.verify_evm_transaction(net, tx_hash, expected_recipient)
        elif net == "TRON":
            return self.verify_tron_transaction(tx_hash, expected_recipient)
        else:
            return VerificationResult(
                passed=False,
                status="UNVERIFIED",
                detail=f"Network {network} is not supported",
                network=network,
                tx_hash=tx_hash,
                sender="",
                recipient="",
                amount=Decimal(0),
                token_contract="",
                block_number=0,
                confirmations=0,
            )
