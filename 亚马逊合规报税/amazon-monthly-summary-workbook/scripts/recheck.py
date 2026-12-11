"""Read the saved workbook and compare it with a separate transcription of the PDFs."""
import argparse
import json
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

from openpyxl import load_workbook


REQUIRED = set("ABCDEFGHIJKLNOPQRSTUVX")
FORMULAS = ("K", "M", "U", "W", "Y")
CENT = Decimal("0.01")


def number(value):
    result = Decimal(str(value))
    if not result.is_finite():
        raise ValueError(f"非有限数值 {value}")
    return result


def cents(value):
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def check_row(values, formulas, entry):
    row = entry["row"]
    source = entry["source"]
    store = entry["store"]
    cells = entry["cells"]
    if type(row) is not int or row < 4 or not str(source or "").strip() or not str(store or "").strip():
        raise ValueError("复录记录缺少有效的行号、店铺名称或来源文件名")
    if set(cells) != REQUIRED:
        raise ValueError(f"{source} 第 {row} 行复录列与模板不符：{sorted(set(cells) ^ REQUIRED)}")
    if any(not isinstance(cells[col], str) or not cells[col].strip() for col in "BCDE"):
        raise ValueError(f"{source} 请补齐简称、主体、站点、币种")
    rate = number(cells["F"])
    if rate <= 0:
        raise ValueError(f"{source} 请确认当月汇率")
    errors = []

    def mismatch(col, expected, actual):
        errors.append(f"{source} / {store} / {col}{row}：应为 {expected}，读回 {actual}")

    def check_amount(col, expected, exact=False):
        actual = values[f"{col}{row}"].value
        if type(actual) not in (int, float):
            mismatch(col, expected, actual)
            return
        actual_number = number(actual)
        same = actual_number == expected if exact else cents(actual_number) == cents(expected)
        if not same:
            mismatch(col, expected, actual)

    for col in "ABCDE":
        actual = values[f"{col}{row}"].value
        if str(actual) != str(cells[col]):
            mismatch(col, cells[col], actual)
    check_amount("F", rate, exact=True)
    for col in sorted(REQUIRED - set("ABCDEF")):
        check_amount(col, number(cells[col]))
    for col, raw in (("M", "L"), ("W", "V"), ("Y", "X")):
        check_amount(col, number(cells[raw]) * rate)
    for group, total in (("GHIJK", "L"), ("NOPQRSTU", "V")):
        expected = sum(number(cells[col]) for col in group)
        if cents(expected) != cents(number(cells[total])):
            errors.append(f"{source} 的复录明细与 {total}{row} 的报表合计不符")
    for col in FORMULAS:
        if formulas[f"{col}{row}"].data_type != "f":
            errors.append(f"{col}{row} 缺少公式")
    for col in ("Z", "AA", "AB", "AC", "AD", "AE", "AF"):
        if formulas[f"{col}{row}"].value is not None:
            errors.append(f"{col}{row} 应留空")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path)
    parser.add_argument("independent_json", type=Path)
    args = parser.parse_args()
    entries = json.loads(args.independent_json.read_text(encoding="utf-8-sig"))
    if not isinstance(entries, list) or not entries or len(entries) != len({item["row"] for item in entries}):
        raise ValueError("请为每条待核记录提供唯一的行号")
    book = load_workbook(args.workbook, data_only=True)
    formula_book = load_workbook(args.workbook, data_only=False)
    try:
        problems = []
        for entry in entries:
            problems.extend(check_row(book.worksheets[0], formula_book.worksheets[0], entry))
    finally:
        book.close()
        formula_book.close()
    if problems:
        raise SystemExit("\n".join(problems))
    print(f"通过：{len(entries)} 行的复录值、换算、公式存在性和留空栏均符合预期。")


if __name__ == "__main__":
    try:
        main()
    except (InvalidOperation, ValueError, KeyError) as exc:
        raise SystemExit(f"复查输入有误：{exc}") from exc
