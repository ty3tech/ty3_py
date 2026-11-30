# ty3

A small Python utilities library for bootstrapping apps and scripts: file system access, logging, events, environment and config loading, timers, and process running.

ty3 exists so that every project starts from the same basic systems instead of rewriting them. It is deliberately system-agnostic. Nothing in it should assume a particular platform, device or application; code that does belongs in a platform library that builds on this one.

## Design

- **Common, not clever.** A utility belongs here if many unrelated apps and scripts would use it and it makes few assumptions about them.
- **No platform code.** Anything specific to Raspberry Pi, Windows, Linux or a particular piece of hardware goes in its own library, which depends on ty3. The dependency never points the other way.
- **One namespace.** Platform libraries install into the same `ty3` package, so they read as parts of one ecosystem: `ty3.fs` comes from this library and `ty3.pi` from the Raspberry Pi one.

| Library | Provides | Contents |
|---|---|---|
| ty3 (this repository) | `ty3.*` | Core utilities |
| [ty3_pi](https://github.com/tye-begotten/ty3_pi) | `ty3.pi.*` | Raspberry Pi GPIO, sensors, ADC, UART, camera, LED pixels |

## Modules

Some modules are far more developed than others. The table is ordered roughly by maturity.

| Module | What it provides |
|---|---|
| `ty3.fs` | `PathNode`, a path object with reading, writing, copying, moving, listing, filtering, sorting, walking, checksums and rolling files. The most complete module. |
| `ty3.log` | Levelled console logging (`verbose`, `info`, `warn`, `error`) with ANSI colours and themes, exception and stack-trace printing, and `LogWriter` for per-component loggers. |
| `ty3.events` | `Event` and `EventManager` for publish/subscribe, with subscriber tracking, suppression and an async variant. |
| `ty3.env`, `ty3.config` | `Envars`, a typed reader for `.env` files (`get_int`, `get_bool`, `get_float`, `get_enum`, `get_file`), and `AppSettings` for JSON settings. |
| `ty3.time` | `TimedAction` for interval and repeat scheduling in an update loop, `Stopwatch`, and unit helpers. |
| `ty3.types` | `IDisposable` and `IAsyncDisposable` for context-managed cleanup, `AutoEnum`, object `describe` and `clone`, and common exception types. |
| `ty3.proc` | `Proc`, `run_proc` and `run_proc_async` for running external commands with captured, logged output. |
| `ty3.cli`, `ty3.apps`, `ty3.app`, `ty3.args` | An application base class, a command-based CLI app, and argument helpers. |
| `ty3.linq` | `first`, `last`, `where`, `select`, `any`, `flatten` and `foreach` over iterables. |
| `ty3.gen` | File templates and a small code generator for C-style source. |
| `ty3.math`, `ty3.text`, `ty3.hash` | Small helpers such as `clamp`, `avg` and `is_null_or_empty`. |
| `ty3.db`, `ty3.comm` | Early MySQL and AWS helpers. Experimental. |

## Examples

### File system

```python
from ty3.fs import path, PathFilter, PathFilterTypes, PathSort

root = path(".")
logs = root["logs"]              # index a directory to get a child path
logs.mkdir()

f = logs["app.log"]
f.write_text("started\n")
f.append("ready\n")
f.read_lines(strip_newlines=True)   # ['started', 'ready']
f.name, f.ext, f.parent.name        # ('app.log', '.log', 'logs')

# every .log file under root, newest first
recent = root.list(
    filters=PathFilter(PathFilterTypes.EXT, ".log"),
    sort=PathSort(PathFilterTypes.MODIFIED, ascending=False),
    recursive=True,
)

for node in root.walk():
    print(node.depth, node.path.name)

f.copy_to(logs["app.bak"])
```

### Logging

```python
from ty3.log import info, warn, error

info("starting up")
warn("config file not found, using defaults")

try:
    connect()
except Exception as ex:
    error("could not connect", ex)   # prints the message, the exception and the stack
```

### Events

```python
from ty3.events import Event, EventManager

volume_changed = Event("volume_changed")
volume_changed.on(lambda e: print(e.get("volume"), "from", e.source))
volume_changed.emit(volume=42, source="knob")

# or route several events by id through one manager
events = EventManager()
events.on("mute", lambda e: print("muted:", e.get("muted")))
events.emit("mute", muted=True)
```

Handlers receive an `EventArgs` carrying the event id, source, timestamp and any arguments passed to `emit`.

### Environment

```python
from ty3.env import Envars

env = Envars("app.env")              # also copies the values into os.environ
pin = env.get_int("PIN_VOLUME_A")
debug = env.get_bool("DEBUG", default=False)
rate = env.get_float("PING_INTERVAL", default=5.0)
```

### Timers

```python
from ty3.time import TimedAction, Stopwatch

ping = TimedAction(send_ping, 5.0)            # every 5 seconds
timeout = Stopwatch(duration=30.0, auto_start=True)
timeout.on_finished.on(lambda e: print("timed out"))

while running:
    ping.update()
    timeout.update()
```

## Installation

```bash
git clone git@github.com:tye-begotten/ty3_py.git
pip install ./ty3_py
```

Requires Python 3.11 or newer. `pathvalidate` is installed automatically. Some modules need further packages, which are only imported when you use that module:

| Module | Needs |
|---|---|
| `ty3.env`, `ty3.config` | `python-dotenv` |
| `ty3.app` | `capturer` |
| `ty3.db` | `mysql-connector-python` |
| `ty3.comm` | `boto3` |

## Adding a platform library

1. Create a separate repository and distribution, for example `ty3_pi`.
2. Put its code under `src/ty3/<name>/`, so that it imports as `ty3.<name>`.
3. Use `find_namespace_packages(where="src")` in its `setup.py`, and do not add a `src/ty3/__init__.py`.
4. Depend on ty3; never import a platform library from ty3.

## Status

This is a personal library that grows as projects need it. `fs`, `log`, `events`, `env` and `time` are in regular use; the modules marked experimental are incomplete, and APIs may change without notice.
