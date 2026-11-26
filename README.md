<p align="center">
  <img src="assets/banner.png" alt="Phantom-Devs Cyber Marble Banner" width="100%" style="border-radius: 14px; max-width: 850px;" />
</p>

<h1 align="center">🛡️ Phantom-Shield: Anti-Flash USDT & Binance Freeze Protection Gateway</h1>

<p align="center">
  <b>The First Non-Custodial Multi-Chain Payment Gateway built to shield Binance Master Accounts from Flash USDT, Fake Smart Contracts, and Sudden Account Suspension.</b>
</p>

<p align="center">
  <a href="https://python.org"><img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10+" /></a>
  <a href="#supported-networks"><img src="https://img.shields.io/badge/Chains-BSC%20%7C%20ETH%20%7C%20TRON-8A2BE2?style=for-the-badge&logo=ethereum&logoColor=white" alt="Networks" /></a>
  <a href="#anti-flash-security-shield"><img src="https://img.shields.io/badge/Security-Anti--Flash%20Immunity-00C853?style=for-the-badge&logo=shield&logoColor=white" alt="Security Verified" /></a>
  <a href="#binance-integration"><img src="https://img.shields.io/badge/Binance-Account%20Freeze%20Protection-F3BA2F?style=for-the-badge&logo=binance&logoColor=black" alt="Binance Protection" /></a>
  <a href="https://t.me/PhantomDevSys" target="_blank"><img src="https://img.shields.io/badge/Community-Phantom--Devs-00E5FF?style=for-the-badge&logo=telegram&logoColor=black" alt="Phantom Devs" /></a>
</p>

---

<p align="center">
  <img src="assets/emblem.png" alt="Cyberpunk Marble Phantom Emblem" width="170px" style="border-radius: 50%;" />
  <br>
  <i>Architected by <b>Phantom-Devs</b> — Autonomous Crypto Security Infrastructure</i>
</p>

---

## 🚨 The Critical Problem: The Binance Account Freeze Nightmare

Centralized exchanges like **Binance** deploy hyper-sensitive AML (Anti-Money Laundering) algorithms. For crypto merchants, P2P traders, and web3 bot operators, receiving customer payments directly into a Binance deposit address carries an existential risk:

1. **Scammers send "Flash USDT":** Unbacked tokens created under clone contracts that mimic USDT in private wallets but possess zero authentic market value.
2. **Tainted or Blacklisted Funds:** If a payer deposits tainted coins or fraudulent smart-contract approvals directly to your Binance address, Binance's compliance engine **instantly freezes your entire account**, locking all your trading capital for months.
3. **Mempool Dropping & Re-org Exploits:** 0-confirmation or low-confirmation deposits that revert after products or services have already been delivered.

---

## 🛡️ The Solution: The Intermediate Buffer Shield

**Phantom-Shield** decouples your Binance master account from untrusted public payers through an automated, non-custodial buffer bridge:

```
[ Untrusted Customer / Payer ]
             │
             ▼ (Sends USDT via BSC / TRON / ETH)
[ Intermediate Buffer Wallet ] (Non-Custodial Trust Wallet)
             │
             ▼
[ Core Security & On-Chain Audit Shield ]
  ├── 1. Dynamic Contract Whitelist: Syncs live with Binance official USDT contract registry
  ├── 2. Anti-Flash Bytecode Verifier: Detects & quarantines counterfeit / clone tokens
  ├── 3. Block Finality Counter: Enforces 15+ confirmations to kill re-org attacks
  ├── 4. Real-Time Fee Engine: Computes exact gas in Gwei/USD before execution
             │
      ┌──────┴──────────────────────────┐
      ▼ (If Fake / Flash / Tainted)     ▼ (If 100% Verified Authentic)
[ QUARANTINED / BLOCKED ]           [ AUTO-SWEEP DISPATCH ]
(Binance is NEVER exposed)           │
                                     ▼
                            [ Binance Master Vault ]
                                     │
                            [ Binance SAPI Tracker ]
                            (Verifies 100% credited to balance)
```

---

## ⚔️ Competitive Analysis: Why Phantom-Shield Outperforms

| Feature / Metric | Phantom-Shield Gateway | Centralized Gateways (NOWPayments, CoinPayments) | BTCPay Server | Generic Open-Source Scripts |
| :--- | :---: | :---: | :---: | :---: |
| **Transaction Fees** | **0% (Completely Free)** | 0.5% – 1.0% + Network Fees | 0% | 0% |
| **Binance Freeze Protection** | **YES (Isolated Buffer)** | NO (Custodian holds funds) | NO (Direct deposit) | **NO (Account gets banned)** |
| **Anti-Flash USDT Filter** | **YES (Deep On-Chain Audit)** | Partial | NO | **NO (Accepts fake tokens)** |
| **Custody Model** | **100% Non-Custodial** | Full Third-Party Custody | Non-Custodial | Non-Custodial |
| **KYC Requirements** | **NONE (Zero KYC)** | Strict Corporate KYC | None | None |
| **Setup Complexity** | **1-Click (Docker)** | Tedious Registration | Heavy Server Setup | Fragile Code |
| **Multi-Chain Coverage** | **BSC, TRON, ETH** | Varies | Mostly Bitcoin | Single Chain |

---

## ✨ Key Features

- **🛡️ 100% Anti-Flash USDT Immunity:** Deep event log and bytecode verification against Binance's authentic contract addresses:
  - **BSC (BEP20):** `0x55d398326f99059ff775485246999027b3197955`
  - **Ethereum (ERC20):** `0xdac17f958d2ee523a2206206994597c13d831ec7`
  - **Tron (TRC20):** `TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t`
- **🌐 Binance Dynamic Auto-Discovery (`discovery.py`):** Automatically fetches official deposit addresses, minimum confirmations, and network statuses via Binance SAPI without manual copy-pasting.
- **⛽ Live Pre-Sweep Gas Fee & Net-Received Calculator (`calculator.py`):** Calculates real-time gas costs in Gwei and USD, confirming that 100% of the token value will be delivered to Binance.
- **📡 Final Settlement Tracker (`binance_tracker.py`):** Monitors Binance capital deposit records until the transaction is credited with full confirmation timestamps.
- **🗄️ SQLite Audit & Anti-Replay Store (`database.py`):** Prevents race conditions and double-sweeping through persistent on-chain transaction hashing.

---

## 📂 Project Architecture

```text
phantom-shield/
├── .env                     # Secret keys & API credentials (Never committed)
├── .env.example             # Clean environment template
├── requirements.txt         # Production dependencies
├── Dockerfile               # Containerized Docker build
├── docker-compose.yml       # 1-Click daemon deployment
├── README.md                # Documentation & architecture guide
├── bridge_gateway.db        # SQLite audit store
├── main.py                  # Main CLI and background gateway daemon
│
├── assets/                  # Branding and graphic assets
│   ├── banner.png           # Phantom-Devs Cyber Marble Banner
│   └── emblem.png           # Cyberpunk Marble Phantom Emblem (<1MB)
│
└── core/                    # Modular domain engine
    ├── __init__.py          # Core package exports
    ├── config.py            # Configuration loader and network constants
    ├── discovery.py         # Binance dynamic contract & vault auto-discovery
    ├── verifier.py          # On-chain anti-flash verification engine
    ├── calculator.py        # Live pre-sweep gas fee & net-delivery calculator
    ├── sweeper.py           # Safe wallet auto-forwarding engine
    ├── binance_tracker.py   # Binance arrival and settlement confirmation
    └── database.py          # SQLite audit store
```

---

## 🚀 Quickstart Guide

### Option A: 1-Click Docker Deployment (Recommended)

```bash
# 1. Clone repository
git clone https://github.com/your-username/phantom-anti-flash-gateway.git
cd phantom-anti-flash-gateway

# 2. Configure environment
cp .env.example .env
# Edit .env with your intermediate wallet keys & Binance API credentials

# 3. Launch with Docker Compose
docker compose up -d
```

### Option B: Local Python Execution

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Configure .env with your credentials
# (See .env.example for schema)

# 3. Run status audit
python main.py status

# 4. Start continuous daemon
python main.py run
```

---

## 💻 CLI Commands Reference

| Command | Description |
| :--- | :--- |
| `python main.py status` | Displays wallet balances, native gas reserves, and destination vaults |
| `python main.py discover` | Dynamically pulls official contracts & vaults from Binance SAPI |
| `python main.py fee BSC 50.0` | Computes live gas price (Gwei), USD fee cost, and net delivery |
| `python main.py verify BSC <TX>` | Runs deep on-chain Anti-Flash verification on a transaction |
| `python main.py track <SWEEP_TX>` | Tracks deposit arrival in Binance until 100% credited |
| `python main.py run` | Starts the automated background bridge & sweeper daemon |

---

## 🤝 Community & Developer Support

**Phantom-Devs** is an elite developer and algorithmic community dedicated to helping developers, traders, and founders build bulletproof, autonomous Web3 and fintech infrastructure.

Connect with us directly for software updates, technical architecture discussions, and developer support:

<p align="center">
  <a href="https://t.me/PhantomDevSys" target="_blank">
    <img src="https://img.shields.io/badge/Telegram-Phantom--Devs%20Channel-2CA5E0?style=for-the-badge&logo=telegram&logoColor=white" alt="Phantom-Devs Official Channel" />
  </a>
  &nbsp;&nbsp;&nbsp;&nbsp;
  <a href="https://t.me/LUX_DOT" target="_blank">
    <img src="https://img.shields.io/badge/Developer%20Contact-@LUX__DOT-0088cc?style=for-the-badge&logo=telegram&logoColor=white" alt="Admin / Developer Contact" />
  </a>
</p>

- 📢 **Official Channel:** [@PhantomDevSys](https://t.me/PhantomDevSys)
- 💬 **Lead Developer / Admin:** [@LUX_DOT](https://t.me/LUX_DOT)

---

## 🔒 Security & Best Practices

- **Zero Simulation Mandate:** All transactions, receipts, and confirmations are validated directly against live blockchain RPC nodes and authentic Binance SAPI endpoints.
- **Least-Privilege API Configuration:** On Binance API Management, only **"Enable Reading"** is required. Keep **"Enable Withdrawals"** disabled for maximum security.
- **Gas Reserves:** Maintain a tiny native gas reserve (~$1-$2 worth of BNB/TRX) in your intermediate wallet to cover blockchain forwardings.

---

## 📜 Compliance & GitHub Policy Adherence

This software is designed exclusively as a defensive security tool and automated non-custodial routing utility:

- **100% Legal & Defensive:** Specifically constructed to detect and prevent counterfeit token fraud, phishing attempts, and unauthorized payment anomalies.
- **Binance API Compliance:** Operates strictly within public and authenticated Binance SAPI endpoints using read-only API access.
- **Non-Custodial Design:** This utility never aggregates, holds, or pools third-party funds. Keys remain exclusively under the local owner's hardware control.
- **GitHub Community Guidelines:** Adheres fully to platform integrity mandates. It contains no exploits, bypass mechanisms, or malware.

---

## 🔍 Search Discovery Keywords

`binance payment gateway` • `auto crypto payment gateway` • `usdt payment gateway python` • `binance auto deposit api` • `anti flash usdt` • `bep20 payment gateway` • `trc20 payment gateway` • `web3 payment gateway python` • `crypto merchant checkout` • `non-custodial crypto payments`

---

<p align="center">
  <sub>Built with ❤️ by <b>Phantom-Devs</b>. Copyright © 2026. All rights reserved.</sub>
</p>
