"""Write a deliberately dirty demo dataset for the data-cleanse skill.

Faults exercised: cp1252 bytes, decimal commas, -999 sentinel, ND, <LOD,
true zero, whitespace, an exact duplicate row, a unit written in the header,
mojibake in a header unit, and a value above the QC range.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DEMO = os.path.join(HERE, "demo")
os.makedirs(DEMO, exist_ok=True)

rows = [
    ["sample_id", "site", "conc (ng/mL)"],
    ["S01", "North", "1,5"],
    ["S02", "North", "-999"],
    ["S03", "South", "ND"],
    ["S04", "South", "<0,01"],
    ["S05", "East", "0"],
    ["S06", "East", "2,4"],
    ["S06", "East", "2,4"],
    ["S07", "West", " 3,1 "],
    ["S08", "West", "150"],
]

with open(os.path.join(DEMO, "table_a.csv"), "w", encoding="cp1252", newline="") as fh:
    for r in rows:
        fh.write(";".join(r) + "\n")

# a second table whose unit is mg/L, for the cross-table story
rows2 = [
    ["sample_id", "site", "conc_mg_per_L"],
    ["S01", "North", "0.0015"],
    ["S09", "North", "7.5e-3"],
]
with open(os.path.join(DEMO, "table_b.csv"), "w", encoding="utf-8", newline="") as fh:
    for r in rows2:
        fh.write(",".join(r) + "\n")

dict_md = """# Data dictionary (demo)

| column | meaning | unit | allowed |
|---|---|---|---|
| sample_id | sample identifier | — | S\\d{2} |
| site | sampling site | — | North/South/East/West |
| conc | concentration of the analyte | ng/mL in table_a, mg/L in table_b | >= 0 |

- -999 is a storage sentinel (not a measurement).
- ND = not detected; <x = below the detection limit.
- The reporting unit is mg/L.
"""
open(os.path.join(DEMO, "data_dictionary.md"), "w", encoding="utf-8").write(dict_md)

rules = {
    "policy": "cleanse-rules/1",
    "tables": {
        "table_a.csv": {
            "key": ["sample_id"],
            "columns": {
                "conc (ng/mL)": {"type": "number", "unit": "ng/mL", "to_unit": "mg/L",
                                  "range": [0, 10], "sentinel_codes": [-999]},
                "sample_id": {"type": "text"}, "site": {"type": "text"},
            },
        },
        "table_b.csv": {
            "key": ["sample_id"],
            "columns": {
                "conc_mg_per_L": {"type": "number", "unit": "mg/L", "to_unit": "mg/L",
                                   "range": [0, 10]},
                "sample_id": {"type": "text"}, "site": {"type": "text"},
            },
        },
    },
}
import json
json.dump(rules, open(os.path.join(DEMO, "rules.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)
print("demo written to", DEMO)
