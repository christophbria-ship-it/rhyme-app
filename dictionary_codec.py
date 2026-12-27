"""Canonical compact, version-bound pronunciation codebook for static builds."""

ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz!#$%&()*+,-./:;<=>?@[]^_{}~"


def encode_dictionary_phones(rows):
    """Encode row pronunciation strings in place, returning code → phone.

    Sorting the actual inventory keeps output deterministic; the loader pins
    the exact codebook and integrity digests for the corresponding shards.
    """
    phones = sorted({phone for row in rows for phone in row[4].replace("|", " ").split()})
    if len(phones) > len(ALPHABET):
        raise ValueError("Dictionary phone codebook is full")
    codes = dict(zip(phones, ALPHABET))
    for row in rows:
        row[4] = "|".join("".join(codes[phone] for phone in reading.split()) for reading in row[4].split("|"))
    return {code: phone for phone, code in codes.items()}
