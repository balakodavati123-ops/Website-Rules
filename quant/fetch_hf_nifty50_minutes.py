"""Fetch one-minute closes of the 50 NIFTY stocks (backend/nifty50.py WEIGHT) from the public Hugging Face dataset
xxparthparekhxx/indian-stock-market-minute-data (MIT; Upstox candles, 2022 to Nov 2026), reading only the parquet row groups that hold them.

Writes <out>/<SYMBOL>.npz: days (YYYY-MM-DD) and closes (days x 375, 09:15..15:29, gaps filled forward).

    python quant/fetch_hf_nifty50_minutes.py <out dir> [from YYYY-MM-DD]"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import nifty50 as N            # noqa: E402

BASE = "https://huggingface.co/datasets/xxparthparekhxx/indian-stock-market-minute-data/resolve/main/minute/train-{:05d}.parquet"


def main(out: str, start: str = "2022-12-01") -> None:
    import fsspec
    import pyarrow.compute as pc
    import pyarrow.parquet as pq
    want = set(N.WEIGHT)
    dst = Path(out)
    dst.mkdir(parents=True, exist_ok=True)
    fs = fsspec.filesystem("http")
    got: dict[str, list] = {}
    for shard in range(10):
        f = fs.open(BASE.format(shard), block_size=2 ** 22)
        pf = pq.ParquetFile(f)
        md = pf.metadata
        si = [md.schema.column(i).name for i in range(md.num_columns)].index("symbol")
        groups = []
        for g in range(md.num_row_groups):
            st = md.row_group(g).column(si).statistics
            if st is None or any(st.min <= s <= st.max for s in want):
                groups.append(g)
        print("shard", shard, "row groups", len(groups), flush=True)
        for g in groups:
            t = pf.read_row_group(g, columns=["symbol", "timestamp", "close"])
            t = t.filter(pc.is_in(t["symbol"], value_set=__import__("pyarrow").array(sorted(want))))
            if t.num_rows:
                for s in set(t["symbol"].to_pylist()):
                    got.setdefault(s, []).append(t.filter(pc.equal(t["symbol"], s)))
    import pyarrow as pa
    for s, parts in got.items():
        t = pa.concat_tables(parts)
        ts = t["timestamp"].to_numpy().astype("datetime64[s]").astype(np.int64) + 19800      # IST seconds
        c = t["close"].to_numpy()
        day = (ts // 86400).astype("datetime64[D]").astype(str)
        m = (ts % 86400) // 60 - 555
        ok = (m >= 0) & (m < 375) & (day >= start)
        days = sorted(set(day[ok]))
        pos = {d: i for i, d in enumerate(days)}
        a = np.full((len(days), 375), np.nan, dtype=np.float32)
        a[[pos[d] for d in day[ok]], m[ok]] = c[ok]
        for j in range(1, 375):
            nan = np.isnan(a[:, j])
            a[nan, j] = a[nan, j - 1]
        np.savez_compressed(dst / f"{s}.npz", days=np.array(days), closes=a)
        print(s, len(days), flush=True)
    print("missing:", sorted(want - set(got)))


if __name__ == "__main__":
    main(sys.argv[1], *(sys.argv[2:3]))
