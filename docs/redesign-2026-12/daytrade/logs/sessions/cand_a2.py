"""Family A, form 2: names that fell hard intraday on a day when many did; opening limit buy below the close
on the next day; sell at the target, otherwise at the close of the last day."""
from dtlab.sim import Exec

NAME = "A2_crowded_intraday_drop"
FAMILY = "A"
PARAMS = {"drop": -0.06, "crowd": 12, "off": -0.02, "target": 0.04, "max_days": 3, "slots": 20}


def make(p):
    def sig(F):
        m = (F.intra <= p["drop"]) & F.universe()
        m = m & F.day(m.sum(axis=1) >= p["crowd"])
        return m, -F.intra
    return dict(sig=sig, ex=Exec("loo", off=p["off"], target=p["target"], stop=None, max_days=p["max_days"]), slots=p["slots"])
