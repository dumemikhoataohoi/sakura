"""Dung SOURCE_MAP.csv tu goi kiem ke (kiem_ke_kho). Trang thai trung thuc theo muc do xu ly thuc te."""
import csv, json, sys, collections
from pathlib import Path

K = Path(sys.argv[1]); OUT = Path(sys.argv[2])
READ_DEEP = {  # tai lieu Claude da doc toan van ban trich trong phien 2026-12-09
 "TO_HOP_PHUONG_PHAP_CAN_THU.md", "nc\\BAO_CAO_ZUMI_GOLD_M1_CHO_CLAUDE.md", "Loki_AI_phan_tich_cho_Claude.md",
 "THE_ELITE_HUB_NGHIEN_CUU_CHO_CLAUDE.md", "ZUMI_GOLD_DA_KHUNG_CHO_CLAUDE.zip::zumi_noi_dung_slide.txt"}
txt = {}
for f, key in (("van_ban.jsonl", "chars"), ("van_ban_trong_zip.jsonl", "chars")):
    for line in open(K / f, encoding="utf-8"):
        d = json.loads(line); txt[d["file"]] = (d.get("sha256", ""), d.get("chars"))
pdf = {d["file"]: d for d in json.load(open(K / "pdf_index.json", encoding="utf-8"))}
zipdoc = {f'{d["zip"]}::{d["path"]}': d for d in json.load(open(K / "zipdoc_index.json", encoding="utf-8"))}
zips = {d["file"]: d for d in json.load(open(K / "zip_index.json", encoding="utf-8"))}
rows = []
for r in csv.DictReader(open(K / "danh_sach_file.csv", encoding="utf-8-sig")):
    p, ext = r["path"], r["extension"]
    sha, chars = txt.get(p, ("", None))
    if p in READ_DEEP: st = "DA_DOC_BAN_TRICH (chua xem hinh/ban goc)"
    elif ext in (".ex5", ".ex4", ".exe"): st = "KHONG_DOC (nhi phan, khong chay)"
    elif p in pdf: st = f"DA_TRICH_CHU_PDF ({pdf[p]['pages']} trang, {pdf[p]['chars']} ky tu) - chua doc"
    elif chars is not None: st = f"DA_TRICH_CHU ({chars} ky tu) - chua doc"
    elif ext == ".zip": st = f"DA_LAP_CHI_MUC_ZIP ({zips.get(p,{}).get('files','?')} file lop trong) - zip long nhau chua kiem"
    elif ext in (".png", ".jpg", ".bmp"): st = "CHUA_XEM_ANH"
    else: st = "CHI_LAP_DANH_MUC"
    rows.append(dict(path=p, inside_zip="", bytes=r["bytes"], ext=ext, sha256=sha, status=st))
for z, d in zips.items():
    pass
for p, (sha, chars) in txt.items():
    if "::" in p:
        st = "DA_DOC_BAN_TRICH (chua xem hinh/ban goc)" if p in READ_DEEP else (
             f"DA_TRICH_CHU ({chars} ky tu) - chua doc" if chars else "TRICH_RONG/__MACOSX")
        zp, inner = p.split("::", 1)
        rows.append(dict(path=zp, inside_zip=inner, bytes="", ext=Path(inner).suffix.lower(), sha256=sha, status=st))
for k, d in zipdoc.items():
    if k not in txt:
        zp, inner = k.split("::", 1)
        rows.append(dict(path=zp, inside_zip=inner, bytes="", ext=Path(inner).suffix.lower(), sha256=d.get("sha256", ""),
                         status=f"DA_TRICH_CHU ({d.get('characters')} ky tu) - chua doc"))
# ban trung theo sha
cnt = collections.Counter(r["sha256"] for r in rows if r["sha256"])
for r in rows: r["dup_count"] = cnt[r["sha256"]] if r["sha256"] else ""
with open(OUT, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["path", "inside_zip", "bytes", "ext", "sha256", "dup_count", "status"]); w.writeheader(); w.writerows(rows)
c = collections.Counter(r["status"].split(" ")[0] for r in rows)
print(len(rows)); [print(k, v) for k, v in c.most_common()]
