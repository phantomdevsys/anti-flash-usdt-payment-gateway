"""
Anti-Flash Intermediate Wallet Bridge & Auto-Forwarding Gateway.
Main Entrypoint and Orchestrator.
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from decimal import Decimal

from core import (
    AutoDiscoveryEngine,
    BinanceArrivalTracker,
    Database,
    OnChainVerifier,
    PreSweepCalculator,
    SUPPORTED_NETWORKS,
    WalletSweeper,
)
from core.config import (
    BINANCE_BSC_ADDRESS,
    BINANCE_ETH_ADDRESS,
    BINANCE_TRON_ADDRESS,
    INTERMEDIATE_EVM_ADDRESS,
    INTERMEDIATE_TRON_ADDRESS,
    POLL_INTERVAL_SECONDS,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("gateway")


class BridgeOrchestrator:
    def __init__(self) -> None:
        self.db = Database()
        self.verifier = OnChainVerifier()
        self.sweeper = WalletSweeper(self.verifier)
        self.calculator = PreSweepCalculator(self.verifier)
        self.tracker = BinanceArrivalTracker()
        self.discovery = AutoDiscoveryEngine()

    def run_auto_discovery(self) -> None:
        """Dynamically pulls official contracts and deposit addresses directly from Binance."""
        print("\n=======================================================")
        print("     🌐  BINANCE AUTO-DISCOVERY & DYNAMIC REGISTRY")
        print("=======================================================")
        profiles = self.discovery.run_full_discovery("USDT")
        for net, prof in profiles.items():
            print(f"[{net}] Official Contract: {prof.contract_address}")
            print(f"      Binance Vault:    {prof.binance_address}")
            print(f"      Intermediate:     {prof.intermediate_address}")
            print(f"      Min Confirmations:{prof.min_confirmations} | Deposit Active: {prof.deposit_enabled}")
            print("-------------------------------------------------------")
        print(">>> Dynamic Auto-Discovery Successful! <<<\n")

    def print_fee_estimation(self, network: str, amount: Decimal) -> None:
        """Displays real-time blockchain gas fees, live USD cost, and net delivery to Binance."""
        net = network.upper()
        wallet = INTERMEDIATE_TRON_ADDRESS if net == "TRON" else INTERMEDIATE_EVM_ADDRESS
        est = self.calculator.calculate_sweep(net, amount, wallet)

        print("\n=======================================================")
        print(f"     ⛽ LIVE PRE-SWEEP FEE ESTIMATION ({net})")
        print("=======================================================")
        print(f"Gross Amount to Sweep:     {est.gross_amount} {est.coin}")
        print(f"Estimated Gas Units:       {est.gas_units}")
        print(f"Current Gas Price:         {est.gas_price_gwei:.2f} Gwei")
        print(f"Estimated Network Fee:     {est.native_gas_fee:.6f} {est.native_currency} (~${est.gas_cost_usd:.4f} USD)")
        print(f"Wallet Gas Available:      {est.wallet_gas_balance:.6f} {est.native_currency}")
        print(f"Net Delivered to Binance:  {est.net_delivered_to_binance} {est.coin} (100% full token)")
        print("-------------------------------------------------------")
        if est.can_afford_gas:
            print("STATUS: ✅ Wallet has sufficient gas to dispatch sweep immediately.")
        else:
            print(f"STATUS: ⚠️ Gas Shortage: Need {est.gas_shortage:.6f} {est.native_currency} in intermediate wallet to send.")
        print("=======================================================\n")

    def track_binance_deposit(self, tx_hash: str) -> None:
        """Checks if a sweep has been received and credited by Binance."""
        print(f"\n🔍 Querying Binance deposit queue for TX: {tx_hash} ...")
        conf = self.tracker.check_deposit_arrival(tx_hash)
        print("=======================================================")
        print(f"Binance Arrival Status: {conf.status}")
        print(f"Amount Received:        {conf.amount_received} {conf.coin}")
        print(f"Confirmations:          {conf.confirm_times}")
        print(f"Detail:                 {conf.detail}")
        print("=======================================================\n")

    def verify_and_process_tx(self, network: str, tx_hash: str) -> None:
        """Full pipeline: verify -> calculate fee -> sweep -> track Binance arrival."""
        net = network.upper()
        expected_recipient = (
            INTERMEDIATE_TRON_ADDRESS if net == "TRON" else INTERMEDIATE_EVM_ADDRESS
        )

        log.info("🔍 Step 1: On-Chain Anti-Flash Verification for %s: %s", net, tx_hash)
        res = self.verifier.verify_transaction(net, tx_hash, expected_recipient)

        log.info("Verification: %s | Amount: %s USDT | Status: %s", res.detail, res.amount, res.status)

        self.db.record_deposit(
            tx_hash=tx_hash,
            network=net,
            sender=res.sender,
            recipient=res.recipient,
            amount=res.amount,
            token_contract=res.token_contract,
            block_number=res.block_number,
            confirmations=res.confirmations,
            is_verified=res.passed,
            verification_detail=res.detail,
            sweep_status="PENDING" if res.passed else "BLOCKED",
        )

        if not res.passed:
            log.warning("🚫 BLOCKED: Fake, Flash or Unconfirmed token quarantined. NEVER forwarded to Binance.")
            return

        log.info("⛽ Step 2: Calculating live gas fee and net delivery...")
        fee_est = self.calculator.calculate_sweep(net, res.amount, expected_recipient)
        log.info(
            "Gas Fee: %s %s (~$%s USD) | Net to Binance: %s %s",
            fee_est.native_gas_fee,
            fee_est.native_currency,
            fee_est.gas_cost_usd,
            fee_est.net_delivered_to_binance,
            fee_est.coin,
        )

        if not fee_est.can_afford_gas:
            log.warning(
                "⚠️ Intermediate wallet needs %s %s to pay gas fee. Sweep deferred until gas added.",
                fee_est.gas_shortage,
                fee_est.native_currency,
            )
            return

        log.info("🚀 Step 3: Sweeping verified funds to Binance Vault...")
        sweep_res = self.sweeper.sweep_deposit(net, res.amount)
        if sweep_res.success:
            self.db.mark_swept(tx_hash, sweep_res.sweep_tx_hash or "")
            log.info("✅ Sweep broadcast on-chain: %s", sweep_res.sweep_tx_hash)

            log.info("📡 Step 4: Tracking deposit arrival in Binance...")
            for _ in range(5):
                time.sleep(6)
                arrival = self.tracker.check_deposit_arrival(sweep_res.sweep_tx_hash or "")
                log.info("Binance Tracker: %s | %s", arrival.status, arrival.detail)
                if arrival.arrived:
                    break
        else:
            log.error("Sweep failed: %s", sweep_res.detail)
            self.db.mark_sweep_failed(tx_hash, sweep_res.detail)

    def print_status(self) -> None:
        """Displays status of the bridge, wallets, gas balances and audit logs."""
        print("\n=======================================================")
        print("     🛡️  ANTI-FLASH BRIDGE & SAFE GATEWAY STATUS")
        print("=======================================================")
        print(f"Intermediate EVM Address (Trust Wallet): {INTERMEDIATE_EVM_ADDRESS or 'NOT CONFIGURED'}")
        print(f"Intermediate TRON Address:               {INTERMEDIATE_TRON_ADDRESS or 'NOT CONFIGURED'}")
        print("-------------------------------------------------------")
        print(f"Binance Destination BSC:  {BINANCE_BSC_ADDRESS or 'NOT CONFIGURED'}")
        print(f"Binance Destination ETH:  {BINANCE_ETH_ADDRESS or 'NOT CONFIGURED'}")
        print(f"Binance Destination TRON: {BINANCE_TRON_ADDRESS or 'NOT CONFIGURED'}")
        print("-------------------------------------------------------")

        if INTERMEDIATE_EVM_ADDRESS:
            for net in ("BSC", "ETH"):
                try:
                    w3 = self.verifier.get_w3(net)
                    gas = self.sweeper.check_evm_gas(w3, INTERMEDIATE_EVM_ADDRESS)
                    curr = SUPPORTED_NETWORKS[net]["native_currency"]
                    print(f"Intermediate Gas on {net}: {gas:.6f} {curr}")
                except Exception as e:
                    print(f"Could not connect to {net} RPC: {e}")

        print("-------------------------------------------------------")
        pending = self.db.get_pending_sweeps()
        print(f"Pending Verified Deposits Awaiting Sweep: {len(pending)}")
        print("=======================================================\n")

    def run_worker(self) -> None:
        """Main automated background bridge service loop."""
        log.info("Starting Anti-Flash Bridge Gateway Service (polling: %ss)...", POLL_INTERVAL_SECONDS)
        self.print_status()

        while True:
            try:
                pending = self.db.get_pending_sweeps()
                for item in pending:
                    fee_est = self.calculator.calculate_sweep(
                        item.network, item.amount, item.recipient
                    )
                    if fee_est.can_afford_gas:
                        log.info("Sweeping pending deposit %s (%s USDT)...", item.tx_hash, item.amount)
                        sweep_res = self.sweeper.sweep_deposit(item.network, item.amount)
                        if sweep_res.success:
                            self.db.mark_swept(item.tx_hash, sweep_res.sweep_tx_hash or "")
                            log.info("✅ Swept successfully: %s", sweep_res.sweep_tx_hash)
            except Exception as e:
                log.error("Worker loop exception: %s", e)

            time.sleep(POLL_INTERVAL_SECONDS)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Anti-Flash Intermediate Wallet Bridge & Auto-Forwarding Gateway"
    )
    subparsers = parser.add_subparsers(dest="command")

    subparsers.add_parser("run", help="Start continuous bridge gateway service")
    subparsers.add_parser("status", help="Print bridge wallet status and balances")
    subparsers.add_parser("discover", help="Run auto-discovery of official Binance contracts & vaults")

    verify_parser = subparsers.add_parser("verify", help="Verify and process a transaction")
    verify_parser.add_argument("network", choices=["BSC", "ETH", "TRON", "bsc", "eth", "tron"], help="Network")
    verify_parser.add_argument("tx_hash", help="Transaction hash")

    fee_parser = subparsers.add_parser("fee", help="Estimate blockchain gas fee and net delivery")
    fee_parser.add_argument("network", choices=["BSC", "ETH", "TRON", "bsc", "eth", "tron"], help="Network")
    fee_parser.add_argument("amount", type=Decimal, help="USDT amount to sweep")

    track_parser = subparsers.add_parser("track", help="Track deposit arrival in Binance")
    track_parser.add_argument("tx_hash", help="Sweep transaction hash")

    args = parser.parse_args()
    orchestrator = BridgeOrchestrator()

    if args.command == "run" or args.command is None:
        orchestrator.run_worker()
    elif args.command == "status":
        orchestrator.print_status()
    elif args.command == "discover":
        orchestrator.run_auto_discovery()
    elif args.command == "fee":
        orchestrator.print_fee_estimation(args.network.upper(), args.amount)
    elif args.command == "track":
        orchestrator.track_binance_deposit(args.tx_hash)
    elif args.command == "verify":
        orchestrator.verify_and_process_tx(args.network.upper(), args.tx_hash)

    return 0


if __name__ == "__main__":
    sys.exit(main())
