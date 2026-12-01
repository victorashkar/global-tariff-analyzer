import json

import pytest

from tariffatlas.sources import worldbank


def test_missing_observations_are_dropped():
    text = json.dumps([{"pages": 1}, [
        {"countryiso3code": "CHN", "date": "2023", "value": 5.0},
        {"countryiso3code": "CHN", "date": "2024", "value": None}]])
    assert worldbank.parse(text) == {("CHN", 2023): 5.0}


def test_a_paged_answer_is_refused_rather_than_half_read():
    with pytest.raises(ValueError):
        worldbank.parse(json.dumps([{"pages": 3}, []]))
