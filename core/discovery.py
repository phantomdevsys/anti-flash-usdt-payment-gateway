"""
Auto-Discovery Engine for Binance & Intermediate Wallet Bridge.
Dynamically retrieves official deposit addresses, token contracts, and network parameters
directly from Binance official capital APIs and derives non-custodial buffer wallets.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import time
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Optional
from urllib.parse import urlencode

import requests
from bip_utils import Bip39SeedGenerator, Bip44, Bip44Coins, Bip44Changes

from core.config import (
    BINANCE_API_KEY,
    BINANCE_API_SECRET,
    INTERMEDIATE_EVM_ADDRESS,
    INTERMEDIATE_TRON_ADDRESS,
)

log = logging.getLogger("discovery")

BINANCE_BASE_URL = "https://api.binance.com"


@dataclass
class NetworkProfile:
    network: str
    coin: str
    contract_address: str
    decimals: int
    binance_address: str
    intermediate_address: str
    min_confirmations: int
    deposit_enabled: bool


class AutoDiscoveryEngine:
    def __init__(
        self,
        api_key: str = BINANCE_API_KEY,
        api_secret: str = BINANCE_API_SECRET,
    ) -> None:
        self.api_key = api_key
        self.api_secret = api_secret.encode() if api_secret else b""
        self.session = requests.Session()
        if api_key:
            self.session.headers.update({"X-MBX-APIKEY": api_key})

    def _signed_request(self, path: str, params: Optional[dict[str, Any]] = None) -> Any:
        if not self.api_key or not self.api_secret:
            raise ValueError("Binance API Key and Secret are required for signed auto-discovery")

        p = dict(params or {})
        p["timestamp"] = int(time.time() * 1000)
        p["recvWindow"] = 10000
        query = urlencode(p)
        sig = hmac.new(self.api_secret, query.encode(), hashlib.sha256).hexdigest()
        url = f"{BINANCE_BASE_URL}{path}?{query}&signature={sig}"

        res = self.session.get(url, timeout=12)
        res.raise_for_status()
        return res.json()

    def discover_coin_networks(self, target_coin: str = "USDT") -> dict[str, dict[str, Any]]:
        all_coins = self._signed_request("/sapi/v1/capital/config/getall")
        coin_info = next((c for c in all_coins if c["coin"].upper() == target_coin.upper()), None)
        if not coin_info:
            raise ValueError(f"Coin {target_coin} not found in Binance catalog")

        network_map = {}
        for net in coin_info.get("networkList", []):
            net_code = net["network"].upper()
            network_map[net_code] = {
                "network": net_code,
                "coin": target_coin.upper(),
                "deposit_enabled": bool(net.get("depositEnable", True)),
                "min_confirm": int(net.get("minConfirm", 1)),
                "un_confirm": int(net.get("unConfirm", 1)),
                "contract_address": net.get("contractAddress", "").strip(),
                "withdraw_fee": Decimal(str(net.get("withdrawFee", "0"))),
            }

        return network_map

    def fetch_deposit_address(self, coin: str, network: str) -> str:
        data = self._signed_request(
            "/sapi/v1/capital/deposit/address",
            {"coin": coin.upper(), "network": network.upper()},
        )
        return data.get("address", "").strip()

    def derive_intermediate_wallets(self, mnemonic: str) -> dict[str, dict[str, str]]:
        seed = Bip39SeedGenerator(mnemonic).Generate()
        evm_acc = (
            Bip44.FromSeed(seed, Bip44Coins.BINANCE_SMART_CHAIN)
            .Purpose()
            .Coin()
            .Account(0)
            .Change(Bip44Changes.CHAIN_EXT)
            .AddressIndex(0)
        )
        tron_acc = (
            Bip44.FromSeed(seed, Bip44Coins.TRON)
            .Purpose()
            .Coin()
            .Account(0)
            .Change(Bip44Changes.CHAIN_EXT)
            .AddressIndex(0)
        )

        return {
            "EVM": {
                "address": evm_acc.PublicKey().ToAddress(),
                "private_key": evm_acc.PrivateKey().Raw().ToHex(),
            },
            "TRON": {
                "address": tron_acc.PublicKey().ToAddress(),
                "private_key": tron_acc.PrivateKey().Raw().ToHex(),
            },
        }

    def run_full_discovery(self, target_coin: str = "USDT") -> dict[str, NetworkProfile]:
        log.info("Starting Full Auto-Discovery for %s...", target_coin)
        binance_networks = self.discover_coin_networks(target_coin)

        profiles: dict[str, NetworkProfile] = {}
        target_networks = [("BSC", 18), ("ETH", 6), ("TRX", 6)]

        for net_code, decimals in target_networks:
            if net_code not in binance_networks:
                continue

            net_data = binance_networks[net_code]
            binance_addr = self.fetch_deposit_address(target_coin, net_code)
            inter_addr = (
                INTERMEDIATE_TRON_ADDRESS
                if net_code == "TRX"
                else INTERMEDIATE_EVM_ADDRESS
            )

            profile_key = "TRON" if net_code == "TRX" else net_code
            profiles[profile_key] = NetworkProfile(
                network=profile_key,
                coin=target_coin,
                contract_address=net_data["contract_address"],
                decimals=decimals,
                binance_address=binance_addr,
                intermediate_address=inter_addr,
                min_confirmations=max(net_data["min_confirm"], 12 if profile_key == "ETH" else 15),
                deposit_enabled=net_data["deposit_enabled"],
            )

            log.info(
                "✅ Discovered %s: Contract=%s | Binance Vault=%s",
                profile_key,
                net_data["contract_address"],
                binance_addr,
            )

        return profiles
