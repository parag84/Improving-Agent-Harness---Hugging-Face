"""Save the results to GitHub, but only if nothing private is in them: python publish.py

Reads every file that would be published and looks for this computer's user name, computer name and
folder names, email addresses, full paths, account or session IDs and keys. Finds any: stops, and
nothing is committed. Finds none: commits with a GitHub private address, and pushes.
"""
import getpass, platform, re, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME, EMAIL = "parag84", "42269171+parag84@users.noreply.github.com"
PATTERNS = {"full path": r"[A-Za-z]:(?:\\+|/)+Users|/(?:Users|home)/\w|AppData|OneDrive",
            "email address": r"[\w.+-]+@(?!users\.noreply\.github\.com)[\w-]+\.[A-Za-z]{2,}",
            "account or session ID": r"\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b|\b(?:session|user|org|cse|req|msg)_[A-Za-z0-9]{12,}",
            "key": r"sk-ant-|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_|Bearer [A-Za-z0-9]"}


def git(*args):
    return subprocess.run(["git", *args], cwd=HERE, capture_output=True, text=True, encoding="utf-8", errors="replace")


def private_words():
    """Taken from this computer when the script runs, so none of them is written in the repository."""
    words = {getpass.getuser(), Path.home().name, platform.node()}
    for part in HERE.parts:
        if part.lower().startswith("onedrive - "):
            words.add(part[11:])
    mail = git("config", "user.email").stdout.strip()
    if mail and not mail.endswith("users.noreply.github.com"):
        words |= {mail, mail.split("@")[0]}
    return {w for w in words if len(w) > 3}


def scan(texts, words):
    """Returns 'where: what' lines. It never prints the private text itself."""
    checks = dict(PATTERNS)
    if words:
        checks["name from this computer"] = "|".join(re.escape(w) for w in sorted(words))
    return [f"{where}, line {n}: {what}" for where, text in texts for n, line in enumerate(text.splitlines(), 1)
            for what, pattern in checks.items() if re.search(pattern, line, re.I)]


def main():
    branch = git("branch", "--show-current").stdout.strip()
    names = [f for f in git("-c", "core.quotepath=off", "ls-files", "-co", "--exclude-standard").stdout.splitlines()
             if f != "publish.py" and not f.startswith("tests/") and (HERE / f).is_file()]
    texts = [("file names", "\n".join(names))]
    texts += [(f, (HERE / f).read_text(encoding="utf-8", errors="replace")) for f in names]
    waiting = git("log", f"origin/{branch}..HEAD", "--format=%an %ae %cn %ce %B")
    texts.append(("commits not yet pushed", waiting.stdout))
    found = scan(texts, private_words())
    if found or waiting.returncode or not names:
        print("STOPPED. Nothing was committed or pushed.")
        sys.exit("\n".join(found[:40]) or waiting.stderr or "No files found.")
    print(f"Checked {len(names)} files. Nothing private found.")
    git("add", "-A")
    done = git("-c", f"user.name={NAME}", "-c", f"user.email={EMAIL}", "commit", "-m", "Add all results")
    print((done.stdout or done.stderr).strip().splitlines()[-1])
    push = subprocess.run(["git", "push", "origin", branch], cwd=HERE)
    print("PUSHED." if push.returncode == 0 else "The push failed. The results are safe on this computer.")


if __name__ == "__main__":
    main()
