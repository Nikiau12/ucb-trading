# UCB Trading

Telegram bot and Mini App for turning live BingX Perpetual Futures market data into
structured trade plans with personalized risk and position sizing.

[Launch the bot](https://t.me/ucbtrading_bot)

[UCB AI · personal assistant, journal and operator guide (RU)](docs/ASSISTANT.md)

[Product walkthrough](docs/PRODUCT_WALKTHROUGH.md) ·
[Evaluation report](docs/EVALUATION_REPORT.md) ·
[Build timeline](docs/BUILD_TIMELINE.md) ·
[Product postmortem](docs/POSTMORTEM.md) ·
[Production smoke test](docs/PRODUCTION_SMOKE_TEST.md)

> UCB Trading is a market-analysis and decision-support product. It does not
> execute trades and does not provide financial advice.

## Product overview

UCB Trading brings market scanning, signal review, position planning, and
subscription access into one Telegram-native workflow.

A user can:

- scan BingX USDT perpetuals for BTC, ETH, SOL, DOT and SUI;
- save several coin groups for both the signal feed and new-signal notifications;
- connect personal read-only BingX keys and size positions from the current futures balance;
- request a plan for a specific USDT pair;
- inspect live candlestick charts inside a Telegram Mini App;
- review entry, stop-loss, TP1, TP2, and confidence;
- calculate position size and required margin from a personal risk profile;
- receive deduplicated automatic alerts;
- opt into individual trades with “I’m in the trade”, and stop their updates with “I’ve exited”;
- distinguish signal-price events from confirmed execution of a linked personal TP1 order;
- use the interface in English, Russian, German, French, or Spanish;
- start with a limited trial and activate monthly access with USDT TRC20.

An eligible trial or paid user receives new-signal alerts even if the connected
BingX futures balance or manual calculation deposit is zero. Those alerts show
signal levels but no estimated position size; group preferences and access
checks still apply. Receiving an alert does not place an order or imply a user fill.

The public production entry point is
[`@ucbtrading_bot`](https://t.me/ucbtrading_bot).

## Core product flows

### Telegram bot

- `/plan BTC_USDT` creates a structured plan for one market.
- `/scan` reviews the configured market universe and ranks actionable setups.
- `/digest` returns a compact market overview.
- `/account` opens the account summary and Mini App; `/settings` remains an alias. `/set` edits calculation preferences.
- Automatic workers scan the same enabled markets and track previously issued
  trades independently of the current list.

New signals use the explicit registry in `miniapp/signal_markets.py`. The
scanner, manual commands and Mini App share it. BTC, ETH and SOL keep their
existing 1D/4H group rules; DOT and SUI use the frozen BingX comparison's L1
rule (relative strength versus BTC and two 4H closes beyond the daily level).
The L1 rule had a positive result on a small historical sample with verified
funding; future profitability is not established. Adding a pair requires an
explicit profile in the registry and a test of its path through the scanner
and `/plan`. Historical trade state and links are not rewritten.

The BTC short profile `btc-4h-breakdown-stop-v1` is off by default.
`BINGX_BTC_SIGNAL_MODE=breakdown-only` replaces both old BTC directions for new
signals from the worker, `/plan`, `/scan` and `/digest`. Without a valid short,
it publishes nothing for BTC. Old drafts cannot be sent in this mode; saved
signals keep their original lifecycle. ETH, SOL, DOT and SUI are unaffected.
The separate test option `BINGX_BTC_SHORT_PROFILE=btc-4h-breakdown-stop-v1`
only replaces the short side when the new mode is unset. An invalid non-empty
mode blocks new BTC plans rather than falling back silently.

`BINGX_BTC_SIGNAL_MODE=breakdown-with-personal-long` keeps those same shorts
and adds the existing BTC 4H/1D group long rule **only** to personal scanner
alerts when `UCB_DIRECTION_PILOT=1`. Only users who saved BTC under Longs can
receive the new alerts. The legacy feed and manual commands still use the
breakdown-short profile. The long is a setup idea, not a validated return
forecast or an order. Revert to `breakdown-only` to stop new personal BTC
long alerts without changing tracking for signals already sent.

The breakdown rule uses only closed bars: a 4H close below the
previous 20-bar low by 0.10 prior ATR, with 1D EMA20 below EMA50. The signal
waits for a fresh price touch one tick below the confirming low, expires at
the next 4H boundary and retains the standard expiry, duplicate and
liquidity checks. Stop distance is 2 ATR, targets are 1.25R and 2.25R, half
is modeled at TP1 and max hold is 96 hours. Only a signal is created, not an
exchange order. This pending-entry variant is **not** the historical
next-open replay and does not inherit its returns. Do not infer live
readiness from the opt-in integration or the 4H-only delivery model.

Set `UCB_DIRECTION_PILOT=1` on the worker and Mini App to expose the optional
BTC/ETH/SOL scanner preferences. The worker evaluates the requested directions
independently from a shared market snapshot. A personal delivery is scoped to
one recipient: their previous setups, send attempts and limits do not govern
anyone else's delivery. An unset selection retains the legacy market feed and
groups; two empty lists pause only that user's new automatic setups. Existing
strategies, manual commands and ongoing trade tracking are unchanged. To pause
the feature without interrupting the lifecycle of sent ideas, turn off the
flag on both services without rolling back the additive migration.

Migration 019 keeps one shared decision for scanner and manual lookups and
one independent personal decision. Count unique market ideas by strategy
version and decision key across both scopes. Count deliveries using the
recipient records. A paid user who received the personal alert sees that
card once in the regular feed.

The polling worker pauses private Telegram delivery on a forbidden response
or a block event. It restores pauses on restart and clears them on unblock
or a new private message such as `/start`. The Mini App shows a recovery link
while delivery is paused. Scanning, eligibility and trial balances are
independent of Telegram reachability. Check `recipients_paused` and
`deliveries_sent` in each scope's scanner journal for delivery diagnostics.

### Telegram Mini App

The Mini App provides:

- an overview of the user's risk profile and access status;
- live BingX candlestick charts across `15m`, `1h`, `4h`, and `1d`;
- recent and historical signal cards;
- detailed entry, stop, take-profit, and confidence views;
- an explicit cancelled-before-entry state when TP1 trades before Entry;
- personalized position size, margin, and stop-risk calculations;
- language, risk, leverage, and margin settings;
- trial and subscription states.

### Subscription flow

1. A user receives a limited number of trial signals.
2. The bot presents USDT TRC20 payment instructions after the trial.
3. The user submits a transaction hash.
4. The backend checks the confirmed transfer through TronGrid.
5. The bot validates token, recipient, amount, and duplicate use.
6. Successful verification activates access for the configured period.

## Architecture

```mermaid
flowchart TD
    U["Telegram user"] --> B["aiogram bot"]
    U --> W["Telegram Mini App"]
    B --> A["Access and user settings"]
    W --> F["FastAPI Mini App API"]
    A <--> D[("PostgreSQL")]
    F <--> D
    B --> S["Market scanners"]
    S --> M["BingX market data"]
    M --> E["Multi-timeframe analysis engine"]
    E --> C["Regime, structure, momentum, confidence"]
    C --> P["Trade plan and position sizing"]
    P --> B
    P --> D
    D --> W
    B --> T["TronGrid payment verification"]
```

The analysis path is deterministic: market data is transformed into market
context, confidence, levels, and risk calculations using explicit rules. This
makes the output inspectable and keeps the system independent of an LLM at
runtime.

## Technical highlights

- Telegram Web App `initData` validation with HMAC signature checking and
  session-age validation.
- PostgreSQL-backed profiles, subscriptions, signal history, and per-user
  signal access.
- Multi-timeframe fusion across `15m`, `1h`, `4h`, `1d`, and `1w`.
- Market-regime, price-structure and momentum analysis; scalp and standalone SMC signals are retired.
- Persistent alert deduplication across deployments.
- Per-user position sizing based on deposit, risk percentage, leverage, and
  margin mode.
- Mini App demo data only when the page is opened without Telegram `initData`. A valid Telegram session with no database returns HTTP 503.
- Responsive, multilingual Mini App built with browser-native JavaScript.

## Technology

- **Backend:** Python 3.12, FastAPI, aiogram, Pydantic
- **Data and analysis:** BingX APIs, ccxt, pandas, NumPy
- **Persistence:** PostgreSQL via psycopg
- **Mini App:** HTML, CSS, JavaScript, Telegram Web App SDK
- **Charts:** TradingView Lightweight Charts
- **Payments:** USDT TRC20 verification through TronGrid

## Repository structure

```text
.
├── bot.py                   # Production entry point
├── bot_mexc.py              # Telegram bot implementation (legacy filename)
├── core/
│   ├── smart_engine/        # Regime, structure, momentum, and MTF fusion
│   ├── access_manager.py    # Trial, subscription, and access state
│   ├── tron_payment.py      # Confirmed USDT TRC20 payment verification
│   └── *_scanner.py         # Market-specific scanners and policies
├── bingx/
│   └── exchange_client_bingx.py
├── miniapp/
│   ├── app.py               # FastAPI API and Telegram authentication
│   └── static/              # Mini App UI
└── trading/
    ├── analytics/           # Indicators, levels, and structure
    ├── scanner.py
    ├── trade_plan.py
    ├── state.py
    └── i18n.py
```

## Personal BingX accounts and trade tracking

The implementation, deployment configuration, failure behavior and acceptance
checks are documented in [Personal signals](docs/PERSONAL_SIGNALS.md).
The existing sizing formula is unchanged. API calls in the personal integration
are read-only; users place and manage their orders on BingX themselves.

After entry the worker checks completed BingX one-minute candles before
applying the current quote. The database records the next unchecked minute
in `signal_lifecycle.exit_path_checked_until`. Existing open signals start
from the confirmed entry or first target. Closed signals stay unchanged.
Each pass can recover 1,000 minutes per position. A missing minute delays
later transitions and TP1 instructions until the history catches up.
Check `runtime_health` for `signal_lifecycle` and its `checked_exit_minutes`,
`pending_exit_paths`, `update_errors` and `ticker_unavailable` fields.

Recovered wick times identify the minute of contact. During the entry
minute, only the close and live quotes can confirm prices after a mid-minute
fill. The same precaution applies when moving the stop to entry after TP1.
For a full candle touching an existing stop and a target, the existing stop
takes priority. These checks track public prices and cannot verify fills.

## Local setup

### 1. Install

```bash
git clone https://github.com/Nikiau12/ucb-trading.git
cd ucb-trading
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -r miniapp/requirements.txt
```

### 2. Configure

```bash
cp .env.example .env
```

At minimum, configure:

- `TELEGRAM_BOT_TOKEN` for the bot;
- `MINI_APP_URL` with the public HTTPS URL of the Mini App;
- `DATABASE_URL` for persistent production state.

Payment verification additionally requires a receiving wallet and should use a
TronGrid API key in production.

### 3. Run the Telegram bot

```bash
python bot.py
```

### 4. Run the Mini App API

```bash
uvicorn miniapp.app:app --reload --port 8000
```

Open `http://localhost:8000` to inspect the UI with demo data when
`TELEGRAM_BOT_TOKEN` and `DATABASE_URL` are unset.

Telegram requires a public HTTPS URL for a production Mini App. Configure that
URL through BotFather and set the same value as `MINI_APP_URL`.

## Configuration

The most important environment variables are:

| Variable | Purpose |
|---|---|
| `TELEGRAM_BOT_TOKEN` | Telegram Bot API authentication |
| `TELEGRAM_CHAT_ID` | Default notification/admin chat |
| `ADMIN_CHAT_IDS` | Comma-separated Telegram user ids. The name is unchanged; in a private chat the user id equals the chat id |
| `ADMIN_ACCESS_EXCLUDED_IDS` | Optional exact admin ids that temporarily do not bypass access checks while still receiving notifications |
| `METRICS_TOKEN` | Secret required by `GET /metrics` (`Authorization: Bearer` or `X-Metrics-Token`) |
| `MINI_APP_URL` | Public HTTPS URL of the Telegram Mini App |
| `DATABASE_URL` | PostgreSQL connection string |
| `FREE_TRIAL_SIGNALS` | Signals available before the paywall |
| `FREE_TRIAL_COOLDOWN_MINUTES` | Delay between trial signals |
| `SUBSCRIPTION_PRICE_USDT` | Subscription price |
| `REFERRAL_SUBSCRIPTION_PRICE_USDT` | Price for a verified direct BingX team referral |
| `BINGX_REFERRAL_CODE` | Referral code used in the public registration link |
| `BINGX_REFERRAL_URL` | Official registration link shown to prospective referrals |
| `BINGX_AGENT_API_KEY` / `BINGX_AGENT_API_SECRET` | Separate read-only Agent API credentials used only to verify direct referrals |
| `SUBSCRIPTION_DAYS` | Paid-access duration |
| `USDT_PAYMENT_ADDRESS` | Receiving TRON wallet |
| `TRONGRID_API_KEY` | TronGrid API access for payment verification |
| `BINGX_API_KEY` / `BINGX_API_SECRET` | Optional private BingX trading access; not used for public scanning |
| `BINGX_MIN_REQUEST_INTERVAL` | Minimum process-wide delay between public BingX REST requests |
| `BINGX_MAX_ATTEMPTS` | Retry count for BingX throttling and transient failures |
| `BINGX_SNAPSHOT_MAX_STALE_SECONDS` | Maximum BingX cache age accepted for diagnostics; stale data is never signalled |
| `BINGX_CONTRACT_CACHE_TTL_SECONDS` | Cache lifetime for BingX symbol and quantity rules |

### BingX referral price

Users submit a public numeric BingX UID in the Mini App or with
`/referral BINGX_UID`. The bot checks the read-only BingX Agent relationship
endpoint and immediately enables the referral price only for a direct referral
visible to the configured team Agent account. If BingX is unavailable, the
claim remains pending and the configured admins receive manual fallback
instructions. `/approve_referral TELEGRAM_USER_ID` and
`/reject_referral TELEGRAM_USER_ID` remain available for that fallback;
`/referrals` lists pending claims. Verification never requires a user's API
keys and never calls trading, withdrawal, or transfer endpoints.

A verified referral applies only to the current paid subscription cycle. Once
that subscription expires, the previous verification becomes `expired`, the
next invoice uses the standard price, and the user must submit the BingX UID
again. Only a fresh direct-referral response from BingX re-enables the referral
price; an API outage leaves the claim pending without granting the discount.

See [`.env.example`](.env.example) for the complete documented template.

## Tests

Install the focused development dependencies and run the suite:

```bash
pip install -r requirements-dev.txt
pytest -q
```

The suite covers deterministic analytics and trade-plan invariants, BingX
throttling/cache recovery, Mini App API validation, Telegram
Web App signature verification, and USDT TRC20 payment verification. GitHub
Actions also compiles all Python sources and runs the tests on every push and
pull request.

## Evaluation

A historical reproducible evaluation was run against 20 predefined USDT
perpetual pairs using MEXC data on July 25, 2026. It must be rerun against
BingX before the migrated strategy can be approved:

| Metric | Result |
|---|---:|
| Symbols completed | 20/20 |
| Generated plans passing all invariants | 10/10 (100%) |
| Safe skips | 10 |
| Symbol-normalization cases | 65/65 (100%) |
| Risk-profile combinations | 36/36 (100%) |
| Full analysis latency | 3.18 s median / 3.30 s p90 |
| Local plan computation | 2.55 ms median |

The checks cover price ordering, target allocation, configured risk exposure,
position size, required margin, normalization, and fresh-data availability.
They measure product correctness rather than trading profitability.

Run the evaluation again with:

```bash
python evaluation/run_evaluation.py
```

See the full [evaluation report](docs/EVALUATION_REPORT.md) and
[machine-readable results](docs/evaluation-results.json).

## Reliability and security boundaries

- Secrets are loaded from environment variables and must never be committed.
- Mini App requests are authenticated with Telegram-signed initialization data.
- Payment hashes cannot be reused across accounts.
- Only confirmed transfers for the configured USDT contract, recipient, and
  minimum amount activate access.
- Signal alerts are filtered and persistently deduplicated.
- External market and payment APIs remain operational dependencies and require
  timeout/error monitoring in production.

## Current limitations

- The repository does not execute trades or connect to an exchange account for
  order placement.
- Analytical confidence is a rule-based product score, not a guarantee of
  market performance.
- Strategy performance requires separate, time-bounded backtesting and should
  not be inferred from generated signals alone.
- Production deployment, monitoring, and database provisioning are
  environment-specific.

## Group coverage and scanner diagnostics

The runtime catalog extends the frozen 89-instrument research catalog with 22
reviewed exact BingX contracts. Review sources and deliberately pending mappings
are recorded in `trading/asset_group_extensions.json`. `group_catalog.py`
validates scanner/server membership; Node tests check browser parity. Numerical
contract prefixes are never stripped and prices are never rescaled by grouping.
The 16-group catalog remains available to classify history and research. The
new-signal allowlist is separate; membership in a group does not enable every
member for new signals. Classification does not certify liquidity or profitability.

Research files are not edited to add runtime coins. Current-group profiles keep
their existing decision identity and catalog version/hash. The DOT/SUI profile
records its own version and decision identity while sharing the frozen rule.

Group snapshots fetch fresh contract/ticker data, then reuse closed-4H history
within the same decision window. Complete UTC days supply the 1D context; there
is no redundant 1H/1D candle download or stale disk fallback in this path.
Minute candles remain execution-path evidence, not a strategy timeframe.
When `/plan` evaluates both directions but finds no group setup, its Telegram
reply explains the long and short rejection separately in the user's language.
Other group skips show a sanitized reason. Neither path exposes raw filter codes
or executable levels. The empty Mini App signal feed distinguishes an active
scanner with no published 1D/4H setup from a silent scanner.
Public retries follow the [BingX error reference](https://github.com/BingX-API/api-ai-skills/blob/main/skills/references/error-codes.md):
bad signatures/permissions/parameters are permanent; busy/rate/network errors
have bounded backoff. Long server cooldowns pause requests rather than blocking
the worker indefinitely. Public calls never carry private API credentials.

Migration `013_scanner_runs.sql` only creates an operational journal; it does not
update existing signals, users or lifecycle rows. Each hourly scanner run records
per-group outcomes and sanitized per-symbol decisions: candidate, no setup,
catalog review, market rejection, insufficient listed history, or unavailable
data. Missing results and stale data are failures, not successful no-setups;
too little listed history is a separate safe eligibility skip. `completed`
includes catalog-review/history skips; `strategy_evaluated` excludes them and
unavailable data. Journal writes cannot change a trading
decision; failed writes and partial scans are visible in `runtime_health`.

Read-only diagnostic commands (no orders, notifications or signal persistence):

```bash
python -m trading.scan_diagnostics --live-universe
python -m trading.scan_diagnostics --dry-scan
python -m trading.scan_diagnostics --hours 24
python -m trading.scan_diagnostics --outcomes --hours 24
```

The last two commands use `DATABASE_URL` in a read-only transaction. The journal
groups by strategy, catalog **and diagnostics schema** version; its counts are scanner attempts, not
unique trades. The outcome command separately counts distinct new-strategy
signals by group, direction and version: cancellations/expired before entry,
stops before TP1, TP1 then model stop, model TP2, and still-open signals. Its
`entered` denominator excludes setups never entered. A TP1-then-stop label
describes **modelled** break-even management, not an actual user's stop order.
Neither report proves fills, after-cost PnL, profitability or win rate. The
separate model-only accounting below estimates after-cost R; user execution
and realised net return remain unverified.

### Virtual group-signal accounting

Migration `014_group_shadow_results.sql` adds a separate, idempotent result per
signal and accounting-model version. The existing worker refreshes up to 20
pending rows at startup and hourly; it never places orders, sends messages, or
updates signal/lifecycle decisions. A signal counts once regardless of how many
users receive it. Historical grouped signals are eligible for backfill, while
legacy signals are left alone.

The model assumes the saved entry/stop/TP levels, 50% at TP1, remaining 50% at
entry after TP1, a fixed adverse 2-bps slippage scenario on each fill and the
public taker fee saved **with that signal**. It reads BingX's public settled
funding-rate history and uses its mark prices; a missing settlement boundary,
rate gap, event-order ambiguity, direct one-tick jump across both targets or
missing fee leaves net R unknown, **not zero**. For a
time-expired position, it requires a nearby, fully closed 1m candle as a model
exit price. All amounts are in planned-risk units (`R`), not user USDT or
realised exchange PnL. Gap fills, account fee tiers, user execution and
overlapping-position portfolio drawdown are not proven.

Read-only aggregate report for the current 16 groups, separately by direction
and strategy/catalog version:

```bash
python -m trading.group_shadow --days 30 --format markdown
python -m trading.group_shadow --days 30 --format json
```

`DATABASE_URL` is required. The report includes non-entered and still-open
setups but excludes them from complete net-return denominators. Below 20
complete after-cost outcomes per group/direction it explicitly says
`insufficient_data`; 20 is only a provisional display threshold, not proof of
profitability. The reported drawdown is the cumulative closed-trade R curve,
not account-equity drawdown. If a lifecycle advances between hourly accounting
cycles, the report shows the new outcome immediately but leaves its net R
unknown until the accounting row catches up. A manual `--sync` command is available for a
controlled backfill; the worker normally runs it automatically.

## Portfolio context

UCB Trading is an end-to-end product case spanning product design, Telegram UX,
backend development, external API integration, data persistence, market
analysis, access control, payments, localization, deployment, and iterative
shipping.

The remaining documentation milestones are deployment and observability
documentation, deeper signal-deduplication coverage, and a product postmortem.
