"""Local I2 matching for scalar results. No inference about scientific meaning."""
from decimal import Decimal, InvalidOperation
import re
import unicodedata

DIGITS = "零一二三四五六七八九"
PLACES = {"千": 1000, "百": 100, "十": 10}
TIME = {
    Decimal("0.001"): ("毫秒", "ms"),
    Decimal(1): ("秒钟", "秒", "s", "sec", "second", "seconds"),
    Decimal(60): ("分钟", "min", "minute", "minutes"),
    Decimal(3600): ("小时", "h", "hr", "hour", "hours"),
}
SECONDS = {alias: factor for factor, aliases in TIME.items() for alias in aliases}
ZH = f"[{DIGITS}十百千万亿]+(?:点[{DIGITS}]+)?"
NUMBER = re.compile(rf"(?<![A-Za-z0-9.+−-])[+−负-]?(?:\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|\.\d+|{ZH})(?!\d|\.\d)")
UNITS = sorted([*SECONDS, "%", "个百分点"], key=len, reverse=True)


def normalize(s):
    return unicodedata.normalize("NFKC", str(s)).replace("−", "-").replace("負", "负")


def number(raw):
    """Arabic decimals or Chinese numbers through 9999, without truncation."""
    raw = raw.replace("负", "-")
    try:
        value = Decimal(raw)
        return value if value.is_finite() else None
    except InvalidOperation:
        pass
    whole, _, fraction = raw.lstrip("+-").partition("点")
    if not whole or any(c not in DIGITS for c in fraction):
        return None
    total, digit, last = 0, None, 10000
    for c in whole:
        if c in DIGITS:
            if digit:
                return None
            digit = DIGITS.index(c)
        elif c in PLACES and PLACES[c] < last:
            last = PLACES[c]
            total += (digit if digit is not None else 1) * last
            digit = None
        else:
            return None
    sign = "-" if raw.startswith("-") else ""
    return Decimal(sign + str(total + (digit or 0)) + "." + "".join(str(DIGITS.index(c)) for c in fraction))


def unit_after(tail, expected):
    tail = tail.lstrip()
    for symbol in sorted(set(UNITS + [expected]), key=len, reverse=True):
        if not symbol or not tail.startswith(symbol):
            continue
        rest = tail[len(symbol):]
        if rest.startswith(("/", "²", "³")) or (symbol[-1].isascii() and re.match("[a-zA-Z0-9]", rest)):
            continue
        return symbol
    return ""


def matches(value, unit, expected, expected_unit):
    if value is None or expected is None:
        return False
    if not expected_unit or unit == expected_unit:
        return value == expected
    if unit in SECONDS and expected_unit in SECONDS:
        return value * SECONDS[unit] == expected * SECONDS[expected_unit]
    return False


def body_text(text):
    text = normalize(text)
    text = re.split(r"(?im)^#{1,6}\s*(?:参考文献|references|bibliography)\s*$", text)[0]
    return re.sub(r"(?m)^#+[^\n]*|§\s*[\d.]+|(?:图|表)\s*\d+(?:[-–]\d+)?|\[[\d,、 –-]+\]", " ", text)


def check_i2(results, draft_text):
    if draft_text is None:
        return [("report", "I2", "-", "未给 --draft，数字一致性未检查")]
    if not results:
        return [("report", "I2", "-", "未声明 results，数字一致性不适用")]
    text = body_text(draft_text)
    findings = []
    for r in results:
        expected = number(normalize(r.get("value")).strip())
        unit = normalize(r.get("unit") or "").strip()
        name = normalize(r.get("name") or "").strip()
        # Prefer explicit metric mentions. A matching sample count elsewhere
        # must never excuse a conflicting runtime directly attached to the name.
        hits = []
        if name:
            for anchor in re.finditer(re.escape(name), text, re.I):
                segment = re.split(r"[,;。!?\n]", text[anchor.end():anchor.end()+64], 1)[0]
                m = NUMBER.search(segment)
                if m:
                    hits.append((m.group(), unit_after(segment[m.end():], unit)))
        if not hits:
            hits = [(m.group(), unit_after(text[m.end():m.end()+64], unit)) for m in NUMBER.finditer(text)]
            if any(matches(number(v), u, expected, unit) for v, u in hits):
                findings.append(("report", "I2", r["id"], f"{name} 仅找到同值，未绑定指标，请人工复核"))
                continue
            hits = []
        wrong = [v + u for v, u in hits if not matches(number(v), u, expected, unit)]
        if not hits or wrong:
            detail = f"不符：{wrong[:3]}" if wrong else "没有找到匹配的数值和单位"
            findings.append(("block", "I2", r["id"], f"{name}={r.get('value')}{unit}，{detail}"))
    return findings
