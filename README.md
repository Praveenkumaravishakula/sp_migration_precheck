# sp-migration-precheck (`spcheck`)

Command-line pre-check for SharePoint Online migrations (for example, restructuring a folder tree into
libraries). Give it a file inventory, or point it at a folder, and it reports what is likely to fail or
cause trouble **before** you migrate. Zero runtime dependencies, Python 3.10+.

It never connects to SharePoint and never changes, moves or renames any file. It only reads an inventory.

## Install
```
python -m venv venv
venv\Scripts\Activate.ps1          (source venv/bin/activate on macOS/Linux)
pip install -e ".[dev]"
```
Run these in the folder that contains `pyproject.toml`.

## Quick demo
```
spcheck --csv sample_data/items.csv --base-length 60 --out report.html --open
```
The errors you see in the demo are intentional: `sample_data/items.csv` is made-up data with bad names,
a long path and a duplicate, so every rule has something to find.

## Using it on a real migration

### 1. Build the inventory
- **Local, mapped or synced folder** (file share, OneDrive/SharePoint sync folder):
  `spcheck --scan "D:\Share\Policies" ...` reads names and sizes directly.
- **Anything else** (an export from another system, a third-party scan): make a CSV with these columns
  and use `--csv`:

  | column | meaning |
  |---|---|
  | `path` | path relative to the library root, e.g. `HR/Leave/Policy.docx` |
  | `size_bytes` | size in bytes (0 for folders) |
  | `type` | `file` or `folder` (optional) |

### 2. Work out `--base-length` for each destination
SharePoint's path limit counts the whole URL path, including site and library, not only your folders.
Use the characters the destination adds in front of your relative path:
```
len("/sites/Policies/Shared Documents")     ->  32
```
In PowerShell: `"/sites/Policies/Shared Documents".Length`. If you are splitting folders into several
new libraries, run the check once per target library, using each library's own name length.

### 3. Run and read the report
```
spcheck --scan "D:\Share\Policies" --base-length 32 --out policies-report.html --open
```
The HTML report is a single file with a summary and a table you can filter by severity and rule, and search.
Use `--out report.csv` if you prefer Excel. Use `--rules path_length invalid_names` to run only some checks.

- **error**: will be blocked or will fail in SharePoint Online. Fix before migrating.
- **warning**: allowed, but risky or worth deciding on (very large files, very deep folders, paths close to the limit).

### 4. Fix, then re-run
Rename or shorten at the **source** (agree changes with the content owners), re-create the inventory, run
again, and repeat until there are 0 errors. Keep each report as a record of what was found and fixed.

### 5. Exit codes (for scripts and pipelines)
`0` no errors (warnings allowed), `1` errors found, `2` bad input (missing file, bad CSV).

## What it checks
| Rule | Checks |
|---|---|
| `path_length` | 400-character full path limit, plus a warning within 40 characters of it |
| `invalid_names` | illegal characters (`" * : < > ? / \ |`), leading/trailing space, trailing period, reserved names (`desktop.ini`, `.lock`, `CON`, `NUL`, `~$` temp files, `_vti_`) |
| `file_size` | over 250 GB error, over 2 GB warning |
| `case_duplicates` | names that differ only by letter case inside the same folder |
| `folder_depth` | folders nested more than 8 levels |

## What it does NOT check (do these separately)
- Name length per segment (SharePoint limits a single file or folder name, around 255 characters)
- A top-level folder called `Forms` in a library (reserved by SharePoint)
- Blocked or unwanted file types, checked-out or locked files, file versions
- Permissions, sharing links, metadata, and who owns what
- Libraries with very many items in one flat list (the 5,000-item list view threshold matters if a
  folder-to-library split leaves a single large flat library)
- Whether the files were actually migrated correctly (compare item counts and spot-check after the run)

Think of it as a first filter alongside Microsoft's own migration tooling (such as SharePoint Migration
Tool or Migration Manager), not a replacement for it.

## Important before you rely on it
- **Verify the limits.** The rules reflect SharePoint Online restrictions as I know them. Microsoft changes
  them over time (for example, `#` and `%` in names are now allowed, so they are not flagged). Check the
  current "SharePoint limits" and "Invalid file names and file types" pages and edit the constants at the
  top of `src/spcheck/rules.py` if anything differs.
- **Very long Windows paths.** `--scan` may fail on folders deeper than Windows' 260-character path limit
  unless long paths are enabled. If it does, produce the inventory CSV another way and use `--csv`.
- **Client data.** An inventory and its report contain real file names and folder structure, which can be
  confidential. Keep client reports out of GitHub (add `*.csv`, `report.*` and `inventory*` to `.gitignore`)
  and follow the client's data-handling rules. Only commit the sample data.
- **Try it first** on a small folder, and compare a few results with what you see by hand.

## Add your own rule
Write a generator function in `src/spcheck/rules.py` and decorate it with `@rule`:
```python
@rule
def no_zip_files(items, base_length):
    for it in items:
        if it.name.lower().endswith(".zip"):
            yield Issue("no_zip_files", Severity.WARNING, it.path, "Zip files should be extracted before migration.")
```
It is picked up automatically, appears in `--rules`, and shows in the report.

## Tests
```
pytest
```

## Ideas to extend
Per-segment name length rule, `Forms` and blocked-extension rules, a rename-suggestion mode, a Microsoft
Graph loader that builds the inventory straight from a source library, and a small browser upload page.
