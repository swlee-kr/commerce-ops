"""사람이 올리는 파일(광고 리포트, 통장 입금 내역) 읽기. CSV와 XLSX 모두 지원.

관리자 화면 업로드나 공유 폴더로 data/inbox/{ads,bank}/ 에 떨어진 파일을 읽고,
처리가 끝나면 data/inbox/processed/ 로 옮깁니다.
"""
from __future__ import annotations

import csv
import shutil
import zipfile
from pathlib import Path

# 매체마다 헤더명이 달라서 여러 이름을 하나의 표준 키로 받습니다.
ADS_HEADERS = {
    "date": ["날짜", "일자", "date"],
    "channel": ["매체", "채널", "channel"],
    "sku": ["상품코드", "판매자상품코드", "sku"],
    "spend": ["광고비", "총비용", "spend"],
    "clicks": ["클릭수", "clicks"],
    "conversions": ["전환수", "총 전환수", "conversions"],
    "revenue": ["전환매출액", "총 전환매출액", "revenue"],
}
BANK_HEADERS = {
    "date": ["거래일자", "거래일", "date"],
    "payer": ["입금자명", "보낸분", "payer"],
    "amount": ["입금액", "맡기신금액", "amount"],
    "memo": ["적요", "memo"],
}


MAX_ROWS = 200_000      # 업로드 파일 하나에서 읽는 최대 행 수 (메모리 고갈 방지)
MAX_XLSX_UNZIPPED = 200 * 1024 * 1024  # 압축 해제 후 합계 상한 (zip bomb 방지)


def _check_xlsx(path: Path) -> None:
    import openpyxl.xml
    if not openpyxl.xml.DEFUSEDXML:  # 엔티티 확장(billion laughs) 같은 XML 공격 차단에 필요
        raise RuntimeError("defusedxml 이 설치되지 않아 xlsx 를 읽지 않습니다")
    with zipfile.ZipFile(path) as z:
        if sum(i.file_size for i in z.infolist()) > MAX_XLSX_UNZIPPED:
            raise ValueError(f"{path.name}: 압축 해제 크기가 너무 큽니다")


def read_table(path: Path) -> list[dict]:
    out: list[dict] = []
    if path.suffix.lower() in (".xlsx", ".xlsm"):
        _check_xlsx(path)
        from openpyxl import load_workbook
        wb = load_workbook(path, read_only=True, data_only=True)
        try:
            rows = wb.active.iter_rows(values_only=True)
            header = [str(h).strip() for h in next(rows)]
            for r in rows:
                if any(v is not None for v in r):
                    out.append(dict(zip(header, r)))
                    if len(out) > MAX_ROWS:
                        raise ValueError(f"{path.name}: {MAX_ROWS:,}행을 넘습니다")
        finally:
            wb.close()
        return out
    with open(path, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            out.append({(k or "").strip(): v for k, v in row.items()})
            if len(out) > MAX_ROWS:
                raise ValueError(f"{path.name}: {MAX_ROWS:,}행을 넘습니다")
    return out


def map_headers(row: dict, spec: dict[str, list[str]]) -> dict:
    out = {}
    for key, names in spec.items():
        for n in names:
            if n in row:
                out[key] = row[n]
                break
    missing = [k for k in spec if k not in out and k not in ("clicks", "memo")]
    if missing:
        raise ValueError(f"필수 컬럼 없음: {missing} (헤더: {list(row)})")
    return out


def to_int(v) -> int:
    if v is None or v == "":
        return 0
    return int(float(str(v).replace(",", "").replace("원", "").strip()))


def pending_files(inbox: Path, sub: str) -> list[Path]:
    d = inbox / sub
    if not d.exists():
        return []
    return sorted(p for p in d.iterdir() if p.suffix.lower() in (".csv", ".xlsx", ".xlsm"))


def archive(path: Path, inbox: Path, folder: str = "processed") -> Path:
    """처리한 파일을 processed/(또는 rejected/)로 옮깁니다. 같은 이름이 있으면 덮어쓰지 않고 번호를 붙입니다."""
    dest_dir = inbox / folder / path.parent.name
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / path.name
    i = 1
    while dest.exists():
        dest = dest_dir / f"{path.stem}.{i}{path.suffix}"
        i += 1
    shutil.move(str(path), dest)
    return dest
