"""List entries that WordNet 3.0 spells only with uppercase letters.

Input: the official WordNet 3.0 dict directory. License: data/wordnet/LICENSE.
"""
import argparse
import re
from pathlib import Path

def case_only_entries(dictionary: Path) -> list[str]:
    lowercase, uppercase = set(), set()
    for part in ("noun", "verb", "adj", "adv"):
        with (dictionary / f"data.{part}").open(encoding="ascii") as source:
            for line in source:
                if not re.match(r"^\d{8} ", line):
                    continue
                fields = line.split("|", 1)[0].split()
                for i in range(4, 4 + int(fields[3], 16) * 2, 2):
                    lemma = re.sub(r"\((?:a|p|ip)\)$", "", fields[i])
                    if re.fullmatch(r"[A-Za-z][A-Za-z'-]*", lemma):
                        (lowercase if lemma.islower() else uppercase).add(lemma.lower())
    return sorted(uppercase - lowercase)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dictionary", type=Path)
    args = parser.parse_args()
    print("# WordNet 3.0 case-only lemmas; see data/wordnet/LICENSE.")
    print(*case_only_entries(args.dictionary), sep="\n")
