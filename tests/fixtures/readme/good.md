# fastcsv

[![CI](https://github.com/example/fastcsv/actions/workflows/ci.yml/badge.svg)](https://github.com/example/fastcsv/actions)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

fastcsv is a streaming CSV parser for Python that validates rows against a schema while it
reads, so you can load multi-gigabyte files with constant memory.

## Installation

```bash
pip install fastcsv
```

## Usage

```python
import fastcsv

for row in fastcsv.read("orders.csv", schema={"id": int}):
    print(row["id"])
```

## Getting help

Open an [issue](https://github.com/example/fastcsv/issues).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)
