"""Each SNR of a traceroute belongs to the node that measured it, or is left out."""

import pytest

from meshtastic.protobuf.mesh_pb2 import RouteDiscovery
from meshview.traceroute import snr_paths, way


def entry(path, snr, complete):
    return {"path": path, "snr": snr, "complete": complete}


def test_a_way_that_arrived():
    assert way(1, 9, [2, 3], [25, -14, 38], 5) == entry([1, 2, 3, 9], [None, 6.25, -3.5, 9.5], True)
    assert way(1, 9, [], [-47], 5) == entry([1, 9], [None, -11.75], True)


def test_a_way_still_going():
    assert way(1, 9, [2, 3], [25, -14], 3) == entry([1, 2, 3], [None, 6.25, -3.5], False)


@pytest.mark.parametrize(
    ("snr", "gateway"),
    [
        ([25, -14], 7),  # the reporting gateway adds itself last, so something is missing here
        ([25, -14], None),
        ([25], 3),
        ([], 3),
        ([1, 2, 3, 4], 3),
        ([1] * 500, 3),
    ],
)
def test_values_that_do_not_fit_are_left_out(snr, gateway):
    assert way(1, 9, [2, 3], snr, gateway) == entry([1, 2, 3], [None] * 3, False)
    assert way(1, 9, [2, 3], snr, gateway, reached=True) == entry([1, 2, 3, 9], [None] * 4, True)


@pytest.mark.parametrize(
    ("value", "shown"),
    [
        (-128, None),  # the firmware's "unknown"
        (-129, None),
        (128, None),
        (2**31 - 1, None),
        (-127, -31.75),
        (127, 31.75),
        (0, 0),
    ],
)
def test_unknown_and_impossible_values(value, shown):
    assert way(1, 9, [], [value], 9)["snr"] == [None, shown]


def test_no_way():
    assert way(1, 9, [], [], 1) is None  # the sender's own report
    assert way(None, 9, [2], [4], 2) is None
    assert way(1, None, [2], [4, 4], 2) is None


def answer(gateway, route=(2,), snr_towards=(4, 8), route_back=(), snr_back=()):
    """A report of the answer that node 9 sent to node 1."""
    message = RouteDiscovery(
        route=route, snr_towards=snr_towards, route_back=route_back, snr_back=snr_back
    )
    return message, True, gateway


def question(gateway, route, snr_towards, **back):
    """A report of the question that node 1 sent to node 9."""
    return RouteDiscovery(route=route, snr_towards=snr_towards, **back), False, gateway


def test_an_answer_has_both_ways():
    reports = [
        answer(3, route_back=[3], snr_back=[12]),
        answer(4, route_back=[4], snr_back=[20]),
        answer(1, route_back=[3], snr_back=[12, 16]),
        answer(9),  # the target reports its own answer
    ]
    assert snr_paths(9, 1, reports) == {
        "forward": [entry([1, 2, 9], [None, 1, 2], True)],
        "reverse": [
            entry([9, 3], [None, 3], False),
            entry([9, 4], [None, 5], False),
            entry([9, 3, 1], [None, 3, 4], True),
        ],
    }


def test_a_question_has_only_the_way_there():
    reports = [
        question(3, [2, 3], [4, 8], route_back=[7], snr_back=[4, 4]),
        question(9, [2, 3], [4, 8, 12]),
        question(1, [], []),
    ]
    assert snr_paths(1, 9, reports) == {
        "forward": [
            entry([1, 2, 3], [None, 1, 2], False),
            entry([1, 2, 3, 9], [None, 1, 2, 3], True),
        ],
        "reverse": [],
    }


def test_reports_of_the_same_way_fill_each_other():
    reports = [
        question(3, [2, 3], [-128, 16]),
        question(3, [2, 3], [8, 20]),
        question(3, [2, 3], [12]),
    ]
    assert snr_paths(1, 9, reports)["forward"] == [entry([1, 2, 3], [None, 2, 4], False)]


def test_reports_that_disagree_stay_apart():
    reports = [answer(1, route=[2], snr_towards=[4, 8]), answer(1, route=[4], snr_towards=[40, 44])]
    assert snr_paths(9, 1, reports)["forward"] == [
        entry([1, 2, 9], [None, 1, 2], True),
        entry([1, 4, 9], [None, 10, 11], True),
    ]


def test_eight_hops():
    hops = list(range(11, 19))
    full = snr_paths(9, 1, [answer(1, route=hops, snr_towards=[4] * 9)])["forward"]
    assert full == [entry([1, *hops, 9], [None] + [1] * 9, True)]
    # The firmware stores eight values at most, so the last one is missing: as the app, show none.
    cut = snr_paths(9, 1, [answer(1, route=hops, snr_towards=[4] * 8)])["forward"]
    assert cut == [entry([1, *hops, 9], [None] * 10, True)]
