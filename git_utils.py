# git_utils.py
import os
import subprocess

# Default base folder for your repos
BASE_DIR = r"C:\GIT"

# Optional callback for logging git commands/output
_log_callback = None


def set_log_callback(cb):
    """
    Register a function that receives log lines (strings).
    Used by the GUI console.
    """
    global _log_callback
    _log_callback = cb


def _log(line: str):
    global _log_callback
    if _log_callback is not None:
        try:
            _log_callback(line)
        except Exception:
            # Don't let logging kill git calls
            pass


def run_git_command(repo_path, args):
    """
    Run a git command in the given repo (or folder) and return (ok, stdout, stderr).
    Also logs command and output via the optional log callback.
    """
    cmd_str = "git " + " ".join(args)
    _log(f"$ {cmd_str}")

    try:
        result = subprocess.run(
            ["git"] + args,
            cwd=repo_path,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            shell=False,
        )
        ok = (result.returncode == 0)

        out = (result.stdout or "").strip()
        err = (result.stderr or "").strip()

        if out:
            _log(out)
        if err:
            _log(err)

        return ok, out, err
    except Exception as e:
        msg = f"[git error] {e}"
        _log(msg)
        return False, "", str(e)


def find_git_repos(base_dir):
    """
    Return list of (name, full_path) of subfolders containing a .git dir.
    Only scans one level deep.
    """
    repos = []
    if not os.path.isdir(base_dir):
        return repos
    for entry in os.listdir(base_dir):
        full = os.path.join(base_dir, entry)
        if os.path.isdir(full) and os.path.isdir(os.path.join(full, ".git")):
            repos.append((entry, full))
    repos.sort(key=lambda x: x[0].lower())
    return repos


def get_repo_summary(repo_path):
    """
    Compose a human-readable summary: branch, upstream, status, last commit, tags, remotes.
    """
    lines = []

    # Current branch
    ok, out, err = run_git_command(repo_path, ["rev-parse", "--abbrev-ref", "HEAD"])
    if ok:
        lines.append(f"Branch: {out}")
    else:
        lines.append("Branch: (unknown)")
        if err:
            lines.append(f"[rev-parse error] {err}")

    # Upstream / ahead-behind
    ok, out, err = run_git_command(repo_path, ["rev-parse", "--abbrev-ref", "@{upstream}"])
    if ok:
        upstream = out
        ok2, out2, err2 = run_git_command(
            repo_path,
            ["rev-list", "--left-right", "--count", "HEAD...@{upstream}"]
        )
        if ok2 and out2:
            ahead_str, behind_str = out2.split()
            lines.append(f"Upstream: {upstream}  (ahead {ahead_str}, behind {behind_str})")
        else:
            lines.append(f"Upstream: {upstream}  (ahead/behind unknown)")
    else:
        lines.append("Upstream: (no upstream set)")

    # Status short
    ok, out, err = run_git_command(repo_path, ["status", "-sb"])
    lines.append("")
    if ok and out:
        lines.append("Status:")
        lines.extend("  " + line for line in out.splitlines())
    elif err:
        lines.append(f"[status error] {err}")

    # Last commit
    ok, out, err = run_git_command(repo_path, ["log", "-1", "--oneline", "--decorate"])
    lines.append("")
    if ok and out:
        lines.append("Last commit:")
        lines.append("  " + out)
    else:
        lines.append("Last commit: (none)")

    # Tags
    ok, out, err = run_git_command(repo_path, ["tag", "--sort=-creatordate"])
    lines.append("")
    if ok and out:
        tags = out.splitlines()
        lines.append(f"Tags ({len(tags)}):")
        for t in tags[:20]:
            lines.append("  " + t)
        if len(tags) > 20:
            lines.append(f"  ... ({len(tags)-20} more)")
    else:
        lines.append("Tags: (none)")

    # Remotes
    ok, out, err = run_git_command(repo_path, ["remote", "-v"])
    lines.append("")
    if ok and out:
        lines.append("Remotes:")
        for line in out.splitlines():
            lines.append("  " + line)
    else:
        lines.append("Remotes: (none)")

    return "\n".join(lines)
