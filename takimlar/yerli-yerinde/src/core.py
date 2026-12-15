"""Yerli Yerinde camera geometry, one-shot descriptors and localized decisions."""
from dataclasses import dataclass
from pathlib import Path
import threading

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
GRID = tuple(f"{row}{col}" for row in "ABC" for col in "1234")
STATES = ("ok", "missing", "extra", "wrong")
MARKERS = {7: (9, 9), 13: (268, 9), 27: (268, 181), 41: (9, 181)}
THRESHOLD = .20
cv2.setNumThreads(2)


def read_bgr(path):
    """Use pathlib for Windows paths containing characters outside the active code page."""
    source = Path(path)
    data = np.frombuffer(source.read_bytes(), dtype=np.uint8)
    image = cv2.imdecode(data, cv2.IMREAD_COLOR) if data.size else None
    if image is None:
        raise ValueError(f"Okunamayan görüntü: {source.name}")
    return image


def align(bgr_frame):
    """Read all four known markers and warp the measured A4 plane to 4x3 cells."""
    if bgr_frame is None or bgr_frame.ndim != 3 or bgr_frame.shape[2] != 3:
        raise ValueError("Kameradan geçerli renkli kare alınamadı.")
    gray = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2GRAY)
    ar = getattr(cv2, "aruco", None)
    if ar is None:
        raise ValueError("ArUco desteği yok. Projenin OpenCV sürümünü kurun.")
    dictionary = ar.getPredefinedDictionary(ar.DICT_4X4_50)
    if hasattr(ar, "ArucoDetector"):
        corners, ids, _ = ar.ArucoDetector(dictionary).detectMarkers(gray)
    else:
        corners, ids, _ = ar.detectMarkers(gray, dictionary)
    found = {}
    for idx, points in zip([] if ids is None else ids.flatten(), corners):
        if idx in MARKERS:
            if idx in found:
                raise ValueError("Karede yalnızca bir altlık olmalı.")
            found[idx] = points.reshape(4, 2)
    if len(found) != 4:
        raise ValueError(f"Dört köşe işaretini görünür tutun ({len(found)}/4).")
    src, dst = [], []
    for idx, (x, y) in MARKERS.items():
        src.extend(found[idx])
        dst.extend([(x, y), (x+20, y), (x+20, y+20), (x, y+20)])
    src = np.float32(src)
    dst = (np.float32(dst) - np.float32([38.5, 22.5])) * (192 / 55.)
    perimeter = np.float32([found[idx].mean(0) for idx in MARKERS])
    if not cv2.isContourConvex(perimeter) or cv2.contourArea(perimeter, oriented=True) < 60000:
        raise ValueError("Altlığı kameraya yaklaştırın ve açıya dikkat edin.")
    h, _ = cv2.findHomography(src, dst, 0)
    if h is None or not np.isfinite(h).all():
        raise ValueError("Altlık düz bir yüzeyde olmalı.")
    err = cv2.perspectiveTransform(src[None], h)[0] - dst
    if np.linalg.norm(err, axis=1).max() > 9:
        raise ValueError("Hizalama kararsız. Altlığı düzeltin.")
    result = cv2.warpPerspective(bgr_frame, h, (768, 576), flags=cv2.INTER_LINEAR)
    # The unprinted rings inside each cell should remain visible, even on occupied cells.
    tiles = cut(result)
    edges = np.concatenate([tiles[:, :3], tiles[:, -3:], tiles.transpose(0, 2, 1, 3)[:, :3],
                            tiles.transpose(0, 2, 1, 3)[:, -3:]], axis=1).mean(3)
    level = np.median(edges, axis=(1, 2))
    if level.min() < 70 or (edges < level[:, None, None] * .73).mean((1, 2)).max() > .13:
        raise ValueError("Göz sınırları kapalı veya ışık yetersiz. Parçaları ortalayın.")
    return result


def cut(grid):
    if grid is None or grid.ndim != 3 or grid.shape[2] != 3 or grid.size == 0:
        raise ValueError("Geçersiz altlık görüntüsü.")
    method = cv2.INTER_LINEAR if grid.shape[1] < 288 else cv2.INTER_AREA
    small = cv2.resize(grid, (288, 216), interpolation=method)
    return small.reshape(3, 72, 4, 72, 3).transpose(0, 2, 1, 3, 4).reshape(12, 72, 72, 3)[:, 4:68, 4:68]


def prepare(grid):
    """Estimate per-cell paper colour, excluding the centre and the printed boundary."""
    cells = cut(grid).astype(np.float32)
    # Fit smooth paper brightness across each tile using four visible margins.
    # Robust medians keep a dark lead or one hot pixel from tinting the whole cell.
    vertical = np.median(cells[:, [1, 2, 3, 60, 61, 62], ::3, :].reshape(12, 2, -1, 3), axis=2)
    horizontal = np.median(cells[:, ::3, [1, 2, 3, 60, 61, 62], :].transpose(0, 2, 1, 3)
                           .reshape(12, 2, -1, 3), axis=2)
    center = (vertical.mean(1) + horizontal.mean(1)) * .5
    ramp = np.linspace(-.5, .5, 64, dtype=np.float32)
    x = (horizontal[:, 1] - horizontal[:, 0])[:, None, None] * ramp[None, None, :, None]
    y = (vertical[:, 1] - vertical[:, 0])[:, None, None] * ramp[None, :, None, None]
    cells /= np.maximum(center[:, None, None] + x + y, 40.)
    rgb = cells.reshape(3, 4, 64, 64, 3).transpose(0, 2, 1, 3, 4).reshape(192, 256, 3)[:, :, ::-1]
    return np.ascontiguousarray(np.minimum(rgb, 1.).transpose(2, 0, 1)[None])


@dataclass
class Code:
    occupied: np.ndarray
    features: np.ndarray


def _tidl_ready():
    if not any((ROOT/"model"/"artifacts").glob("*tidl_net.bin")):
        return False
    try:
        import onnxruntime as ort
    except ImportError:
        return False
    return "TIDLExecutionProvider" in ort.get_available_providers()


class Engine:
    def __init__(self, backend="auto", *, model=None):
        if backend not in ("auto", "opencv", "cpu", "tidl"):
            raise ValueError("Motor auto, opencv veya tidl olmalı.")
        self.lock = threading.Lock()
        if model is not None and backend not in ("opencv", "cpu"):
            raise ValueError("Özel model denemesi için opencv motoru gerekli.")
        if backend == "tidl" or (backend == "auto" and _tidl_ready()):
            from tidl import Tidl
            self.accelerator = Tidl()
            self.name = "TIDL EP"
        else:
            self.accelerator = None
            binary = Path(model or ROOT/"model"/"yerli-yerinde.onnx").read_bytes()
            self.net = cv2.dnn.readNetFromONNX(np.frombuffer(binary, dtype=np.uint8))
            if int(cv2.__version__.split(".")[0]) == 4:
                self.net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
                self.net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)
            self.name = "OpenCV CPU"

    def encode(self, grid):
        x = 1. - prepare(grid)
        with self.lock:
            if self.accelerator is not None:
                out = self.accelerator.run(x)
            else:
                self.net.setInput(x)
                out = self.net.forward()
        if out.shape != (1, 32, 3, 4) or not np.isfinite(out).all():
            raise RuntimeError("Beklenmeyen model çıktısı.")
        data = out[0].reshape(32, 12).T
        vectors = data[:, 1:]
        unit = vectors / np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-7)
        return Code(data[:, 0].copy() > 0, unit)


def permutation_cycles(dist, present, seen):
    """Find closed permutation cycles (k >= 2) of uniquely, clearly matched occupied slots.

    Each directed edge a -> b means reference slot a's part is currently in slot b.
    Every edge must be the unique mutual argmin in both row and column across all
    occupied slots, with low distance and clear margin over every competing candidate.
    Cycles are rotated to start at their alphabetically smallest slot and sorted by it.
    """
    n = len(present)
    if n < 2:
        return []
    valid = present[:, None] & seen[None, :]
    costs = np.where(valid, dist, np.inf)
    row = costs.argmin(axis=1)
    col = costs.argmin(axis=0)
    row_next = np.partition(costs, 1, axis=1)[:, 1]
    col_next = np.partition(costs, 1, axis=0)[1, :]
    nxt = {}
    for a in range(n):
        if not (present[a] and seen[a]):
            continue
        b = int(row[a])
        if b == a or not (present[b] and seen[b]) or col[b] != a or not valid[a, b]:
            continue
        d = float(costs[a, b])
        if d <= .08 and 3 * d + .03 < float(min(row_next[a], col_next[b])):
            nxt[a] = b
    cycles = []
    visited = set()
    for start in sorted(nxt):
        if start in visited:
            continue
        path = []
        pos = {}
        cur = start
        while cur in nxt and cur not in visited and cur not in pos:
            pos[cur] = len(path)
            path.append(cur)
            cur = nxt[cur]
        if cur in pos:
            cycle = path[pos[cur]:]
            if len(cycle) >= 2:
                first = min(range(len(cycle)), key=lambda idx: cycle[idx])
                cycles.append(tuple(cycle[first:] + cycle[:first]))
        visited.update(path)
    cycles.sort(key=lambda cycle: cycle[0])
    return cycles


def cycle_swaps(cycle):
    """Return k-1 ordered slot swaps that resolve cycle c0 -> c1 -> ... -> c_{k-1} -> c0."""
    return [(cycle[i], cycle[i + 1]) for i in range(len(cycle) - 1)]


def reciprocal_swaps(dist, present, seen):
    """Yield mutually preferred 2-slot exchanges (compatibility wrapper over permutation_cycles)."""
    for cycle in permutation_cycles(dist, present, seen):
        if len(cycle) == 2:
            yield cycle[0], cycle[1]


def classify(ref, now, threshold=THRESHOLD):
    distances = np.clip(1. - ref.features @ now.features.T, 0., 2.)
    present, seen = ref.occupied, now.occupied
    labels = np.select([present & ~seen, ~present & seen,
                        present & seen & (distances.diagonal() > threshold)], [1, 2, 3], default=0)
    for cycle in permutation_cycles(distances, present, seen):
        labels[list(cycle)] = 3
    return labels, distances


def compare(ref, now):
    labels, dist = classify(ref, now)
    cells = [dict(slot=slot, state=STATES[label], distance=round(float(dist[i, i]), 5))
             for i, (slot, label) in enumerate(zip(GRID, labels))]
    actions = []
    done = set()
    for cycle in permutation_cycles(dist, ref.occupied, now.occupied):
        for a, b in cycle_swaps(cycle):
            actions.append(f"{GRID[a]} ile {GRID[b]} parçalarının yerini değiştirin.")
        done.update(cycle)
    # Only propose a swap or a relocation if both assignments are unambiguous.
    def match(i, j):
        candidates = np.flatnonzero((dist[i] <= THRESHOLD) & now.occupied & (labels != 0))
        sources = np.flatnonzero((dist[:, j] <= THRESHOLD) & ref.occupied & (labels != 0))
        return len(candidates) == len(sources) == 1 and candidates[0] == j and sources[0] == i

    for i, a in enumerate(GRID):
        if i in done or not labels[i]:
            continue
        for j, b in enumerate(GRID):
            if i == j or j in done:
                continue
            if labels[i] == labels[j] == 3 and match(i, j) and match(j, i):
                actions.append(f"{a} ile {b} parçalarının yerini değiştirin.")
            elif labels[i] == 1 and labels[j] == 2 and match(i, j):
                actions.append(f"{b} parçasını {a} gözüne taşıyın.")
            else:
                continue
            done.update((i, j))
            break
    for i, a in enumerate(GRID):
        if labels[i] and i not in done:
            actions.append(["", f"{a} gözüne eksik parçayı ekleyin.",
                            f"{a} gözündeki fazla parçayı çıkarın.",
                            f"{a} parçasını referansla karşılaştırın."][labels[i]])
    return dict(cells=cells, actions=actions, ok=not bool(labels.any()))


def demo(scenario):
    folder = ROOT/"model"/"prova"
    if scenario not in ("ok", "missing", "extra", "swap", "wrong", "mixed"):
        raise ValueError("Bilinmeyen senaryo.")
    return tuple(read_bgr(folder/(key + ".png")) for key in ("reference", scenario))
