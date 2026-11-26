"""
Anti-Flash Intermediate Wallet Bridge & Auto-Forwarding Gateway Core Package.
"""

from core.binance_tracker import BinanceArrivalTracker, DepositArrivalConfirmation
from core.calculator import FeeEstimation, PreSweepCalculator
from core.config import (
    AMOUNT_TOLERANCE,
    BASE_DIR,
    BINANCE_API_KEY,
    BINANCE_API_SECRET,
    BINANCE_BSC_ADDRESS,
    BINANCE_ETH_ADDRESS,
    BINANCE_TRON_ADDRESS,
    DB_PATH,
    ENV_PATH,
    ERC20_ABI,
    INTERMEDIATE_EVM_ADDRESS,
    INTERMEDIATE_EVM_PRIVATE_KEY,
    INTERMEDIATE_TRON_ADDRESS,
    INTERMEDIATE_TRON_PRIVATE_KEY,
    MIN_SWEEP_AMOUNT,
    POLL_INTERVAL_SECONDS,
    SUPPORTED_NETWORKS,
    TRANSFER_TOPIC,
)
from core.database import Database, DepositRecord
from core.discovery import AutoDiscoveryEngine, NetworkProfile
from core.sweeper import SweepResult, WalletSweeper
from core.verifier import OnChainVerifier, VerificationResult

__all__ = [
    "Database",
    "DepositRecord",
    "OnChainVerifier",
    "VerificationResult",
    "WalletSweeper",
    "SweepResult",
    "PreSweepCalculator",
    "FeeEstimation",
    "BinanceArrivalTracker",
    "DepositArrivalConfirmation",
    "AutoDiscoveryEngine",
    "NetworkProfile",
    "SUPPORTED_NETWORKS",
]
