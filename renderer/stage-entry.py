"""Bind a single candidate using exactly the digests used by admission/promotion."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from admission.store import bind, encoded, load, local

descriptor=load(local(sys.argv[1]))
bound=bind(descriptor.get("entry",descriptor))
sys.stdout.buffer.write(encoded(bound))
