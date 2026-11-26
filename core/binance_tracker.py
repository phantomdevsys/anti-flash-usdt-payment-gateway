"""
Binance Deposit Arrival & Final Settlement Tracker.
Polls Binance official capital deposit history to confirm when swept funds
are 100% credited into your main Binance account, verifying the exact amount received.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import time
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional
from urllib.parse import urlencode

import requests

from core.config import BINANCE_API_KEY, BINANCE_API_SECRET

log = logging.getLogger("tracker")

BINANCE_BASE_URL = "https://api.binance.com"


@dataclass(frozen=True, slots=True)
class DepositArrivalConfirmation:
    arrived: bool
    status: str
    amount_received: Decimal
    coin: str
    network: str
    tx_id: str
    confirm_times: str
    credited_timestamp_ms: int
    detail: str


class BinanceArrivalTracker:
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

    def _signed_get(self, path: str, params: dict[str, str]) -> list[dict]:
        p = dict(params)
        p["timestamp"] = str(int(time.time() * 1000))
        p["recvWindow"] = "10000"
        query = urlencode(p)
        sig = hmac.new(self.api_secret, query.encode(), hashlib.sha256).hexdigest()
        url = f"{BINANCE_BASE_URL}{path}?{query}&signature={sig}"

        res = self.session.get(url, timeout=12)
        res.raise_for_status()
        return res.json()

    def check_deposit_arrival(
        self,
        sweep_tx_hash: str,
        coin: str = "USDT",
    ) -> DepositArrivalConfirmation:
        if not self.api_key or not self.api_secret:
            return DepositArrivalConfirmation(
                arrived=False,
                status="NOT_CONFIGURED",
                amount_received=Decimal(0),
                coin=coin,
                network="",
                tx_id=sweep_tx_hash,
                confirm_times="",
                credited_timestamp_ms=0,
                detail="Binance API key/secret not configured",
            )

        try:
            since_ms = int((time.time() - 48 * 3600) * 1000)
            rows = self._signed_get(
                "/sapi/v1/capital/deposit/hisrec",
                {"coin": coin.upper(), "startTime": str(since_ms), "limit": "100"},
            )

            target_tx = sweep_tx_hash.lower().strip()
            matched_row = None
            for row in rows:
                if row.get("txId", "").lower().strip() == target_tx:
                    matched_row = row
                    break

            if not matched_row:
                return DepositArrivalConfirmation(
                    arrived=False,
                    status="NOT_YET_DETECTED",
                    amount_received=Decimal(0),
                    coin=coin,
                    network="",
                    tx_id=sweep_tx_hash,
                    confirm_times="0/15",
                    credited_timestamp_ms=0,
                    detail="Binance has not yet indexed this transaction in deposit queue",
                )

            status_code = int(matched_row.get("status", 0))
            amount_received = Decimal(str(matched_row.get("amount", "0")))
            net = matched_row.get("network", "")
            confirm_times = matched_row.get("confirmTimes", "")
            insert_time = int(matched_row.get("insertTime", 0))

            if status_code == 1:
                return DepositArrivalConfirmation(
                    arrived=True,
                    status="CREDITED",
                    amount_received=amount_received,
                    coin=coin,
                    network=net,
                    tx_id=sweep_tx_hash,
                    confirm_times=confirm_times,
                    credited_timestamp_ms=insert_time,
                    detail=f"CONFIRMED IN BINANCE: Exactly {amount_received} {coin} credited to main balance! (Confirmations: {confirm_times})",
                )
            elif status_code in (0, 6):
                return DepositArrivalConfirmation(
                    arrived=False,
                    status="PENDING_CONFIRMATION",
                    amount_received=amount_received,
                    coin=coin,
                    network=net,
                    tx_id=sweep_tx_hash,
                    confirm_times=confirm_times,
                    credited_timestamp_ms=insert_time,
                    detail=f"Detected by Binance: In progress ({confirm_times} confirmations)",
                )
            else:
                return DepositArrivalConfirmation(
                    arrived=False,
                    status="FAILED",
                    amount_received=Decimal(0),
                    coin=coin,
                    network=net,
                    tx_id=sweep_tx_hash,
                    confirm_times=confirm_times,
                    credited_timestamp_ms=insert_time,
                    detail=f"Binance reported non-successful status code {status_code}",
                )

        except Exception as e:
            log.error("Failed to query Binance deposit arrival for %s: %s", sweep_tx_hash, e)
            return DepositArrivalConfirmation(
                arrived=False,
                status="ERROR",
                amount_received=Decimal(0),
                coin=coin,
                network="",
                tx_id=sweep_tx_hash,
                confirm_times="",
                credited_timestamp_ms=0,
                detail=f"Tracker query exception: {e}",
            )
