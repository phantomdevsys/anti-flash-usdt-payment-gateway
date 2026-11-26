"""
Live Pre-Sweep Fee & Net-Received Calculator.
Computes real-time blockchain gas fees, live USD cost, and net delivery amounts
before broadcasting any transactions to Binance.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

import requests
from web3 import Web3

from core.config import SUPPORTED_NETWORKS
from core.verifier import OnChainVerifier

log = logging.getLogger("calculator")


@dataclass(frozen=True, slots=True)
class FeeEstimation:
    network: str
    coin: str
    gross_amount: Decimal
    gas_units: int
    gas_price_gwei: Decimal
    native_gas_fee: Decimal
    native_currency: str
    native_price_usd: Decimal
    gas_cost_usd: Decimal
    net_delivered_to_binance: Decimal
    wallet_gas_balance: Decimal
    can_afford_gas: bool
    gas_shortage: Decimal


class PreSweepCalculator:
    def __init__(self, verifier: OnChainVerifier) -> None:
        self.verifier = verifier

    def get_live_crypto_price_usd(self, symbol: str) -> Decimal:
        clean_symbol = symbol.upper()
        if clean_symbol in ("USDT", "USD"):
            return Decimal("1.0")

        pair = f"{clean_symbol}USDT"
        try:
            res = requests.get(
                "https://api.binance.com/api/v3/ticker/price",
                params={"symbol": pair},
                timeout=5,
            )
            if res.status_code == 200:
                return Decimal(res.json()["price"])
        except Exception as e:
            log.warning("Could not fetch price for %s: %s", pair, e)

        fallbacks = {
            "BNB": Decimal("650.0"),
            "ETH": Decimal("3200.0"),
            "TRX": Decimal("0.20"),
        }
        return fallbacks.get(clean_symbol, Decimal("1.0"))

    def estimate_evm_sweep_fee(
        self,
        network: str,
        gross_amount: Decimal,
        wallet_address: str,
    ) -> FeeEstimation:
        net = network.upper()
        net_cfg = SUPPORTED_NETWORKS[net]
        w3 = self.verifier.get_w3(net)

        gas_price_wei = w3.eth.gas_price
        gas_price_gwei = Decimal(gas_price_wei) / Decimal(10**9)

        gas_units = 68000
        native_gas_fee = (Decimal(gas_units) * Decimal(gas_price_wei)) / Decimal(10**18)

        native_currency = net_cfg["native_currency"]
        price_usd = self.get_live_crypto_price_usd(native_currency)
        gas_cost_usd = native_gas_fee * price_usd

        raw_bal = w3.eth.get_balance(Web3.to_checksum_address(wallet_address))
        wallet_gas_balance = Decimal(raw_bal) / Decimal(10**18)

        can_afford = wallet_gas_balance >= native_gas_fee
        shortage = max(Decimal(0), native_gas_fee - wallet_gas_balance)
        net_delivered = gross_amount

        return FeeEstimation(
            network=net,
            coin=net_cfg["symbol"],
            gross_amount=gross_amount,
            gas_units=gas_units,
            gas_price_gwei=gas_price_gwei,
            native_gas_fee=native_gas_fee,
            native_currency=native_currency,
            native_price_usd=price_usd,
            gas_cost_usd=gas_cost_usd,
            net_delivered_to_binance=net_delivered,
            wallet_gas_balance=wallet_gas_balance,
            can_afford_gas=can_afford,
            gas_shortage=shortage,
        )

    def calculate_sweep(
        self,
        network: str,
        gross_amount: Decimal,
        wallet_address: str,
    ) -> FeeEstimation:
        net = network.upper()
        if net in ("BSC", "ETH"):
            return self.estimate_evm_sweep_fee(net, gross_amount, wallet_address)
        else:
            trx_price = self.get_live_crypto_price_usd("TRX")
            est_trx_fee = Decimal("28.0")
            gas_cost_usd = est_trx_fee * trx_price
            return FeeEstimation(
                network="TRON",
                coin="USDT",
                gross_amount=gross_amount,
                gas_units=28000,
                gas_price_gwei=Decimal("420"),
                native_gas_fee=est_trx_fee,
                native_currency="TRX",
                native_price_usd=trx_price,
                gas_cost_usd=gas_cost_usd,
                net_delivered_to_binance=gross_amount,
                wallet_gas_balance=Decimal("0"),
                can_afford_gas=False,
                gas_shortage=est_trx_fee,
            )
