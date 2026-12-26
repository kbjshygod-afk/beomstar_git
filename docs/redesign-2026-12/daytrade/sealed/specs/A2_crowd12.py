"""Family A candidate: names that fell hard intraday on a day when many did; opening limit buy below the
close on the next trading day; sell at the target, otherwise at the close of the last holding day.

Signal day t (after the close): ordinary shares of the floor universe whose close is at least 6% below
their open, on days when at least `crowd` such names exist. Orders for day t+1: opening-auction limit buy
at 2% below the close of day t, at most `slots` names (largest intraday drop first), each 1/slots of
equity. Exit: limit sell 4% above the entry price; if it has not filled, sell at the close of holding day 3.
No stop. Train-panel selection: sessions s02-s09 under ../../logs/sessions.
"""
from dtlab.sim import Exec

NAME = "A2_crowd12"
FAMILY = "A"
PARAMS = {"drop": -0.06, "crowd": 12, "off": -0.02, "target": 0.04, "max_days": 3, "slots": 20}


def make(p):
    def sig(F):
        m = (F.intra <= p["drop"]) & F.universe()
        m = m & F.day(m.sum(axis=1) >= p["crowd"])
        return m, -F.intra
    return dict(sig=sig, ex=Exec("loo", off=p["off"], target=p["target"], stop=None, max_days=p["max_days"]), slots=p["slots"])
