"""Idempotent acquisition of pinned aggregate source files."""
import hashlib,json,os
from urllib.request import urlopen
from .data import ROOT,RAW
SOURCE_COMMIT="adbc301830469ac6d1315f4910c69ae8f3497692"
EXPECTED={
"Y_train.csv":"39f4cedf74df2b379f0ae8ed43837b66313f8580aa452a37395e3a50912c022a",
"Y_validation.csv":"e7232b420062823c0d70407a921de154867577010efd839ee49ed06ff4cfb318",
"Y_test.csv":"6b4a4ce0a8b3623a62d9d89ef29a072fb77831ce12fa39624a2e3603da9ef30f",
"Y_post-covid.csv":"eee9d957d32f8b313457368ee490cf4971a89aee7cf047fc53f58ce15a863755"}
def digest(b):return hashlib.sha256(b).hexdigest()
def run(offline=False):
    RAW.mkdir(parents=True,exist_ok=True)
    for name,sha in EXPECTED.items():
        p=RAW/name
        if p.exists():
            if digest(p.read_bytes())!=sha:raise ValueError(f"Unverified source {name}; preserve it separately and restore the pinned data.")
            continue
        if offline:raise FileNotFoundError(p)
        url=f"https://raw.githubusercontent.com/complexParide/son_espases/{SOURCE_COMMIT}/{name}"
        with urlopen(url,timeout=60)as res: payload=res.read()
        if digest(payload)!=sha:raise ValueError(f"Download checksum failed for {name}")
        tmp=p.with_suffix(".tmp");tmp.write_bytes(payload);os.replace(tmp,p)
    return {"source_commit":SOURCE_COMMIT,"sha256":EXPECTED}
if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser();p.add_argument("--offline",action="store_true")
    print(json.dumps(run(p.parse_args().offline),indent=2))
