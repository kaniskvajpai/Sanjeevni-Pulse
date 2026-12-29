"""One command reproducible offline/online pipeline."""
import argparse,json
from .ingest import run as ingest
from .benchmark import run as benchmark
from .monitor import run as monitor
from .optimize import run as optimize
from .warehouse import run as warehouse
from .insights import run as sql
from .build_powerbi import run as bi

def main(offline=True):
    ingest(offline);r=benchmark(offline)
    monitor();optimize();w=warehouse();sql();bi()
    return {"selected_model":r["selected"],"historical_mae":r["periods"]["pre-pandemic holdout"]["model"]["mae"],"warehouse_rows":w}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--download-source",action="store_true")
    print(json.dumps(main(not p.parse_args().download_source),indent=2))
