"""
Safe Sweeper & Forwarding Engine.
Transfers 100% on-chain verified funds from the intermediate Trust Wallet to the main Binance address.
Shields the Binance master account from unverified or tainted transactions.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

from eth_account import Account
from web3 import Web3

from core.config import (
    BINANCE_BSC_ADDRESS,
    BINANCE_ETH_ADDRESS,
    BINANCE_TRON_ADDRESS,
    ERC20_ABI,
    INTERMEDIATE_EVM_ADDRESS,
    INTERMEDIATE_EVM_PRIVATE_KEY,
    INTERMEDIATE_TRON_ADDRESS,
    INTERMEDIATE_TRON_PRIVATE_KEY,
    MIN_SWEEP_AMOUNT,
    SUPPORTED_NETWORKS,
)
from core.verifier import OnChainVerifier

log = logging.getLogger("sweeper")


@dataclass(frozen=True, slots=True)
class SweepResult:
    success: bool
    sweep_tx_hash: Optional[str]
    amount_swept: Decimal
    destination: str
    network: str
    detail: str


class WalletSweeper:
    def __init__(self, verifier: OnChainVerifier) -> None:
        self.verifier = verifier

    def get_destination_address(self, network: str) -> str:
        net = network.upper()
        if net == "BSC":
            return BINANCE_BSC_ADDRESS
        elif net == "ETH":
            return BINANCE_ETH_ADDRESS
        elif net == "TRON":
            return BINANCE_TRON_ADDRESS
        return ""

    def check_evm_gas(self, w3: Web3, address: str) -> Decimal:
        raw_balance = w3.eth.get_balance(Web3.to_checksum_address(address))
        return Decimal(raw_balance) / Decimal(10**18)

    def sweep_evm(
        self,
        network: str,
        amount: Optional[Decimal] = None,
    ) -> SweepResult:
        net_cfg = SUPPORTED_NETWORKS.get(network)
        if not net_cfg:
            return SweepResult(
                success=False,
                sweep_tx_hash=None,
                amount_swept=Decimal(0),
                destination="",
                network=network,
                detail=f"Unsupported network {network}",
            )

        destination = self.get_destination_address(network)
        if not destination:
            return SweepResult(
                success=False,
                sweep_tx_hash=None,
                amount_swept=Decimal(0),
                destination="",
                network=network,
                detail=f"Binance destination address not configured for {network}",
            )

        if not INTERMEDIATE_EVM_PRIVATE_KEY or not INTERMEDIATE_EVM_ADDRESS:
            return SweepResult(
                success=False,
                sweep_tx_hash=None,
                amount_swept=Decimal(0),
                destination=destination,
                network=network,
                detail="Intermediate EVM address or private key is missing in config",
            )

        try:
            w3 = self.verifier.get_w3(network)
            account = Account.from_key(INTERMEDIATE_EVM_PRIVATE_KEY)
            sender_address = Web3.to_checksum_address(account.address)
            dest_address = Web3.to_checksum_address(destination)

            if sender_address.lower() != INTERMEDIATE_EVM_ADDRESS.lower():
                return SweepResult(
                    success=False,
                    sweep_tx_hash=None,
                    amount_swept=Decimal(0),
                    destination=destination,
                    network=network,
                    detail=f"Configured address {INTERMEDIATE_EVM_ADDRESS} does not match private key ({sender_address})",
                )

            gas_balance = self.check_evm_gas(w3, sender_address)
            if gas_balance < Decimal("0.000001"):
                return SweepResult(
                    success=False,
                    sweep_tx_hash=None,
                    amount_swept=Decimal(0),
                    destination=destination,
                    network=network,
                    detail=f"INSUFFICIENT GAS: Intermediate wallet has {gas_balance} {net_cfg['native_currency']}.",
                )

            contract_address = Web3.to_checksum_address(net_cfg["usdt_contract"])
            token_contract = w3.eth.contract(address=contract_address, abi=ERC20_ABI)
            decimals = net_cfg["decimals"]

            raw_balance = token_contract.functions.balanceOf(sender_address).call()
            total_available = Decimal(raw_balance) / (Decimal(10) ** decimals)

            sweep_amount = amount if amount is not None else total_available
            if sweep_amount < MIN_SWEEP_AMOUNT:
                return SweepResult(
                    success=False,
                    sweep_tx_hash=None,
                    amount_swept=sweep_amount,
                    destination=destination,
                    network=network,
                    detail=f"Amount {sweep_amount} USDT is below minimum sweep threshold ({MIN_SWEEP_AMOUNT} USDT)",
                )

            if sweep_amount > total_available:
                return SweepResult(
                    success=False,
                    sweep_tx_hash=None,
                    amount_swept=sweep_amount,
                    destination=destination,
                    network=network,
                    detail=f"Requested sweep amount {sweep_amount} exceeds available balance {total_available}",
                )

            raw_sweep_amount = int(sweep_amount * (Decimal(10) ** decimals))
            nonce = w3.eth.get_transaction_count(sender_address, "pending")
            gas_price = w3.eth.gas_price

            tx_data = token_contract.functions.transfer(
                dest_address, raw_sweep_amount
            ).build_transaction(
                {
                    "chainId": net_cfg["chain_id"],
                    "from": sender_address,
                    "gasPrice": int(gas_price * 1.15),
                    "nonce": nonce,
                }
            )

            try:
                estimated_gas = w3.eth.estimate_gas(tx_data)
                tx_data["gas"] = int(estimated_gas * 1.25)
            except Exception:
                tx_data["gas"] = 80000

            signed_tx = account.sign_transaction(tx_data)
            tx_hash_bytes = w3.eth.send_raw_transaction(signed_tx.raw_transaction)
            sweep_tx_hash = w3.to_hex(tx_hash_bytes)

            log.info(
                "🚀 [SWEEP DISPATCHED] Swept %s %s to Binance %s | TX: %s",
                sweep_amount,
                net_cfg["symbol"],
                dest_address,
                sweep_tx_hash,
            )

            return SweepResult(
                success=True,
                sweep_tx_hash=sweep_tx_hash,
                amount_swept=sweep_amount,
                destination=dest_address,
                network=network,
                detail=f"Successfully broadcast sweep transaction to Binance ({sweep_tx_hash})",
            )

        except Exception as exc:
            log.error("Sweep execution failed on %s: %s", network, exc)
            return SweepResult(
                success=False,
                sweep_tx_hash=None,
                amount_swept=Decimal(0),
                destination=destination,
                network=network,
                detail=f"Sweep exception: {exc}",
            )

    def sweep_deposit(
        self,
        network: str,
        amount: Decimal,
    ) -> SweepResult:
        net = network.upper()
        if net in ("BSC", "ETH"):
            return self.sweep_evm(net, amount)
        elif net == "TRON":
            return SweepResult(
                success=False,
                sweep_tx_hash=None,
                amount_swept=amount,
                destination=self.get_destination_address("TRON"),
                network="TRON",
                detail="TRON sweeping requires manual transfer or TronWeb key configuration in environment.",
            )
        else:
            return SweepResult(
                success=False,
                sweep_tx_hash=None,
                amount_swept=amount,
                destination="",
                network=network,
                detail=f"Unsupported sweep network {network}",
            )
