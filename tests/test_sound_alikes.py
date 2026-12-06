"""Keep creative spellings separate from the actual rhyme engine."""
import shutil
import subprocess
from pathlib import Path

import pytest


def test_sound_alike_rules():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required for the sound-alike unit test")
    script = Path(__file__).resolve().parents[1] / "static" / "sound-alikes.js"
    subprocess.run([node, "-e", """
const assert = require('node:assert/strict');
const {suggest} = require(process.argv[1]);
const rhyme = (word, conf='dict') => ({word, conf, syllables:1, freq:4});
const result = {word:'night', known:true, pronunciations:['N AY1 T'],
  perfect:[rhyme('nite'),rhyme('light'),rhyme('height'),rhyme('sight')],
  near:[rhyme('fine')], slant:[rhyme('sly', 'g2p')]};
const copy=JSON.stringify(result), words=suggest(result);
assert.deepEqual(words[0], {text:'nyte',source:'night',tier:'query',kind:'alternate'});
assert.ok(words.some(x=>x.text==='syte'&&x.kind==='coined'));
assert.ok(!words.some(x=>['nite','heyte','sly'].includes(x.text)||x.source==='sly'));
assert.equal(words.length,new Set(words.map(x=>x.text)).size);
assert.ok(suggest(result,'near').every(x=>['query','near'].includes(x.tier)));
assert.equal(suggest(result,'all',1).length,1);
assert.equal(JSON.stringify(result),copy);
assert.deepEqual(suggest({word:'unverified',known:false,pronunciations:['N AY1 T']}),[]);
assert.deepEqual(suggest({word:'constructor',known:true,pronunciations:[]}),[]);
""", str(script)], check=True)
