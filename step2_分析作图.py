# -*- coding: utf-8 -*-
"""
步骤 2 / 走势图 + 最大回撤
==========================
读步骤1落下的表格，画「近一年日收盘价走势 + 回撤曲线」，并计算最大回撤。

最大回撤定义（收盘价口径）
--------------------------
对每个交易日 t，先取 t 之前（含 t）的历史最高收盘价 peak_t，
当天的回撤 dd_t = close_t / peak_t - 1（≤0）。
最大回撤 MDD = min(dd_t)，即"从某个历史高点买在最高点、之后最惨时亏的比例"。
"""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")                 # 无界面环境下出图
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import font_manager

# ================= 中文字体 =================
_avail = {f.name for f in font_manager.fontManager.ttflist}
for _cand in ("Microsoft YaHei", "SimHei", "SimSun", "Noto Sans CJK SC"):
    if _cand in _avail:
        plt.rcParams["font.sans-serif"] = [_cand]
        break
plt.rcParams["axes.unicode_minus"] = False   # 负号正常显示

BASE = Path(__file__).resolve().parent
CSV_PATH = next(iter(sorted(BASE.glob("600519_贵州茅台_日线_前复权_*.csv"))), None)
if CSV_PATH is None:
    raise SystemExit("没找到步骤1的输出表格，请先运行 step1_取数.py")

PNG_PATH = BASE / "600519_贵州茅台_走势图与回撤.png"
TXT_PATH = BASE / "600519_贵州茅台_回撤指标.txt"


def load_close() -> tuple[pd.DataFrame, pd.Series]:
    df = pd.read_csv(CSV_PATH, parse_dates=["日期"])
    df = df.sort_values("日期").reset_index(drop=True)
    return df, df.set_index("日期")["收盘"].astype(float)


def max_drawdown(close: pd.Series) -> dict:
    """最大回撤：返回回撤幅度、高点日、低点日、峰谷值。"""
    peak = close.cummax()                    # 历史最高收盘价（逐日滚动）
    dd = close / peak - 1.0                  # 逐日回撤（≤0）
    trough_date = dd.idxmin()                # 最惨的那天
    mdd = float(dd.loc[trough_date])         # 最大回撤（负数）
    peak_date = close.loc[:trough_date].idxmax()   # 该轮的高点
    return {
        "回撤": mdd,
        "高点日": peak_date,
        "低点日": trough_date,
        "高点价": float(close.loc[peak_date]),
        "低点价": float(close.loc[trough_date]),
    }


def plot(df: pd.DataFrame, close: pd.Series, dd_info: dict) -> None:
    peak_d, trough_d = dd_info["高点日"], dd_info["低点日"]
    peak_v, trough_v = dd_info["高点价"], dd_info["低点价"]
    peak = close.cummax()
    dd = (close / peak - 1.0) * 100

    C_LINE, C_DD = "#b3241c", "#2c6b8f"
    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(14, 9), sharex=True,
        gridspec_kw={"height_ratios": [3, 1.35], "hspace": 0.08},
    )
    fig.patch.set_facecolor("white")

    # ---------- 上图：收盘价 ----------
    ax1.plot(close.index, close.values, color=C_LINE, lw=1.35, label="日收盘价（前复权）", zorder=3)
    ax1.plot(close.index, peak.values, color="#9a9a9a", lw=0.9, ls="--",
             label="历史最高收盘价（回撤基准）", zorder=2)
    ax1.axvspan(peak_d, trough_d, color=C_LINE, alpha=0.07, zorder=1)
    ax1.scatter([peak_d], [peak_v], marker="v", s=70, color="#1a1a1a", zorder=5)
    ax1.scatter([trough_d], [trough_v], marker="^", s=70, color="#1a1a1a", zorder=5)

    _box = dict(boxstyle="round,pad=0.3", fc="white", ec="none", alpha=0.85)
    ax1.annotate(f"回撤起点（区间内高点） {peak_v:,.2f} 元\n{peak_d:%Y-%m-%d}",
                 xy=(peak_d, peak_v), xytext=(26, -62), textcoords="offset points",
                 fontsize=9.5, bbox=_box,
                 arrowprops=dict(arrowstyle="-", color="#1a1a1a", lw=0.8))
    ax1.annotate(f"回撤低点 {trough_v:,.2f} 元\n{trough_d:%Y-%m-%d}",
                 xy=(trough_d, trough_v), xytext=(26, 34), textcoords="offset points",
                 fontsize=9.5, bbox=_box,
                 arrowprops=dict(arrowstyle="-", color="#1a1a1a", lw=0.8))

    mid = peak_d + (trough_d - peak_d) / 2
    ax1.text(mid, (peak_v + trough_v) / 2, f"最大回撤\n{dd_info['回撤']*100:.2f}%",
             ha="center", va="center", fontsize=15, fontweight="bold", color=C_LINE,
             bbox=dict(boxstyle="round,pad=0.45", fc="white", ec=C_LINE, alpha=0.92), zorder=6)

    ax1.set_ylabel("价格（元）", fontsize=11)
    ax1.set_ylim(close.min() * 0.955, close.max() * 1.045)
    ax1.set_title(
        f"贵州茅台(600519) 近一年日收盘价走势与回撤     "
        f"{close.index[0]:%Y-%m-%d} ~ {close.index[-1]:%Y-%m-%d}    共 {len(close)} 个交易日",
        fontsize=13.5, fontweight="bold", pad=14,
    )
    ax1.legend(loc="upper left", fontsize=9, framealpha=0.9)
    ax1.grid(alpha=0.25, ls=":")

    # ---------- 下图：回撤曲线（水下曲线） ----------
    ax2.fill_between(dd.index, dd.values, 0, color=C_DD, alpha=0.28, zorder=2)
    ax2.plot(dd.index, dd.values, color=C_DD, lw=1.0, zorder=3)
    ax2.axhline(0, color="#555", lw=0.8)
    ax2.scatter([trough_d], [dd_info["回撤"] * 100], s=45, color=C_DD, zorder=5)
    ax2.annotate(f"{dd_info['回撤']*100:.2f}%", xy=(trough_d, dd_info["回撤"] * 100),
                 xytext=(10, -14), textcoords="offset points", fontsize=10,
                 fontweight="bold", color=C_DD)
    ax2.set_ylabel("回撤（%）", fontsize=11)
    ax2.set_ylim(min(dd.min() * 1.25, -1), 1.2)
    ax2.grid(alpha=0.25, ls=":")
    ax2.xaxis.set_major_locator(mdates.MonthLocator(interval=1))
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    plt.setp(ax2.get_xticklabels(), rotation=45, ha="right", fontsize=9)
    ax2.set_xlim(close.index[0], close.index[-1])

    fig.savefig(PNG_PATH, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"[已保存] {PNG_PATH.name}")


def main() -> None:
    df, close = load_close()
    info = max_drawdown(close)

    ret_total = close.iloc[-1] / close.iloc[0] - 1
    vol_annual = close.pct_change().std() * np.sqrt(252)

    lines = [
        "=" * 58,
        "  贵州茅台(600519) 近一年回撤指标",
        "=" * 58,
        f"  数据区间      {close.index[0]:%Y-%m-%d} ~ {close.index[-1]:%Y-%m-%d}（{len(close)} 个交易日）",
        f"  口径          前复权日收盘价",
        "-" * 58,
        f"  起始收盘      {close.iloc[0]:>10,.2f} 元",
        f"  期末收盘      {close.iloc[-1]:>10,.2f} 元",
        f"  区间涨跌幅    {ret_total*100:>10.2f} %",
        f"  区间最高      {close.max():>10,.2f} 元（{close.idxmax():%Y-%m-%d}）",
        f"  区间最低      {close.min():>10,.2f} 元（{close.idxmin():%Y-%m-%d}）",
        f"  年化波动率    {vol_annual*100:>10.2f} %",
        "-" * 58,
        "  【最大回撤】",
        f"  幅度          {info['回撤']*100:>10.2f} %",
        f"  高点          {info['高点价']:>10,.2f} 元（{info['高点日']:%Y-%m-%d}）",
        f"  低点          {info['低点价']:>10,.2f} 元（{info['低点日']:%Y-%m-%d}）",
        f"  下跌历时      {info['低点日'] - info['高点日']}",
        "=" * 58,
    ]
    text = "\n".join(lines)
    print(text)
    TXT_PATH.write_text(text + "\n", encoding="utf-8-sig")

    plot(df, close, info)
    print(f"[已保存] {TXT_PATH.name}")


if __name__ == "__main__":
    main()
