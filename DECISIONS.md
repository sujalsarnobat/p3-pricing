# Decisions

- Percent values are parsed with `Decimal` (int/str/Decimal accepted). A JSON number like 12.5 must reach the
  engine as a Decimal/str: the API parses request bodies with `parse_float=Decimal`.
- `spread`: remainder ties go to the last index (spec: 1000 over 3 equal lines -> 333/333/334).
