"""Apply the reviewed single-file patch to a matching ComfyUI checkout."""
import argparse
import hashlib
import os
from pathlib import Path
import stat
import uuid

BASE = "dd756d1f6a19dbfa3008b637780bab91cfb274b23f0908ed3a39d254bb9a8ad9"
FIXED = "fbf0dc341aa86b556ee31e5d49473c9e878683966a71da0ac896fb4ec5f64878"


def digest(data):
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def versions(root):
    target = root / "comfy" / "model_patcher.py"
    if target.is_symlink() or not target.is_file():
        raise SystemExit("Expected a regular comfy/model_patcher.py. Check the ComfyUI root.")
    raw = target.read_bytes()
    ending = b"\r\n" if b"\r\n" in raw else b"\n"
    if ending == b"\r\n" and b"\n" in raw.replace(ending, b""):
        raise SystemExit("Mixed line endings. No changes.")
    diff = Path(__file__).with_name("clip-deepclone.patch").read_bytes().splitlines()
    block = ending.join(line[1:] for line in diff if line.startswith(b"+") and not line.startswith(b"+++")) + ending
    anchor = b"        # multigpu clone should not have multigpu additional_models entry"
    if digest(raw) == FIXED:
        before, after = raw.replace(block, b"", 1), raw
    elif digest(raw) == BASE:
        before, after = raw, raw.replace(anchor, block + anchor, 1)
    else:
        raise SystemExit("Unsupported source or local edits. Nothing changed. Do not force the patch.")
    if digest(before) != BASE or digest(after) != FIXED:
        raise SystemExit("Patch verification failed. Nothing changed.")
    compile(after, str(target), "exec")
    return target, raw, before, after


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "install", "restore"])
    parser.add_argument("root", type=Path, help="ComfyUI directory containing main.py")
    args = parser.parse_args()
    target, raw, before, after = versions(args.root.resolve())
    print(target, "patched" if raw == after else "original")
    desired = after if args.action == "install" else before
    if args.action == "check" or raw == desired:
        return
    backup = target.with_name("model_patcher.py.multigpu-clip.bak")
    if args.action == "install" and not backup.exists():
        with backup.open("xb") as stream:
            stream.write(before)
    if backup.is_symlink() or not backup.is_file() or backup.read_bytes() != before:
        raise SystemExit("Missing or conflicting backup. Source unchanged.")
    tmp = target.with_name(".multigpu-clip-" + uuid.uuid4().hex + ".tmp")
    with tmp.open("xb") as stream:
        try:
            stream.write(desired)
        except OSError:
            stream.close()
            tmp.unlink()
            raise
    try:
        tmp.chmod(stat.S_IMODE(target.stat().st_mode))
        if tmp.read_bytes() != desired or target.read_bytes() != raw:
            raise SystemExit("File changed during operation. Stopped.")
        os.replace(tmp, target)
        if target.read_bytes() != desired:
            raise SystemExit("Verification failed. Inspect the backup.")
    finally:
        tmp.unlink(missing_ok=True)
    print("Verified", args.action, target)


if __name__ == "__main__":
    main()
