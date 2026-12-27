"""Prepare an isolated, nonproduction short-pronunciation sharing experiment."""
import argparse
from pathlib import Path

OLD = """  function decode(reading){
    const ph=new Array(reading.length);
    for(let i=0;i<ph.length;i++)ph[i]=man.phones[reading[i]];
    return ph;
  }"""
NEW = """  // Experiment: reuse short, immutable homophone arrays during construction.
  // The temporary map is discarded as soon as the completed index is built.
  const shortReadings=new Map();
  function decode(reading){
    const small=reading.length<=4;
    if(small){const existing=shortReadings.get(reading);if(existing)return existing}
    const ph=new Array(reading.length);
    for(let i=0;i<ph.length;i++)ph[i]=man.phones[reading[i]];
    if(small){Object.freeze(ph);shortReadings.set(reading,ph)}
    return ph;
  }"""


def prepare(site: Path, output: Path):
    site, output = site.resolve(), output.resolve()
    if output.exists() or site in output.parents:
        raise ValueError("Audit destination must be a new directory outside source")
    output.mkdir(parents=True)
    for scope in ("", "phone"):
        source, target = site / scope, output / scope
        target.mkdir(exist_ok=True)
        for entry in source.iterdir():
            if entry.name in ("api-shim.js", "phone"):
                continue
            (target / entry.name).symlink_to(entry, target_is_directory=entry.is_dir())
        path = target / "api-shim.js"
        text = (source / "api-shim.js").read_text()
        if text.count(OLD) != 1 or text.count("  suffixIndexes.clear();") != 1:
            raise ValueError(f"Missing or ambiguous candidate anchor: {path}")
        path.write_text(text.replace(OLD, NEW).replace(
            "  suffixIndexes.clear();", "  suffixIndexes.clear();shortReadings.clear();"
        ))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    prepare(args.site, args.output)
