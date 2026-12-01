"""python -m tariffatlas  ->  http://127.0.0.1:5000"""
import argparse

from .web import create_app

parser = argparse.ArgumentParser(prog="tariffatlas")
parser.add_argument("--port", type=int, default=5000)
create_app().run(host="127.0.0.1", port=parser.parse_args().port)
