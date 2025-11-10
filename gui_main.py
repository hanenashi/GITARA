# gui_main.py
import os
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog

from git_utils import BASE_DIR, run_git_command, find_git_repos, get_repo_summary
from github_api import load_github_token, save_github_token, github_create_repo


class GitManagerGUI:
    def __init__(self, root, base_dir):
        self.root = root
        self.base_dir = base_dir
        self.repos = []
        self.github_token = load_github_token()

        self.root.title("GITARA – Mini Git Manager")
        self.root.geometry("900x600")

        self.create_menu()
        self.create_widgets()
        self.refresh_repo_list()

    # ----- menu -----
    def create_menu(self):
        menubar = tk.Menu(self.root)

        # File menu
        file_menu = tk.Menu(menubar, tearoff=False)
        file_menu.add_command(label="Set base folder...", command=self.change_base_dir)
        file_menu.add_command(label="Init repo in folder...", command=self.init_repo_in_folder)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.destroy)
        menubar.add_cascade(label="File", menu=file_menu)

        # Settings menu
        settings_menu = tk.Menu(menubar, tearoff=False)
        settings_menu.add_command(label="Set GitHub token...", command=self.set_github_token)
        settings_menu.add_command(
            label="Create GitHub repo for selected...",
            command=self.create_github_repo_for_selected
        )
        menubar.add_cascade(label="Settings", menu=settings_menu)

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

    # ----- Settings actions -----
    def set_github_token(self):
        current = self.github_token or ""
        token = simpledialog.askstring(
            "GitHub token",
            "Enter your GitHub personal access token.\n"
            "It will be stored in plain text in your user profile.\n\n"
            "Required scope: repo",
            initialvalue=current,
            show="*",
            parent=self.root
        )
        if not token:
            return
        token = token.strip()
        if not token:
            return
        self.github_token = token
        save_github_token(token)
        messagebox.showinfo("GitHub token", "Token saved for future GITARA runs.")

    def create_github_repo_for_selected(self):
        name, path = self.get_selected_repo()
        if not path:
            messagebox.showwarning("No repo", "Select a repository first.")
            return

        # Ensure token
        if not self.github_token:
            go = messagebox.askyesno(
                "GitHub token",
                "No GitHub token configured.\n\n"
                "You need a personal access token with 'repo' scope to create repos.\n"
                "Set it now?"
            )
            if not go:
                return
            self.set_github_token()
            if not self.github_token:
                return

        # Check for existing remotes
        ok_remote, remote_out, _ = run_git_command(path, ["remote"])
        if ok_remote and remote_out.strip():
            messagebox.showwarning(
                "Remotes already exist",
                "This repository already has remotes configured:\n\n"
                + remote_out
                + "\n\nRemove or adjust them manually if you want to recreate."
            )
            return

        default_name = name or os.path.basename(path.rstrip("\\/"))

        repo_name = simpledialog.askstring(
            "GitHub repo name",
            "Name on GitHub:",
            initialvalue=default_name,
            parent=self.root
        )
        if not repo_name:
            return

        desc = simpledialog.askstring(
            "Description",
            "Description (optional):",
            parent=self.root
        ) or ""

        is_private = messagebox.askyesno(
            "Private repo?",
            "Create as PRIVATE repository?\n\nYes = private\nNo = public"
        )

        ok, data_or_err = github_create_repo(self.github_token, repo_name, desc, is_private)
        if not ok:
            messagebox.showerror("GitHub error", f"Failed to create repository:\n{data_or_err}")
            return

        clone_url = data_or_err.get("clone_url")
        html_url = data_or_err.get("html_url") or "(no URL)"

        # Determine current branch
        ok_branch, branch, _ = run_git_command(path, ["rev-parse", "--abbrev-ref", "HEAD"])
        if not ok_branch or not branch:
            branch = "master"

        # Add remote
        ok_ra, _, err_ra = run_git_command(path, ["remote", "add", "origin", clone_url])
        if not ok_ra:
            messagebox.showerror(
                "Remote error",
                f"Repository created on GitHub ({html_url}), but\n"
                f"'git remote add origin' failed:\n{err_ra}"
            )
            return

        # Push branch
        ok_push, out_push, err_push = run_git_command(path, ["push", "-u", "origin", branch])
        self.on_repo_select()

        if ok_push:
            messagebox.showinfo(
                "GitHub repo created",
                f"Repository created on GitHub:\n{html_url}\n\n"
                f"Remote 'origin' set and branch '{branch}' pushed.\n\n"
                f"git says:\n{out_push}"
            )
        else:
            messagebox.showwarning(
                "Push error",
                f"Repository created on GitHub ({html_url}) and remote set to:\n{clone_url}\n\n"
                f"But initial push failed:\n{err_push}"
            )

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

        # Need at least one commit (HEAD must exist)
        ok_head, _, _ = run_git_command(path, ["rev-parse", "--verify", "HEAD"])
        if not ok_head:
            messagebox.showwarning(
                "No commits yet",
                "Cannot create a tag because this repository has no commits yet.\n\n"
                "Make at least one commit first (e.g. with Quick Commit)."
            )
            return

        # Check if we have a remote 'origin'
        ok_remote, remote_out, _ = run_git_command(path, ["remote"])
        has_origin = ok_remote and ("origin" in remote_out.splitlines())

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

        self.on_repo_select()

        if not has_origin:
            messagebox.showinfo(
                "Tag created",
                f"Tag '{tag_name}' created locally.\n\n"
                "This repository has no 'origin' remote configured,\n"
                "so the tag was not pushed anywhere."
            )
            return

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


def run_app(base_dir=None):
    if base_dir is None:
        base_dir = BASE_DIR
    root = tk.Tk()
    GitManagerGUI(root, base_dir)
    root.mainloop()
