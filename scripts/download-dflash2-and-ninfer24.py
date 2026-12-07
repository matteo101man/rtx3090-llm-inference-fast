import hashlib
import os
import shutil
import sys
import time
import urllib.request
import zipfile

ROOT = os.environ.get("AIMODELS_ROOT", r"F:\AIModels")

DFLASH2_URL = "https://huggingface.co/maternion/Inkling-2-Mini-DFlash2-GGUF/resolve/main/Inkling-2-Mini-DFlash2-Draft-Q4_K_M.gguf"
DFLASH2_DST = os.path.join(ROOT, "models", "inkling-2-mini-unbound", "Inkling-2-Mini-DFlash2-Draft-Q4_K_M.gguf")

NINFER_URL = "https://github.com/ashalliants/ninfer-3090/releases/download/v0.24.0-rtx3090/ninfer-rtx3090-windows-x64-0.24.0-rtx3090.zip"
NINFER_SHA = "https://github.com/ashalliants/ninfer-3090/releases/download/v0.24.0-rtx3090/SHA256SUMS-v0.24.0-windows.txt"
NINFER_ZIP = os.path.join(ROOT, ".cache", "tmp", "ninfer-rtx3090-windows-x64-0.24.0-rtx3090.zip")
NINFER_DIR = os.path.join(ROOT, "engines", "ninfer-3090")


def download_resumable(url, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "python"})
    with urllib.request.urlopen(req, timeout=30) as r:
        final_url = r.geturl()
        total = int(r.headers.get("Content-Length", "0"))
    have = os.path.getsize(dst) if os.path.exists(dst) else 0
    if total > 0 and have == total:
        print(f"[SKIP] Already downloaded: {dst} ({total / 1e6:.1f} MB)")
        return
    if have > total and total > 0:
        os.remove(dst)
        have = 0
    print(f"[GET]  {os.path.basename(dst)} ({have / 1e6:.1f} / {total / 1e6:.1f} MB)")
    t0 = time.time()
    start_have = have
    while True:
        headers = {"User-Agent": "python"}
        if have > 0:
            headers["Range"] = f"bytes={have}-"
        try:
            r = urllib.request.Request(final_url, headers=headers)
            with urllib.request.urlopen(r, timeout=60) as resp:
                mode = "ab" if have > 0 and resp.status == 206 else "wb"
                if mode == "wb":
                    have = 0
                    start_have = 0
                with open(dst, mode) as f:
                    last_print = time.time()
                    while True:
                        buf = resp.read(262144)
                        if not buf:
                            break
                        f.write(buf)
                        have += len(buf)
                        now = time.time()
                        if now - last_print >= 5.0:
                            rate = (have - start_have) / max(0.1, now - t0) / 1e6
                            pct = 100.0 * have / total if total else 0.0
                            eta = (total - have) / max(1.0, rate * 1e6) / 60.0 if rate > 0 else 999
                            print(f"  {pct:5.1f}% ({have / 1e6:.1f}/{total / 1e6:.1f} MB) @ {rate:.2f} MB/s | ETA {eta:.1f} min", flush=True)
                            last_print = now
            if total == 0 or have >= total:
                break
        except Exception as e:
            print(f"  [WARN] Retry after error: {e}", flush=True)
            time.sleep(3)
    print(f"[DONE] {dst} ({have / 1e6:.1f} MB)")


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    if mode in ("all", "dflash2"):
        download_resumable(DFLASH2_URL, DFLASH2_DST)
    if mode in ("all", "ninfer"):
        download_resumable(NINFER_URL, NINFER_ZIP)
        print("[VERIFY] Checking SHA-256 of NInfer v0.24.0 archive...")
        with urllib.request.urlopen(urllib.request.Request(NINFER_SHA, headers={"User-Agent": "python"}), timeout=30) as r:
            sums = r.read().decode("utf-8", "replace")
        expected = None
        for line in sums.splitlines():
            if "ninfer-rtx3090-windows-x64-0.24.0-rtx3090.zip" in line:
                expected = line.split()[0].lower()
        h = hashlib.sha256()
        with open(NINFER_ZIP, "rb") as f:
            while chunk := f.read(1048576):
                h.update(chunk)
        got = h.hexdigest().lower()
        if expected and got != expected:
            raise RuntimeError(f"SHA-256 mismatch: expected={expected} got={got}")
        print(f"[OK] SHA-256 verified: {got}")

        tmp_ext = os.path.join(ROOT, ".cache", "tmp", "ninfer-0.24.0-ext")
        if os.path.exists(tmp_ext):
            shutil.rmtree(tmp_ext)
        with zipfile.ZipFile(NINFER_ZIP) as zf:
            zf.extractall(tmp_ext)
        subs = [d for d in os.listdir(tmp_ext) if os.path.isdir(os.path.join(tmp_ext, d))]
        src_dir = os.path.join(tmp_ext, subs[0]) if len(subs) == 1 else tmp_ext
        os.makedirs(os.path.dirname(NINFER_DIR), exist_ok=True)
        if os.path.exists(NINFER_DIR):
            bak = NINFER_DIR + ".bak"
            if os.path.exists(bak):
                shutil.rmtree(bak)
            os.rename(NINFER_DIR, bak)
        shutil.move(src_dir, NINFER_DIR)
        shutil.rmtree(tmp_ext, ignore_errors=True)
        os.remove(NINFER_ZIP)
        print(f"[OK] Installed NInfer-3090 v0.24.0 into {NINFER_DIR}")


if __name__ == "__main__":
    main()
