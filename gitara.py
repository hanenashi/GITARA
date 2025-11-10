import os
import subprocess
import sys
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog

# Default base folder for your repos
BASE_DIR = r"C:\GIT"


def run_git_command(repo_path, args):
    """
    Run a git command in the given repo (or folder) and return (ok, stdout, stderr).
    """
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
        return ok, result.stdout.strip(), result.stderr.strip()
    except Exception as e:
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


class GitManagerGUI:
    def __init__(self, root, base_dir):
        self.root = root
        self.base_dir = base_dir
        self.repos = []

        self.root.title("GITARA – Mini Git Manager")
        self.root.geometry("900x600")

        self.create_menu()
        self.create_widgets()
        self.refresh_repo_list()

    # ----- menu -----
    def create_menu(self):
        menubar = tk.Menu(self.root)

        file_menu = tk.Menu(menubar, tearoff=False)
        file_menu.add_command(label="Set base folder...", command=self.change_base_dir)
        file_menu.add_command(label="Init repo in folder...", command=self.init_repo_in_folder)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.destroy)

        menubar.add_cascade(label="File", menu=file_menu)
        self.root.config(menu=menubar)

    # ----- layout -----
    def create_widgets(self):
        main = ttk.Frame(self.root)
        main.pack(fill=tk.BOTH, expand=True)

        # Left: repo list
        left = ttk.Frame(main, width=250)
        left.pack(side=tk.LEFT, fill=tk.Y)
        left.pack_propagate(False)

        top_left = ttk.Frame(left)
        top_left.pack(fill=tk.X, pady=4, padx=4)

        ttk.Label(top_left, text="Repositories").pack(side=tk.LEFT)
        self.refresh_button = ttk.Button(top_left, text="Refresh", command=self.refresh_repo_list)
        self.refresh_button.pack(side=tk.RIGHT)

        self.repo_listbox = tk.Listbox(left, exportselection=False)
        self.repo_listbox.pack(fill=tk.BOTH, expand=True, padx=4, pady=(0, 4))
        self.repo_listbox.bind("<<ListboxSelect>>", self.on_repo_select)

        # Base folder label
        self.base_label = ttk.Label(left, text=f"Base: {self.base_dir}")
        self.base_label.pack(fill=tk.X, padx=4, pady=(0, 4))

        # Right: info + buttons
        right = ttk.Frame(main)
        right.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        # Buttons row
        btn_frame = ttk.Frame(right)
        btn_frame.pack(fill=tk.X, pady=4)

        self.btn_pull = ttk.Button(btn_frame, text="Pull", command=self.pull_repo)
        self.btn_pull.pack(side=tk.LEFT, padx=2)

        self.btn_push = ttk.Button(btn_frame, text="Push", command=self.push_repo)
        self.btn_push.pack(side=tk.LEFT, padx=2)

        self.btn_quick_commit = ttk.Button(btn_frame, text="Quick Commit", command=self.quick_commit)
        self.btn_quick_commit.pack(side=tk.LEFT, padx=2)

        self.btn_tag = ttk.Button(btn_frame, text="Tag", command=self.create_tag)
        self.btn_tag.pack(side=tk.LEFT, padx=2)

        self.btn_pages = ttk.Button(btn_frame, text="Publish to gh-pages", command=self.publish_pages)
        self.btn_pages.pack(side=tk.LEFT, padx=2)

        # Repo path label
        self.repo_label = ttk.Label(right, text="No repository selected")
        self.repo_label.pack(fill=tk.X, padx=4, pady=(4, 2))

        # Summary text
        self.summary_text = tk.Text(right, wrap=tk.NONE, state=tk.DISABLED)
        self.summary_text.pack(fill=tk.BOTH, expand=True, padx=4, pady=(0, 4))

        # Scrollbars
        yscroll = ttk.Scrollbar(self.summary_text, orient=tk.VERTICAL, command=self.summary_text.yview)
        xscroll = ttk.Scrollbar(self.summary_text, orient=tk.HORIZONTAL, command=self.summary_text.xview)
        self.summary_text.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
        yscroll.pack(side=tk.RIGHT, fill=tk.Y)
        xscroll.pack(side=tk.BOTTOM, fill=tk.X)

    # ----- base dir & repo list -----
    def change_base_dir(self):
        new_dir = filedialog.askdirectory(
            initialdir=self.base_dir or os.getcwd(),
            title="Select base folder for repositories"
        )
        if new_dir:
            self.base_dir = new_dir
            self.base_label.config(text=f"Base: {self.base_dir}")
            self.refresh_repo_list()

    def init_repo_in_folder(self):
        folder = filedialog.askdirectory(
            initialdir=self.base_dir or os.getcwd(),
            title="Select folder to initialize as git repo"
        )
        if not folder:
            return

        git_dir = os.path.join(folder, ".git")
        if os.path.isdir(git_dir):
            messagebox.showinfo("Already a repo", f"This folder is already a git repo:\n{folder}")
            return

        ok, out, err = run_git_command(folder, ["init"])
        if ok:
            messagebox.showinfo("Repo initialized", f"Initialized Git repository in:\n{folder}")
            # If under base folder, refresh so it appears in the list
            if os.path.abspath(folder).startswith(os.path.abspath(self.base_dir)):
                self.refresh_repo_list()
        else:
            messagebox.showerror("Init failed", err or "git init failed.")

    def refresh_repo_list(self):
        self.repos = find_git_repos(self.base_dir)
        self.repo_listbox.delete(0, tk.END)
        for name, path in self.repos:
            self.repo_listbox.insert(tk.END, name)

    def get_selected_repo(self):
        sel = self.repo_listbox.curselection()
        if not sel:
            return None, None
        idx = sel[0]
        if idx < 0 or idx >= len(self.repos):
            return None, None
        return self.repos[idx]

    # ----- UI helpers -----
    def on_repo_select(self, event=None):
        name, path = self.get_selected_repo()
        if not path:
            return
        self.repo_label.config(text=f"{name}  ({path})")
        summary = get_repo_summary(path)
        self.set_summary(summary)

    def set_summary(self, text):
        self.summary_text.config(state=tk.NORMAL)
        self.summary_text.delete("1.0", tk.END)
        self.summary_text.insert(tk.END, text)
        self.summary_text.config(state=tk.DISABLED)

    # ----- git actions -----
    def pull_repo(self):
        name, path = self.get_selected_repo()
        if not path:
            messagebox.showwarning("No repo", "Select a repository first.")
            return
        ok, out, err = run_git_command(path, ["pull"])
        self.on_repo_select()
        if ok:
            messagebox.showinfo("Pull", out or "Pull successful.")
        else:
            messagebox.showerror("Pull error", err or "Pull failed.")

    def push_repo(self):
        name, path = self.get_selected_repo()
        if not path:
            messagebox.showwarning("No repo", "Select a repository first.")
            return
        ok, out, err = run_git_command(path, ["push"])
        self.on_repo_select()
        if ok:
            messagebox.showinfo("Push", out or "Push successful.")
        else:
            messagebox.showerror("Push error", err or "Push failed.")

    def quick_commit(self):
        name, path = self.get_selected_repo()
        if not path:
            messagebox.showwarning("No repo", "Select a repository first.")
            return

        # Anything to commit?
        ok, out, err = run_git_command(path, ["status", "--porcelain"])
        if not ok:
            messagebox.showerror("Status error", err or "Could not check status.")
            return
        if not out.strip():
            messagebox.showinfo("Nothing to commit", "Working tree clean.")
            return

        default_msg = "auto commit " + datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        msg = simpledialog.askstring(
            "Commit message",
            "Message:",
            initialvalue=default_msg,
            parent=self.root
        )
        if msg is None or not msg.strip():
            return

        # git add -A
        ok, out, err = run_git_command(path, ["add", "-A"])
        if not ok:
            messagebox.showerror("Add error", err or "git add failed.")
            return

        ok, out, err = run_git_command(path, ["commit", "-m", msg])
        self.on_repo_select()
        if ok:
            messagebox.showinfo("Commit", out or "Commit successful.")
        else:
            messagebox.showerror("Commit error", err or "Commit failed.")

    def create_tag(self):
        name, path = self.get_selected_repo()
        if not path:
            messagebox.showwarning("No repo", "Select a repository first.")
            return

        # Make sure there is at least one commit (HEAD must exist)
        ok_head, _, _ = run_git_command(path, ["rev-parse", "--verify", "HEAD"])
        if not ok_head:
            messagebox.showwarning(
                "No commits yet",
                "Cannot create a tag because this repository has no commits yet.\n\n"
                "Make at least one commit (e.g. with Quick Commit) first."
            )
            return

        tag_name = simpledialog.askstring(
            "New tag",
            "Tag name (e.g. v0.1.0):",
            parent=self.root
        )
        if not tag_name:
            return

        tag_msg = simpledialog.askstring(
            "Tag message",
            "Tag message (optional):",
            parent=self.root
        )

        args = ["tag", "-a", tag_name]
        if tag_msg:
            args += ["-m", tag_msg]
        else:
            args += ["-m", tag_name]

        ok, out, err = run_git_command(path, args)
        if not ok:
            messagebox.showerror("Tag error", err or "git tag failed.")
            return

        # Push tag
        ok, out, err = run_git_command(path, ["push", "origin", tag_name])
        self.on_repo_select()
        if ok:
            messagebox.showinfo("Tag", f"Tag '{tag_name}' created and pushed.")
        else:
            messagebox.showwarning(
                "Tag push",
                f"Tag created locally, but push failed:\n{err}"
            )

    def publish_pages(self):
        """
        Push current HEAD to remote gh-pages branch.
        You still need to enable Pages in repo settings (source = gh-pages).
        """
        name, path = self.get_selected_repo()
        if not path:
            messagebox.showwarning("No repo", "Select a repository first.")
            return

        confirm = messagebox.askyesno(
            "Publish to gh-pages",
            "This will push current HEAD to remote branch 'gh-pages'.\n"
            "Make sure the repo is configured in GitHub Settings to use 'gh-pages' as source.\n\nContinue?"
        )
        if not confirm:
            return

        ok, out, err = run_git_command(path, ["push", "origin", "HEAD:gh-pages"])
        if ok:
            messagebox.showinfo("GitHub Pages", out or "Pushed HEAD to gh-pages.")
        else:
            messagebox.showerror("GitHub Pages error", err or "Push to gh-pages failed.")


def main():
    base = BASE_DIR
    if len(sys.argv) > 1:
        base = sys.argv[1]

    root = tk.Tk()
    app = GitManagerGUI(root, base)
    root.mainloop()


if __name__ == "__main__":
    main()
