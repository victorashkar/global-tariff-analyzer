"""python -m tariffatlas  ->  http://127.0.0.1:5000

--host 0.0.0.0 makes it answer on every network address of the machine; the Docker image uses it, since a
container's own 127.0.0.1 cannot be reached from outside it."""
import argparse

from . import __version__

parser = argparse.ArgumentParser(prog="tariffatlas")
parser.add_argument("--host", default="127.0.0.1")
parser.add_argument("--port", type=int, default=5000)
parser.add_argument("--version", action="version", version="%(prog)s " + __version__)
arguments = parser.parse_args()

from .web import create_app  # noqa: E402  (imported after parsing, so --version does not load the data)

create_app().run(host=arguments.host, port=arguments.port)
