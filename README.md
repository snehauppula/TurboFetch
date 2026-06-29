# TurboFetch

Production-ready multi-threaded HTTP file downloader — a portfolio project demonstrating networking, concurrency, synchronization, file I/O, and clean backend architecture.

## Highlights for interviews

- **HTTP Range requests** for parallel chunk downloads
- **ThreadPoolExecutor** with per-chunk workers and thread-safe progress
- **Resume** from partial `.partN` files without restarting completed chunks
- **Retry with exponential backoff** for transient network failures only
- **Structured download report** with speed, thread count, and retry stats
- **Layered architecture** with SOLID / DRY / KISS principles

## Quick start

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt

python app.py --url https://proof.ovh.net/files/10Mb.dat --threads 4 --output ./downloads/
```

## Install as package

```bash
pip install -e ".[dev]"
turbofetch --url https://example.com/file.zip --threads 4 --resume
```

## CLI

```bash
python app.py \
  --url https://example.com/large.iso \
  --threads 8 \
  --output ./downloads/ \
  --resume \
  --debug \
  --log-file ./logs/turbofetch.log \
  --report-json ./report.json
```

| Flag | Description |
|------|-------------|
| `--url` | Download URL (required) |
| `--threads` | Parallel workers (default: 4) |
| `--output` | Output file or directory |
| `--resume` / `--no-resume` | Resume partial downloads |
| `--debug` | DEBUG logging |
| `--report-json` | Save structured JSON report |

## Architecture

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for:

- Component diagram
- Class diagram
- Sequence diagram
- Thread lifecycle
- Error handling matrix

## Project structure

```
turbofetch/
├── app.py                    # CLI
├── config.py                 # All configuration
├── downloader/               # Orchestration, workers, progress, reports
├── network/                  # HTTP client, URL validation
├── storage/                  # File I/O, resume, validation
├── utils/                    # Logging, retry, exceptions
└── tests/                    # pytest suite (50+ tests)
```

## Testing

```bash
pytest turbofetch/tests -v
pytest turbofetch/tests --cov=turbofetch
```

## Exit codes

| Code | Meaning |
|------|---------|
| 0 | Success |
| 1 | General error |
| 2 | Disk full |
| 3 | Permission denied |
| 4 | Server unavailable |
| 130 | Cancelled (Ctrl+C) |

## License

MIT
