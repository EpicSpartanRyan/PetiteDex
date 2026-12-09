import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
from mangum import Mangum

from main import create_app

# Vercel runs with lifespan="off": the lifespan protocol never runs, so
# the app is built without any lifespan dependency (see create_app).
handler = Mangum(create_app(lifespan_off=True), lifespan="off")
