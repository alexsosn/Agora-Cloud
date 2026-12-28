from functools import lru_cache
from collections import Counter
from pathlib import Path
import subprocess
import threading
from tf.fabric import Fabric

REGISTRY = {"gothic": {"repository": "https://github.com/alexsosn/Gothic-TF.git", "version": "ud-1.0", "license": "CC BY-NC-SA 3.0", "source": "UD Gothic-PROIEL", "use": "noncommercial research"}}
LOCK = threading.RLock()

def corpora():
    return REGISTRY

@lru_cache(maxsize=1)
def _load(corpus):
    if corpus not in REGISTRY:
        raise ValueError("Unknown corpus")
    spec = REGISTRY[corpus]
    root = Path(__file__).resolve().parent / "data" / corpus
    if not root.exists():
        root.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "--depth", "1", spec["repository"], str(root)], check=True, timeout=180)
    revision = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    tf = Fabric(locations=str(root / "tf" / spec["version"]), silent="deep")
    api = tf.loadAll(silent="deep")
    if not api:
        raise RuntimeError("TF load failed")
    return api, revision

def load(corpus):
    with LOCK:
        return _load(corpus)

def provenance(corpus, revision):
    return {"corpus": corpus, "revision": revision, **REGISTRY[corpus]}

def describe(corpus):
    a, rev = load(corpus)
    return {"source": provenance(corpus, rev), "node_types": list(a.F.otype.all), "loaded_node_features": list(a.Fall()), "loaded_edge_features": list(a.Eall())}

def passage(corpus, book, chapter, verse):
    a, rev = load(corpus)
    n = a.T.nodeFromSection((book.upper(), int(chapter), int(verse)))
    if not n:
        return {"source": provenance(corpus, rev), "tokens": [], "found": False}
    return {"source": provenance(corpus, rev), "reference": list(a.T.sectionFromNode(n)), "found": True, "tokens": [{"node": w, "word": a.F.word.v(w), "lemma": a.F.lemma.v(w), "upos": a.F.upos.v(w)} for w in a.L.d(n, otype="word")]}

def concordance(corpus, lemma, limit=30, offset=0):
    a, rev = load(corpus)
    limit, offset = min(100, max(1, int(limit))), max(0, int(offset))
    hits = [n for n in a.F.lemma.s(lemma) if a.F.otype.v(n) == "word"]
    rows = []
    for n in hits[offset:offset+limit]:
        ref = a.T.sectionFromNode(n)
        verse = a.T.nodeFromSection(ref)
        rows.append({"node": n, "reference": list(ref), "word": a.F.word.v(n), "context": " ".join(a.F.word.v(w) or "" for w in a.L.d(verse, otype="word")) if verse else ""})
    return {"source": provenance(corpus, rev), "lemma": lemma, "total": len(hits), "offset": offset, "hits": rows}

def frequency(corpus, lemma):
    a, rev = load(corpus)
    counts, totals = Counter(), Counter()
    for n in a.F.otype.s("word"):
        book = a.T.sectionFromNode(n)[0]
        totals[book] += 1
        if a.F.lemma.v(n) == lemma:
            counts[book] += 1
    return {"source": provenance(corpus, rev), "lemma": lemma, "total": sum(counts.values()), "books": [{"book": b, "count": counts[b], "tokens": t, "per_1000": round(1000*counts[b]/t, 4)} for b,t in totals.items()]}

def search_tokens(corpus, lemma="", word="", upos="", feature="", value="", limit=30, offset=0):
    """Bounded exact-match conjunction over word-level features."""
    a, rev = load(corpus)
    filters = {k:v for k,v in {"lemma":lemma,"word":word,"upos":upos}.items() if v}
    if feature:
        if feature in filters or feature not in a.Fall() or feature == "otype":
            raise ValueError("Invalid or duplicate feature")
        if not value:
            raise ValueError("A feature value is required")
        filters[feature] = value
    if not filters:
        raise ValueError("At least one filter is required")
    limit, offset = min(100,max(1,int(limit))), max(0,int(offset))
    matches = []
    total = 0
    for n in a.F.otype.s("word"):
        if all(str(a.Fs(k).v(n)) == v for k,v in filters.items()):
            if offset <= total < offset+limit:
                matches.append({"node":n,"reference":list(a.T.sectionFromNode(n)), "word":a.F.word.v(n),"lemma":a.F.lemma.v(n),"upos":a.F.upos.v(n)})
            total += 1
    return {"source":provenance(corpus,rev),"filters":filters,"total":total,"offset":offset,"hits":matches}

def collocations(corpus, lemma, window=3, limit=30):
    """Count neighboring lemmas within the same verse, excluding the focal token."""
    a, rev = load(corpus)
    window, limit = min(10,max(1,int(window))), min(100,max(1,int(limit)))
    counts = Counter()
    hits = [n for n in a.F.lemma.s(lemma) if a.F.otype.v(n)=="word"]
    for n in hits:
        verse = a.T.nodeFromSection(a.T.sectionFromNode(n))
        if not verse:
            continue
        words = a.L.d(verse,otype="word")
        i = words.index(n)
        for w in words[max(0,i-window):i]+words[i+1:i+window+1]:
            if a.F.lemma.v(w):
                counts[a.F.lemma.v(w)] += 1
    return {"source":provenance(corpus,rev),"lemma":lemma,"window":window,"anchors":len(hits),"collocations":[{"lemma":l,"count":c} for l,c in sorted(counts.items(),key=lambda x:(-x[1],x[0]))[:limit]]}
