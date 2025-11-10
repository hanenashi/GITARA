# github_api.py
import os
import json
import urllib.request
import urllib.error

# Where to store the GitHub token (plain text)
GITHUB_TOKEN_FILE = os.path.join(os.path.expanduser("~"), ".gitara_github_token")


def load_github_token():
    try:
        with open(GITHUB_TOKEN_FILE, "r", encoding="utf-8") as f:
            token = f.read().strip()
            return token or None
    except FileNotFoundError:
        return None
    except Exception:
        return None


def save_github_token(token):
    try:
        with open(GITHUB_TOKEN_FILE, "w", encoding="utf-8") as f:
            f.write(token.strip())
    except Exception:
        # Worst case: fail silently; the in-memory token still works for this run
        pass


def github_create_repo(token, name, description, private_flag):
    """
    Call GitHub API to create a new repo under the authenticated user.
    Returns (ok, data_or_error_string).
    On success, data_or_error_string is a dict with clone_url/html_url.
    """
    url = "https://api.github.com/user/repos"
    payload = {
        "name": name,
        "description": description or "",
        "private": bool(private_flag),
    }
    data = json.dumps(payload).encode("utf-8")

    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Authorization", f"token {token}")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", "GITARA")

    try:
        with urllib.request.urlopen(req) as resp:
            status = resp.getcode()
            body = resp.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        try:
            body = e.read().decode("utf-8", errors="ignore")
        except Exception:
            body = str(e)
        return False, f"HTTP {e.code}: {body}"
    except Exception as e:
        return False, str(e)

    if status in (200, 201):
        try:
            info = json.loads(body)
        except Exception:
            return False, f"Could not parse GitHub response: {body[:400]}"
        return True, {
            "clone_url": info.get("clone_url"),
            "html_url": info.get("html_url"),
        }
    else:
        return False, f"HTTP {status}: {body}"
