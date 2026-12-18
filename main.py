"""Multi-source shortest paths on up to 32 directed road networks.

Input (the single /input/<id>.in case file, or stdin when there is none):
T, then per map "N M S", S hub ids, and M directed edges "u v w" with
0 <= w <= 1_000_000.  Output per map: "<reachable> <sum of distances>",
where each distance is from the nearest hub.  The matching answer goes to
/output/<id>.out, or stdout in the stdin fallback.  MAKEFUN_INPUT_DIR and
MAKEFUN_OUTPUT_DIR override those directories when set.

Lowest CPU time wins, so the hot paths avoid per-token Python work:

* Parsing: whitespace is translated to commas in C and the whole input is
  handed to the C JSON scanner as one array of ints.  That measured about
  1.6x faster than map(int, data.split()) on a maximal 32-map input.
  Anything the scanner rejects (repeated whitespace, stray bytes) falls
  back to the split/map parse, so correctness never depends on the trick.
* Edges are packed into single ints, (v << 20) | w (w < 2**20), in plain
  adjacency lists built by one comprehension over C-sliced columns.
* Uniform weights use a level-by-level BFS; the answer is the weight
  times the sum of BFS levels, so no distance array is needed at all.
* Small integer weights (max w <= 512) use Dial's algorithm: circular
  buckets of size max_w + 1 (queued distances always lie within
  [current, current + max_w]), with a Python-int bitmask of the nonempty
  buckets so empty stretches are skipped with one bigint operation
  instead of a scan.  Push/pop are bare list append/pop.
* Large weights use Dijkstra over a binary heap of packed ints,
  (dist << 13) | node (N <= 5000 < 2**13), so heap comparisons never
  touch tuples.

Every variant stops as soon as all N nodes are settled, and the process
ends with os._exit after the answer is written, skipping interpreter
shutdown work over millions of temporary ints.  Standard library only,
deterministic, no network.
"""

import os
import sys
from heapq import heappop, heappush
from json import loads

# Whitespace -> comma, for the JSON-scanner parse.  Carriage returns are
# normalised away before this table is applied (see _parse).
_TABLE = bytes.maketrans(b" \n\t", b",,,")
_INF = 1 << 62
_WMASK = (1 << 20) - 1  # weights fit in 20 bits


def _parse(data):
    """Parse every integer in data into a list, as fast as possible."""
    if not data:
        return []
    if b"\r" in data:
        data = data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    if data[0] <= 32:
        data = data.lstrip()
        if not data:
            return []
    try:
        body = data.translate(_TABLE)
        if data[-1] <= 32:
            # Trailing separator became a trailing comma; a harmless
            # extra 0 after it keeps the array valid, and the solver
            # never reads past the last map's edges.
            return loads(b"[" + body + b"0]")
        return loads(b"[" + body + b"]")
    except ValueError:
        return list(map(int, data.split()))


def _bfs(adj, hubs, weight):
    """Uniform-weight case: reachable count and weight * sum of levels."""
    seen = bytearray(len(adj))
    queue = []
    for h in hubs:
        if not seen[h]:
            seen[h] = 1
            queue.append(h)
    level_sum = 0
    depth = 0
    head = 0
    while head < len(queue):
        end = len(queue)
        # Nodes in queue[head:end] are exactly the ones at this depth,
        # so their distances are depth * weight each.
        level_sum += depth * (end - head)
        while head < end:
            for v in adj[queue[head]]:
                if not seen[v]:
                    seen[v] = 1
                    queue.append(v)
            head += 1
        depth += 1
    return len(queue), weight * level_sum


def _dial(adj, hubs, max_w):
    """Dial's algorithm for small integer weights, packed edges.

    Buckets form a ring of size max_w + 1; a bitmask marks the nonempty
    ones so the next distance is found by isolating the lowest set bit
    at or after the current bucket, wrapping around the ring when the
    rest of the ring is empty.  Stale bucket entries (a node later
    improved to a smaller distance) are recognised by dist[node] != cur.
    """
    n = len(adj)
    size = max_w + 1
    buckets = [[] for _ in range(size)]
    dist = [_INF] * n
    for h in hubs:
        if dist[h]:
            dist[h] = 0
            buckets[0].append(h)
    mask = 1
    cur = 0
    idx = 0
    settled = 0
    wmask = _WMASK
    while mask:
        shifted = mask >> idx
        if shifted:
            step = (shifted & -shifted).bit_length() - 1
            idx += step
            cur += step
        else:
            step = (mask & -mask).bit_length() - 1
            cur += size - idx + step
            idx = step
        bucket = buckets[idx]
        mask &= ~(1 << idx)
        while bucket:
            u = bucket.pop()
            if dist[u] != cur:
                continue
            settled += 1
            if settled == n:
                break
            for e in adj[u]:
                w = e & wmask
                nd = cur + w
                v = e >> 20
                if nd < dist[v]:
                    dist[v] = nd
                    bi = idx + w
                    if bi >= size:
                        bi -= size
                    buckets[bi].append(v)
                    mask |= 1 << bi
        if settled == n:
            break
    missing = dist.count(_INF)
    return n - missing, sum(dist) - missing * _INF


def _heap_dijkstra(adj, hubs):
    """Binary-heap Dijkstra for large weights, packed edges and heap."""
    n = len(adj)
    dist = [_INF] * n
    heap = []
    for h in hubs:
        if dist[h]:
            dist[h] = 0
            heap.append(h)  # packed (0 << 13) | h
    push = heappush
    pop = heappop
    wmask = _WMASK
    settled = 0
    while heap:
        x = pop(heap)
        d = x >> 13
        u = x & 8191
        if d != dist[u]:
            continue
        settled += 1
        if settled == n:
            break
        for e in adj[u]:
            nd = d + (e & wmask)
            v = e >> 20
            if nd < dist[v]:
                dist[v] = nd
                push(heap, (nd << 13) | v)
    missing = dist.count(_INF)
    return n - missing, sum(dist) - missing * _INF


def solve(a):
    """Answer every map in the flat int list a; return the output text."""
    if not a:
        return ""
    out = []
    append = out.append
    i = 1
    for _ in range(a[0]):
        n, m, s = a[i], a[i + 1], a[i + 2]
        i += 3
        hubs = a[i:i + s]
        i += s
        end = i + 3 * m
        us = a[i:end:3]
        vs = a[i + 1:end:3]
        ws = a[i + 2:end:3]
        i = end
        adj = [[] for _ in range(n)]
        if m:
            max_w = max(ws)
            if max_w == min(ws):
                # Uniform weight (including all-zero): plain adjacency
                # and BFS, no packing or distance array.
                [adj[u].append(v) for u, v in zip(us, vs)]
                reach, total = _bfs(adj, hubs, max_w)
            else:
                [adj[u].append((v << 20) | w)
                 for u, v, w in zip(us, vs, ws)]
                if max_w <= 512:
                    reach, total = _dial(adj, hubs, max_w)
                else:
                    reach, total = _heap_dijkstra(adj, hubs)
        else:
            reach, total = len(set(hubs)), 0
        append(f"{reach} {total}")
    return "\n".join(out) + "\n"


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    data = None
    out_path = None
    try:
        names = sorted(os.listdir(in_dir))
    except OSError:
        names = []
    for name in names:
        if name.endswith(".in"):
            with open(os.path.join(in_dir, name), "rb") as fh:
                data = fh.read()
            out_path = os.path.join(out_dir, name[:-3] + ".out")
            break
    if data is None:
        data = sys.stdin.buffer.read()
    text = solve(_parse(data)).encode()
    if out_path is None:
        os.write(1, text)
    else:
        fd = os.open(out_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
        try:
            os.write(fd, text)
        finally:
            os.close(fd)
    # Skip interpreter shutdown: freeing millions of parsed ints and
    # adjacency lists would otherwise be charged to this run.
    os._exit(0)


if __name__ == "__main__":
    main()
