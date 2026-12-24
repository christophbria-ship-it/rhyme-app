import copy
from dictionary_codec import encode_dictionary_phones


def test_codec_preserves_reading_order_and_all_nonphonetic_fields():
    original=[["row",1,4.2,"n,v","R OW1|R AW1",0],
              ["does",1,4.7,"v","D AH1 Z|D IH0 Z|D OW1 Z",0],
              ["vowelless",1,2,"n","SH",1]]
    rows=copy.deepcopy(original)
    codes=encode_dictionary_phones(rows)
    repeat=copy.deepcopy(original)
    assert encode_dictionary_phones(repeat)==codes and repeat==rows
    assert " " not in codes and "|" not in codes
    for row in rows:
        row[4]="|".join(" ".join(codes[c] for c in r) for r in row[4].split("|"))
    assert rows==original
