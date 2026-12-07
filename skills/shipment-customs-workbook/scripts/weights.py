"""Reconcile shipment weights. CLI: python weights.py input.json output.json."""

import argparse
import json
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

CENT = Decimal("0.01")
LIMIT = Decimal("0.15")


def number(value, label):
    try:
        result = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError(f"{label} 需要数值") from exc
    if not result.is_finite() or result < 0:
        raise ValueError(f"{label} 需要非负有限数值")
    return result


def kg(value):
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def reconcile_batch(lines, *, cartons=None, gross_kg=None, unit_gross_kg=None,
                    tare_per_carton_kg="1", allow_large_reduction=False):
    """One lines entry per source row. Weights are kg. Supply one gross weight basis.

    allow_large_reduction=True applies only to a confirmed reduction for this batch.
    """
    result = {"status": "待复核", "categories": []}
    try:
        raw = {}
        for line in lines:
            name = line.get("category")
            if not isinstance(name, str) or not name.strip():
                raise ValueError("缺商品分类")
            weight = kg(number(line.get("net_kg"), "装箱重"))
            raw[name] = raw.get(name, Decimal(0)) + weight
        if not raw:
            raise ValueError("缺发货单明细")
        original = sum(raw.values())
        result["original_net_kg"] = original
        result["categories"] = [{"category": name, "original_net_kg": w} for name, w in raw.items()]
        missing = []
        if cartons is None:
            missing.append("箱数")
        if gross_kg is None and unit_gross_kg is None:
            missing.append("毛重")
        if missing:
            result.update(status="待补数据", reason="、".join(missing))
            return result

        count = number(cartons, "箱数")
        if count == 0 or count != count.to_integral_value():
            raise ValueError("箱数须为正整数")
        tare = kg(count * number(tare_per_carton_kg, "每箱空箱重"))
        measured = kg(number(gross_kg, "实称毛重")) if gross_kg is not None else None
        if unit_gross_kg is not None:
            from_cartons = kg(count * number(unit_gross_kg, "单箱毛重"))
            if measured is not None and from_cartons != measured:
                raise ValueError("单箱毛重乘箱数与整批实称毛重不一致")
            measured = from_cartons
        target = measured - tare
        delta = target - original
        result.update(cartons=int(count), gross_kg=measured, tare_kg=tare,
                      target_net_kg=target, delta_kg=delta, original_over_gross=original > measured)
        if min(original, target) <= 0:
            raise ValueError("原始净重和扣箱后毛重须为正")
        result["variance_rate"] = delta / original
        limit = original * LIMIT
        if delta >= limit:
            result.update(status="标红跳过", reason="扣箱后毛重偏高达 15%")
            return result
        if delta <= -limit and allow_large_reduction is not True:
            raise ValueError("扣箱后毛重偏低达 15%，需确认调整方向")

        leader = max(raw, key=raw.get)
        result["adjusted_category"] = leader if delta else None
        result["tied_heaviest"] = [name for name in raw if raw[name] == raw[leader]]
        net = raw.copy()
        net[leader] += delta
        if net[leader] < 0:
            raise ValueError("最大品类不足扣减")
        shares = {name: kg(w / target * tare) for name, w in net.items() if name != leader}
        shares[leader] = tare - sum(shares.values())
        if shares[leader] < 0 or (net[leader] == 0 and shares[leader] != 0):
            # When independent rounding exhausts the tare, distribute whole cents
            # by fractional remainder; a zero-weight item then receives zero.
            exact = {name: w * tare / (target * CENT) for name, w in net.items()}
            shares = {name: CENT * int(v) for name, v in exact.items()}
            residual = int((tare - sum(shares.values())) / CENT)
            order = sorted(net, key=lambda k: exact[k] - int(exact[k]), reverse=True)
            for name in order[:residual]:
                shares[name] += CENT
            result["rounding_note"] = "按分摊余数分配尾差"
        for row in result["categories"]:
            name = row["category"]
            row.update(net_kg=net[name], tare_kg=shares[name], gross_kg=net[name]+shares[name])
        result["status"] = "已纳入"
    except (ValueError, InvalidOperation) as error:
        result["reason"] = str(error)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        parser.error("输入和输出须使用不同文件")
    data = json.loads(args.input.read_text(encoding="utf-8-sig"), parse_float=Decimal)
    output = []
    for batch in data["batches"]:
        params = {k: batch[k] for k in ("cartons", "gross_kg", "unit_gross_kg",
                                       "allow_large_reduction") if k in batch}
        params["tare_per_carton_kg"] = batch.get("tare_per_carton_kg", data.get("tare_per_carton_kg", "1"))
        output.append({"id": batch["id"], **reconcile_batch(batch["lines"], **params)})
    args.output.write_text(json.dumps({"batches": output}, default=str, ensure_ascii=False, indent=2),
                           encoding="utf-8")


if __name__ == "__main__":
    main()
