"""Pilot subscriptions for new scanner setups, not trade tracking."""
import os

if __package__:
    from . import groups
    from .signal_markets import pair_symbol
else:
    import groups
    from signal_markets import pair_symbol


PILOT_SYMBOLS = ("BTC_USDT", "ETH_USDT", "SOL_USDT")
SIDES = ("long", "short")


def enabled():
    return os.getenv("UCB_DIRECTION_PILOT", "0") == "1"


def validate(value):
    # NULL = unchanged legacy group selection; two empty lists = paused.
    if value is None:
        return None
    if not isinstance(value, dict) or set(value) != set(SIDES):
        raise ValueError("Both long and short lists are required")
    normalized = {}
    for side in SIDES:
        symbols = value[side]
        if (not isinstance(symbols, list) or len(symbols) > len(PILOT_SYMBOLS)
                or any(not isinstance(s, str) or s not in PILOT_SYMBOLS for s in symbols)):
            raise ValueError("Only BTC, ETH and SOL are supported in the pilot")
        normalized[side] = [symbol for symbol in PILOT_SYMBOLS if symbol in symbols]
    return normalized


def load(connection, user_id):
    row = connection.execute(
        "SELECT signal_preferences FROM user_profiles WHERE telegram_user_id = %s", (user_id,),
    ).fetchone()
    return validate(row[0]) if row else None


def matches(symbol, side, preferences, legacy_groups):
    selection = validate(preferences)
    if selection is None:
        return groups.matches(symbol, legacy_groups)
    return pair_symbol(symbol) in selection.get(str(side).lower(), ())


def scan_union(selections):
    """Collapse eligible recipients' choices into one ordered scan per market."""
    pairs = {symbol: set() for symbol in PILOT_SYMBOLS}
    for value, legacy_groups in selections:
        try:
            selection = validate(value)
            if selection is None:
                allowed_groups = groups.validate_groups(legacy_groups)
                for symbol in PILOT_SYMBOLS:
                    if groups.matches(symbol, allowed_groups):
                        pairs[symbol].update(SIDES)
            else:
                for side, symbols in selection.items():
                    for symbol in symbols:
                        pairs[symbol].add(side)
        except ValueError:
            # Bad stored settings must not broaden this account's demand.
            continue
    return {symbol: tuple(side for side in SIDES if side in sides)
            for symbol, sides in pairs.items() if sides}
