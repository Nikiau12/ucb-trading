"""Read-only USDT linear futures. Amounts are base units, never multiply by leverage."""

import math
from itertools import combinations

from .market import correlation


def num(value):
    try:
        n = float(value)
        return n if math.isfinite(n) else None
    except (TypeError, ValueError, OverflowError):
        return None


def yes(value):
    return str(value).lower() in ("1", "true")


def stop_loss_amount(entry, stop, qty, side):
    sign = 1 if side == "LONG" else -1
    return max(0, (entry - stop) * qty * sign)


def protection(p, orders, side, qty):
    if orders is None:
        return None, "unknown"
    sign = 1 if side == "LONG" else -1
    matches = []
    for o in orders:
        if (
            o.get("symbol") != p["symbol"]
            or o.get("positionSide") not in (side, "BOTH")
            or o.get("side") != ("SELL" if sign == 1 else "BUY")
            or o.get("type")
            not in ("STOP", "STOP_MARKET", "STOP_LOSS", "STOP_LOSS_MARKET")
            or o.get("status") not in ("NEW", "PARTIALLYFILLED", "PARTIALLY_FILLED")
        ):
            continue
        if o.get("positionId") and str(o["positionId"]) != str(p.get("positionId")):
            continue
        if o.get("positionSide") == "BOTH" and not (
            yes(o.get("reduceOnly")) or yes(o.get("closePosition"))
        ):
            continue
        price = num(o.get("stopPrice"))
        if price is None or price <= 0:
            continue
        covered = (
            qty
            if yes(o.get("closePosition"))
            else (num(o.get("origQty", o.get("quantity"))) or 0)
            - (num(o.get("executedQty")) or 0)
        )
        matches.append((price, covered))
    if not matches:
        return None, "unconfirmed"
    if len(matches) != 1:
        return None, "ambiguous"
    price, covered = matches[0]
    if covered + 1e-12 < qty:
        return None, "partial"
    mark = num(p.get("markPrice"))
    if mark and (mark - price) * sign <= 0:
        return None, "check"
    return price, "covered"


def portfolio(wallet, positions, orders, previous=None):
    balance = num(wallet.get("balance"))
    if balance is None or balance < 0:
        raise ValueError("balance")
    rows = []
    for p in positions:
        qty = num(p.get("positionAmt"))
        if qty is None:
            raise ValueError("quantity")
        if not qty or not p["symbol"].endswith("-USDT"):
            continue
        side = p.get("positionSide")
        if side == "BOTH":
            side = "LONG" if qty > 0 else "SHORT"
        entry = num(p.get("avgPrice"))
        if side not in ("LONG", "SHORT") or entry is None or entry <= 0:
            raise ValueError("position")
        qty = abs(qty)
        price, status = protection(p, orders, side, qty)
        sign = 1 if side == "LONG" else -1
        mark = num(p.get("markPrice"))
        unreal = num(p.get("unrealizedProfit"))
        if not mark and unreal is not None:
            mark = entry + sign * unreal / qty
        liquidation = num(p.get("liquidationPrice"))
        if (
            price
            and liquidation
            and liquidation > 0
            and (price - liquidation) * sign <= 0
        ):
            price, status = None, "behind_liquidation"
        if price and mark and (mark - price) * sign <= 0:
            price, status = None, "check"
        risk = stop_loss_amount(entry, price, qty, side) if price else None
        gap = (
            round(sign * (mark - liquidation) / mark * 100, 3)
            if mark and liquidation and liquidation > 0
            else None
        )
        rows.append(
            dict(
                coin=p["symbol"][:-5],
                side=side,
                entry=entry,
                qty=qty,
                stop=price,
                protection=status,
                loss=round(risk, 6) if risk is not None else None,
                risk_pct=round(100 * risk / balance, 5)
                if risk is not None and balance
                else None,
                leverage=num(p.get("leverage")),
                unreal=unreal,
                mark=mark,
                liquidation_gap=gap,
                position=str(p.get("positionId") or ""),
            )
        )
    known = sum(r["loss"] for r in rows if r["loss"] is not None)
    missing = sum(r["loss"] is None for r in rows)
    return dict(
        balance=balance,
        equity=num(wallet.get("equity")),
        used=num(wallet.get("usedMargin")),
        available=num(wallet.get("availableMargin")),
        positions=rows,
        missing=missing,
        known=round(known, 6),
        risk_pct=round(known * 100 / balance, 5) if balance and not missing else None,
    )


def risks(s, p, market, per_trade, losses=None):
    if not s:
        return {}
    flags = {}

    def check(key, number, cap, label, unit="%"):
        if number is not None and cap and number > cap:
            flags[key] = f"{label} {number:.2f}{unit} при лимите {cap:g}{unit}"

    if s["balance"]:
        check(
            "total", s["known"] * 100 / s["balance"], p.total, "Риск до стопов минимум"
        )
    check("count", len(s["positions"]), p.max_open, "Открытые позиции", "")
    for row in s["positions"]:
        label = row["coin"] + " " + row["side"]
        tag = label + row["position"]
        if row["loss"] is None:
            reason = {
                "partial": "стоп покрывает только часть позиции",
                "unknown": "ордера недоступны",
                "ambiguous": "несколько стопов, проверь покрытие",
                "check": "проверь исполнение стопа",
                "behind_liquidation": "цена стопа за уровнем расчётной ликвидации",
            }
            flags["stop" + tag] = (
                label
                + " · "
                + reason.get(row["protection"], "защитный стоп не подтверждён")
            )
        check("limit" + tag, row["risk_pct"], per_trade, label + " · риск")
        if (
            p.liquidation
            and row["liquidation_gap"] is not None
            and row["liquidation_gap"] <= p.liquidation
        ):
            flags["liq" + tag] = (
                f"{label} · до расчётной ликвидации {row['liquidation_gap']:.2f}%"
            )
    for a, b in combinations(s["positions"], 2):
        if a["coin"] == b["coin"] or a["side"] != b["side"]:
            continue
        corr = correlation(market.get(a["coin"], {}), market.get(b["coin"], {}))
        if corr is not None and corr >= 0.75:
            k = " + ".join(sorted((a["coin"], b["coin"])))
            flags["corr" + k] = (
                f"{k} · одно направление, корреляция за 42 свечи 4ч около {corr:.2f}"
            )
    if losses:
        check("daily", losses.get("daily"), p.daily, "Убыток за день")
        check("weekly", losses.get("weekly"), p.weekly, "Убыток за неделю")
    return flags
