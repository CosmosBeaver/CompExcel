# Input Files

> Real sample files in `input/` (excluded from Git via `.gitignore` `*.xls`).
> Back to [[Index]] | Related: [[Performance and Tech Stack]], [[Design Decisions]].

## File A: `NOU_Lista de inventariere 2023-2024 FINAL -    2    - 09.04.2024.xls`
- **Format / Size:** `.xls` (BIFF8), ~2.86 MB
- **16 sheets** (heterogeneous layouts):
  - **Main "Cont" sheets** (header starts at Row 3, Col A = `Nr. crt.`, multi-row header R3–R5/R6):
    - `Cont 208` (176×22), `Cont 211` (18×22), `Cont 212` (19×23), `Cont 2131` (51×23), `Cont 2132` (633×24 — contains `#NAME?` error cell!), `Cont 2133` (55×23), `Cont 214` (308×25)
  - **Main "Ob inv" sheets** (same template, **shifted 2 columns right** — Col C = `Nr. crt.`):
    - `Ob inv` (3,635×26)
    - `Ob inv (2)` (3,585×26)
  - **Auxiliary / scratch sheets:** `NR MF` (38×5), `Model` (44×15), `FARA NUMAR` (35×13), `Sheet1` (69×13), `Sheet2` (178×20), `Sheet3` (87×21), `Sheet4` (42×6)
- **Key columns:** `Denumirea bunurilor inventariate`, `Codul sau nr. de inventar`, `Utilizator`, `U/M`, `Cantitati` (`Faptice`/`Scriptice`), `Pret unitar`, `Valoarea contabila` (`Valoarea`), `Valoarea de inventar`, `Functional`/`Nefunctional`, `Cont`, `Locatia`
- **Gotchas:** Inconsistent spacing in inventory numbers (`MF 970` vs `MF974`), multi-row headers, `Ob inv` shifted right by 2 cols, `#NAME?` formula error in `Cont 2132` col 22.

## File B: `TABEL    2.xls`
- **Format / Size:** `.xls` (BIFF8), ~2.18 MB
- **1 sheet:** `Sheet` (4,768×46) — export from asset/RFID tracking app
- **Headers:** Row 1 = section banners; Row 2 = actual column headers
- **Key columns:** `Name`, `Inventory number`, `Serial number`, `Număr RFID`, `Acquisition price`, `Cantitate`, `Utilizartor` *(sic)*, `Tip` (e.g., `Obiect de inventar`), `Cont`, `Activ`, `Functionala`/`Nefunctionala`, `Camera`, `Etaj`, `Locatie`
- **Gotchas:** Summary/footer rows at bottom (e.g., `CASARE`, `TOTAL-CASARE` with no inventory number).

## Cross-File Differences to Handle
- Completely different sheet counts (16 vs 1) and header rows/offsets.
- Different column names (Romanian accounting vs English/Romanian asset-app export).
- Non-item rows (headers, column-number rows `0..17`, totals/footers).
