"""Private, bounded native Text-Fabric queries. Run in a disposable process."""
import contextlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

SPECS = {
    "cuc": ("DT-UCPH/cuc", "0.4.0", "4ae4c9312a161e938c9173c718d359d84721ca8c"),
    "bhsa": ("ETCBC/bhsa", "2021", "f69b43c53344ab42d3f62f1cb4088632da896d4d"),
    "peshitta": ("ETCBC/peshitta", "0.2", "9850f5addade26f681334aa475570bef9b0b440a"),
    "gothic": ("alexsosn/Gothic-TF", "ud-1.0", "710984b4a043c25c69e2f3187daebcb0918db230"),
    "dss": ("ETCBC/dss", "2.0.10", "10eef762bdad862305947e17e8c34b29c0a86604"),
    "sp": ("DT-UCPH/sp", "7.5.1", "eec6ab2249bea5a7e96a2e51c42de64fd0579f2a"),
    "extrabiblical": ("ETCBC/extrabiblical", "0.2", "9a56288e6777bad6328856acf055c780e65dd5d9"),
    "targum": ("ETCBC/targum", "0.1", "b57577486b80c438a898ee8a3597c7708d761d7b"),
    "syriac": ("ETCBC/syriac", "0.92", "0b6ded2b369c7d81589a98c92325290e24b20af6"),
}


def source(corpus):
    repo, version, revision = SPECS[corpus]
    license = {"gothic": "CC BY-NC-SA 3.0"}.get(corpus, "CC BY-NC 4.0")
    return dict(corpus=corpus, repository="https://github.com/" + repo, version=version,
                revision=revision, license=license, path="tf/" + version)


def acquire(corpus):
    spec = source(corpus)
    data_root = os.environ.get("AGORA_DATA_ROOT")
    cache = (Path(data_root) / "native-tf" if data_root else
             Path.home() / ".cache" / "agora-private-tf")
    cache.mkdir(parents=True, exist_ok=True)
    root = cache / spec["revision"]
    if root.exists() and not (root / "otype.tf").is_file():
        raise RuntimeError("Incomplete corpus cache; inspect storage before retrying")
    if not root.exists():
        with tempfile.TemporaryDirectory(dir=cache) as tmp:
            def git(*args):
                subprocess.run(["git", *args], cwd=tmp, check=True, timeout=130,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            git("init", "-q")
            git("remote", "add", "origin", spec["repository"] + ".git")
            git("config", "remote.origin.promisor", "true")
            git("config", "remote.origin.partialclonefilter", "blob:none")
            git("sparse-checkout", "set", "--no-cone", "/" + spec["path"] + "/")
            git("fetch", "--depth", "1", "--filter=blob:none", "origin", spec["revision"])
            git("checkout", "--detach", spec["revision"])
            Path(tmp, spec["path"]).rename(root)
    return root


def execute(corpus, template="", features=None, limit=10, offset=0):
    from tf.fabric import Fabric
    if not 1 <= limit <= 50 or not 0 <= offset <= 5000 or len(template) > 4000:
        raise ValueError("Invalid bounds")
    features = features or []
    if not isinstance(features, list) or len(features) > 15:
        raise ValueError("Invalid feature list")
    tf = Fabric(locations=str(acquire(corpus)), silent="deep")
    a = tf.load("", silent="deep")
    if not a:
        raise RuntimeError("Cannot load TF")
    names = sorted(n for n, f in tf.features.items() if not f.isConfig and not f.isEdge)
    edges = sorted(n for n, f in tf.features.items() if f.isEdge)
    out = dict(source=source(corpus), node_types=list(a.F.otype.all))
    out["attribution"] = {k:v for k,v in tf.features["otext"].metaData.items()
                          if k in {"attribution","source","sourceDoi","createdBy","author","datasetName","dataset","doi","licenseUrl","licenceUrl"}}
    if not template.strip():
        return dict(out, node_features=names, edge_features=edges,
                    sections=a.T.sectionTypes, formats=sorted(a.T.formats))
    unknown = [f for f in features if f not in names]
    if unknown:
        return dict(out, error="Unknown node feature", unknown=unknown)
    if features:
        a = tf.load(" ".join(features), silent="deep")
    messages = []
    matches, ok, reason = a.S.search(template, limit=offset + limit + 1,
                                    silent="deep", _msgCache=messages)
    if not ok or not a.S.exe.good:
        return dict(out, error="Invalid TF query", diagnostics=str(reason)[:1500])
    def render(n):
        slots = a.L.d(n, otype=a.F.otype.slotType) if n > a.F.otype.maxSlot else (n,)
        return dict(node=n, type=a.F.otype.v(n), reference=a.T.sectionFromNode(n),
                    text=a.T.text(slots[:60])[:500], truncated=len(slots)>60,
                    features={f:a.Fs(f).v(n) for f in features})
    rows = list(matches)
    return dict(out, template=template, offset=offset, more=len(rows)>offset+limit,
                matches=[[render(n) for n in row] for row in rows[offset:offset+limit]])


if __name__ == "__main__":
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (5 * 2**30, 5 * 2**30))
    resource.setrlimit(resource.RLIMIT_CPU, (100, 105))
    with contextlib.redirect_stdout(sys.stderr):
        result = execute(**json.load(sys.stdin))
    print(json.dumps(result, ensure_ascii=False))
