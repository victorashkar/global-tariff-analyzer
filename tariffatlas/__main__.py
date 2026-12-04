"""python -m tariffatlas  ->  http://127.0.0.1:5000"""
import argparse

from . import __version__

parser = argparse.ArgumentParser(prog="tariffatlas")
parser.add_argument("--port", type=int, default=5000)
parser.add_argument("--version", action="version", version="%(prog)s " + __version__)
port = parser.parse_args().port

from .web import create_app  # noqa: E402  (imported after parsing, so --version does not load the data)

create_app().run(host="127.0.0.1", port=port)
