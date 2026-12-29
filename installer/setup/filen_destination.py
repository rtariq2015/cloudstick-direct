"""Saved Filen folders use one to eight safe, nonempty ASCII components."""
import re

COMPONENT_LIMIT = 64
DEPTH_LIMIT = 8
DESTINATION_LIMIT = DEPTH_LIMIT * (1 + COMPONENT_LIMIT)
DESTINATION = re.compile(rf"(?:/[A-Za-z0-9_-]{{1,{COMPONENT_LIMIT}}}){{1,{DEPTH_LIMIT}}}")
