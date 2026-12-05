"""Unit tests for navigation generation, CSR adjacency, and graph_mask.wasm execution."""

from __future__ import annotations

import json
import shutil
import subprocess
from collections import deque
from pathlib import Path

import pytest

from impress_again.dot_parser import parse_dots_directory, resolve_coordinates
from impress_again.models import NavigationConfig, PresentationConfig
from impress_again.navigation import populate_navigation
from impress_again.resources import get_vendor_dir

PRES3_DIR = Path(__file__).parent / "presentations" / "03_large_graph_navigation"


def _python_bfs_hops(csr: dict, start_idx: int, max_hops: int) -> list[int]:
    n = len(csr["ids"])
    dist = [-1] * n
    dist[start_idx] = 0
    if max_hops <= 0:
        return dist
    q = deque([start_idx])
    while q:
        u = q.popleft()
        if dist[u] >= max_hops:
            continue
        for e in range(csr["offsets"][u], csr["offsets"][u + 1]):
            v = csr["neighbors"][e]
            if dist[v] == -1:
                dist[v] = dist[u] + 1
                q.append(v)
    return dist


def test_navigation_generates_overview_and_branch_hub() -> None:
    cfg = PresentationConfig(
        title="Nav Test",
        first_slide="hub",
        navigation=NavigationConfig(mode="slides", generate_overview=True, generate_branch_hubs=True),
    )
    graph = parse_dots_directory(PRES3_DIR)
    resolve_coordinates(graph, cfg)
    populate_navigation(graph, cfg)

    assert "nav-overview" in graph.nodes
    assert graph.nodes["nav-overview"].slide_type == "navigation"
    assert graph.nodes["nav-overview"].generated is True
    assert "nav-branch-hub" in graph.nodes
    assert len(graph.nodes["nav-branch-hub"].nav_links) >= 4


def test_wasm_graph_mask_binary_and_bfs_parity() -> None:
    wasm_path = get_vendor_dir() / "wasm" / "graph_mask.wasm"
    assert wasm_path.is_file()
    raw = wasm_path.read_bytes()
    assert raw[:4] == b"\x00asm", "graph_mask.wasm must have valid WebAssembly magic header"

    if shutil.which("node") is None:
        pytest.skip("Node.js not installed; skipping runtime WebAssembly parity check")

    cfg = PresentationConfig(first_slide="hub", navigation=NavigationConfig(mode="manual"))
    graph = parse_dots_directory(PRES3_DIR)
    resolve_coordinates(graph, cfg)
    csr = graph.build_csr()

    for max_hops in (0, 1, 2, 3):
        expected = _python_bfs_hops(csr, 0, max_hops)
        script = f"""
const fs = require('fs');
(async () => {{
  const buf = fs.readFileSync({json.dumps(str(wasm_path))});
  const inst = (await WebAssembly.instantiate(buf)).instance;
  const csr = {json.dumps(csr)};
  const n = csr.ids.length;
  const m = csr.neighbors.length;
  const offPtr = 0;
  const nbrPtr = (n + 1) * 4;
  const distPtr = nbrPtr + m * 4;
  const qPtr = distPtr + n * 4;
  const mem = new Int32Array(inst.exports.memory.buffer);
  csr.offsets.forEach((v, i) => mem[(offPtr >> 2) + i] = v);
  csr.neighbors.forEach((v, i) => mem[(nbrPtr >> 2) + i] = v);
  const vis = inst.exports.compute_hops(n, 0, {max_hops}, offPtr, nbrPtr, distPtr, qPtr);
  const dists = Array.from(mem.slice(distPtr >> 2, (distPtr >> 2) + n));
  console.log(JSON.stringify({{ vis, dists }}));
}})();
"""
        proc = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
        out = json.loads(proc.stdout.strip())
        assert out["dists"] == expected
        assert out["vis"] == sum(1 for d in expected if d >= 0)
