import time
from finai.rag import ensure_indexed, search_hybrid, stats
from run_real_benchmark import QUERIES

t0 = time.perf_counter()
info = ensure_indexed(force=True, build_vectors=True)
t1 = time.perf_counter()
print(f"Indexed in {(t1 - t0):.2f}s -> {stats()}")

formal_hits = 0
colloq_hits = 0
total_lat = []

for qid, qtype, target_doc, qtext in QUERIES:
    res = search_hybrid(qtext, top_k=3)
    top1 = res[0]["doc_id"] if res else None
    top3 = [r["doc_id"] for r in res]
    lat = res[0]["latency_ms"] if res else 0.0
    total_lat.append(lat)
    ok1 = (top1 == target_doc)
    ok3 = (target_doc in top3)
    if qtype == "formal" and ok1:
        formal_hits += 1
    if qtype == "colloquial" and ok1:
        colloq_hits += 1
    if not ok1:
        print(f"MISS {qid} ({qtype}): expected={target_doc}, got top3={top3}, q={qtext}")

print(f"\nFormal Top-1: {formal_hits}/15 ({formal_hits/15*100:.1f}%)")
print(f"Colloquial Top-1: {colloq_hits}/10 ({colloq_hits/10*100:.1f}%)")
print(f"Mean query latency: {sum(total_lat)/len(total_lat):.2f} ms")
