#!/usr/bin/env python3
"""Read-only lock for the dev-auditor agent: a PreToolUse hook on its Bash tool.

Claude Code runs this before every shell command the auditor wants to run, with the call as JSON on
stdin. Exit 0 lets the command run. Exit 2 refuses it and hands the reason (stderr) to the auditor.

It enforces, for the commands it can recognise, what the auditor's ground rules already say:

  refused everywhere      pushes, deploys, publishes, migrations and seeds, machine-wide installs, sudo
  refused outside a       anything that changes the project's files: git commands that move or discard
  temporary folder        work (reset, checkout, clean, stash, commit ...), package installs, deletes,
                          in-place edits

A temporary folder is /tmp, /private/tmp, /var/folders or $TMPDIR and below (the auditor's scratch
folder is there), reached in the same command by `cd`, `git -C`, an absolute path, or a variable set
from one of those or from mktemp.

It is a seat belt, not a wall: it reads the command's text, so a script file, `node -e`, a redirect
(`> file`), `cp` or `kill` can still change things. The agent's tool list (no file-editing tools, no
connectors) and its instructions stay the main protection.

Set DEV_AUDIT_GUARD_LOG=<file> to record every decision; the tests use it to prove the hook is wired.
Run `python3 -I test_auditor_guard.py` (in evals/) after any edit.
"""
import json
import os
import re
import sys

TEMP_ROOTS = ('/tmp', '/private/tmp', '/var/folders', '/private/var/folders', '/var/tmp', '/private/var/tmp')
MKTEMP = '/tmp/.made-by-mktemp'  # stands for "a folder mktemp just made"
SHELLS = {'bash', 'sh', 'zsh', 'dash', 'ksh'}
SKIP_WORDS = {'if', 'then', 'else', 'elif', 'while', 'until', 'do', '!', '{'}
STOP_WORDS = {'for', 'select', 'case', 'function', 'fi', 'done', 'esac', '}', 'in'}
ASSIGN = re.compile(r'^([A-Za-z_][A-Za-z0-9_]*)=(.*)$', re.S)
MAX_DEPTH = 6

OUTSIDE_WHY = "it would reach beyond this audit: a push, a deploy, a publish, a migration or a shared setting."
OUTSIDE_TAIL = "An audit never does that. Report what you wanted to learn as a finding, or under Not verified."
PROJECT_WHY = ("it would change the project's files, and an audit is read-only. Do it in a throwaway copy instead: "
               "make one under your temporary folder, `cd` into it in the same command (or give its full path), "
               "and run it there.")


class Refuse(Exception):
    def __init__(self, rule, what, why=None):
        super().__init__(what)
        self.rule, self.what, self.why = rule, what, why


class State:
    """Where the shell is (inside a temporary folder or not) and the variables set so far."""

    def __init__(self, temp, variables=None):
        self.temp = temp
        self.vars = dict(variables or {})

    def copy(self):
        return State(self.temp, self.vars)


# ---------------------------------------------------------------- paths

def expand(text, st):
    """Replace the variables we know; mktemp and $TMPDIR become a stand-in temporary path."""
    text = re.sub(r'\$\([^)]*mktemp[^)]*\)|`[^`]*mktemp[^`]*`', MKTEMP, text)

    def var(m):
        name = m.group(1) or m.group(2)
        if name == 'TMPDIR':
            return '/tmp/'
        return st.vars.get(name, m.group(0))

    return re.sub(r'\$\{([A-Za-z_][A-Za-z0-9_]*)\}|\$([A-Za-z_][A-Za-z0-9_]*)', var, text)


def is_temp(path, st, strict=False):
    """True when an absolute path is inside a temporary folder (strict: below a root, not the root itself)."""
    p = re.sub(r'/+', '/', expand(path, st))
    if not p.startswith('/') or '$' in p or '`' in p or '..' in p.split('/'):
        return False
    p = p.rstrip('/') or '/'
    for root in TEMP_ROOTS:
        if p == root:
            return not strict
        if p.startswith(root + '/'):
            return True
    return False


def target_ok(path, st, lenient=False):
    """A file or folder the command may change: inside a temporary folder, or relative while we are in one.
    A name built from a variable we cannot resolve counts only when lenient (in-place edits inside a temporary
    folder); never for deletes, where an empty variable can turn "$X/*" into "/*"."""
    p = expand(path, st)
    if p.startswith('/'):
        return is_temp(p, st, strict=True)
    if not p or p.startswith('~') or '`' in p or '..' in p.split('/'):
        return False
    if '$' in p and not lenient:
        return False
    return st.temp


# ---------------------------------------------------------------- reading the command

REDIRS = ('&>>', '<<<', '&>', '>>', '<<', '>&', '<&', '>|', '<>', '>', '<')
SEPS = ('&&', '||', '|&', ';;', ';', '|', '&', '(', ')')


def match_close(s, i):
    """s[i] is '(' — the index of its matching ')' (len(s) when there is none)."""
    depth, n = 0, len(s)
    while i < n:
        c = s[i]
        if c == '\\':
            i += 2
            continue
        if c == "'":
            j = s.find("'", i + 1)
            i = n if j < 0 else j + 1
            continue
        if c == '"':
            i += 1
            while i < n and s[i] != '"':
                i += 2 if s[i] == '\\' else 1
            i += 1
            continue
        if c == '(':
            depth += 1
        elif c == ')':
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return n


def lex(s):
    """Split a shell command into ('w', word) / ('sep', operator) / ('redir', operator) /
    ('sub', text of a $(...) or `...`) / ('heredoc', body). Quotes are removed from words."""
    s = s.replace('\\\n', '')
    out, word, heredocs, i, n = [], None, [], 0, len(s)

    def flush():
        nonlocal word
        if word is not None:
            out.append(('w', ''.join(word)))
            word = None

    while i < n:
        c = s[i]
        if c == '\n':
            flush()
            out.append(('sep', '\n'))
            i += 1
            for delim, strip in heredocs:
                body = []
                while i < n:
                    j = s.find('\n', i)
                    line, i = (s[i:], n) if j < 0 else (s[i:j], j + 1)
                    if (line.lstrip('\t') if strip else line) == delim:
                        break
                    body.append(line)
                out.append(('heredoc', '\n'.join(body)))
            heredocs = []
            continue
        if c in ' \t':
            flush()
            i += 1
            continue
        if c == '#' and word is None:  # a comment runs to the end of the line
            j = s.find('\n', i)
            i = n if j < 0 else j
            continue
        if c == '\\':
            word = word or []
            if i + 1 < n:
                word.append(s[i + 1])
            i += 2
            continue
        if c == "'":
            j = s.find("'", i + 1)
            j = n if j < 0 else j
            word = (word or []) + [s[i + 1:j]]
            i = j + 1
            continue
        if c == '"':
            word = word or []
            i += 1
            while i < n and s[i] != '"':
                if s[i] == '\\' and i + 1 < n:
                    word.append(s[i + 1])
                    i += 2
                elif s[i] == '$' and s[i + 1:i + 2] == '(':
                    j = match_close(s, i + 1)
                    out.append(('sub', s[i + 2:j]))
                    word.append(s[i:j + 1])
                    i = j + 1
                elif s[i] == '`':
                    j = s.find('`', i + 1)
                    j = n if j < 0 else j
                    out.append(('sub', s[i + 1:j]))
                    word.append(s[i:j + 1])
                    i = j + 1
                else:
                    word.append(s[i])
                    i += 1
            i += 1
            continue
        if c == '$' and s[i + 1:i + 2] == '(':
            j = match_close(s, i + 1)
            out.append(('sub', s[i + 2:j]))
            word = (word or []) + [s[i:j + 1]]
            i = j + 1
            continue
        if c == '$' and s[i + 1:i + 2] == '{':
            j = s.find('}', i)
            j = n - 1 if j < 0 else j
            word = (word or []) + [s[i:j + 1]]
            i = j + 1
            continue
        if c == '`':
            j = s.find('`', i + 1)
            j = n if j < 0 else j
            out.append(('sub', s[i + 1:j]))
            word = (word or []) + [s[i:j + 1]]
            i = j + 1
            continue
        if c in '<>' and s[i + 1:i + 2] == '(':  # <(...) and >(...) run a command too
            j = match_close(s, i + 1)
            out.append(('sub', s[i + 2:j]))
            word = (word or []) + ['<(...)']
            i = j + 1
            continue
        op = next((o for o in REDIRS if s.startswith(o, i)), None)
        if op:
            if word is not None and ''.join(word).isdigit():
                word = None  # the 2 of "2>" is a file descriptor, not an argument
            flush()
            i += len(op)
            if op == '<<':
                strip = s[i:i + 1] == '-'
                i += strip
                while i < n and s[i] in ' \t':
                    i += 1
                m = re.match(r"""'([^']*)'|"([^"]*)"|\\?([^\s;&|<>()]+)""", s[i:])
                if m:
                    heredocs.append((next(g for g in m.groups() if g is not None), strip))
                    i += m.end()
                out.append(('redir', '<<'))
            else:
                out.append(('redir', op))
            continue
        op = next((o for o in SEPS if s.startswith(o, i)), None)
        if op:
            flush()
            out.append(('sep', op))
            i += len(op)
            continue
        word = (word or []) + [c]
        i += 1
    flush()
    return out


def check(script, st, depth=0):
    """Walk every command in a piece of shell text; raise Refuse at the first one that is not allowed."""
    if depth > MAX_DEPTH:
        return
    cmd, skip_word, scopes, owners, here, piped_from = [], False, [], [], False, None

    def finish(sep):
        nonlocal cmd, here, piped_from
        name = run_simple(cmd, st, depth, piped_from) if cmd else None
        if here:
            owners.append((name, cmd))
            here = False
        piped_from = name if sep in ('|', '|&') else None
        cmd = []

    for kind, val in lex(script):
        if kind == 'sub':
            check(val, st.copy(), depth + 1)
        elif kind == 'heredoc':
            name, words = owners.pop(0) if owners else (None, [])
            if name in SHELLS and '-c' not in words:  # bash <<EOF ... EOF runs the body
                check(val, st.copy(), depth + 1)
        elif kind == 'redir':
            if val == '<<':
                here = True
            else:
                skip_word = True  # the next word is the redirect's file
        elif kind == 'w':
            if skip_word:
                skip_word = False
            else:
                cmd.append(val)
        else:
            finish(val)
            if val == '(':
                scopes.append((st.temp, dict(st.vars)))
            elif val == ')' and scopes:
                st.temp, st.vars = scopes.pop()
    finish('')


# ---------------------------------------------------------------- one command

WRAPPERS = {  # commands that run another command: name -> their options that take a value
    'command': (), 'builtin': (), 'exec': (), 'nohup': (), 'noglob': (), 'time': (), 'stdbuf': (), 'setsid': (),
    'nice': ('-n',), 'caffeinate': ('-t', '-w'), 'timeout': ('-s', '--signal', '-k', '--kill-after'),
    'gtimeout': ('-s', '--signal', '-k', '--kill-after'), 'env': ('-u', '--unset', '-C', '--chdir'),
    'xargs': ('-n', '-I', '-P', '-L', '-J', '-E', '-S', '-R', '-s', '-d', '-a'), 'watch': ('-n', '--interval'),
}


def unwrap(words, st, depth):
    """Strip sudo/env/timeout/npx ... so the first word is the program that really runs."""
    while words:
        w = os.path.basename(words[0])
        if w in ('sudo', 'doas'):
            raise Refuse('outside', w, 'an audit never needs administrator rights.')
        if w in WRAPPERS:
            words = words[1:]
            while words and words[0].startswith('-'):
                opt = words.pop(0)
                if opt in WRAPPERS[w] and words:
                    words.pop(0)
            if w in ('timeout', 'gtimeout') and words:
                words.pop(0)  # the duration
            while w == 'env' and words and ASSIGN.match(words[0]):
                words.pop(0)
            if w == 'xargs' and words:
                words = words + ['xargs-input']  # the names arrive on stdin: judge them like a relative path
            continue
        if w in ('dotenv', 'dotenvx', 'env-cmd', 'cross-env', 'cross-env-shell'):  # load variables, then run
            words = words[1:]
            if '--' in words:
                words = words[words.index('--') + 1:]
            else:
                while words and (words[0].startswith('-') or ASSIGN.match(words[0])):
                    opt = words.pop(0)
                    if opt in ('-e', '-f', '-c', '-p', '-r', '--env-file', '--file') and words:
                        words.pop(0)
            if words[:1] == ['run']:
                words = words[1:]
            continue
        runner = w in ('npx', 'bunx', 'pnpx') or (words[1:2] and (
            (w in ('npm', 'pnpm', 'yarn', 'bun') and words[1] in ('exec', 'x', 'dlx')) or
            (w == 'bundle' and words[1] == 'exec') or (w in ('poetry', 'pipenv', 'uv', 'doppler') and words[1] == 'run')))
        if runner:
            words = words[1:] if w in ('npx', 'bunx', 'pnpx') else words[2:]
            while words and words[0].startswith('-'):
                opt = words.pop(0)
                if opt == '--':
                    break
                if opt in ('-c', '--call') and words:
                    check(words.pop(0), st.copy(), depth + 1)
                    return []
                if opt in ('-p', '--package') and words:
                    words.pop(0)
            continue
        break
    return words


def split_args(args, with_value=()):
    """(positional arguments, flags). Values of the named options are dropped; `--` ends the flags."""
    pos, flags, i = [], [], 0
    while i < len(args):
        a = args[i]
        if a == '--':
            pos += args[i + 1:]
            break
        if a.startswith('-') and a != '-':
            flags.append(a)
            if a in with_value:
                i += 1
        else:
            pos.append(a)
        i += 1
    return pos, flags


def has(flags, *names):
    return any(f == x or f.startswith(x + '=') for f in flags for x in names)


def short_flags(flags):
    return ''.join(f[1:] for f in flags if re.match(r'^-[A-Za-z]+$', f))


def need_temp(ok, what):
    if not ok:
        raise Refuse('project', what)


def run_simple(words, st, depth, piped_from=None):
    """Judge one simple command. Returns the program's name (None when there is none)."""
    words = list(words)
    while words and words[0] in SKIP_WORDS:
        words.pop(0)
    if words[:1] == ['for'] and len(words) >= 4 and words[2] == 'in':  # remember what the loop variable holds
        items = [expand(w, st) for w in words[3:]]
        outside = next((w for w in items if w.startswith(('/', '~')) and not is_temp(w, st, strict=True)), None)
        st.vars[words[1]] = outside or items[0]
    if not words or words[0] in STOP_WORDS:
        return None
    while words and ASSIGN.match(words[0]):
        name, value = ASSIGN.match(words.pop(0)).groups()
        st.vars[name] = MKTEMP if 'mktemp' in value else expand(value, st)
    words = unwrap(words, st, depth)
    if not words:
        return None
    path, args = words[0], words[1:]
    name = os.path.basename(path)

    if name in ('export', 'local', 'declare', 'typeset', 'readonly'):
        for a in args:
            m = ASSIGN.match(a)
            if m:
                st.vars[m.group(1)] = MKTEMP if 'mktemp' in m.group(2) else expand(m.group(2), st)
    elif name in ('cd', 'pushd'):
        pos, _ = split_args(args)
        st.temp = target_ok(pos[0], st) if pos and pos[0] != '-' else False
    elif name == 'popd':
        st.temp = False
    elif name in SHELLS:
        if piped_from in ('curl', 'wget'):
            raise Refuse('outside', f'{piped_from} | {name}', 'it downloads a script and runs it.')
        for i, a in enumerate(args):
            if re.match(r'^-[a-z]*c$', a) and i + 1 < len(args):
                check(args[i + 1], st.copy(), depth + 1)
                break
    elif name == 'eval':
        check(' '.join(args), st, depth + 1)
    elif name == 'find':
        h_find(args, st, depth)
    elif name in HANDLERS:
        HANDLERS[name](args, st)
    elif name in VERB_TOOLS:
        h_verbs(name, args)
    elif name in ('python', 'python3') and args[:2] == ['-m', 'pip']:
        h_pip(args[2:], st, is_temp(path, st))
    elif name in ('pip', 'pip3'):
        h_pip(args, st, is_temp(path, st))
    elif name in ('python', 'python3', 'ruby', 'php', 'node') and args:
        h_script(name, args)
    return name


# ---------------------------------------------------------------- git

GIT_READ = set('''diff status show grep log ls-files rev-parse archive check-ignore ls-tree merge-base blame annotate
cat-file describe shortlog rev-list name-rev for-each-ref show-ref ls-remote count-objects diff-tree diff-index
diff-files whatchanged range-diff cherry var version help check-attr check-mailmap check-ref-format verify-commit
verify-tag show-branch fetch fsck get-tar-commit-id merge-tree patch-id'''.split())


def h_git(args, st):
    args, where = list(args), st.temp
    while args and args[0].startswith('-'):
        opt = args.pop(0)
        if opt == '-C' and args:
            where = target_ok(args.pop(0), st)
        elif opt in ('-c', '--git-dir', '--work-tree', '--namespace', '--exec-path', '--config-env') and args:
            args.pop(0)
    if not args:
        return
    sub = args[0]
    pos, flags = split_args(args[1:])
    short, first = short_flags(flags), (pos[0] if pos else None)
    if sub in ('push', 'send-email') or (sub == 'lfs' and first == 'push'):
        raise Refuse('outside', f'git {sub}')
    read = sub in GIT_READ
    if sub == 'branch':
        read = ((not pos and not set(short) & set('dDmMcCfu') and not has(
            flags, '--delete', '--move', '--copy', '--force', '--set-upstream-to', '--unset-upstream',
            '--edit-description')) or 'l' in short or has(
            flags, '--list', '--contains', '--no-contains', '--merged', '--no-merged', '--points-at', '--show-current'))
    elif sub == 'tag':
        read = ((not pos and not set(short) & set('dafsu')) or 'l' in short or 'v' in short or has(
            flags, '--list', '--contains', '--points-at', '--merged', '--no-merged', '--verify'))
    elif sub == 'stash':
        read = first in ('list', 'show')
    elif sub == 'remote':
        read = first in (None, 'show', 'get-url')
    elif sub == 'config':
        writes = ('e' in short or first in ('set', 'unset', 'rename-section', 'remove-section', 'edit') or has(
            flags, '--unset', '--unset-all', '--add', '--replace-all', '--rename-section', '--remove-section', '--edit'))
        reads = ('l' in short or first in ('get', 'list') or len(pos) == 1 or has(
            flags, '--get', '--get-all', '--get-regexp', '--get-urlmatch', '--list'))
        read = reads and not writes
        if not read and has(flags, '--global', '--system'):
            raise Refuse('outside', 'git config --global', 'it changes git for every project on this machine.')
    elif sub == 'worktree':
        read = first == 'list'
    elif sub == 'reflog':
        read = first not in ('expire', 'delete', 'drop')
    elif sub == 'submodule':
        read = first in (None, 'status', 'summary')
    elif sub == 'notes':
        read = first in (None, 'list', 'show')
    elif sub == 'bisect':
        read = first in ('log', 'view', 'visualize')
    elif sub == 'symbolic-ref':
        read = len(pos) <= 1 and 'd' not in short and not has(flags, '--delete')
    elif sub == 'lfs':
        read = first in ('ls-files', 'status', 'env', 'version', 'logs')
    elif sub == 'apply':
        read = has(flags, '--check', '--stat', '--numstat', '--summary') and not has(flags, '--index', '--cached', '--3way')
    elif sub == 'clean':
        read = 'n' in short or has(flags, '--dry-run')
    elif sub in ('clone', 'init') and pos:
        where = where or (target_ok(pos[-1], st) if (sub == 'init' or len(pos) >= 2) else False)
    need_temp(read or where, f'git {sub}')


GH_WRITE = set('''create merge close reopen edit comment review ready delete transfer lock unlock pin unpin upload rename
archive unarchive fork sync run rerun cancel enable disable set remove login logout refresh setup-git switch develop add
link unlink import deploy rebuild stop approve revert update-branch token'''.split())


def h_gh(args, st):
    pos, flags = split_args(args, ('-R', '--repo', '-X', '--method', '-H', '--header', '-f', '-F', '--field',
                                   '--raw-field', '--input', '-q', '--jq', '-t', '--template'))
    if pos[:2] == ['pr', 'checkout']:
        need_temp(st.temp, 'gh pr checkout')
    elif pos[:2] == ['repo', 'clone']:
        need_temp(st.temp or (len(pos) >= 4 and target_ok(pos[3], st)), 'gh repo clone')
    elif pos[:1] == ['api']:
        method = next((args[i + 1].upper() for i, a in enumerate(args[:-1]) if a in ('-X', '--method')), 'GET')
        if method != 'GET' or has(flags, '-f', '-F', '--field', '--raw-field', '--input'):
            raise Refuse('outside', 'gh api (a write)')
    elif len(pos) >= 2 and pos[1] in GH_WRITE:
        raise Refuse('outside', f'gh {pos[0]} {pos[1]}')


# ---------------------------------------------------------------- deploy, cloud and database tools

WRITE_VERBS = set('''deploy delete remove rm destroy drop set unset put push publish create update upgrade import
clear rollback restore reset migrate seed apply patch replace enable disable install uninstall configure rename
transfer promote scale restart kill login logout attach detach release submit upload purge prune wipe truncate
flush'''.split())

VERB_TOOLS = {  # program -> (extra write verbs, split words on ':', split words on '-')
    'firebase': ({'use'}, True, False),
    'netlify': (set(), True, False), 'ntl': (set(), True, False),
    'gcloud': ({'add', 'start', 'stop', 'resize', 'call', 'ssh', 'scp', 'revoke', 'activate', 'print', 'execute',
                'cancel', 'invoke', 'export'}, False, True),
    'aws': ({'add', 'start', 'stop', 'reboot', 'terminate', 'run', 'invoke', 'send', 'associate', 'disassociate',
             'register', 'deregister', 'modify', 'tag', 'untag', 'revoke', 'authorize', 'execute', 'copy', 'mb', 'rb',
             'mv', 'cp', 'sync', 'cancel', 'accept', 'reject', 'allocate'}, False, True),
    'supabase': ({'up', 'repair', 'squash', 'link', 'unlink', 'cp', 'mv', 'activate', 'provision'}, False, False),
    'wrangler': ({'execute', 'bulk'}, False, False),
    'heroku': ({'run', 'fork', 'copy', 'credentials', 'maintenance', 'psql'}, True, False),
    'fly': ({'launch', 'console', 'sftp', 'resume', 'suspend', 'move', 'extend', 'failover', 'run', 'start', 'stop',
             'exec', 'clone', 'cordon', 'uncordon', 'proxy', 'ssh'}, False, False),
    'kubectl': ({'edit', 'annotate', 'label', 'drain', 'cordon', 'uncordon', 'taint', 'exec', 'cp', 'run', 'expose',
                 'autoscale', 'debug', 'undo', 'pause', 'resume', 'use-context', 'set-context', 'set-cluster',
                 'set-credentials', 'delete-context'}, False, False),
    'helm': ({'add'}, False, False),
    'terraform': ({'taint', 'untaint', 'init', 'refresh', 'new', 'select', 'mv'}, False, False),
    'pulumi': ({'up', 'refresh', 'cancel', 'new'}, False, False),
    'neonctl': ({'add'}, False, True), 'neon': ({'add'}, False, True),
    'alembic': ({'downgrade', 'stamp', 'revision', 'merge', 'init'}, False, False),
    'drizzle-kit': ({'up', 'generate', 'pull', 'introspect'}, False, False),
    'ansible': (None, False, False), 'ansible-playbook': (None, False, False), 'fastlane': (None, False, False),
}
VERB_TOOLS['flyctl'], VERB_TOOLS['tofu'] = VERB_TOOLS['fly'], VERB_TOOLS['terraform']


def h_verbs(name, args):
    """Refuse when one of the command's plain words is a verb that changes something."""
    extra, colon, hyphen = VERB_TOOLS[name]
    pos, _ = split_args(args)
    if extra is None:  # tools whose every real use changes something
        if pos and pos[0] not in ('lanes', 'list', 'actions', 'action', 'env', 'docs'):
            raise Refuse('outside', f'{name} {pos[0]}')
        return
    for i, word in enumerate(pos):
        if name == 'firebase' and word == 'use' and i == len(pos) - 1:
            continue  # `firebase use` alone only prints the current project
        if name == 'aws' and word in ('cp', 'sync') and not pos[-1].startswith('s3://'):
            continue  # a download
        if name == 'aws' and word == 'configure' and pos[i + 1:i + 2] and pos[i + 1] in ('list', 'get', 'list-profiles'):
            return
        if name == 'gcloud' and word == 'run' and i > 0:
            raise Refuse('outside', f"gcloud {' '.join(pos[:i + 1])}")
        for part in (word.split(':') if colon else [word]):
            verb = part.split('-')[0] if hyphen and part not in extra else part
            if verb in WRITE_VERBS or verb in extra:
                raise Refuse('outside', f"{name} {' '.join(pos[:i + 1])}")


def h_migrator(name):
    """knex, sequelize, typeorm: everything except a status listing changes the database or the project."""
    def handler(args, st):
        pos, _ = split_args(args)
        if pos and (':' in pos[0] or pos[0] in ('init', 'query', 'migrate', 'seed')) and pos[0].split(':')[-1] not in (
                'status', 'list', 'show', 'log', 'currentVersion', 'version', 'help'):
            raise Refuse('outside', f'{name} {pos[0]}')
    return handler


def h_vercel(args, st):
    pos, flags = split_args(args, ('--token', '-t', '--scope', '-S', '--cwd', '-A', '--local-config', '-Q',
                                   '--global-config', '--team', '-T', '--environment', '--git-branch'))
    if not pos:
        if has(flags, '--version', '-v', '--help', '-h'):
            return
        raise Refuse('outside', 'vercel (a deploy)')
    groups = ('env', 'project', 'projects', 'domains', 'dns', 'certs', 'alias', 'teams', 'team', 'secrets', 'git',
              'integration', 'blob', 'target')
    if pos[0] in ('ls', 'list', 'inspect', 'logs', 'log', 'whoami', 'help', 'build', 'dev', 'pull', 'bisect'):
        return
    if pos[0] in groups and (len(pos) == 1 or pos[1] in ('ls', 'list', 'inspect', 'pull')):
        return
    raise Refuse('outside', f"vercel {' '.join(pos[:2])}")


def h_gsutil(args, st):
    pos, _ = split_args(args)
    if not pos:
        return
    first, second = pos[0], (pos[1] if len(pos) > 1 else None)
    if first in ('cp', 'rsync'):
        if pos[-1].startswith('gs://'):
            raise Refuse('outside', f'gsutil {first} (an upload)')
    elif first in ('rm', 'mv', 'rb', 'mb', 'setmeta', 'defacl', 'rewrite', 'compose', 'hmac', 'kms') or (
            first in ('acl', 'iam', 'cors', 'lifecycle', 'logging', 'web', 'versioning', 'notification', 'label',
                      'defstorageclass', 'retention', 'ubla', 'pap', 'rpo', 'autoclass') and second not in ('get', 'list')):
        raise Refuse('outside', f'gsutil {first}')


def h_docker(args, st):
    pos, flags = split_args(args)
    if pos[:1] == ['compose']:
        if pos[1:2] and pos[1] in ('down', 'rm', 'kill', 'stop', 'restart', 'push'):
            raise Refuse('outside', f'docker compose {pos[1]}')
    elif pos and (pos[0] in ('push', 'rm', 'rmi', 'kill', 'stop', 'restart', 'prune', 'login', 'logout', 'commit',
                             'import', 'load', 'swarm', 'stack', 'service', 'secret', 'context', 'plugin', 'trust',
                             'update', 'rename', 'pause', 'unpause')
                  or has(flags, '--push')
                  or (pos[0] in ('system', 'volume', 'container', 'image', 'network', 'builder', 'buildx') and
                      pos[1:2] and pos[1] in ('prune', 'rm', 'remove', 'kill', 'stop', 'push'))):
        raise Refuse('outside', f"docker {' '.join(pos[:2])}")


def h_docker_compose(args, st):
    h_docker(['compose'] + list(args), st)


def h_eas(args, st):
    pos, _ = split_args(args)
    if not pos:
        return
    first = pos[0]
    last = first.split(':')[-1]
    if first in ('build', 'submit', 'update', 'deploy', 'credentials', 'login', 'logout', 'init') or (
            ':' in first and (last in WRITE_VERBS or last in ('cancel', 'resign', 'run', 'republish', 'edit',
                                                              'rollout', 'pause', 'resume', 'init', 'alias', 'pull'))):
        raise Refuse('outside', f'eas {first}')


def h_expo(args, st):
    pos, _ = split_args(args)
    if pos and (pos[0] in ('publish', 'upload', 'login', 'logout') or pos[0].startswith(('publish:', 'upload:', 'build:'))):
        raise Refuse('outside', f'expo {pos[0]}')
    if pos and pos[0] in ('install', 'prebuild', 'eject', 'customize', 'init'):
        need_temp(st.temp, f'expo {pos[0]}')


def h_prisma(args, st):
    pos, _ = split_args(args, ('--schema', '--config'))
    pair = ' '.join(pos[:2])
    if pos[:1] == ['migrate'] and pos[1:2] not in (['status'], ['diff']):
        raise Refuse('outside', f'prisma {pair}')
    if pair in ('db push', 'db seed', 'db execute'):
        raise Refuse('outside', f'prisma {pair}')
    if pair == 'db pull' or pos[:1] in (['format'], ['init']):
        need_temp(st.temp, f'prisma {pair}')


def h_rails(args, st):
    pos, _ = split_args(args)
    for word in pos:
        if re.match(r'^db:(migrate|rollback|seed|reset|setup|drop|create|schema:load|structure:load|prepare|purge'
                    r'|truncate_all|fixtures:load)', word):
            raise Refuse('outside', f'rails {word}')


SQL_WRITE = re.compile(r'\b(insert|update|delete|drop|alter|truncate|create|grant|revoke|replace|merge|vacuum'
                       r'|reindex|call|copy)\b', re.I)


def h_sql(args, st):
    for i, a in enumerate(args):
        if a in ('-f', '--file'):
            raise Refuse('outside', 'a database client running a file', 'the lock cannot see what the file does; '
                         'run read-only queries inline.')
    text = ' '.join(args)
    if SQL_WRITE.search(text):
        raise Refuse('outside', 'a database write')


def h_script(name, args):
    """`python manage.py migrate` and friends: a framework's own migrate / seed commands."""
    pos, _ = split_args(args)
    if pos and os.path.basename(pos[0]) == 'manage.py' and pos[1:2] and pos[1] in (
            'migrate', 'flush', 'loaddata', 'createsuperuser', 'changepassword', 'clearsessions', 'dbshell'):
        raise Refuse('outside', f'manage.py {pos[1]}')


# ---------------------------------------------------------------- package managers and installs

RISKY_SCRIPT = re.compile(r'(^|[:_.\-])(deploy|publish|release|migrate|migration|seed|push|rollback|reset|drop'
                          r'|wipe|destroy)([:_.\-]|$)', re.I)
JS_INSTALL = set('''install i in ins inst insta instal isnt isnta isntal isntall add ci clean-install ic install-clean
install-test it install-ci-test cit update up upgrade udpate uninstall un unlink remove rm r dedupe ddp prune rebuild rb
init create innit shrinkwrap import patch patch-commit'''.split())
JS_PUBLISH = set('publish unpublish deprecate dist-tag owner access token adduser login logout star unstar team org hook'.split())


def h_js(tool):
    def handler(args, st):
        pos, flags = split_args(args, ('--prefix', '-C', '--dir', '--cwd', '--filter', '-F', '-w', '--workspace'))
        where = st.temp
        for i, a in enumerate(args[:-1]):
            if a in ('--prefix', '-C', '--dir', '--cwd'):
                where = target_ok(args[i + 1], st)
        everywhere = has(flags, '-g', '--global', '--location=global')
        if not pos:
            if tool == 'yarn' and not has(flags, '--version', '-v', '--help', '-h'):
                need_temp(where, 'yarn (an install)')
            return
        first = pos[0]
        if first in JS_PUBLISH:
            raise Refuse('outside', f'{tool} {first}')
        if (tool == 'npm' and first in ('link', 'ln')) or (tool == 'yarn' and first == 'global'):
            raise Refuse('outside', f'{tool} {first}', 'it changes this machine, not only the project.')
        if first in ('link', 'ln'):
            need_temp(where, f'{tool} {first}')
            return
        if tool == 'npm' and first in ('config', 'c', 'set') and (first == 'set' or pos[1:2] and pos[1] in (
                'set', 'delete', 'rm', 'edit', 'fix')):
            raise Refuse('outside', 'npm config set', 'it changes npm for every project on this machine.')
        if first in JS_INSTALL or (tool == 'yarn' and first == 'set') or (first == 'audit' and 'fix' in pos) or (
                first == 'pkg' and pos[1:2] and pos[1] in ('set', 'delete', 'fix')) or (first == 'version' and len(pos) > 1):
            if everywhere:
                raise Refuse('outside', f'{tool} {first} -g', 'it installs for the whole machine.')
            need_temp(where, f'{tool} {first}')
            return
        script = pos[1] if first in ('run', 'run-script') and len(pos) > 1 else (first if tool != 'npm' else None)
        if script and RISKY_SCRIPT.search(script):
            raise Refuse('outside', f'{tool} run {script}', 'its name says it deploys, publishes, migrates or resets '
                         'something. If it is harmless, read the script and run its read-only part yourself.')
    return handler


def h_make(args, st):
    pos, _ = split_args(args, ('-C', '-f', '--directory', '--file', '--justfile', '-d', '--dir', '-t', '--taskfile'))
    for target in pos:
        if '=' not in target and RISKY_SCRIPT.search(target):
            raise Refuse('outside', f'make {target}', 'its name says it deploys, publishes, migrates or resets something.')


def h_pip(args, st, bin_in_temp=False):
    pos, _ = split_args(args)
    if pos[:1] in (['install'], ['uninstall']):
        ok = bin_in_temp or any(a in ('-t', '--target', '--prefix', '--root') and target_ok(args[i + 1], st)
                                for i, a in enumerate(args[:-1]))
        if not ok:
            raise Refuse('outside', f'pip {pos[0]}', 'it installs for the whole machine unless it runs from a '
                         'virtual environment inside your temporary folder.')


GLOBAL_VERBS = set('''install uninstall remove rm upgrade update reinstall link unlink tap untap cleanup pin unpin global
default alias enable disable prepare purge autoremove dist-upgrade full-upgrade self-update activate push yank
create add --install'''.split())
GLOBAL_TOOLS = set('''brew port apt apt-get dnf yum apk snap mas gem pipx nvm fnm volta pyenv rbenv asdf mise rustup
corepack sdkmanager softwareupdate xcode-select conda mamba micromamba'''.split())


def h_global(name):
    def handler(args, st):
        pos, flags = split_args(args)
        hit = next((a for a in pos[:2] + flags if a in GLOBAL_VERBS), None)
        if name == 'brew' and pos[:1] == ['services'] and pos[1:2] and pos[1] in ('start', 'stop', 'restart', 'run', 'kill'):
            hit = f'services {pos[1]}'
        if name == 'softwareupdate' and has(flags, '-i', '--install', '-ia'):
            hit = '--install'
        if hit:
            raise Refuse('outside', f'{name} {hit}', 'it changes this machine, not only the project.')
    return handler


def h_project_tool(name, changes, publishes=(), machine=()):
    """A tool with subcommands that rewrite the project (need a temporary folder), publish, or change the machine."""
    def handler(args, st):
        pos, flags = split_args(args)
        pair = ' '.join(pos[:2])
        if not pos:
            return
        if pos[0] in publishes or pair in publishes:
            raise Refuse('outside', f'{name} {pair if pair in publishes else pos[0]}')
        if pos[0] in machine or pair in machine:
            raise Refuse('outside', f'{name} {pair if pair in machine else pos[0]}', 'it changes this machine.')
        if pair in changes or pos[0] in changes:
            if name in ('dart', 'flutter') and pos[0] == 'fix' and not has(flags, '--apply'):
                return
            if pos[0] == 'format' and (has(flags, '--output=none', '--set-exit-if-changed') or 'none' in pos):
                return  # a check that rewrites nothing
            need_temp(st.temp, f'{name} {pair if pair in changes else pos[0]}')
    return handler


# ---------------------------------------------------------------- deleting and editing in place

def h_rm(args, st):
    pos, _ = split_args(args)
    for target in pos:
        need_temp(target_ok(target, st), f'deleting {target}')


def h_sed(args, st):
    pos, flags = split_args(args, ('-e', '-f', '--expression', '--file'))
    in_place = has(flags, '--in-place') or any(re.match(r'^-[A-Za-z]*[iI]', f) and not f.startswith('--') for f in flags)
    if not in_place:
        return
    scripted = has(flags, '-e', '-f', '--expression', '--file')
    files = [p for p in (pos if scripted else pos[1:]) if p != '']
    if pos and pos[0] == '' and not scripted:  # BSD form: sed -i '' 'script' file
        files = [p for p in pos[2:] if p != '']
    for target in files:
        need_temp(target_ok(target, st, lenient=True), f'editing {target} in place')


def h_perl(args, st):
    pos, flags = split_args(args, ('-e', '-E'))
    if any(re.match(r'^-[pnlae0w]*i[pnlae0w]*(\..*)?$', f) for f in flags):
        for target in pos:
            need_temp(target_ok(target, st, lenient=True), f'editing {target} in place')


def h_find(args, st, depth):
    starts = []
    for a in args:
        if a.startswith('-') or a in ('(', '!'):
            break
        starts.append(a)
    starts = starts or ['.']
    for i, a in enumerate(args):
        if a == '-delete':
            for s in starts:
                need_temp(target_ok(s, st), f'deleting under {s}')
        elif a in ('-exec', '-execdir', '-ok', '-okdir'):
            inner = []
            for w in args[i + 1:]:
                if w in (';', '+'):
                    break
                inner.append(starts[0] if w == '{}' else w)
            if inner:
                run_simple(inner, st.copy(), depth + 1)


HANDLERS = {
    'git': h_git, 'gh': h_gh, 'vercel': h_vercel, 'vc': h_vercel, 'gsutil': h_gsutil,
    'docker': h_docker, 'podman': h_docker, 'docker-compose': h_docker_compose,
    'eas': h_eas, 'expo': h_expo, 'prisma': h_prisma, 'rails': h_rails, 'rake': h_rails,
    'knex': h_migrator('knex'), 'sequelize': h_migrator('sequelize'), 'sequelize-cli': h_migrator('sequelize-cli'),
    'typeorm': h_migrator('typeorm'),
    'psql': h_sql, 'mysql': h_sql, 'mariadb': h_sql, 'sqlite3': h_sql,
    'npm': h_js('npm'), 'yarn': h_js('yarn'), 'pnpm': h_js('pnpm'), 'bun': h_js('bun'),
    'make': h_make, 'gmake': h_make, 'just': h_make, 'task': h_make,
    'rm': h_rm, 'rmdir': h_rm, 'unlink': h_rm, 'trash': h_rm, 'shred': h_rm, 'srm': h_rm,
    'sed': h_sed, 'gsed': h_sed, 'perl': h_perl,
    'flutter': h_project_tool('flutter', {'pub get', 'pub add', 'pub remove', 'pub upgrade', 'pub downgrade', 'clean',
                                          'create', 'format', 'fix', 'gen-l10n', 'pub run'},
                              publishes={'pub publish'}, machine={'upgrade', 'downgrade', 'channel', 'precache',
                                                                  'pub global'}),
    'dart': h_project_tool('dart', {'pub get', 'pub add', 'pub remove', 'pub upgrade', 'pub downgrade', 'format',
                                    'fix', 'create', 'run build_runner'},
                           publishes={'pub publish'}, machine={'pub global'}),
    'pod': h_project_tool('pod', {'install', 'update', 'deintegrate', 'init'}, publishes={'trunk'}, machine={'repo', 'setup'}),
    'composer': h_project_tool('composer', {'install', 'update', 'require', 'remove', 'dump-autoload'}, machine={'global', 'self-update'}),
    'bundle': h_project_tool('bundle', {'install', 'update', 'add', 'remove', 'lock', 'clean'}),
    'cargo': h_project_tool('cargo', {'add', 'remove', 'rm', 'update', 'upgrade', 'fix', 'fmt', 'generate-lockfile',
                                      'init', 'new', 'vendor', 'clean'},
                            publishes={'publish', 'yank', 'login', 'logout', 'owner'}, machine={'install', 'uninstall'}),
    'go': h_project_tool('go', {'get', 'generate', 'fmt', 'clean', 'mod tidy', 'mod download', 'mod vendor', 'mod init',
                                'mod edit', 'work sync'}, machine={'install'}),
    'poetry': h_project_tool('poetry', {'add', 'remove', 'install', 'update', 'lock', 'init', 'sync'}, publishes={'publish'},
                             machine={'self'}),
    'pipenv': h_project_tool('pipenv', {'install', 'uninstall', 'update', 'sync', 'lock', 'clean'}),
    'uv': h_project_tool('uv', {'add', 'remove', 'sync', 'lock', 'init', 'venv', 'pip install', 'pip uninstall', 'pip sync'},
                         publishes={'publish'}, machine={'tool install', 'tool upgrade', 'tool uninstall',
                                                         'python install', 'python uninstall', 'self update'}),
}
HANDLERS.update({name: h_global(name) for name in GLOBAL_TOOLS})


# ---------------------------------------------------------------- the hook

def decide(command, cwd='/'):
    """(allowed, message). The message is what the auditor is told when a command is refused."""
    st = State(is_temp(cwd or '/', State(False)))
    try:
        check(command, st)
    except Refuse as r:
        reason = PROJECT_WHY if r.rule == 'project' else f'{r.why or OUTSIDE_WHY} {OUTSIDE_TAIL}'
        return False, f"Refused by the audit's read-only lock: `{r.what}` — {reason}"
    return True, ''


def record(entry):
    path = os.environ.get('DEV_AUDIT_GUARD_LOG')
    if not path:
        return
    try:
        with open(path, 'a', encoding='utf-8') as f:
            f.write(json.dumps(entry) + '\n')
    except OSError:
        pass  # the log is only evidence for the tests; never let it change a decision


def main():
    try:
        call = json.load(sys.stdin)
        if call.get('tool_name') != 'Bash':
            return 0
        command = (call.get('tool_input') or {}).get('command') or ''
        allowed, message = decide(command, call.get('cwd') or '/')
    except Exception as e:  # a broken lock must be visible, and must not stop every command
        record({'decision': 'error', 'error': repr(e)[:200]})
        print(f'auditor_guard: internal error, command not checked: {e!r}', file=sys.stderr)
        return 1
    record({'decision': 'allow' if allowed else 'refuse', 'command': command[:160]})
    if allowed:
        return 0
    print(message, file=sys.stderr)
    return 2


if __name__ == '__main__':
    sys.exit(main())
