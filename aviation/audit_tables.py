"""Cross-check operating carrier tables from two PDF text engines."""

import re
import subprocess

from .reports import MONTHS


def claims(page, month, table, names):
    body = " ".join(page.upper().split())
    expected = f"{MONTHS[int(month[-2:]) - 1]} {month[:4]}"
    if (
        expected not in body
        or "REPORTING OPERATING CARRIER" not in body
        or not re.search(rf"TABLE {table}\.", body)
        or "RANK" not in body
        or ("ON-TIME" if table == "1A" else "FLIGHT CANCELLATIONS") not in body
    ):
        return {}
    result = {}
    for line in page.splitlines():
        line = " ".join(line.split())
        for name in names:
            match = re.fullmatch(re.escape(name) + r"\d? (.*)", line)
            if not match:
                continue
            fields = match[1].replace(",", "").split()
            if (
                len(fields) != (3 if table == "1A" else 5)
                or not re.fullmatch(r"\d+\.\d", fields[-2])
                or not all(f.isdecimal() for f in [*fields[:-2], fields[-1]])
                or name in result
            ):
                return {}
            result[name] = fields
    if set(result) != names or sorted(int(x[-1]) for x in result.values()) != list(range(1, len(names) + 1)):
        return {}
    return result


def supplement(pdf, month, rows):
    names = {r["carrier"] for r in rows}
    pages = (
        subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, check=True, timeout=60)
        .stdout.decode()
        .split("\f")
    )
    import pdfplumber

    with pdfplumber.open(pdf) as doc:
        for table, key in (("1A", "on_time"), ("6A", "cancelled")):
            matches = [(i, values) for i, p in enumerate(pages) if (values := claims(p, month, table, names))]
            if len(matches) != 1:
                continue
            i, values = matches[0]
            if claims(doc.pages[i].extract_text(), month, table, names) != values:
                continue
            for row in rows:
                fields = values[row["carrier"]]
                data = {
                    key + "_pct": fields[-2],
                    key + "_rank": int(fields[-1]),
                    key + "_page": i + 1,
                    key + "_airports": int(fields[0]),
                }
                if table == "6A":
                    data.update(scheduled=int(fields[1]), cancelled=int(fields[2]))
                old = row["reliability"]
                if any(k in old and old[k] != v for k, v in data.items()):
                    raise ValueError(f"Different {table} source interpretations in {month}")
                old.update(data)
                old[key + "_source_status"] = "AVAILABLE"
