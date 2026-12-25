"""Run one bounded static test build and surface its first actionable failure."""
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import subprocess
import sys

MOCK_AI_URL="https://rhymer-ai.mock.invalid"
TIMEOUT_SECONDS=180
MAX_OUTPUT=8000

class StaticTestBuildError(RuntimeError):
    pass

def sanitized_tail(data):
    if data is None:
        return "(none)"
    if isinstance(data,bytes):
        data=data.decode("utf-8",errors="replace")
    # Output is from a controlled build with no user lyrics or live AI key.
    # Avoid leaking URL auth, query strings, or runner secret values on error.
    for key,value in os.environ.items():
        if len(value)>=8 and re.search(r"secret|token|password|credential|api.?key|authorization",key,re.I):
            data=data.replace(value,"[redacted]")
    data=re.sub(r"(https?://)[^\s/@]+:[^\s/@]+@",r"\1[redacted]@",data)
    data=re.sub(r"(https?://[^\s?'\"]+)\?[^\s'\"]+",r"\1?[redacted]",data)
    data=re.sub(r"(?im)^(\s*[^\n:=]*(?:password|secret|token|api.?key)\s*[=:]\s*)[^\r\n]+$",r"\1[redacted]",data)
    return data[-MAX_OUTPUT:] or "(none)"

def failure(root,reason,stdout=None,stderr=None):
    return StaticTestBuildError(
        f"{datetime.now(timezone.utc).isoformat()} ERROR static test build: {reason}\n"
        f"script={root/'build_static.py'} timeout={TIMEOUT_SECONDS}s Python={sys.version.split()[0]}\n"
        f"Build stdout (tail):\n{sanitized_tail(stdout)}\n"
        f"Build stderr (tail):\n{sanitized_tail(stderr)}"
    )

def build_static_for_tests(root):
    root=Path(root).resolve()
    try:
        result=subprocess.run([sys.executable,str(root/"build_static.py")],
                              cwd=root,env={**os.environ,"RHYMER_AI_URL":MOCK_AI_URL},
                              capture_output=True,text=True,errors="replace",timeout=TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired as error:
        raise failure(root,"timed out",error.stdout,error.stderr) from error
    except OSError as error:
        raise failure(root,f"{type(error).__name__}: {error}") from error
    if result.returncode:
        raise failure(root,f"exit status {result.returncode}",result.stdout,result.stderr)
    required=["index.html","sw.js","phone/index.html","phone/sw.js"]
    missing=[name for name in required if not (root/"site"/name).is_file()]
    if missing:
        raise failure(root,"successful process but missing required files: "+", ".join(missing),result.stdout,result.stderr)

def require_static_build(root):
    # A shared prerequisite failure invalidates every browser test. Fail once
    # with its exact diagnostics, not hundreds of derivative setup errors.
    import pytest
    try:
        build_static_for_tests(root)
    except StaticTestBuildError as error:
        pytest.exit(str(error),returncode=1)
