"""Reference values for the shipped questions, separate from bank construction."""

from fractions import Fraction as F

from mathcoach import engine
from mathcoach.graph import Graph

# Each pair checks the final answer and the intermediate quantity in stage order.
KEYS = {
    "quadratic": "3,2 2,3 4,1 1,-2 -2,4 5,-3 -2,3 -4,-1 2,5 -4,3 -1,6 16,4",
    "derivative": "4,-3 6,-5 2,-1 8,-7 10,-9 12,-11 -686,7 -1024,8 -1458,9 2,-16 -2662,11 -11,2",
    "probability": "6/10,10 12/21,21 3/6,6 4/6,6 12/21,21 10/21,21 15/18,18 16/22,22 20/26,26 3/9,9 18/33,33 2/5,5",
    "vector": "-6,5 -12,10 -2,2 -8,5 -20,17 -6,10 4,5 9,6 9,7 0,4 16,9 5,0",
    "sequence": "13,2 22,3 16,2 26,3 96,2 162,3 126,2 205,3 160,2 253,3 198,2 306,3",
    "circle": "5,2 10,3 15,2 20,3 25,2 30,3 56,21 64,24 72,27 80,30 88,33 96,36",
    "trig": "4/5,16/25 -4/5,16/25 12/13,144/169 -12/13,144/169 15/17,225/289 -15/17,225/289 336/625,24/25 -336/625,-24/25 1681/841,21/29 1/841,-21/29 840/1369,35/37 -840/1369,-35/37",
    "log": "10,1 65,1 11,2 66,2 12,3 67,3 5,-5 5,-12 6,-4 6,-11 7,-3 7,-10",
}

PROBES = {
    "quadratic.expand": "6 -10",
    "quadratic.square": "-15 -7",
    "quadratic.range": "7 2",
    "quadratic.bound": "4 5",
    "derivative.power": "12 -4",
    "derivative.zero": "4 2",
    "derivative.sign": "-1 1",
    "derivative.extreme": "18 -16",
    "probability.count": "10 28",
    "probability.ratio": "1/2 2/5",
    "probability.conditional": "2/3 1/4",
    "vector.coords": "4 -6",
    "vector.dot": "-5 -2",
    "vector.length": "9 25",
    "sequence.diff": "4 -2",
    "sequence.term": "-5 29",
    "sequence.sum": "80 15",
    "circle.radius": "7 9",
    "circle.distance": "5 6",
    "circle.chord": "6 24",
    "trig.sign": "-1 -1",
    "trig.identity": "-4/5 -12/13",
    "trig.double": "-1/2 4/3",
    "log.domain": "5 4",
    "log.rule": "3 2",
    "log.check": "3 7",
}


def test_shipped_keys():
    expected = {}
    for target, entries in KEYS.items():
        for index, pair in enumerate(entries.split()):
            key = f"{target}-{engine.STAGES[index // 2]}-{index % 2 + 1}"
            expected[key] = tuple(map(F, pair.split(",")))
    assert set(expected) == set(engine.PROBLEMS)
    for key, p in engine.PROBLEMS.items():
        assert (F(p["answer"][0]), F(p["check"][0])) == expected[key], key


def test_concept_keys():
    g = Graph()
    assert set(g.nodes) == set(PROBES)
    for k, answers in PROBES.items():
        assert [F(q["answer"]) for q in g.bank[k]] == [F(x) for x in answers.split()], k
