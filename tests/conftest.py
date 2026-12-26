import os
import sys
import pathlib
import tempfile

ROOT = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

os.environ["TRACER_DATA_DIR"] = tempfile.mkdtemp(prefix="qps-tracer-test-")
os.environ["RATE_LIMIT_PER_MINUTE"] = "1000"
os.environ["TOKEN_PEPPER"] = "test-pepper"
