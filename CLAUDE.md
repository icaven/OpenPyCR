# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

OpenPyCR is a Python 3 library and CLI client for controlling and monitoring an [OpenPCR](https://openpcr.org/) thermocycler device. It has no runtime dependencies beyond the Python standard library.

## Running the CLI

```bash
python openpycr.py status
python openpycr.py monitor
python openpycr.py sendstring 's=ACGTC&c=start&n=MyProgram&p=(35[20|95|Den][10|55|Ann][90|70|Ext])'
python openpycr.py sendprogram ExampleProgram
python openpycr.py sendprogram -          # read from stdin
python openpycr.py stop
python openpycr.py log <interval_secs> <file_or_->
python openpycr.py proghelp
```

The CLI requires a physical OpenPCR device mounted at `/media/$USER/OPENPCR/` (Linux default). Pass a custom path by instantiating `OpenPCR(devicepath=...)` directly.

## Architecture

- **`openpcrlib.py`** — the `OpenPCR` class; all device interaction lives here.
- **`openpycr.py`** — thin CLI wrapper; parses `argv` and calls `openpcrlib`.
- **`ncc` / `ncc.exe`** — pre-compiled "No Cache Cat" binaries from the original OpenPCR distribution. These are required to read `STATUS.TXT` because the OS caches the file and Python cannot bypass this cache natively. The Linux binary is invoked via `subprocess.check_output(["./ncc", ...])`, so the script must be run from the repo root.

## Device Communication Protocol

OpenPCR mounts as a USB mass-storage device. Two files matter:

- **`CONTROL.TXT`** — write a program string here to upload a new program.
- **`STATUS.TXT`** — read this (via `ncc`) to get device state.

Both files use an `&`-delimited `key=value` format (called "YAML" in the source, though it is not standard YAML). Example program string:

```
s=ACGTC&c=start&n=ProgramName&p=(35[20|95|Den][10|55|Ann][90|70|Ext])
```

`sendprogram()` automatically reads the current nonce (`d=`), increments it, injects it into the program string, and verifies delivery by re-reading the nonce after writing.

## Program Format Constraints

- Max 252 characters total
- Max 16 top-level steps, 20 cycles, 30 steps
- Lid temperature (`l=`) must be an integer (no decimals)
- Step format: `(repetitions[seconds|temp_C|label]...)`

## Instructions to LLMs

- Don't include a co-authorship statement.
- use PEP-8 formatting with a 100-character line limit.
