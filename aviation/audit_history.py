"""Handle separately printed footnotes in older operating-carrier tables."""

import re
import subprocess

import pdfplumber

from .audit_tables import claims


def recover_footnotes(pdf, month, records):
    names = set(records)
    pending = [
        (table, key)
        for table, key in (("1A", "on_time"), ("6A", "cancelled"))
        if any(key + "_rank" not in v for v in records.values())
    ]
    if not pending:
        return
    pages = (
        subprocess.run(["pdftotext", "-layout", str(pdf), "-"], check=True, capture_output=True, timeout=60)
        .stdout.decode()
        .split("\f")
    )
    with pdfplumber.open(pdf) as doc:
        for table, key in pending:

            def read(page, table=table):
                width = 4 if table == "1A" else 6
                normalized = []
                for line in page.splitlines():
                    text = " ".join(line.split())
                    for name in names:
                        if text.startswith(name + " "):
                            parts = text[len(name) :].split()
                            if len(parts) == width and re.fullmatch(r"[1-9]", parts[0]):
                                text = name + " " + " ".join(parts[1:])
                    normalized.append(text)
                return claims("\n".join(normalized), month, table, names)

            hits = [(i, r) for i, page in enumerate(pages) if (r := read(page))]
            # Some editions put the title and month at the foot of the prior page.
            start = None
            if not hits:
                for pos, page in enumerate(pages[:-1]):
                    if (
                        re.search(rf"TABLE {table}\. OVERALL", page)
                        and "RANK" not in page[page.index("TABLE " + table + ". OVERALL") :]
                    ):
                        combined = page[page.index("TABLE " + table + ". OVERALL") :] + "\n" + pages[pos + 1]
                        values = read(combined)
                        if values:
                            hits.append((pos + 1, values))
                            start = pos
            if len(hits) != 1:
                continue
            i, rows = hits[0]
            second = doc.pages[i].extract_text()
            if start is not None:
                title = doc.pages[start].extract_text().split("TABLE " + table + ". OVERALL")[-1]
                second = "TABLE " + table + ". OVERALL" + title + "\n" + second
            if read(second) != rows:
                continue
            for name, fields in rows.items():
                data = {
                    key + "_pct": fields[-2],
                    key + "_rank": int(fields[-1]),
                    key + "_page": i + 1,
                    key + "_airports": int(fields[0]),
                    key + "_source_status": "AVAILABLE",
                }
                if table == "6A":
                    data.update(scheduled=int(fields[1]), cancelled=int(fields[2]))
                records[name].update(data)
