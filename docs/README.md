# TurboFetch Documentation

Detailed documentation for the TurboFetch downloader. See the [root README](../README.md) for a quick start.

## Download workflow

1. **Validate** the URL (`URLValidator`)
2. **Probe** metadata with a HEAD request (`HTTPClient.fetch_metadata`)
3. **Choose strategy** — multi-thread if Range is supported, else single connection
4. **Split** the file into chunks (`Chunk.split_file`)
5. **Download** each chunk in parallel (`DownloadWorker` + `ThreadPoolExecutor`)
6. **Resume** partial `.partN` files when `--resume` is enabled
7. **Validate** part sizes before merge (`DownloadValidator`)
8. **Merge** parts sequentially into the final file (`FileManager`)
9. **Verify** final file size and report metrics

## Progress display

The interactive progress bar shows:

| Field | Source |
|-------|--------|
| Speed | tqdm rate (rolling average) |
| ETA | tqdm remaining time estimate |
| Downloaded MB | Custom postfix on total bar |
| Thread status | `T0:downloading T1:done …` per worker |

## Logging

- Console: INFO by default, DEBUG with `--debug`
- File: optional rotating logs via `--log-file` (default 5 MB × 3 backups)
- Events logged: chunk started/finished, retry, merge, errors, completion time

## Configuration

All tunables live in `turbofetch/config.py` (`AppConfig`). The CLI overrides these at runtime.

## Packaging

Install as a library or CLI tool:

```bash
pip install -e .
turbofetch --url https://example.com/file.bin --threads 4
```
