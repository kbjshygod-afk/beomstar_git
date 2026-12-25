"""Session 7: full train-gate report of the family A form 2 centre (diagnostic; a nomination runs it again)."""
import json, importlib.util
from labcommon import *
sp = importlib.util.spec_from_file_location("cand", HERE / (sys.argv[1] if len(sys.argv) > 1 else "cand_a2.py")); C = importlib.util.module_from_spec(sp); sp.loader.exec_module(C)
L = open_lab(C.FAMILY)
rep = gates.train_report(L, C.make, C.PARAMS, name=C.NAME, cuts=100)
out = HERE.parent / f"report-{C.NAME}.json"
json.dump(rep, open(out, "w"), indent=1, default=str, ensure_ascii=False)
print("gates", rep["gates"])
for k in ("plateau", "placebo", "staggered", "close_noise"):
    v = rep.get(k)
    print(k, json.dumps(v, default=str)[:1500] if v else v)
print({k: rep[k] for k in ("all_signals_mean_net_pct", "lcb_mean_net_pct", "lcb_cagr_base", "lcb_cagr_c2")})
