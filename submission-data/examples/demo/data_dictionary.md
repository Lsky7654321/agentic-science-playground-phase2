# Data dictionary (demo)

| column | meaning | unit | allowed |
|---|---|---|---|
| sample_id | sample identifier | — | S\d{2} |
| site | sampling site | — | North/South/East/West |
| conc | concentration of the analyte | ng/mL in table_a, mg/L in table_b | >= 0 |

- -999 is a storage sentinel (not a measurement).
- ND = not detected; <x = below the detection limit.
- The reporting unit is mg/L.
