"""Measure one local command; writes no source and starts no persistent processes."""
import json
import resource
import subprocess
import sys
import time

start = time.monotonic()
result = subprocess.run(sys.argv[1:], check=False)
print(json.dumps({'command': sys.argv[1:], 'exit': result.returncode,
                  'elapsed_seconds': time.monotonic() - start,
                  'child_peak_rss_kib': resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss}))
sys.exit(result.returncode)
