#!/usr/bin/env python3
"""Claude Code PreToolUse hook for Bash, used by the read-only Opus Team helpers.

Reads the hook JSON on stdin. Exit 0 allows the command; exit 2 blocks it with a
one-line reason on stderr. Input or quoting that cannot be read is blocked.

This is a guard against accidents, not a security sandbox. It recognises common
file-changing commands only: a script, an interpreter (python -c), an alias or an
unlisted tool can still write.

Paths are judged as written; variables and "cd" are not followed. So a redirect
to "$out" and "cd /tmp && rm -rf work" are blocked even if they would be safe.
"""
import json
import os
import re
import sys

SHELLS = {"bash", "sh", "zsh", "dash"}
KEYWORDS = {"if", "then", "else", "elif", "do", "while", "until", "!", "{", "}"}
# Wrapper name -> options that take a separate value.
WRAPPERS = {
    "sudo": {"-u", "-g", "-h", "-p", "-C", "-D", "-r", "-t", "-U"},
    "env": {"-u", "-C", "--unset", "--chdir"},
    "time": {"-o", "-f"},
    "nohup": set(),
    "command": set(),
    "exec": {"-a"},
    "xargs": {"-I", "-n", "-P", "-L", "-d", "-E", "-s", "-a"},
    "timeout": {"-s", "-k", "--signal", "--kill-after"},
    "nice": {"-n", "--adjustment"},
    "stdbuf": {"-i", "-o", "-e", "--input", "--output", "--error"},
    "setsid": set(),
    "ionice": {"-c", "-n", "-p", "-P", "-u", "--class", "--classdata", "--pid", "--pgid", "--uid"},
    "busybox": set(),
}
WRAPPERS["xargs"] |= {"--max-args", "--max-procs", "--max-lines", "--max-chars", "--delimiter",
                      "--arg-file"}
# Writing command -> options whose value is not a path. cp is checked on its own.
WRITERS = {
    "rm": set(), "rmdir": set(), "mv": set(), "ln": set(), "tee": set(),
    "unlink": set(), "shred": {"-n", "-s", "--iterations", "--size"},
    "touch": {"-d", "-r", "-t"}, "mkdir": {"-m"}, "truncate": {"-s", "-r"},
    "install": {"-m", "-o", "-g"}, "chmod": set(), "chown": set(),
}
MANAGERS = {"pip", "pip3", "uv", "npm", "pnpm", "yarn", "brew", "apt", "apt-get", "cargo", "gem", "bun", "poetry"}
MANAGER_VERBS = {
    "install", "add", "remove", "uninstall", "publish", "ci", "i", "un", "rm",
    "purge", "upgrade", "update", "autoremove", "sync", "link", "unlink", "reinstall",
}
MANAGER_VALUE_OPTIONS = {"--prefix", "-C", "--cwd", "--filter", "--dir", "--directory", "--manifest-path"}
APT_VALUE_OPTIONS = {"-o", "-c", "-t", "--option", "--config-file", "--target-release"}
GIT_READ_ONLY = {
    "status", "diff", "log", "show", "blame", "grep", "ls-files", "ls-tree", "rev-parse",
    "rev-list", "describe", "cat-file", "shortlog", "merge-base", "help",
    "for-each-ref", "ls-remote", "check-ignore", "name-rev", "count-objects",
}
REDIRECT = re.compile(r"&>>|&>|>>|>&|>\||<<<|<<-|<<|<&|<>|>|<")


class Command:
    def __init__(self):
        self.words = []
        self.redirects = []  # (operator, target)
        self.heredocs = []   # body text


class Scanner:
    """Split shell text into simple commands, keeping quoted text apart from operators."""

    def __init__(self, text):
        self.text = text
        self.pos = 0
        self.commands = []

    def scan(self, closer=None):
        command, word, pending_redirect, heredocs = Command(), None, None, []
        quoted = False    # the current word had quotes or a backslash
        in_test = False   # between [[ and ]], where < > && || ( ) are not shell operators

        def end_word():
            nonlocal word, pending_redirect, quoted, in_test
            if word is None:
                return
            if pending_redirect in ("<<", "<<-"):
                heredocs.append((word, pending_redirect, command, quoted))
            elif pending_redirect:
                command.redirects.append((pending_redirect, word))
            else:
                if not quoted and word == "[[" and all(w in KEYWORDS for w in command.words):
                    in_test = True
                elif not quoted and word == "]]":
                    in_test = False
                command.words.append(word)
            word, pending_redirect, quoted = None, None, False

        def end_command():
            nonlocal command
            end_word()
            if command.words or command.redirects or any(h[2] is command for h in heredocs):
                self.commands.append(command)
            command = Command()

        while self.pos < len(self.text):
            char = self.text[self.pos]
            at = lambda *prefixes: self.text.startswith(prefixes, self.pos)
            if in_test and word == "]]" and not quoted and char in "<>&|();`\n":
                end_word()
            if char == closer and not in_test:
                self.pos += 1
                end_command()
                return
            if char in " \t\r":
                end_word()
                self.pos += 1
            elif char == "#" and word is None:
                newline = self.text.find("\n", self.pos)
                self.pos = len(self.text) if newline < 0 else newline
            elif char == "\n":
                self.pos += 1
                end_command()
                self.read_heredocs(heredocs)
                heredocs = []
            elif char == "\\":
                following = self.text[self.pos + 1:self.pos + 2]
                if following != "\n":
                    word, quoted = (word or "") + following, True
                self.pos += 2
            elif char in "'\"" or at("$'"):
                word, quoted = (word or "") + self.read_quoted(), True
            elif at("$((") or (at("((") and word is None and not in_test):
                word = (word or "") + self.read_arithmetic()
            elif at("`", "$("):
                word = (word or "") + self.read_substitution()
            elif at("<(", ">("):
                self.pos += 2
                self.scan(")")
                word = (word or "") + "<substitution>"
            elif in_test and char in "<>&|()\n":
                end_word()
                self.pos += 1
            elif redirect := REDIRECT.match(self.text, self.pos):
                operator = redirect.group()
                if word is not None and word.isdigit():
                    word = None
                end_word()
                pending_redirect = operator
                self.pos += len(operator)
            elif char in ";&|()":
                end_command()
                self.pos += 1
                if char == "(":
                    self.scan(")")
            else:
                word = (word or "") + char
                self.pos += 1
        if closer:
            raise ValueError("unterminated substitution")
        end_command()
        if in_test:
            raise ValueError("unterminated [[")
        self.read_heredocs(heredocs)

    def read_quoted(self):
        ansi = self.text[self.pos] == "$"
        self.pos += 1 if ansi else 0
        quote = self.text[self.pos]
        self.pos += 1
        value = ""
        while self.pos < len(self.text):
            char = self.text[self.pos]
            if char == quote:
                self.pos += 1
                return value
            if char == "\\" and (ansi or quote == '"'):
                following = self.text[self.pos + 1:self.pos + 2]
                value += following if following in ('"', "\\", "$", "`", "'") else char + following
                self.pos += 2
            elif quote == '"' and self.text.startswith("$((", self.pos):
                value += self.read_arithmetic()
            elif quote == '"' and (char == "`" or self.text.startswith("$(", self.pos)):
                value += self.read_substitution()
            else:
                value += char
                self.pos += 1
        raise ValueError("unterminated quote")

    def read_substitution(self):
        backtick = self.text[self.pos] == "`"
        self.pos += 1 if backtick else 2
        self.scan("`" if backtick else ")")
        return "$(...)"

    def read_arithmetic(self):
        """Skip $(( )) or (( )), still reading the commands substituted inside it."""
        self.pos += 3 if self.text[self.pos] == "$" else 2
        depth = 0
        while self.pos < len(self.text):
            char = self.text[self.pos]
            if char == "`" or (self.text.startswith("$(", self.pos)
                               and not self.text.startswith("$((", self.pos)):
                self.read_substitution()
                continue
            if char == "(":
                depth += 1
            elif char == ")":
                if not depth:
                    if not self.text.startswith("))", self.pos):
                        break  # nested subshells, not arithmetic
                    self.pos += 2
                    return "$((...))"
                depth -= 1
            self.pos += 1
        raise ValueError("unterminated arithmetic")

    def read_expansions(self, body):
        """Read the commands that an unquoted heredoc body runs; its quotes are plain text."""
        inner = Scanner(body)
        while inner.pos < len(body):
            if body[inner.pos] == "\\":
                inner.pos += 2
            elif body.startswith("$((", inner.pos):
                inner.read_arithmetic()
            elif body.startswith(("$(", "`"), inner.pos):
                inner.read_substitution()
            else:
                inner.pos += 1
        self.commands += inner.commands

    def read_heredocs(self, heredocs):
        for delimiter, operator, command, quoted in heredocs:
            lines = []
            while self.pos < len(self.text):
                newline = self.text.find("\n", self.pos)
                newline = len(self.text) if newline < 0 else newline
                line = self.text[self.pos:newline]
                self.pos = newline + 1
                if (line.lstrip("\t") if operator == "<<-" else line) == delimiter:
                    break
                lines.append(line)
            body = "\n".join(lines)
            command.heredocs.append(body)
            if not quoted:
                self.read_expansions(body)


def is_temporary(path):
    """True for a path strictly inside /tmp or $TMPDIR, without '..'."""
    if ".." in path:
        return False
    roots = ["/tmp"]
    tmpdir = os.environ.get("TMPDIR", "").rstrip("/")
    if tmpdir:
        roots += [tmpdir, "$TMPDIR", "${TMPDIR}"]
    return any(path.startswith(root + "/") and path[len(root):].strip("/") for root in roots)


def is_temporary_dir(path):
    """True for a temporary directory itself or a path inside it, to write into."""
    return is_temporary(path.rstrip("/") + "/x")


def is_discardable(path):
    return path in ("/dev/null", "/dev/stdout", "/dev/stderr") or is_temporary(path)


def operands(args, value_options=()):
    """Arguments that are neither options nor the values of the listed options."""
    found, skip, options_done = [], False, False
    for arg in args:
        if skip:
            skip = False
        elif not options_done and arg == "--":
            options_done = True
        elif not options_done and arg.startswith("-") and arg != "-":
            skip = arg in value_options
        else:
            found.append(arg)
    return found


def options(args, value_letters, long_valued=()):
    """Yield (option, value): short clusters are split; value is None for plain flags."""
    rest = iter(args)
    for arg in rest:
        if arg == "--":
            return
        if arg.startswith("--"):
            name, equals, value = arg.partition("=")
            if not equals:
                value = next(rest, "") if name in long_valued else None
            yield name, value
        elif arg.startswith("-"):
            for index, letter in enumerate(arg[1:], 1):
                if letter in value_letters:
                    yield "-" + letter, arg[index + 1:] or next(rest, "")
                    break
                yield "-" + letter, None


def values_of(found, *names):
    return [value for name, value in found if name in names]


def check_redirects(command):
    for operator, target in command.redirects:
        if ">" not in operator:
            continue
        if operator == ">&" and re.fullmatch(r"\d+-?|-", target):
            continue
        if not is_discardable(target):
            return f"redirect writes to {target}"
    return None


def strip_wrappers(words):
    """Drop assignments, shell keywords and wrappers ahead of the real command."""
    words = list(words)
    while words:
        if re.match(r"[A-Za-z_]\w*\+?=", words[0]) or words[0] in KEYWORDS:
            words.pop(0)
            continue
        if words[0] == "function":
            del words[:2]  # keyword and function name
            continue
        name = os.path.basename(words[0])
        if name not in WRAPPERS:
            break
        words.pop(0)
        if name == "command" and words[:1] in (["-v"], ["-V"]):
            return []
        while words and words[0].startswith("-"):
            if words.pop(0) in WRAPPERS[name] and words:
                words.pop(0)
        if name == "timeout" and words:
            words.pop(0)  # duration
    return words


def check_writer(name, args):
    paths = operands(args, WRITERS[name])
    if name in ("chmod", "chown"):
        paths = paths[1:]  # mode or owner
    for arg in args:
        if arg.startswith("--target-directory="):
            paths.append(arg.split("=", 1)[1])
    allowed = is_discardable if name == "tee" else is_temporary
    if paths and all(allowed(path) for path in paths):
        return None
    return f"{name} changes files outside a temporary directory"


def check_cp(args):
    """Only the destination has to be temporary: the sources are just read."""
    found = options(args, "tS", ("--target-directory", "--suffix"))
    targets = values_of(found, "-t", "--target-directory")
    if not targets:
        paths = operands(args, {"-S", "--suffix"})
        targets = paths[-1:] if len(paths) > 1 else []
    if targets and all(is_temporary_dir(target) for target in targets):
        return None
    return "cp writes outside a temporary directory"


def check_curl(args):
    found = list(options(args, "AbcCdDeEFHhKmoPQrTtuUwxXYyz", ("--output", "--output-dir")))
    folders = values_of(found, "--output-dir")
    in_temporary = bool(folders) and all(is_temporary_dir(folder) for folder in folders)
    for target in values_of(found, "-o", "--output"):
        relative = not target.startswith("/") and ".." not in target
        if not (target == "-" or is_discardable(target) or (in_temporary and relative)):
            return f"curl writes to {target}"
    if not in_temporary and any(name in ("-O", "--remote-name", "--remote-name-all") for name, _ in found):
        return "curl saves a file in the current directory"
    return None


def check_wget(args):
    found = list(options(args, "oaOPitTwQeUADRIXlB",
                         ("--output-document", "--directory-prefix", "--output-file", "--append-output")))
    documents = values_of(found, "-O", "--output-document")
    logs = values_of(found, "-o", "--output-file", "-a", "--append-output")
    folders = values_of(found, "-P", "--directory-prefix")
    if not all(path == "-" or is_discardable(path) for path in documents + logs):
        return "wget writes outside a temporary directory"
    if documents or any(name in ("--spider", "--help", "--version", "-h", "-V") for name, _ in found):
        return None
    if folders and all(is_temporary_dir(folder) for folder in folders):
        return None
    return "wget saves a file in the current directory"


def check_tar(args):
    old_style = args[0] if args and not args[0].startswith("-") else ""
    found = list(options(args[1:] if old_style else args, "fCbFLNTXgHIKV", ("--directory", "--file")))
    names = {name for name, _ in found} | {"-" + letter for letter in old_style}
    if not names & {"-x", "--extract", "--get"} or names & {"-O", "--to-stdout"}:
        return None
    folders = values_of(found, "-C", "--directory")
    if folders and all(is_temporary_dir(folder) for folder in folders):
        return None
    return "tar extracts outside a temporary directory"


def check_unzip(args):
    found = list(options(args, "dP"))
    if any(name in ("-l", "-v", "-t", "-Z", "-p", "-c", "-z", "-h") for name, _ in found):
        return None
    folders = values_of(found, "-d")
    if folders and all(is_temporary_dir(folder) for folder in folders):
        return None
    return "unzip extracts outside a temporary directory"


def check_sort(args):
    targets = values_of(options(args, "ktSTo", ("--output",)), "-o", "--output")
    if all(is_discardable(target) for target in targets):
        return None
    return "sort -o writes a file"


def check_awk(name, args):
    included = values_of(options(args, "ifvFeEl", ("--include",)), "-i", "--include")
    if any(value.startswith("inplace") for value in included):
        return f"{name} edits files in place"
    return None


def check_dd(args):
    targets = [arg[3:] for arg in args if arg.startswith("of=")]
    if targets and all(is_discardable(target) for target in targets):
        return None
    return "dd writes data"


def check_in_place(name, args):
    cluster = r"-[nErsuz]*i" if name == "sed" else r"-[pnlaws0-9]*i"
    if any(re.match(cluster, arg) or arg.startswith("--in-place") for arg in args):
        return f"{name} edits files in place"
    return None


def check_find(args):
    for index, arg in enumerate(args):
        if arg in ("-delete", "-fprint", "-fprint0", "-fprintf", "-fls"):
            return f"find {arg} changes files"
        if arg in ("-exec", "-execdir", "-ok", "-okdir"):
            inner = Command()
            for word in args[index + 1:]:
                if word in (";", "+"):
                    break
                inner.words.append(word)
            reason = check_command(inner)
            if reason:
                return reason
    return None


def split_git(args):
    """Skip git's global options and return the subcommand and its arguments."""
    index = 0
    while index < len(args) and args[index].startswith("-"):
        takes_value = args[index] in ("-C", "-c", "--git-dir", "--work-tree", "--namespace")
        index += 2 if takes_value else 1
    return (args[index], args[index + 1:]) if index < len(args) else (None, [])


def has_option(args, *options):
    return any(arg.split("=", 1)[0] in options for arg in args)


def is_git_listing(subcommand, args):
    names = operands(args, {"--sort", "--format", "--points-at", "--contains", "--no-contains",
                            "--merged", "--no-merged", "--file", "-f", "--type", "--default"})
    if subcommand == "branch":
        if has_option(args, "-d", "-D", "-m", "-M", "-c", "-C", "-f", "-u", "--delete", "--move",
                      "--copy", "--force", "--set-upstream-to", "--unset-upstream",
                      "--edit-description", "--track", "--create-reflog"):
            return False
        return not names or has_option(args, "-l", "--list")
    if subcommand == "tag":
        if has_option(args, "-d", "-a", "-s", "-f", "-m", "-F", "-u", "--delete", "--annotate",
                      "--sign", "--force", "--message", "--file"):
            return False
        return not names or has_option(args, "-l", "--list", "-v", "--verify")
    if subcommand == "remote":
        return not names or names[0] in ("show", "get-url")
    if subcommand == "stash":
        return bool(names) and names[0] in ("list", "show")
    if subcommand == "reflog":
        return not names or names[0] not in ("expire", "delete", "drop")
    if subcommand == "worktree":
        return names[:1] == ["list"]
    if subcommand == "submodule":
        return names[:1] in ([], ["status"])
    if has_option(args, "--unset", "--unset-all", "--add", "--replace-all", "--rename-section",
                  "--remove-section", "-e", "--edit"):
        return False
    if has_option(args, "-l", "--list", "--get", "--get-all", "--get-regexp", "--get-urlmatch"):
        return True
    if names[:1] in (["list"], ["get"]):
        return True
    return len(names) == 1 and "." in names[0]


def check_git(args):
    subcommand, rest = split_git(args)
    if subcommand is None:
        return None
    if subcommand in ("branch", "tag", "remote", "stash", "config", "reflog", "worktree", "submodule"):
        allowed = is_git_listing(subcommand, rest)
    else:
        allowed = subcommand in GIT_READ_ONLY and not has_option(rest, "--output")
    return None if allowed else f"git {subcommand} can change the repository"


def check_manager(name, args):
    value_options = MANAGER_VALUE_OPTIONS
    if name in ("apt", "apt-get"):
        value_options = value_options | APT_VALUE_OPTIONS
    words = [a for a in operands(args, value_options) if not a.startswith("+")]
    if name == "uv" and words[:1] in (["pip"], ["tool"]):
        words = words[1:]
    if name == "yarn" and words[:1] == ["global"]:
        words = words[1:]
    if (words and words[0] in MANAGER_VERBS) or (name == "yarn" and not args):
        return f"{name} installs, removes or publishes packages"
    return None


def check_shell(command, args):
    for index, arg in enumerate(args):
        if re.fullmatch(r"-[A-Za-z]*c[A-Za-z]*", arg):
            script = operands(args[index + 1:])
            return check_text(script[0]) if script else None
    if not operands(args):
        for body in command.heredocs:
            reason = check_text(body)
            if reason:
                return reason
    return None


def check_command(command):
    reason = check_redirects(command)
    words = strip_wrappers(command.words)
    if reason or not words:
        return reason
    name, args = os.path.basename(words[0]), words[1:]
    if name in WRITERS:
        return check_writer(name, args)
    if name == "cp":
        return check_cp(args)
    if name == "curl":
        return check_curl(args)
    if name == "wget":
        return check_wget(args)
    if name == "tar":
        return check_tar(args)
    if name == "unzip":
        return check_unzip(args)
    if name == "sort":
        return check_sort(args)
    if name in ("awk", "gawk"):
        return check_awk(name, args)
    if name == "dd":
        return check_dd(args)
    if name == "patch":
        return "patch changes files"
    if name in ("sed", "perl"):
        return check_in_place(name, args)
    if name == "find":
        return check_find(args)
    if name == "git":
        return check_git(args)
    if re.fullmatch(r"pip[\d.]*", name):
        return check_manager("pip", args)
    if name in MANAGERS:
        return check_manager(name, args)
    if re.fullmatch(r"python[\d.]*", name) and args[:2] == ["-m", "pip"]:
        return check_manager("pip", args[2:])
    if name in SHELLS:
        return check_shell(command, args)
    if name == "eval":
        return check_text(" ".join(args))
    return None


def check_text(text):
    """Return why the shell text is blocked, or None when it is allowed."""
    scanner = Scanner(text)
    scanner.scan()
    for command in scanner.commands:
        reason = check_command(command)
        if reason:
            return reason
    return None


def main():
    try:
        command = json.load(sys.stdin)["tool_input"]["command"]
        if not isinstance(command, str):
            raise ValueError("command is not text")
        reason = check_text(command)
    except Exception as error:  # Any failure must block: exit 1 would let the command run.
        reason = f"could not read the command ({type(error).__name__})"
    if reason:
        print("Blocked by the Opus Team read-only hook: " + " ".join(reason.split()), file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
