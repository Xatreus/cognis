"""Write the local behavioral and mocked adapter measurements as JSON."""

import argparse
import asyncio
import json
from pathlib import Path

from app.inference.benchmark import benchmark


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    options = parser.parse_args()
    data = json.dumps(asyncio.run(benchmark()), indent=2)
    if options.output:
        options.output.write_text(data + "\n", encoding="utf-8")
    else:
        print(data)


if __name__ == "__main__":
    main()
