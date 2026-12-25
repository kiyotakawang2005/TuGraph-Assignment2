"""Read CollegeMsg from TuGraph, compute the graph algorithms, and write the results back."""
import csv
import getpass
import json
import os
import random
import urllib.error
import urllib.request
from bisect import bisect
from itertools import accumulate
from pathlib import Path
from zlib import crc32

import gensim
import numpy as np
import scipy
from gensim.models import Word2Vec
from scipy.sparse import csr_matrix

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"
GRAPH = "college_msg"
URL = "http://127.0.0.1:7072"
SEED = 42
DIM = 32
WALKS = 10
WALK_LEN = 25
P = 1.0
Q = 2.0
QUERY_NODES = "MATCH (u:User) RETURN u.id AS id ORDER BY id"
QUERY_EDGES = (
    "MATCH (a:User)-[r:MESSAGED]->(b:User) "
    "RETURN a.id AS src,b.id AS dst,r.count AS messages ORDER BY src,dst"
)
QUERY_TOTAL = (
    "MATCH (:User)-[r:MESSAGED]->(:User) "
    "RETURN count(r) AS edges,sum(r.count) AS messages"
)
QUERY_RANK = (
    "MATCH (u:User) RETURN u.id AS id,u.pagerank AS score "
    "ORDER BY score DESC,id ASC LIMIT 10"
)


class TuGraph:
    def __init__(self, password):
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self.token = None
        self.token = self.request("/login", {"user": "admin", "password": password})["jwt"]

    def request(self, path, body):
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        request = urllib.request.Request(URL + path, json.dumps(body).encode(), headers)
        try:
            with self.opener.open(request, timeout=60) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"TuGraph HTTP {exc.code} at {path}: {detail}") from None

    def query(self, script, **parameters):
        return self.request("/cypher", {"graph": GRAPH, "script": script,
                                        "parameters": parameters})["result"]


def write_json(name, obj):
    (OUT / name).write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def pagerank(n, src, dst, damping=0.85, tolerance=1e-12):
    graph = csr_matrix((np.ones(len(src)), (src, dst)), shape=(n, n))
    degree = np.asarray(graph.sum(axis=1)).ravel()
    transpose = graph.T.tocsr()
    dangling = degree == 0
    inverse = np.divide(1, degree, out=np.zeros(n), where=~dangling)
    rank = np.full(n, 1 / n)
    for iteration in range(1, 201):
        new_rank = (1 - damping + damping * rank[dangling].sum()) / n
        new_rank = new_rank + damping * (transpose @ (rank * inverse))
        error = float(abs(new_rank - rank).sum())
        rank = new_rank
        if error < tolerance:
            assert np.isclose(rank.sum(), 1.0) and np.all(rank >= 0)
            return rank, iteration, error, int(dangling.sum())
    raise RuntimeError("PageRank did not converge")


def node2vec(ids, src, dst):
    rng = random.Random(SEED)
    neighbors = [set() for _ in ids]
    for a, b in zip(src.tolist(), dst.tolist()):
        neighbors[a].add(b)
        neighbors[b].add(a)
    adjacency = [sorted(row) for row in neighbors]
    tokens = [str(user) for user in ids]
    transitions = {}
    walks = []
    order = list(range(len(ids)))
    for _ in range(WALKS):
        rng.shuffle(order)
        for start in order:
            path = [start]
            while len(path) < WALK_LEN:
                here = path[-1]
                options = adjacency[here]
                if not options:
                    break
                if len(path) == 1:
                    path.append(rng.choice(options))
                    continue
                previous = path[-2]
                key = previous, here
                if key not in transitions:
                    weights = [
                        1 / P if candidate == previous else
                        1.0 if candidate in neighbors[previous] else 1 / Q
                        for candidate in options
                    ]
                    transitions[key] = list(accumulate(weights))
                cumulative = transitions[key]
                path.append(options[bisect(cumulative, rng.random() * cumulative[-1])])
            walks.append([tokens[x] for x in path])
    model = Word2Vec(walks, vector_size=DIM, window=5, min_count=1, sg=1, hs=0,
                     negative=5, sample=0, workers=1, seed=SEED, epochs=10,
                     hashfxn=lambda word: crc32(word.encode("ascii")))
    vectors = np.vstack([model.wv[token] for token in tokens])
    assert vectors.shape == (len(ids), DIM) and np.isfinite(vectors).all()
    return vectors, neighbors, len(walks)


def compare_neighbors(ids, vectors, contacts, example, count=5):
    normalized = vectors / np.linalg.norm(vectors, axis=1, keepdims=True)
    similarity = normalized @ normalized[example]
    similarity[example] = -np.inf
    closest = np.argsort(-similarity, kind="stable")[:count]
    return [
        {"id": ids[i], "cosine": float(similarity[i]), "direct_contact": i in contacts[example],
         "common_contacts": len(contacts[i] & contacts[example]), "contacts": len(contacts[i])}
        for i in closest
    ]


def write_back(db, ids, rank, vectors):
    schema = {row[0] for row in db.query("CALL db.getLabelSchema('vertex','User')")}
    fields = {"pagerank": "double", "embedding": "string"}
    for name, kind in fields.items():
        if name not in schema:
            default = "0.0" if kind == "double" else "''"
            db.query(f"CALL db.alterLabelAddFields('vertex','User',['{name}','{kind}',{default},true])")
    for user_id, score, vector in zip(ids, rank, vectors):
        serialized = json.dumps(vector.tolist(), separators=(",", ":"))
        returned = db.query(
            f"MATCH (u:User {{id:{user_id}}}) "
            f"SET u.pagerank={score:.17g}, u.embedding='{serialized}' RETURN u.id AS id"
        )
        if returned != [[user_id]]:
            raise ValueError(f"TuGraph did not update user {user_id}")


def main():
    OUT.mkdir(exist_ok=True)
    db = TuGraph(os.environ.get("TUGRAPH_PASSWORD") or getpass.getpass("TuGraph password: "))
    ids = [row[0] for row in db.query(QUERY_NODES)]
    edges = db.query(QUERY_EDGES)
    totals = db.query(QUERY_TOTAL)
    source_stats = json.loads((ROOT / "data/source_stats.json").read_text(encoding="utf-8"))
    with (ROOT / "data/users.csv").open(encoding="utf-8", newline="") as file:
        csv_ids = [int(row["id"]) for row in csv.DictReader(file)]
    with (ROOT / "data/messages.csv").open(encoding="utf-8", newline="") as file:
        csv_edges = [[int(row[k]) for k in ("src", "dst", "count")]
                     for row in csv.DictReader(file)]
    if ids != csv_ids or edges != csv_edges or totals != [[source_stats["pairs"], source_stats["events"]]]:
        raise ValueError("TuGraph vertex IDs, edge rows or totals differ from the import data")
    evidence = {"endpoint": URL, "graph": GRAPH, "node_query": QUERY_NODES,
                "edge_query": QUERY_EDGES, "totals_query": QUERY_TOTAL, "nodes": len(ids),
                "totals": totals, "first_edge_rows": edges[:5], "all_rows_match_import": True,
                "vertex_schema": db.query("CALL db.getVertexSchema('User')"),
                "edge_schema": db.query("CALL db.getEdgeSchema('MESSAGED')")}
    write_json("tugraph-import-check.json", evidence)
    print(f"TuGraph verified: {len(ids)} users, {totals[0][0]} edges, {totals[0][1]} messages", flush=True)

    index = dict(zip(ids, range(len(ids))))
    src = np.array([index[a] for a, _, _ in edges])
    dst = np.array([index[b] for _, b, _ in edges])
    rank, iterations, residual, dangling = pagerank(len(ids), src, dst)
    native_query = (
        f"CALL algo.pagerank({iterations}) YIELD node,pr "
        "RETURN node.id AS id,pr AS score ORDER BY score DESC,id ASC"
    )
    native_rows = db.query(native_query)
    if len(native_rows) != len(ids) or {r[0] for r in native_rows} != set(ids):
        raise ValueError("TuGraph native PageRank did not cover all vertices")
    native_by_id = dict(native_rows)
    native_rank = np.asarray([native_by_id[user] for user in ids])
    native_error = float(abs(native_rank - rank).sum())
    if not np.isfinite(native_rank).all():
        raise ValueError("TuGraph native PageRank returned non-finite scores")
    vectors, neighbors, walk_count = node2vec(ids, src, dst)
    in_degree = np.bincount(dst, minlength=len(ids))
    out_degree = np.bincount(src, minlength=len(ids))
    top = np.argsort(-rank, kind="stable")[:10]
    example = int(top[0])
    similar = compare_neighbors(ids, vectors, neighbors, example)

    print(f"PageRank converged in {iterations} iterations. Node2Vec completed {walk_count} walks.", flush=True)
    write_back(db, ids, rank, vectors)
    rank_db = db.query(QUERY_RANK)
    if [r[0] for r in rank_db] != [ids[i] for i in top]:
        raise ValueError("TuGraph ranking differs from the computed ranking")
    np.testing.assert_allclose([row[1] for row in rank_db], rank[top], atol=1e-14, rtol=0)
    populated_query = "MATCH (u:User) WHERE u.embedding IS NOT NULL AND u.embedding <> '' RETURN count(u) AS embedded"
    example_query = f"MATCH (u:User {{id:{ids[example]}}}) RETURN u.embedding AS embedding"
    populated = db.query(populated_query)
    if populated != [[len(ids)]]:
        raise ValueError("Missing TuGraph embeddings")
    saved_vector = json.loads(db.query(example_query)[0][0])
    np.testing.assert_allclose(saved_vector, vectors[example], atol=1e-7, rtol=0)
    neighbor_query = (
        f"MATCH (u:User {{id:{ids[example]}}})-[r:MESSAGED]->(v:User) "
        "RETURN v.id AS contact,r.count AS messages ORDER BY messages DESC,contact ASC LIMIT 5"
    )
    outgoing = db.query(neighbor_query)
    write_json("tugraph-analysis-check.json", {
        "ranking_query": QUERY_RANK, "ranking": rank_db, "coverage_query": populated_query,
        "embedding_coverage": populated, "example_query": example_query,
        "verified_embedding_dimensions": len(saved_vector), "neighbor_query": neighbor_query,
        "outgoing_neighbors": outgoing, "native_pagerank_query": native_query,
        "native_pagerank_top": native_rows[:10], "native_pagerank_mass": float(native_rank.sum()),
    })
    summary = {
        "software": {"numpy": np.__version__, "scipy": scipy.__version__, "gensim": gensim.__version__},
        "pagerank": {"damping": 0.85, "tolerance": 1e-12, "iterations": iterations,
                     "residual": residual, "dangling": dangling, "sum": float(rank.sum()),
                     "native_sum": float(native_rank.sum()), "native_l1_difference": native_error,
                     "native_normalized_l1": float(abs(native_rank / native_rank.sum() - rank).sum()),
                     "native_top10_overlap": len(set(ids[i] for i in top) & {r[0] for r in native_rows[:10]}),
                     "top": [{"id": ids[i], "score": float(rank[i]), "in": int(in_degree[i]),
                              "out": int(out_degree[i])} for i in top]},
        "node2vec": {"seed": SEED, "p": P, "q": Q, "dimensions": DIM, "nodes": len(ids),
                     "walk_count": walk_count, "walks_per_node": WALKS, "walk_length": WALK_LEN,
                     "undirected_pairs": sum(map(len, neighbors)) // 2,
                     "example_id": ids[example], "example_contacts": len(neighbors[example]), "similar_users": similar},
    }
    write_json("summary.json", summary)
    with (OUT / "pagerank.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["id", "pagerank", "in_degree", "out_degree"])
        for i, user in enumerate(ids):
            writer.writerow([user, rank[i], in_degree[i], out_degree[i]])
    np.savez_compressed(OUT / "node2vec.npz", ids=np.asarray(ids), embedding=vectors)
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
