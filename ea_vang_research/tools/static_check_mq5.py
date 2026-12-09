"""Kiem tra tinh toi thieu cho XAU1P_Research (KHONG thay the bien dich F7 trong MetaEditor).

- can bang (), [], {} sau khi bo chuoi va chu thich;
- moi ham tu viet duoc goi deu co dinh nghia;
- StringFormat: so tham so khop so dinh dang;
- so input va do dai chuoi input.
"""
import re
import sys

BUILTIN = set("""if for while switch return sizeof iATR iRSI iBands iMA iADXWilder iTime CopyBuffer CopyRates Print
StringFind FileOpen FileSeek FileTell FileWrite FileFlush FileClose FileIsEnding FileReadString IndicatorRelease
MQLInfoInteger AccountInfoInteger AccountInfoDouble TimeTradeServer TimeGMT MathRound MathIsValidNumber
SymbolInfoDouble SymbolInfoSessionTrade SymbolInfoInteger TimeToString DoubleToString StringFormat IntegerToString StringTrimLeft
StringTrimRight StringLen StringGetCharacter StringToTime StringSubstr ArraySize ArrayResize ArraySort
PositionsTotal PositionGetTicket PositionGetString PositionGetInteger OrdersTotal OrderGetTicket OrderGetString
OrderGetInteger TimeCurrent HistoryDealSelect HistoryDealGetInteger HistoryDealGetDouble OrderCalcProfit MathFloor
MathMin MathMax OrderCalcMargin NormalizeDouble ArraySetAsSeries TimeToStruct PeriodSeconds StringSplit
StringToInteger MathAbs ZeroMemory OrderCheck Buy Sell ResultRetcode ResultComment ResultPrice ResultOrder
ResultDeal PositionClose SetExpertMagicNumber SetDeviationInPoints SetTypeFillingBySymbol RequestTypeFilling
ENUM_ORDER_TYPE_FILLING datetime double int long string bool uint ulong""".split())


def strip(src):
    src = re.sub(r"//[^\n]*", "", src)
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    return re.sub(r'"(?:\\.|[^"\\])*"', '""', src)


def main(path):
    raw = open(path, encoding="utf-8").read()
    src = strip(raw)
    errs = []
    for a, b in ("()", "[]", "{}"):
        if src.count(a) != src.count(b):
            errs.append(f"khong can bang {a}{b}: {src.count(a)} vs {src.count(b)}")
    defined = set(re.findall(r"^\s*(?:void|bool|int|double|string|datetime|long)\s+(\w+)\s*\(", src, re.M))
    defined |= {"OnInit", "OnDeinit", "OnTick", "OnTradeTransaction"}
    called = set(re.findall(r"\b([A-Za-z_]\w*)\s*\(", src))
    unknown = sorted(c for c in called - defined - BUILTIN if not c.isupper())
    if unknown:
        errs.append("ham duoc goi nhung chua dinh nghia/khong trong danh sach builtin: " + ", ".join(unknown))
    for m in re.finditer(r'StringFormat\(\s*("(?:\\.|[^"\\])*")', raw):
        fmt = m.group(1)
        nfmt = len(re.findall(r"%(?!%)[-+ #0]*\d*(?:\.\d+)?(?:I64)?[a-zA-Z]", fmt))
        depth, i, args = 0, m.end(), 0
        while i < len(raw):
            ch = raw[i]
            if ch == "(":
                depth += 1
            elif ch == ")":
                if depth == 0:
                    break
                depth -= 1
            elif ch == "," and depth == 0:
                args += 1
            elif ch == '"':
                i += 1
                while raw[i] != '"':
                    i += 2 if raw[i] == "\\" else 1
            i += 1
        if nfmt != args:
            errs.append(f"StringFormat {fmt}: {nfmt} dinh dang, {args} tham so")
    inputs = re.findall(r"^input\s+\w+\s+\w+\s*=\s*([^;]+);", raw, re.M)
    if len(inputs) > 1024:
        errs.append("qua 1024 input")
    for v in inputs:
        if len(v) > 255:
            errs.append("chuoi input > 255")
    print(f"inputs={len(inputs)} ham_tu_viet={len(defined)}")
    for e in errs:
        print("LOI:", e)
    print("OK" if not errs else f"{len(errs)} loi")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
