"""Generate the fixed letter grids for the Pathways game in Beat the Noise.

Usage (macOS):  python3 -I tools/gen_pathways.py grids.json

For each puzzle, the theme words and the through-line (the word that names the
theme) are laid out as paths of touching letters, in any of 8 directions.
Paths never cross diagonally, and the through-line touches two opposite sides
of the grid. In the oscillation puzzle ('fill') every cell belongs to a word;
otherwise the leftover cells get random noise letters. Out of many random
layouts, the script keeps the one where theme words can be spelled along the
fewest extra paths (the game accepts any path that spells a theme word).
Words on the puzzle's 'avoid' list are ones a player would expect to be theme
words (such as MEMORY under "Thanks for the memories"). Layouts where one of
them runs only through theme letters are skipped; in the others, noise letters
that spell one are redrawn until none of those words can be traced. Layouts are
scored after that redraw.

'extra' lists every word in /usr/share/dict/web2 (4+ letters) that a player
could trace; the game counts these as non-theme words. For the published game
that list was then cut down to words the macOS spell checker accepts
(tools/spell.swift reads words on stdin and prints the accepted ones) minus a
few offensive words, and the result was pasted into PATH_GRIDS in index.html.
"""
import json, random, sys

PUZZLES = {
    "noosc": dict(rows=8, cols=6, fill=False, seed=11,
                  spangram="NEURALNETWORK",
                  words=["LAYER", "WEIGHT", "INPUT", "OUTPUT"],
                  # other neural-network and brain words a player would expect to count
                  avoid=["NEURON", "NEURONS", "NODE", "NODES", "BIAS", "UNIT", "UNITS",
                         "LINK", "LINKS", "WIRE", "WIRED", "WIRES", "LAYERS", "WEIGHTS",
                         "INPUTS", "OUTPUTS", "NETWORKS", "DATA", "LEARN", "TRAIN", "BRAIN",
                         "BRAINS", "AXON", "MODEL", "SPIKE", "CODE", "LOOP", "TOKEN", "GRAPH",
                         "MIND", "ERROR", "KERNEL", "PINEAL", "RETINA"]),
    # 'tries' caps the layouts searched (each full-grid layout takes a few seconds)
    "osc": dict(rows=6, cols=6, fill=True, seed=4, tries=30,
                spangram="HIPPOCAMPUS",
                words=["REMEMBER", "RECALL", "FORGET", "STORE"],
                # other memory words; every cell is a theme letter here, so layouts
                # where any of these can be traced are skipped
                avoid=["MEMORY", "LEARN", "TRACE", "TRACES", "SAVE", "SAVED", "KEEP",
                       "STORED", "STORES", "RECALLS", "FORGETS", "FORGOT", "REMEMBERS",
                       "MIND", "BRAIN", "LOSE", "LOST", "RETAIN", "RECORD", "CORTEX"]),
}
DIRS = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


def nbrs(r, c, R, C):
    for dr, dc in DIRS:
        rr, cc = r + dr, c + dc
        if 0 <= rr < R and 0 <= cc < C:
            yield rr, cc


def crosses(a, b, diag_edges):
    (r1, c1), (r2, c2) = a, b
    if r1 != r2 and c1 != c2:
        other = frozenset([(r1, c2), (r2, c1)])
        return other in diag_edges
    return False


def components(empty, R, C):
    seen, sizes = set(), []
    for cell in empty:
        if cell in seen:
            continue
        stack, n = [cell], 0
        seen.add(cell)
        while stack:
            x = stack.pop(); n += 1
            for y in nbrs(*x, R, C):
                if y in empty and y not in seen:
                    seen.add(y); stack.append(y)
        sizes.append(n)
    return sizes


def subset_sums(lengths):
    s = {0}
    for L in lengths:
        s |= {x + L for x in s}
    return s


def place(p, rng):
    R, C = p["rows"], p["cols"]
    order = [p["spangram"]] + sorted(p["words"], key=len, reverse=True)
    grid, paths, diag = {}, {}, set()

    def path_for(word, is_span):
        starts = [(r, c) for r in range(R) for c in range(C) if (r, c) not in grid]
        rng.shuffle(starts)
        for st in starts[:20]:
            for _ in range(60):
                path = [st]; used = {st}; ok = True
                for _k in range(len(word) - 1):
                    opts = [n for n in nbrs(*path[-1], R, C)
                            if n not in grid and n not in used and not crosses(path[-1], n, diag)]
                    if not opts:
                        ok = False; break
                    n = rng.choice(opts); path.append(n); used.add(n)
                if not ok:
                    continue
                if is_span:
                    rs = {x[0] for x in path}; cs = {x[1] for x in path}
                    if not ((0 in rs and R - 1 in rs) or (0 in cs and C - 1 in cs)):
                        continue
                yield path

    def rec(i):
        if i == len(order):
            return (not p["fill"]) or len(grid) == R * C
        word = order[i]
        tries = 0
        for path in path_for(word, i == 0):
            tries += 1
            if tries > 40:
                return False
            for cell, ch in zip(path, word):
                grid[cell] = ch
            new_diag = [frozenset([a, b]) for a, b in zip(path, path[1:]) if a[0] != b[0] and a[1] != b[1]]
            diag.update(new_diag)
            empty = {(r, c) for r in range(R) for c in range(C) if (r, c) not in grid}
            rest = [len(w) for w in order[i + 1:]]
            good = True
            if p["fill"]:
                sums = subset_sums(rest)
                good = all(s in sums for s in components(empty, R, C))
            if good and rec(i + 1):
                paths[word] = path
                return True
            for cell in path:
                del grid[cell]
            for d in new_diag:
                diag.discard(d)
        return False

    for attempt in range(4000):
        grid.clear(); paths.clear(); diag.clear()
        if rec(0):
            return grid, paths
    raise SystemExit("could not place " + p["spangram"])


def all_paths(word, letters, R, C, limit=5):
    found = []

    def dfs(path):
        if len(found) >= limit:
            return
        if len(path) == len(word):
            found.append(list(path)); return
        for n in nbrs(*path[-1], R, C):
            if n not in path and letters[n] == word[len(path)]:
                path.append(n); dfs(path); path.pop()

    for cell, ch in letters.items():
        if ch == word[0]:
            dfs([cell])
    return found


def build_trie(words):
    root = {}
    for w in words:
        node = root
        for ch in w:
            node = node.setdefault(ch, {})
        node["$"] = True
    return root


def traceable(letters, R, C, trie, maxlen=11):
    out = set()

    def dfs(cell, node, path, s):
        ch = letters[cell].lower()
        if ch not in node:
            return
        node = node[ch]; s += ch
        if "$" in node and len(s) >= 4:
            out.add(s)
        if len(s) >= maxlen:
            return
        for n in nbrs(*cell, R, C):
            if n not in path:
                path.add(n); dfs(n, node, path, s); path.discard(n)

    for cell in letters:
        dfs(cell, trie, {cell}, "")
    return out


NOISE_POOL = "EEEAAIIOOUNNRRSSTTLLDDCCMMPPBGHKFWY"


def clear_avoided(p, letters, noise_cells, R, C):
    """Redraw noise letters until no word on the puzzle's avoid list can be traced.
    Returns False if that can't be done (some avoid word runs only through theme letters)."""
    fix = random.Random(p["seed"])
    noise = set(noise_cells)
    for _ in range(500):
        hits = {}
        for w in p.get("avoid", []):
            for path in all_paths(w, letters, R, C, limit=50):
                cells = [c for c in path if c in noise]
                if not cells:
                    return False
                for c in cells:
                    hits[c] = hits.get(c, 0) + 1
        if not hits:
            return True
        cell = max(sorted(hits), key=hits.get)   # the noise cell on the most of their paths
        letters[cell] = fix.choice([ch for ch in NOISE_POOL if ch != letters[cell]])
    return False


def main():
    words = [w.strip() for w in open("/usr/share/dict/web2")]
    words = [w for w in words if w.isalpha() and w.islower() and 4 <= len(w) <= 11]
    trie = build_trie(words)
    out = {}
    for key, p in PUZZLES.items():
        rng = random.Random(p["seed"])
        R, C = p["rows"], p["cols"]
        theme = [p["spangram"]] + p["words"]
        best = None
        for attempt in range(p.get("tries", 1500)):
            g_, p_ = place(p, rng)
            L = dict(g_)
            nc = [(r, c) for r in range(R) for c in range(C) if (r, c) not in L]
            for cell in nc:
                L[cell] = rng.choice(NOISE_POOL)
            if not clear_avoided(p, L, nc, R, C):
                continue
            score = sum(len(all_paths(w, L, R, C)) - 1 for w in theme)
            if best is None or score < best[0]:
                best = (score, g_, p_, L, nc)
            if score == 0:
                break
        if best is None:
            raise SystemExit(f"{key}: every layout traces a word on the avoid list")
        score, grid, paths, letters, noise_cells = best
        print(key, "duplicate paths:", score)
        extra = sorted(traceable(letters, R, C, trie) - {w.lower() for w in theme})
        rows = ["".join(letters[(r, c)] for c in range(C)) for r in range(R)]
        out[key] = dict(rows=rows, spangram=p["spangram"],
                        words={w: [[r, c] for r, c in paths[w]] for w in theme},
                        noise=[[r, c] for r, c in noise_cells], extra=extra)
        print(key, "\n" + "\n".join(" ".join(r) for r in rows))
        print("  noise cells:", len(noise_cells), " traceable non-theme words:", len(extra))
    json.dump(out, open(sys.argv[1], "w"))


main()
