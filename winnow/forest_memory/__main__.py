import json
import sys
from contextlib import redirect_stdout

from .experiment import run

with redirect_stdout(sys.stderr):
    result = run()
print(json.dumps(result, indent=2, allow_nan=False))
