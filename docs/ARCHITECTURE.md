# TurboFetch Architecture

This document describes the system design of TurboFetch for portfolio and interview discussions.

## Component diagram

```mermaid
flowchart TB
    subgraph CLI["Presentation"]
        APP[app.py]
    end

    subgraph Core["Application Core"]
        DM[DownloadManager]
        CFG[AppConfig]
        RPT[DownloadReport]
    end

    subgraph Download["Download Layer"]
        DW[DownloadWorker]
        CH[Chunk]
        PT[ProgressTracker]
        MC[MetricsCollector]
        RC[RetryCounter]
        SP[stream_pipeline]
    end

    subgraph Network["Network Layer"]
        UV[URLValidator]
        HC[HTTPClient]
    end

    subgraph Storage["Storage Layer"]
        FM[FileManager]
        RM[ResumeManager]
        DV[DownloadValidator]
    end

    subgraph Utils["Cross-cutting"]
        LOG[Logger]
        RET[retry_with_backoff]
        EX[exceptions]
    end

    APP --> DM
    APP --> CFG
    DM --> UV
    DM --> HC
    DM --> FM
    DM --> DV
    DM --> RM
    DM --> DW
    DM --> RPT
    DM --> LOG
    DW --> HC
    DW --> FM
    DW --> RM
    DW --> PT
    DW --> MC
    DW --> RC
    DW --> SP
    DW --> RET
    FM --> EX
    HC --> EX
```

## Class diagram

```mermaid
classDiagram
    class DownloadManager {
        +download(url, output_path) DownloadResult
    }
    class DownloadWorker {
        +run()
    }
    class HTTPClient {
        +fetch_metadata(url) FileMetadata
        +stream_range_download(url, start, end)
        +stream_download(url)
    }
    class FileManager {
        +write_stream(destination, stream)
        +merge_part_files(destination, chunks, parts)
    }
    class ProgressTracker {
        +report(chunk_index, bytes)
        +set_thread_status(index, status)
    }
    class Chunk {
        +split_file(size, n) list~Chunk~
    }
    class DownloadReport {
        +format_text() str
        +format_json() str
    }
    class MetricsCollector {
        +record_bytes(n)
        +finish(total) PerformanceMetrics
    }

    DownloadManager --> DownloadWorker
    DownloadManager --> HTTPClient
    DownloadManager --> FileManager
    DownloadManager --> ProgressTracker
    DownloadManager --> DownloadReport
    DownloadWorker --> HTTPClient
    DownloadWorker --> FileManager
    DownloadWorker --> ProgressTracker
    DownloadManager --> Chunk
```

## Sequence diagram (multi-threaded download)

```mermaid
sequenceDiagram
    actor User
    participant CLI as app.py
    participant DM as DownloadManager
    participant HC as HTTPClient
    participant EX as ThreadPoolExecutor
    participant W as DownloadWorker
    participant FM as FileManager
    participant DV as DownloadValidator

    User->>CLI: --url --threads --output
    CLI->>DM: download(url)
    DM->>HC: fetch_metadata (HEAD)
    HC-->>DM: FileMetadata
    DM->>DM: Chunk.split_file()
    DM->>EX: submit workers

    par Worker 0..N
        EX->>W: run()
        W->>HC: stream_range_download
        HC-->>W: byte stream
        W->>FM: write_stream (.partN)
    end

    EX-->>DM: all complete
    DM->>DV: validate_part_files
    DM->>FM: merge_part_files
    DM->>DV: validate_file_size
    DM->>FM: delete_part_files
    DM-->>CLI: DownloadResult + DownloadReport
    CLI-->>User: formatted report
```

## Thread lifecycle

```mermaid
stateDiagram-v2
    [*] --> Pending: worker submitted
    Pending --> Skipped: part file complete (resume)
    Pending --> Active: network download starts
    Active --> Active: bytes written + progress updated
    Active --> Retrying: transient network error
    Retrying --> Active: backoff retry succeeds
    Retrying --> Failed: max retries exceeded
    Active --> Complete: chunk size verified
    Skipped --> [*]
    Complete --> [*]
    Failed --> [*]
```

| State | Description |
|-------|-------------|
| **Pending** | Worker queued, not yet started |
| **Active** | HTTP Range stream open, writing to `.partN` |
| **Retrying** | Transient failure; exponential backoff before retry |
| **Skipped** | Resume detected a complete chunk |
| **Complete** | Part file matches expected chunk size |
| **Failed** | Non-recoverable error after retries |

## Design principles

| Principle | How it is applied |
|-----------|-------------------|
| **SOLID** | Single-responsibility modules; `DownloadManager` orchestrates via DI |
| **DRY** | `ResumeManager.plan_chunk_download`, `track_byte_stream`, shared retry |
| **KISS** | Standard library threading + requests; no custom HTTP stack |
| **Clean Code** | Typed dataclasses, explicit exceptions, buffered streaming I/O |

## Error handling

| Scenario | Exception | Retry? |
|----------|-----------|--------|
| Invalid URL | `InvalidURLError` | No |
| Server 503/502/504 | `ServerUnavailableError` | Yes |
| Connection timeout | `NetworkError` | Yes |
| Disk full | `DiskFullError` | No |
| Permission denied | `PermissionDeniedError` | No |
| Incomplete file | `IncompleteDownloadError` | No |
| User Ctrl+C | `DownloadCancelledError` | No (part files kept) |

## Memory model

All network and disk operations use fixed-size buffers (`buffer_size`, `merge_buffer_size`). The full file is never loaded into RAM.
