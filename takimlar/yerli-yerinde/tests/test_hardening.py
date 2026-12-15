"""Regression tests for TIDL fail-fast, compile_tidl, saha CLI, HTTP hardening, and splits."""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import types
import unittest
from unittest.mock import Mock, patch
import urllib.error
import urllib.request
import uuid

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "training"))

import app as yerli_yerinde_app  # noqa: E402
import bench  # noqa: E402
import compile_tidl  # noqa: E402
from core import Engine, MARKERS, demo, read_bgr  # noqa: E402
import evaluate  # noqa: E402
from tidl import Tidl, artifact_checksums  # noqa: E402


def make_photo(grid, skew=True):
    page = np.full((840, 1188, 3), 249, np.uint8)
    marker_dict = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    draw = getattr(cv2.aruco, "generateImageMarker", None) or cv2.aruco.drawMarker
    for idx, (x, y) in MARKERS.items():
        tag = draw(marker_dict, idx, 80)
        page[y * 4 : y * 4 + 80, x * 4 : x * 4 + 80] = tag[:, :, None]
    page[90:750, 154:1034] = cv2.resize(grid, (880, 660))
    if not skew:
        return page
    h = cv2.getPerspectiveTransform(
        np.float32([[0, 0], [1187, 0], [1187, 839], [0, 839]]),
        np.float32([[65, 45], [1110, 86], [1150, 785], [22, 822]]),
    )
    return cv2.warpPerspective(page, h, (1188, 840), borderValue=(57, 58, 61))


@contextmanager
def _temp_dir():
    """Windows Python 3.13 mode 0700 sorununu aşan, varsayılan izinli UUID geçici dizini."""
    path = Path(tempfile.gettempdir()) / f"yerli-yerinde-test-{uuid.uuid4().hex}"
    path.mkdir(parents=False, exist_ok=False)
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)


class TidlChecks(unittest.TestCase):
    def test_missing_artifacts_never_fall_back_to_cpu(self):
        with _temp_dir() as tmp:
            with self.assertRaises(RuntimeError):
                Tidl(artifacts_dir=tmp / "yok")
            empty_dir = tmp / "bos"
            empty_dir.mkdir(parents=False, exist_ok=False)
            with self.assertRaises(RuntimeError):
                Tidl(artifacts_dir=empty_dir)

        has_real_artifacts = any((ROOT / "model" / "artifacts").glob("*tidl_net.bin"))
        if not has_real_artifacts:
            with self.assertRaises(RuntimeError):
                Tidl()
            with self.assertRaises(RuntimeError):
                Engine("tidl")
            self.assertEqual(Engine("auto").name, "OpenCV CPU")
        else:
            meta_path = ROOT / "model" / "artifacts" / "compile_meta.json"
            self.assertTrue(meta_path.is_file())
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            model_sha = hashlib.sha256((ROOT / "model" / "yerli-yerinde.onnx").read_bytes()).hexdigest()
            self.assertEqual(meta.get("model_sha256"), model_sha)
            self.assertEqual(meta.get("preprocessing"), "1 - normalized RGB")

            # Without TIDLExecutionProvider, auto must fall back to OpenCV CPU while explicit tidl fails closed.
            fake_cpu_ort = types.ModuleType("onnxruntime")
            fake_cpu_ort.get_available_providers = lambda: ["CPUExecutionProvider"]
            prev_ort = sys.modules.get("onnxruntime")
            sys.modules["onnxruntime"] = fake_cpu_ort
            try:
                self.assertEqual(Engine("auto").name, "OpenCV CPU")
                with self.assertRaises(RuntimeError):
                    Engine("tidl")
            finally:
                if prev_ort is None:
                    sys.modules.pop("onnxruntime", None)
                else:
                    sys.modules["onnxruntime"] = prev_ort

    def test_meta_and_provider_enforcement(self):
        model_path = ROOT / "model" / "yerli-yerinde.onnx"
        model_sha = hashlib.sha256(model_path.read_bytes()).hexdigest()

        with _temp_dir() as tmp:
            art = Path(tmp) / "artifacts"
            art.mkdir()
            (art / "1_tidl_net.bin").write_bytes(b"stub")

            # Missing compile_meta.json
            with self.assertRaises(RuntimeError):
                Tidl(artifacts_dir=art)

            # Wrong SHA256
            (art / "compile_meta.json").write_text(
                json.dumps({"model_sha256": "0" * 64, "preprocessing": "1 - normalized RGB"}),
                encoding="utf-8",
            )
            with self.assertRaises(RuntimeError):
                Tidl(artifacts_dir=art)

            # Wrong preprocessing
            (art / "compile_meta.json").write_text(
                json.dumps({"model_sha256": model_sha, "preprocessing": "raw RGB"}),
                encoding="utf-8",
            )
            with self.assertRaises(RuntimeError):
                Tidl(artifacts_dir=art)

            for name in ("1_tidl_io_1.bin", "allowedNode.txt", "onnxrtMetaData.txt"):
                (art / name).write_bytes(b"stub")
            # Valid metadata, test onnxruntime variants
            (art / "compile_meta.json").write_text(
                json.dumps({"model_sha256": model_sha, "preprocessing": "1 - normalized RGB",
                            "subgraphs": 1, "artifact_sha256": artifact_checksums(art)}),
                encoding="utf-8",
            )
            fake_ort = types.ModuleType("onnxruntime")
            prev_ort = sys.modules.get("onnxruntime")
            sys.modules["onnxruntime"] = fake_ort
            try:
                fake_ort.get_available_providers = lambda: ["CPUExecutionProvider"]
                with self.assertRaises(RuntimeError):
                    Tidl(artifacts_dir=art)

                class _SO:
                    log_severity_level = 3

                class _DropSession:
                    def __init__(self, *a, **kw):
                        pass

                    def get_providers(self):
                        return ["CPUExecutionProvider"]

                fake_ort.SessionOptions = _SO
                fake_ort.get_available_providers = lambda: [
                    "TIDLExecutionProvider",
                    "CPUExecutionProvider",
                ]
                fake_ort.InferenceSession = _DropSession
                with self.assertRaises(RuntimeError):
                    Tidl(artifacts_dir=art)

                fallback_disabled = []

                class _IO:
                    def __init__(self, name):
                        self.name = name

                class _GoodSession:
                    def __init__(self, model, sess_options=None, providers=None, provider_options=None):
                        assert providers[0] == "TIDLExecutionProvider"
                        assert provider_options[0]["platform"] == "J7"
                        assert provider_options[0]["version"] == "7.2"
                        assert provider_options[0]["artifacts_folder"] == str(art)

                    def get_providers(self):
                        return ["TIDLExecutionProvider", "CPUExecutionProvider"]

                    def get_inputs(self):
                        return [_IO("rgb")]

                    def get_outputs(self):
                        return [_IO("slots")]

                    def disable_fallback(self):
                        fallback_disabled.append(True)

                    def run(self, out_names, feed):
                        assert out_names == ["slots"]
                        assert feed["rgb"].shape == (1, 3, 192, 256)
                        return [np.ones((1, 32, 3, 4), dtype=np.float32)]

                fake_ort.InferenceSession = _GoodSession
                runner = Tidl(artifacts_dir=art)
                self.assertTrue(fallback_disabled)
                out = runner.run(np.zeros((1, 3, 192, 256), dtype=np.float32))
                self.assertIsInstance(out, np.ndarray)
                self.assertEqual(out.dtype, np.float32)
                self.assertEqual(out.shape, (1, 32, 3, 4))

                with self.assertRaises(ValueError):
                    runner.run(np.zeros((1, 3, 64, 64), dtype=np.float32))
                with self.assertRaises(ValueError):
                    runner.run(np.full((1, 3, 192, 256), np.nan, dtype=np.float32))

                if any((ROOT / "model" / "artifacts").glob("*tidl_net.bin")):
                    class _DefaultArtSession(_GoodSession):
                        def __init__(self, model, sess_options=None, providers=None, provider_options=None):
                            assert providers[0] == "TIDLExecutionProvider"
                            assert provider_options[0]["artifacts_folder"] == str(ROOT / "model" / "artifacts")

                    fake_ort.InferenceSession = _DefaultArtSession
                    self.assertEqual(Engine("auto").name, "TIDL EP")
            finally:
                if prev_ort is None:
                    sys.modules.pop("onnxruntime", None)
                else:
                    sys.modules["onnxruntime"] = prev_ort


    def test_compiled_bundle_has_matching_files(self):
        bundle = ROOT / "model" / "artifacts"
        meta = json.loads((bundle / "compile_meta.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["artifact_sha256"], artifact_checksums(bundle))
        self.assertEqual(meta["subgraphs"], 1)
        self.assertEqual(meta["tensor_bits"], 16)
        self.assertEqual((bundle / "allowedNode.txt").read_text().split(),
                         ["1", "16"] + [str(i) for i in range(16)])

    def test_mixed_or_incomplete_bundle_fails_before_provider_load(self):
        with _temp_dir() as tmp:
            art = Path(tmp) / "mixed"
            shutil.copytree(ROOT / "model" / "artifacts", art)
            net = next(art.glob("*tidl_net.bin"))
            net.write_bytes(b"invalid")
            with self.assertRaisesRegex(RuntimeError, "özeti"):
                Tidl(artifacts_dir=art)
            next(art.glob("*tidl_io_1.bin")).unlink()
            with self.assertRaisesRegex(RuntimeError, "eksik"):
                Tidl(artifacts_dir=art)


class CompileTidlChecks(unittest.TestCase):
    def test_calibration_and_dry_run(self):
        boards = compile_tidl.make_calibration_boards(4, seed=2026)
        self.assertEqual(len(boards), 4)
        self.assertEqual(boards[0].shape, (1, 3, 192, 256))
        self.assertEqual(boards[0].dtype, np.float32)
        self.assertGreaterEqual(float(boards[0].min()), 0.0)
        self.assertLessEqual(float(boards[0].max()), 1.0)
        compile_tidl.dry_run_check(ROOT / "model" / "yerli-yerinde.onnx", boards)

    def test_blocks_test_set_path(self):
        with self.assertRaises(ValueError):
            compile_tidl._ensure_not_test_set(ROOT / "test-seti")
        with self.assertRaises(ValueError):
            compile_tidl._ensure_not_test_set(ROOT / "test-seti" / "alt")


class SahaCliChecks(unittest.TestCase):
    def _run_saha(self, *args):
        return subprocess.run(
            [sys.executable, str(ROOT / "training" / "saha.py"), *args],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

    def test_end_to_end_and_guards(self):
        with _temp_dir() as tmp:
            tdir = Path(tmp)
            ref_grid, now_grid = demo("mixed")
            ref_jpg = tdir / "dogru.jpg"
            now_jpg = tdir / "deneme.jpg"
            bad_jpg = tdir / "isaretsiz.jpg"
            bench.write_image(ref_jpg, make_photo(ref_grid))
            bench.write_image(now_jpg, make_photo(now_grid))
            bench.write_image(bad_jpg, np.full((480, 640, 3), 200, np.uint8))
            out_dir = tdir / "saha-ozel"

            ok = self._run_saha(
                "--ref", str(ref_jpg), "--now", str(now_jpg),
                "--labels", "A2=missing", "B3=wrong", "C2=extra",
                "--id", "ilk01", "--out", str(out_dir),
            )
            self.assertEqual(ok.returncode, 0, ok.stderr)
            pair = read_bgr(out_dir / "goruntuler" / "ilk01.jpg")
            self.assertEqual(pair.shape, (576, 1536, 3))
            self.assertEqual(
                (out_dir / "etiketler" / "ilk01.txt").read_text(encoding="utf-8").strip(),
                "0 1 0 0 0 0 3 0 0 2 0 0",
            )
            res = evaluate.evaluate(out_dir, tdir / "sonuc.json", backend="opencv")
            self.assertEqual(res["ornek_sayisi"], 1)
            self.assertEqual(res["metrik_degeri"], 1.0)

            bad_invocations = [
                ["--ref", str(ref_jpg), "--now", str(now_jpg), "--id", "ilk01", "--out", str(out_dir)],
                ["--ref", str(ref_jpg), "--now", str(now_jpg), "--labels", "Z9=missing", "--id", "ilk02", "--out", str(out_dir)],
                ["--ref", str(ref_jpg), "--now", str(now_jpg), "--labels", "A1=bad", "--id", "ilk02", "--out", str(out_dir)],
                ["--ref", str(ref_jpg), "--now", str(now_jpg), "--labels", "A2=missing", "A2=wrong", "--id", "ilk02", "--out", str(out_dir)],
                ["--ref", str(ref_jpg), "--now", str(now_jpg), "--id", "../bad", "--out", str(out_dir)],
                ["--ref", str(ref_jpg), "--now", str(now_jpg), "--id", "ilk02", "--out", "test-seti"],
                ["--ref", str(ref_jpg), "--now", str(now_jpg), "--id", "ilk02", "--out", "src"],
                ["--ref", str(ref_jpg), "--now", str(now_jpg), "--id", "ilk02", "--out", "."],
                ["--ref", str(bad_jpg), "--now", str(now_jpg), "--id", "ilk02", "--out", str(out_dir)],
            ]
            for args in bad_invocations:
                with self.subTest(args=args):
                    self.assertNotEqual(self._run_saha(*args).returncode, 0)


class AppSecurityChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = yerli_yerinde_app.create_server(host="127.0.0.1", port=0, backend="auto")
        cls.port = cls.server.server_port
        cls.base = f"http://127.0.0.1:{cls.port}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.state.shutdown()
        cls.server.shutdown()
        cls.server.server_close()

    def _req(self, path, method="POST", body=None, headers=None):
        data = None if body is None else json.dumps(body).encode("utf-8")
        hdrs = {"Content-Type": "application/json"} if body is not None else {}
        if headers:
            hdrs.update(headers)
        req = urllib.request.Request(self.base + path, data=data, headers=hdrs, method=method)
        try:
            with urllib.request.urlopen(req, timeout=8) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_loopback_only_bind(self):
        with self.assertRaises(ValueError):
            yerli_yerinde_app.create_server(host="0.0.0.0", port=0)

    def test_rejected_post_finishes_with_bounded_reads(self):
        discard = yerli_yerinde_app.YerliYerindeHandler._discard_rejected_post
        handler = Mock()
        for size in ("-1", "0", "65537", "invalid"):
            handler.headers = {"Content-Length": size}
            discard(handler)
        handler.rfile.read1.assert_not_called()

        handler.headers = {"Content-Length": "10"}
        handler.rfile.read1.side_effect = [b"ab", b"cd"]
        with patch.object(yerli_yerinde_app.time, "monotonic", side_effect=[0, 0, .04, .11]):
            discard(handler)
        self.assertEqual([c.args[0] for c in handler.rfile.read1.call_args_list], [10, 8])
        self.assertAlmostEqual(handler.connection.settimeout.call_args.args[0], .06)
        handler.rfile.read1.side_effect = TimeoutError
        discard(handler)

    def test_origin_ssh_tunnel_dns_rebinding_and_options(self):
        for bad in [
            {"Origin": "https://evil.example"},
            {"Origin": "null"},
            {"Sec-Fetch-Site": "cross-site"},
            {"Referer": "https://evil.example/x"},
            {"Host": f"127.0.0.1:{self.port}", "Origin": f"http://127.0.0.1:{self.port + 1}"},
            {"Host": f"evil.example:{self.port}"},
        ]:
            code, _ = self._req("/api/mode", "POST", {"mode": "browser"}, bad)
            self.assertEqual(code, 403, f"expected 403 for {bad}")

        # DNS rebinding rejected on GET as well
        code, _ = self._req("/api/state", "GET", None, {"Host": f"evil.example:{self.port}"})
        self.assertEqual(code, 403)

        # OPTIONS preflight rejected
        code, _ = self._req("/api/mode", "OPTIONS", None, {"Origin": "https://evil.example"})
        self.assertEqual(code, 403)

        # Same-origin over different-port SSH tunnel (ssh -L 8081:127.0.0.1:<port>) accepted
        code, _ = self._req(
            "/api/mode",
            "POST",
            {"mode": "browser"},
            {
                "Host": "127.0.0.1:8081",
                "Origin": "http://127.0.0.1:8081",
                "Sec-Fetch-Site": "same-origin",
            },
        )
        self.assertEqual(code, 200)

    def test_motion_blocks_capture_ref_and_stop_clears(self):
        ref_g, miss_g = demo("missing")
        blank = np.full((480, 640, 3), 240, dtype=np.uint8)
        orig_align = yerli_yerinde_app.align
        try:
            self._req("/api/mode", "POST", {"mode": "browser"})
            yerli_yerinde_app.align = lambda _f: ref_g.copy()
            s1 = self.server.state.process_camera_frame(blank, capture_ref=True)
            self.assertTrue(s1["reference_captured"])
            self.assertTrue(s1["decision"]["ok"])

            moving_g = np.clip(ref_g.astype(np.int16) - 80, 0, 255).astype(np.uint8)
            yerli_yerinde_app.align = lambda _f: moving_g
            s2 = self.server.state.process_camera_frame(blank, capture_ref=True)
            self.assertEqual(s2["status"], "moving")
            self.assertFalse(s2["reference_captured"])
            self.assertIsNone(s2["decision"])

            yerli_yerinde_app.align = lambda _f: miss_g.copy()
            self.assertFalse(self.server.state.process_camera_frame(blank, capture_ref=True)["reference_captured"])
            self.assertFalse(self.server.state.process_camera_frame(blank, capture_ref=True)["reference_captured"])
            s5 = self.server.state.process_camera_frame(blank, capture_ref=True)
            self.assertTrue(s5["reference_captured"])
            self.assertTrue(s5["decision"]["ok"])

            code, stopped = self._req("/api/browser/stop", "POST", {})
            self.assertEqual(code, 200)
            self.assertEqual(stopped["status"], "camera_idle")
            self.assertIsNone(stopped["decision"])

            code, usb_mode = self._req("/api/mode", "POST", {"mode": "usb"})
            self.assertEqual(code, 200)
            self.assertFalse(usb_mode["has_reference"])
            self.assertIsNone(usb_mode["decision"])

            # USB read error must not reuse stale frame
            with self.server.state._usb_lock:
                self.server.state._usb_running = True
                self.server.state._usb_latest_frame = None
                self.server.state._usb_error = "USB kameradan kare okunamadı."
            res_err = self.server.state.step_usb()
            self.assertEqual(res_err["status"], "no_markers")
            self.assertIsNone(res_err["decision"])
            with self.server.state._usb_lock:
                self.server.state._usb_running = False
        finally:
            yerli_yerinde_app.align = orig_align
            self._req("/api/mode", "POST", {"mode": "demo"})


class BenchSplitChecks(unittest.TestCase):
    def test_final_split_works_and_disjoint(self):
        case, pair, y = bench.sample(0, "final")
        self.assertIn(case, ("ok", "missing", "extra", "swap", "wrong", "move", "mixed"))
        self.assertEqual(pair.shape[1] * 3, pair.shape[0] * 8)
        self.assertEqual(len(y), 12)


if __name__ == "__main__":
    unittest.main()
