"""fv2c with the class-interval certified head (scheme 1, the G7 DSE C08 hardware): G10 B8/B9 (ADR-0026)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))
import fv2c  # noqa: E402

sys.argv.append("--cert=1")
fv2c.main()
