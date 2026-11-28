import argparse
import sys
import os
import shutil
from huggingface_hub import HfApi, snapshot_download, model_info

CACHE = os.path.expanduser("~/.cache/huggingface/hub")

def fmt_size(n):
    for unit in ("B", "K", "M", "G"):
        if n < 1024:
            return f"{n:.1f}{unit}" if unit != "B" else f"{n}B"
        n /= 1024
    return f"{n:.1f}T"

def hub_dir(repo_id):
    return os.path.join(CACHE, "models--" + repo_id.replace("/", "--"))

def cmd_search(args):
    api = HfApi()
    tag = "lora" if args.type == "lora" else None
    pipeline = "text-to-image" if args.type == "model" else None
    lib = "diffusers"
    results = api.list_models(search=args.query, pipeline_tag=pipeline,
                               library=lib, tags=[tag] if tag else None,
                               sort="downloads", direction=-1, limit=20)
    print(f"{'Repo ID':50s} {'Downloads':>10s}  {'Updated':14s}")
    print("-" * 76)
    for m in results:
        d = m.downloads or 0
        u = str(m.last_modified or "unknown")[:10]
        print(f"{m.modelId:50s} {d:>10d}  {u:14s}")

def cmd_install(args):
    repo_id = args.id
    print(f"Downloading {args.type}: {repo_id} ...")
    try:
        path = snapshot_download(repo_id)
        size = os.popen(f"du -sh {hub_dir(repo_id)} 2>/dev/null").read().split()[0] if os.path.exists(hub_dir(repo_id)) else "?"
        print(f"Installed: {repo_id}  ({size})")
        print(f"  Cache: {hub_dir(repo_id)}")
    except Exception as e:
        print(f"Error installing '{repo_id}': {e}")
        sys.exit(1)

def cmd_uninstall(args):
    repo_id = args.id
    d = hub_dir(repo_id)
    if not os.path.exists(d):
        print(f"Not found in cache: {repo_id}")
        print(f"  (looked in {d})")
        sys.exit(1)
    size = os.popen(f"du -sh {d} 2>/dev/null").read().split()[0] if os.path.exists(d) else "?"
    shutil.rmtree(d)
    print(f"Uninstalled: {repo_id}  (freed {size})")

LORA_FILES = ("adapter_config.json", "adapter_model.safetensors",
              "pytorch_lora_weights.safetensors", "pytorch_lora_weights.bin")


def repo_has_lora_files(path):
    snap = os.path.join(path, "snapshots")
    if not os.path.isdir(snap):
        return False
    for snapshot in os.listdir(snap):
        root_dir = os.path.join(snap, snapshot)
        for root, dirs, files in os.walk(root_dir):
            if any(f in files for f in LORA_FILES):
                return True
            # LoRA files normally live at the repo root or one level below.
            depth = root[len(root_dir):].count(os.sep)
            if depth >= 1:
                dirs[:] = []
    return False


def cmd_list(args):
    if not os.path.exists(CACHE):
        print("No cache directory found.")
        return
    items = []
    for d in os.listdir(CACHE):
        if not d.startswith("models--") and not d.startswith("lora--"):
            continue
        is_lora_prefix = d.startswith("lora--")
        path = os.path.join(CACHE, d)
        is_lora = is_lora_prefix or repo_has_lora_files(path)
        if args.type == "lora" and not is_lora:
            continue
        if args.type == "model" and is_lora:
            continue
        prefix = d[6:].replace("--", "/") if is_lora_prefix else d[8:].replace("--", "/")

        snap = os.path.join(CACHE, d, "snapshots")
        if not os.path.isdir(snap):
            continue

        for s in os.listdir(snap):
            size = os.popen(f"du -sh {os.path.join(CACHE, d)} 2>/dev/null").read().split()[0]
            tag = " [lora]" if is_lora else ""
            items.append((prefix, size, tag))
            break

    if not items:
        print(f"No {args.type}s cached.")
        return
    print(f"{'Repo ID':50s} {'Size':>8s}  Type")
    print("-" * 62)
    for name, size, tag in sorted(items):
        print(f"{name:50s} {size:>8s}{tag}")

def cmd_info(args):
    repo_id = args.id
    try:
        info = model_info(repo_id, files_metadata=True)
        print(f"ID:         {info.modelId}")
        print(f"Pipeline:   {info.pipeline_tag or 'N/A'}")
        print(f"Downloads:  {info.downloads or 0}")
        print(f"Likes:      {info.likes or 0}")
        print(f"License:    {info.cardData.get('license', 'N/A') if info.cardData else 'N/A'}")
        updated = str(info.last_modified or 'unknown')[:10]
        print(f"Updated:    {updated}")
        if info.cardData and info.cardData.get('tags'):
            print(f"Tags:       {', '.join(info.cardData['tags'][:10])}")
        if info.siblings:
            files = [(s.rfilename, s.size) for s in info.siblings if s.size]
            total = sum(s[0] for s in [(s.size, s.rfilename) for s in info.siblings if s.size])
            print(f"Files:      {len(files)} files, {fmt_size(total)} total")
            for fname, fsize in sorted(files, key=lambda x: -x[1])[:10]:
                print(f"  {fname:50s} {fmt_size(fsize):>8s}")
    except Exception as e:
        print(f"Error fetching info for '{repo_id}': {e}")
        sys.exit(1)

def cmd_clean(args):
    if not os.path.exists(CACHE):
        print("No cache directory found.")
        return
    blobs_dir = os.path.join(CACHE, "blobs")
    if not os.path.exists(blobs_dir):
        print("No blobs directory (nothing to clean).")
        return
    refs = set()
    for d in os.listdir(CACHE):
        dpath = os.path.join(CACHE, d)
        if d.startswith("models--") or d.startswith("lora--") or d.startswith("spaces--"):
            snap = os.path.join(dpath, "snapshots")
            if os.path.isdir(snap):
                for s in os.listdir(snap):
                    for f in os.listdir(os.path.join(snap, s)):
                        refs.add(f)
    total = 0
    count = 0
    for f in os.listdir(blobs_dir):
        fpath = os.path.join(blobs_dir, f)
        if os.path.isfile(fpath) and f not in refs:
            size = os.path.getsize(fpath)
            os.remove(fpath)
            total += size
            count += 1
    if count:
        print(f"Cleaned {count} orphaned blob(s), freed {fmt_size(total)}")
    else:
        print("No orphaned blobs found.")

def main():
    parser = argparse.ArgumentParser(
        description="Manage HuggingFace models and LoRAs for generate.py")
    parser.add_argument("command", type=str,
                        choices=["search", "install", "uninstall", "list", "info", "clean"],
                        help="Operation")
    parser.add_argument("type", type=str, nargs="?", choices=["model", "lora"], default=None,
                        help="Type: model or lora (optional for clean)")
    parser.add_argument("id", type=str, nargs="?", default=None,
                        help="Repo ID or search query")
    parser.add_argument("--query", type=str, default=None,
                        help="Search query (for search command)")
    args = parser.parse_args()

    if args.command == "search":
        if not args.id:
            print("Usage: python manage.py search model|lora <query>")
            sys.exit(1)
        args.query = args.id
        cmd_search(args)
    elif args.command == "install":
        if not args.id:
            print("Usage: python manage.py install model|lora <repo_id>")
            sys.exit(1)
        cmd_install(args)
    elif args.command == "uninstall":
        if not args.id:
            print("Usage: python manage.py uninstall model|lora <repo_id>")
            sys.exit(1)
        cmd_uninstall(args)
    elif args.command == "list":
        cmd_list(args)
    elif args.command == "info":
        if not args.id:
            print("Usage: python manage.py info model|lora <repo_id>")
            sys.exit(1)
        cmd_info(args)
    elif args.command == "clean":
        cmd_clean(args)

if __name__ == "__main__":
    main()
