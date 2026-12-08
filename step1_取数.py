# -*- coding: utf-8 -*-
"""
步骤 1 / 取数落表
=================
从公开渠道获取【贵州茅台 600519】最近一年的日线行情，存成本地表格。

数据来源
--------
东方财富网 行情中心 · 历史K线公开接口
    https://push2his.eastmoney.com/api/qt/stock/kline/get
特点：公开网页接口，**无需注册、无需 API Key**，免费。
（tushare 也有同样数据，但要 token + 积分；此接口最省事。）

口径说明
--------
- klt=101  日K
- fqt=1    前复权。近一年若有分红送转，不复权价会在除权日"跳空"，
           那是分红不是亏损，会把最大回撤算错，所以用前复权。
- 区间     今天往前推 365 天 ~ 今天（含两端内的全部交易日）
"""

from __future__ import annotations

import datetime as dt
import json
import time
from pathlib import Path

import pandas as pd
import requests

# ================= 配置 =================
CODE = "600519"
NAME = "贵州茅台"
SECID = "1.600519"     # 东财约定：1=沪市，0=深市
ADJUST = 1             # 0=不复权  1=前复权  2=后复权
ADJUST_TXT = "前复权"

END = dt.date.today()                 # 今天
START = END - dt.timedelta(days=365)  # 往前一年

OUT_DIR = Path(__file__).resolve().parent
CSV_PATH = OUT_DIR / f"{CODE}_{NAME}_日线_{ADJUST_TXT}_{START:%Y%m%d}-{END:%Y%m%d}.csv"
XLSX_PATH = CSV_PATH.with_suffix(".xlsx")
META_PATH = OUT_DIR / f"{CODE}_{NAME}_数据说明.json"

URL = "https://push2his.eastmoney.com/api/qt/stock/kline/get"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                         "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"}

# 东财返回的 klines 是逗号分隔字符串，字段顺序固定
FIELDS2 = "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61"
COLUMNS = ["日期", "开盘", "收盘", "最高", "最低", "成交量(手)",
           "成交额(元)", "振幅(%)", "涨跌幅(%)", "涨跌额(元)", "换手率(%)"]


def fetch_eastmoney(secid: str, beg: str, end: str, fqt: int, retries: int = 3) -> pd.DataFrame:
    """调东财接口，返回未裁剪的 DataFrame（含涨跌等全部字段）。"""
    params = {
        "secid": secid,
        "fields1": "f1,f2,f3,f4,f5,f6",
        "fields2": FIELDS2,
        "klt": "101",          # 日K
        "fqt": str(fqt),       # 复权方式
        "beg": beg,
        "end": end,
        "lmt": "100000",
    }
    last_err = None
    for attempt in range(1, retries + 1):
        try:
            r = requests.get(URL, params=params, headers=HEADERS, timeout=20)
            r.raise_for_status()
            payload = r.json()
            data = payload.get("data") or {}
            klines = data.get("klines") or []
            if not klines:
                raise RuntimeError(f"接口返回空数据：{payload}")
            rows = [line.split(",") for line in klines]
            df = pd.DataFrame(rows, columns=COLUMNS)
            df.attrs["name"] = data.get("name", "")
            return df
        except Exception as exc:                      # 网络抖动就重试
            last_err = exc
            print(f"  第 {attempt} 次请求失败：{exc}")
            time.sleep(1.5 * attempt)
    raise RuntimeError(f"取数失败（已重试 {retries} 次）：{last_err}")


def fetch_tencent_qfq(start: dt.date, end: dt.date, retries: int = 3) -> pd.DataFrame:
    """备用源：腾讯财经前复权日K。

    仅在东财接口不可用时启用。只提供 开/收/高/低/量，
    成交额、换手率无法获得（留空）；涨跌额/涨跌幅/振幅由价格自行推算。
    注意：腾讯前复权通常比不复权滞后一个交易日。
    """
    url = "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get"
    param = f"sh600519,day,{start:%Y-%m-%d},{end:%Y-%m-%d},320,qfq"
    last_err = None
    for attempt in range(1, retries + 1):
        try:
            r = requests.get(url, params={"param": param}, headers=HEADERS, timeout=20)
            r.raise_for_status()
            rows = r.json()["data"]["sh600519"]["qfqday"]
            data = [row[:6] for row in rows]
            df = pd.DataFrame(data, columns=["日期", "开盘", "收盘", "最高", "最低", "成交量(手)"])
            df["日期"] = pd.to_datetime(df["日期"]).dt.date
            for col in ["开盘", "收盘", "最高", "最低", "成交量(手)"]:
                df[col] = pd.to_numeric(df[col], errors="coerce")
            return df
        except Exception as exc:
            last_err = exc
            print(f"  腾讯备用源第 {attempt} 次失败：{exc}")
            time.sleep(1.5 * attempt)
    raise RuntimeError(f"备用源也失败：{last_err}")


def main() -> None:
    print("=" * 62)
    print(f"步骤1 取数  {NAME}({CODE})   {START} ~ {END}   {ADJUST_TXT}")
    print("=" * 62)

    source = "东方财富"
    try:
        raw = fetch_eastmoney(SECID, f"{START:%Y%m%d}", f"{END:%Y%m%d}", ADJUST)
        print(f"主源返回：{len(raw)} 行")
        df = raw.copy()
        df["日期"] = pd.to_datetime(df["日期"]).dt.date
        num_cols = [c for c in COLUMNS if c != "日期"]
        df[num_cols] = df[num_cols].apply(pd.to_numeric, errors="coerce")
    except Exception as err:
        print(f"\n[警告] 主源（东方财富）不可用：{err}")
        if CSV_PATH.exists():
            print(f"[已保护] 本地已有数据文件，本次不覆盖：{CSV_PATH.name}")
            print("         如确认要重新抓取，请稍后再跑一次。")
            return
        print("[降级] 改用备用源（腾讯财经），成交额/换手率将为空白。")
        df = fetch_tencent_qfq(START, END)
        source = "腾讯财经（备用源）"
        prev = df["收盘"].shift(1)
        df["成交额(元)"] = pd.NA
        df["振幅(%)"] = ((df["最高"] - df["最低"]) / prev * 100).round(2)
        df["涨跌幅(%)"] = ((df["收盘"] / prev - 1) * 100).round(2)
        df["涨跌额(元)"] = (df["收盘"] - prev).round(2)
        df["换手率(%)"] = pd.NA
        df = df[COLUMNS]

    df = df[(df["日期"] >= START) & (df["日期"] <= END)]
    df = df.sort_values("日期").drop_duplicates("日期").reset_index(drop=True)

    if df.empty:
        raise SystemExit("裁剪后没有数据，检查日期区间。")

    print(f"裁剪后区间：{df['日期'].iloc[0]} ~ {df['日期'].iloc[-1]}，共 {len(df)} 个交易日")
    print(f"收盘价区间：{df['收盘'].min():.2f} ~ {df['收盘'].max():.2f}")
    print("\n前 3 行：")
    print(df.head(3).to_string(index=False))
    print("\n后 3 行：")
    print(df.tail(3).to_string(index=False))

    # ---------- 落盘 ----------
    df.to_csv(CSV_PATH, index=False, encoding="utf-8-sig")   # BOM 让 Excel 正确显示中文
    df.to_excel(XLSX_PATH, index=False, sheet_name="日线")
    print(f"\n[已保存] {CSV_PATH.name}")
    print(f"[已保存] {XLSX_PATH.name}")

    # ---------- 来源存档，方便复核 ----------
    meta = {
        "标的": f"{NAME}({CODE})",
        "数据来源": (f"{source} 历史K线公开接口（免费，无需密钥）" if source == "东方财富"
                     else source + "，仅价格与成交量；成交额/换手率为空"),
        "接口地址": URL if source == "东方财富" else "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get",
        "请求参数": {"secid": SECID, "klt": 101, "fqt": ADJUST, "beg": f"{START:%Y%m%d}", "end": f"{END:%Y%m%d}"},
        "复权口径": ADJUST_TXT,
        "抓取时间": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "区间": [str(df["日期"].iloc[0]), str(df["日期"].iloc[-1])],
        "交易日数": int(len(df)),
        "CSV": CSV_PATH.name,
        "XLSX": XLSX_PATH.name,
    }
    META_PATH.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[已保存] {META_PATH.name}")


if __name__ == "__main__":
    main()
