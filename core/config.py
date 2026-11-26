"""
Bridge Gateway Configuration Module.
Loads environment variables and sets official contracts, RPCs, and security thresholds.
"""

from __future__ import annotations

import os
from decimal import Decimal
from pathlib import Path

# Project Root Directory
BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"
DB_PATH = BASE_DIR / "bridge_gateway.db"


def load_env_file(path: Path = ENV_PATH) -> None:
    """Manually parse .env file to ensure reliable loading without third-party dependencies."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        os.environ.setdefault(key, val)


load_env_file()

# Standard ERC20 / TRC20 Transfer Event Signature
TRANSFER_TOPIC = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"

# Minimal ERC20 ABI for querying balance and executing safe sweeps
ERC20_ABI = [
    {
        "constant": True,
        "inputs": [{"name": "_owner", "type": "address"}],
        "name": "balanceOf",
        "outputs": [{"name": "balance", "type": "uint256"}],
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [],
        "name": "decimals",
        "outputs": [{"name": "", "type": "uint8"}],
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [],
        "name": "symbol",
        "outputs": [{"name": "", "type": "string"}],
        "type": "function",
    },
    {
        "constant": False,
        "inputs": [
            {"name": "_to", "type": "address"},
            {"name": "_value", "type": "uint256"},
        ],
        "name": "transfer",
        "outputs": [{"name": "success", "type": "bool"}],
        "type": "function",
    },
]

# Supported Networks & Official USDT Contracts
SUPPORTED_NETWORKS = {
    "BSC": {
        "chain_id": 56,
        "name": "BNB Smart Chain (BEP20)",
        "usdt_contract": "0x55d398326f99059fF775485246999027B3197955",
        "decimals": 18,
        "symbol": "USDT",
        "native_currency": "BNB",
        "min_confirmations": int(os.getenv("BSC_MIN_CONFIRMATIONS", "15")),
        "rpc_urls": [
            os.getenv("BSC_RPC_URL", "https://bsc-dataseed.binance.org"),
            "https://bsc-dataseed1.binance.org",
            "https://bsc.nodereal.io",
            "https://1rpc.io/bnb",
        ],
        "explorer_api": "https://api.etherscan.io/v2/api",
    },
    "ETH": {
        "chain_id": 1,
        "name": "Ethereum (ERC20)",
        "usdt_contract": "0xdAC17F958D2ee523a2206206994597C13D831ec7",
        "decimals": 6,
        "symbol": "USDT",
        "native_currency": "ETH",
        "min_confirmations": int(os.getenv("ETH_MIN_CONFIRMATIONS", "12")),
        "rpc_urls": [
            os.getenv("ETH_RPC_URL", "https://ethereum-rpc.publicnode.com"),
            "https://eth.drpc.org",
            "https://rpc.mevblocker.io",
        ],
        "explorer_api": "https://api.etherscan.io/v2/api",
    },
    "TRON": {
        "chain_id": None,
        "name": "Tron (TRC20)",
        "usdt_contract": "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t",
        "decimals": 6,
        "symbol": "USDT",
        "native_currency": "TRX",
        "min_confirmations": int(os.getenv("TRON_MIN_CONFIRMATIONS", "19")),
        "rpc_urls": [
            os.getenv("TRON_RPC_URL", "https://api.trongrid.io"),
        ],
        "explorer_api": "https://api.trongrid.io",
    },
}

# Binance Credentials (For Auto-Discovery and Arrival Tracking)
BINANCE_API_KEY = os.getenv("BINANCE_API_KEY", "").strip()
BINANCE_API_SECRET = os.getenv("BINANCE_API_SECRET", "").strip()

# Intermediate Wallet (Trust Wallet) Settings
INTERMEDIATE_EVM_ADDRESS = os.getenv("INTERMEDIATE_EVM_ADDRESS", "").strip()
INTERMEDIATE_EVM_PRIVATE_KEY = os.getenv("INTERMEDIATE_EVM_PRIVATE_KEY", "").strip()

INTERMEDIATE_TRON_ADDRESS = os.getenv("INTERMEDIATE_TRON_ADDRESS", "").strip()
INTERMEDIATE_TRON_PRIVATE_KEY = os.getenv("INTERMEDIATE_TRON_PRIVATE_KEY", "").strip()

# Binance Destination Addresses (Final Safe Vault)
BINANCE_BSC_ADDRESS = os.getenv("BINANCE_BSC_ADDRESS", "").strip()
BINANCE_ETH_ADDRESS = os.getenv("BINANCE_ETH_ADDRESS", "").strip()
BINANCE_TRON_ADDRESS = os.getenv("BINANCE_TRON_ADDRESS", "").strip()

# General Security Settings
MIN_SWEEP_AMOUNT = Decimal(os.getenv("MIN_SWEEP_AMOUNT", "1.0"))
POLL_INTERVAL_SECONDS = int(os.getenv("POLL_INTERVAL_SECONDS", "15"))
AMOUNT_TOLERANCE = Decimal("0.000001")
ETHERSCAN_API_KEY = os.getenv("ETHERSCAN_API_KEY", "").strip()
TRON_API_KEY = os.getenv("TRON_API_KEY", "").strip()
