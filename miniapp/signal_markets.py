"""Single allowlist for new BingX signals; historical trades are independent."""

import re
from types import MappingProxyType

if __package__:
    from . import groups
else:  # Railway runs the Mini App with miniapp/ as the root.
    import groups


GROUP_RULES = "current_group"
L1_TWO_CLOSE = "btc_relative_two_close_confirmation"
PERSONAL_SCANNER_SOURCE = "personal_scanner"
SIGNAL_PROFILES = MappingProxyType({
    "BTC_USDT": GROUP_RULES,
    "ETH_USDT": GROUP_RULES,
    "SOL_USDT": GROUP_RULES,
    "DOT_USDT": L1_TWO_CLOSE,
    "SUI_USDT": L1_TWO_CLOSE,
})
SIGNAL_SYMBOLS = tuple(SIGNAL_PROFILES)


def pair_symbol(value):
    match = re.fullmatch(r"([A-Z0-9]{1,20}?)[_/-]?USDT(?::USDT)?", str(value or "").strip().upper())
    return f"{match[1]}_USDT" if match else None


def profile_for(symbol):
    return SIGNAL_PROFILES.get(pair_symbol(symbol))


def symbols_for_groups(selected=None):
    return [symbol for symbol in SIGNAL_SYMBOLS if groups.matches(symbol, selected)]
