"""Optional user-login launch and reuse of the local visual interface."""
from pathlib import Path
import base64
import hashlib
import json
import os
import plistlib
import subprocess
import sys
import time
from urllib.request import Request, urlopen


def state_dir():
    if os.environ.get('AURA_STATE_DIR'):
        return Path(os.environ['AURA_STATE_DIR']).expanduser().resolve()
    return Path(os.environ.get('LOCALAPPDATA') or os.environ.get('XDG_STATE_HOME') or
                Path.home() / '.local/state') / 'ViralTrac/Aura'


def workspace_settings_path(workspace, store=None):
    identity = hashlib.sha256(str(workspace).encode()).hexdigest()[:20]
    return Path(store or state_dir()) / (identity + '.json')


def launch_background(argv, product):
    """Explicit app launch, independent of an agent/terminal's process cleanup."""
    argv = list(map(str, argv))
    if os.name == 'nt':
        # Creating another child (even Start-Process or breakaway) can retain
        # an outer Windows job. The existing Windows process broker avoids it.
        if Path(argv[0]).with_name('pythonw.exe').is_file():
            argv[0] = str(Path(argv[0]).with_name('pythonw.exe'))
        quoted = lambda value: "'" + str(value).replace("'", "''") + "'"
        command = ("$e=[string[]](Get-ChildItem Env:|ForEach-Object{$_.Name+'='+$_.Value});"
            "$s=New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property "
            "@{ShowWindow=[uint16]0;CreateFlags=[uint32]1024;EnvironmentVariables=$e};"
            "$r=Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine=" +
            quoted(subprocess.list2cmdline(argv)) + ";CurrentDirectory=" + quoted(Path(product).resolve()) +
            ";ProcessStartupInformation=$s};if($r.ReturnValue -ne 0){throw 'AURA could not start in the background.'};$r.ProcessId")
        encoded = base64.b64encode(command.encode('utf-16-le')).decode('ascii')
        powershell = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
        result = subprocess.run([str(powershell), '-NoProfile', '-NonInteractive', '-EncodedCommand', encoded],
                                capture_output=True, text=True, check=True, timeout=20,
                                env=dict(os.environ, AURA_STATE_DIR=str(state_dir().resolve())),
                                creationflags=subprocess.CREATE_NO_WINDOW)
        return int(result.stdout.strip())
    state_dir().mkdir(parents=True, exist_ok=True)
    with (state_dir() / 'interface.log').open('ab') as output:
        process = subprocess.Popen(argv, cwd=product, stdin=subprocess.DEVNULL,
                                   stdout=output, stderr=output, start_new_session=True)
    return process.pid


def _windows_shortcut(target, argv, folder, settings):
    """Write a Windows shortcut through Windows PowerShell's shortcut object (Python has no built-in way)."""
    def quoted(value):
        return "'" + str(value).replace("'", "''") + "'"
    command = ("$ErrorActionPreference='Stop';$s=(New-Object -ComObject WScript.Shell).CreateShortcut(" + quoted(target) + ");"
               "$s.TargetPath=" + quoted(argv[0]) + ";$s.Arguments=" + quoted(subprocess.list2cmdline(argv[1:])) +
               ";$s.WorkingDirectory=" + quoted(folder) + ";" + settings + "$s.Save()")
    encoded = base64.b64encode(command.encode('utf-16-le')).decode('ascii')
    powershell = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    try:
        subprocess.run([str(powershell), '-NoProfile', '-NonInteractive', '-EncodedCommand', encoded],
                       check=True, timeout=15, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
    except subprocess.TimeoutExpired:
        raise ValueError('Windows PowerShell isn’t responding on this computer, so AURA couldn’t make the shortcut. '
                         'Restarting Windows usually fixes this; then try again.') from None
    except subprocess.CalledProcessError:
        raise ValueError('Windows couldn’t make the shortcut. Try again; if it keeps happening, report it from Settings.') from None


def registration():
    if sys.platform == 'win32':
        return Path(os.environ['APPDATA']) / 'Microsoft/Windows/Start Menu/Programs/Startup/ViralTrac AURA.lnk'
    if sys.platform == 'darwin':
        return Path.home() / 'Library/LaunchAgents/com.viraltrac.aura.plist'
    if sys.platform.startswith('linux'):
        return Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config') / 'autostart/viraltrac-aura.desktop'
    raise ValueError('Automatic startup is not available on this system.')


def status():
    try:
        target = registration()
    except (ValueError, KeyError):
        return {'supported':False, 'enabled':False}
    try:
        saved = json.loads((state_dir() / 'startup.json').read_text(encoding='utf-8'))
        owned = saved['sha256'] == hashlib.sha256(target.read_bytes()).hexdigest()
        return {'supported':True, 'enabled':owned, 'workspace':saved.get('workspace', ''), 'product':saved.get('product', '')}
    except (OSError, ValueError, KeyError, TypeError):
        return {'supported':True, 'enabled':False}


def _aura_entry(target):
    """An entry AURA wrote (it starts AURA's own launcher), as opposed to one the person made or changed by hand."""
    try:data = target.read_bytes()
    except OSError:return False
    return any(mark in data for mark in (b'open_aura.py', 'open_aura.py'.encode('utf-16-le')))


def configure(enabled, product, workspace, business='', extra=(), interpreter=None):
    target = registration()
    saved = state_dir() / 'startup.json'
    current = status()
    # AURA's own entry whose record was lost (a cleared settings folder) is still AURA's to replace or turn off; one
    # changed since AURA wrote it is the person's.
    try:json.loads(saved.read_text(encoding='utf-8'))['sha256'];lost=False
    except (OSError, ValueError, KeyError, TypeError):lost=True
    if target.exists() and not current['enabled'] and not (lost and _aura_entry(target)):
        raise ValueError('An existing AURA startup entry was changed elsewhere. Remove it in your system startup settings first.')
    if not enabled and target.exists() and not current['enabled']:
        target.unlink()
    if not enabled:
        if current['enabled']:
            target.unlink()
        saved.unlink(missing_ok=True)
        return status()
    product, workspace = Path(product).resolve(), Path(workspace).resolve()
    interpreter = Path(interpreter or sys.executable).resolve()
    if sys.platform == 'win32' and interpreter.with_name('pythonw.exe').is_file():
        interpreter = interpreter.with_name('pythonw.exe')
    argv = [str(interpreter), '-X', 'utf8', '-E', '-s', '-B', str(product / 'scripts/open_aura.py'),
            '--no-open', '--workspace', str(workspace), '--local-state', str(state_dir().resolve()), *extra]
    if business:
        argv += ['--business-id', business]
    target.parent.mkdir(parents=True, exist_ok=True)
    state_dir().mkdir(parents=True, exist_ok=True)
    if sys.platform == 'win32':
        _windows_shortcut(target, argv, product, "$s.WindowStyle=7;$s.Description='Start the local AURA interface';")
    elif sys.platform == 'darwin':
        # launchd starts programs with only the system folders on the search path; keep the one AI apps were found on.
        target.write_bytes(plistlib.dumps({'Label':'com.viraltrac.aura', 'ProgramArguments':argv,
            'WorkingDirectory':str(product), 'RunAtLoad':True, 'EnvironmentVariables':{'PATH':os.environ.get('PATH','')},
            'StandardOutPath':str(state_dir() / 'startup.log'),
            'StandardErrorPath':str(state_dir() / 'startup-error.log')}))
    else:
        def escaped(value):
            return '"' + str(value).replace('\\', '\\\\').replace('"', '\\"').replace('`', '\\`').replace('$', '\\$').replace('%', '%%') + '"'
        # A desktop session's search path may lack folders a shell adds (where AI apps are often installed).
        target.write_text('[Desktop Entry]\nType=Application\nName=AURA\nTerminal=false\nExec=' +
                          ' '.join(map(escaped, ['env', 'PATH=' + os.environ.get('PATH', ''), *argv])) + '\n', encoding='utf-8')
    target.chmod(0o600)
    saved.write_text(json.dumps({'workspace':str(workspace), 'product':str(product),
                                'sha256':hashlib.sha256(target.read_bytes()).hexdigest()}), encoding='utf-8')
    return status()


class VisualInstance:
    """A lock held by one process at a time, with a record of where it can be reached (see RunningAura)."""
    def __init__(self, product):
        identity = hashlib.sha256(str(Path(product).resolve()).encode()).hexdigest()[:16]
        self.path = state_dir() / ('running-' + identity + '.json')
        self.handle = None
        self.product = str(Path(product).resolve())

    def acquire(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.handle = self.path.with_suffix('.lock').open('a+b')
        self.handle.seek(0)
        if os.name == 'nt':
            import msvcrt
            if os.fstat(self.handle.fileno()).st_size == 0:
                self.handle.write(b'0'); self.handle.flush()
            self.handle.seek(0)
            try:
                msvcrt.locking(self.handle.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                self.handle.close(); self.handle = None
                return False
        else:
            import fcntl
            try:
                fcntl.flock(self.handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                self.handle.close(); self.handle = None
                return False
        return True

    def publish(self, port, token):
        temporary = self.path.with_suffix('.tmp')
        temporary.write_text(json.dumps({'port':port, 'token':token}), encoding='utf-8')
        temporary.chmod(0o600)
        temporary.replace(self.path)

    def close(self):
        if self.handle:
            self.path.unlink(missing_ok=True)
            self.handle.close()
            self.handle = None


def _held(lock_path):
    """Whether another process holds this lock file now (checked without keeping it)."""
    try:handle = Path(lock_path).open('a+b')
    except OSError:return False
    try:
        if os.name == 'nt':
            import msvcrt
            handle.seek(0)
            try:msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:return True
            handle.seek(0);msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            try:fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:return True
            fcntl.flock(handle, fcntl.LOCK_UN)
        return False
    finally:handle.close()


class RunningAura(VisualInstance):
    """The one AURA open for these AURA settings, whichever AURA folder it runs from. Two would each keep their own copy
    of the same settings file and overwrite each other's changes (a new chat could vanish), and both would send phone
    notices, import phone chats and move scheduled tasks to themselves."""
    def __init__(self, product):
        super().__init__(product)
        self.path = state_dir() / 'running.json'

    def publish(self, port, token):
        temporary = self.path.with_suffix('.tmp')
        temporary.write_text(json.dumps({'port':port, 'token':token, 'product':self.product}), encoding='utf-8')
        temporary.chmod(0o600)
        temporary.replace(self.path)

    @staticmethod
    def _answering(path):
        """The record of an AURA that is open and answering: {'url','token','product'}, or None."""
        try:
            record = json.loads(Path(path).read_text(encoding='utf-8'))
            port = int(record['port'])
            if not 1 <= port <= 65535:return None
            url = 'http://127.0.0.1:' + str(port)
            with urlopen(Request(url + '/api/state', headers={'X-Aura-Token':record['token']}), timeout=2) as response:
                data = json.load(response)
            return {'url':url + '/', 'token':record['token'], 'product':str(data.get('product') or record.get('product') or '')}
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def running(self, wait=3.0):
        """The open AURA holding these settings, waiting briefly for one that is still starting."""
        until = time.monotonic() + wait
        while True:
            found = self._answering(self.path)
            if found or time.monotonic() >= until:return found
            time.sleep(.15)

    def older(self):
        """An AURA from before this check (it kept one record per AURA folder) that is open on these settings."""
        for record in sorted(state_dir().glob('running-*.json')):
            if _held(record.with_suffix('.lock')):
                found = self._answering(record)
                if found:return {**found, 'lock':str(record.with_suffix('.lock'))}
        return None

    def hand_over(self, other):
        """Ask another open AURA to close so this one can open, as its own Quit does. It stays open, says why on its
        page, and the answer here is its reason, when it is working (a chat, a backup, task setup)."""
        body = json.dumps({'action':'quit', 'handover':self.product}).encode('utf-8')
        request = Request(other['url'] + 'api/lifecycle', data=body, method='POST',
                          headers={'X-Aura-Token':other['token'], 'Content-Type':'application/json'})
        try:
            with urlopen(request, timeout=10):return ''
        except OSError as error:
            try:return json.loads(error.read().decode('utf-8')).get('error') or 'It did not close.'
            except (AttributeError, OSError, ValueError):return 'It did not answer. Close it, then open AURA again.'

    def hold_older(self):
        """Hold the sign each earlier AURA folder checks before starting (one per folder, left in this settings
        folder by every one that has run here), so opening an old folder beside this one doesn't start a second
        AURA on the same settings. Released when this one closes."""
        self.older_signs = []
        for record in sorted(state_dir().glob('running-*.lock')):
            sign = VisualInstance(record)
            sign.path = record.with_suffix('.json')
            if sign.acquire():self.older_signs.append(sign)

    def close(self):
        for sign in getattr(self, 'older_signs', []):
            if sign.handle:sign.handle.close();sign.handle = None
        self.older_signs = []
        super().close()

    def take_over(self, other, wait=40.0):
        """Hand over from another open AURA and wait until it has closed (this one then holds the settings). Returns ''
        once it has, or the reason it hasn't."""
        reason = self.hand_over(other)
        if reason:return reason
        closed = (lambda:not _held(other['lock'])) if other.get('lock') else self.acquire
        until = time.monotonic() + wait
        while time.monotonic() < until:
            if closed():return ''
            time.sleep(.25)
        return 'It is still closing. Open AURA again in a moment.'


def shortcut_path():
    """Where people look for an app: the Start menu, Applications, or the desktop's app menu."""
    if sys.platform == 'win32':
        return Path(os.environ['APPDATA']) / 'Microsoft/Windows/Start Menu/Programs/AURA.lnk'
    if sys.platform == 'darwin':
        return Path.home() / 'Applications/AURA.app'
    if sys.platform.startswith('linux'):
        return Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share') / 'applications/viraltrac-aura.desktop'
    raise ValueError('A shortcut is not available on this system.')


SHORTCUT_LABELS = {'win32':'Show AURA in the Start menu', 'darwin':'Add AURA to Applications'}


def shortcut_status():
    label = SHORTCUT_LABELS.get(sys.platform, 'Add AURA to the app menu')
    try:target = shortcut_path()
    except (ValueError, KeyError):return {'supported':False, 'enabled':False, 'label':label}
    try:saved = json.loads((state_dir() / 'shortcut.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):saved = {}
    enabled = isinstance(saved, dict) and saved.get('path') == str(target) and target.exists()
    return {'supported':True, 'enabled':enabled, 'label':label, 'product':saved.get('product', '') if enabled else '',
            'opener':saved.get('opener') if enabled else None}


def _opener(root):
    """What the shortcut runs: the folder's own opener (which also opens versions AURA updated to), or Python with
    AURA's opener where there is no such file (a copy run from source). On Windows the bundled windowless Python runs
    it, as starting at sign-in does, so no command window flashes up."""
    quiet = root / '.aura-runtime/pythonw.exe'
    if sys.platform == 'win32' and quiet.is_file() and (root / 'scripts/open_aura.py').is_file():
        return [str(quiet), '-X', 'utf8', '-E', '-s', '-B', str(root / 'scripts/open_aura.py')]
    for name in ('Open AURA.cmd', 'Open AURA.command', 'Open AURA.sh'):
        if (root / name).is_file():
            return [str(root / name)] if name.endswith('.cmd') else ['/bin/sh', str(root / name)]
    # A copy run from source (a Git clone of main): the same Python, windowless on Windows like the bundled one.
    python = Path(sys.executable).resolve()
    if sys.platform == 'win32' and python.with_name('pythonw.exe').is_file():
        python = python.with_name('pythonw.exe')
    return [str(python), '-X', 'utf8', '-E', '-s', '-B', str(root / 'scripts/open_aura.py')]


def configure_shortcut(enabled, product):
    """Add or remove AURA's shortcut. One AURA didn't make (or that was changed since) is left alone."""
    target, saved = shortcut_path(), state_dir() / 'shortcut.json'
    current = shortcut_status()
    if not enabled:
        if current['enabled']:
            if target.is_dir():
                import shutil;shutil.rmtree(target)
            else:target.unlink()
        saved.unlink(missing_ok=True)
        return shortcut_status()
    if target.exists() and not current['enabled']:
        raise ValueError(f'There is already an AURA shortcut at {target}. Remove it first, then try again.')
    root = Path(product).resolve()
    argv = _opener(root)
    target.parent.mkdir(parents=True, exist_ok=True)
    if sys.platform == 'win32':
        _windows_shortcut(target, argv, root, "$s.Description='Open AURA';")
    elif sys.platform == 'darwin':
        # A small app made here, not downloaded, so macOS opens it without asking. Apps started from the Dock get only
        # the system folders on their search path; keep the one AI apps were found on.
        quoted = lambda value: "'" + str(value).replace("'", "'\\''") + "'"
        (target / 'Contents/MacOS').mkdir(parents=True, exist_ok=True)
        (target / 'Contents/Info.plist').write_bytes(plistlib.dumps({'CFBundleName':'AURA', 'CFBundleDisplayName':'AURA',
            'CFBundleExecutable':'AURA', 'CFBundleIdentifier':'com.viraltrac.aura.open', 'CFBundlePackageType':'APPL'}))
        script = target / 'Contents/MacOS/AURA'
        script.write_text('#!/bin/sh\nexport PATH=' + quoted(os.environ.get('PATH', '')) + '\nexec ' + ' '.join(map(quoted, argv)) + '\n',
                          encoding='utf-8')
        script.chmod(0o755)
    else:
        def escaped(value):
            return '"' + str(value).replace('\\', '\\\\').replace('"', '\\"').replace('`', '\\`').replace('$', '\\$').replace('%', '%%') + '"'
        target.write_text('[Desktop Entry]\nType=Application\nName=AURA\nComment=Open AURA\nTerminal=false\nExec=' +
                          ' '.join(map(escaped, ['env', 'PATH=' + os.environ.get('PATH', ''), *argv])) + '\n', encoding='utf-8')
    state_dir().mkdir(parents=True, exist_ok=True)
    saved.write_text(json.dumps({'path':str(target), 'product':str(root), 'opener':argv}), encoding='utf-8')
    return shortcut_status()


LAUNCHERS = ('.aura-runtime/python.exe', '.aura-runtime/pythonw.exe', 'Open AURA.cmd')


def trust_launchers(*roots):
    """Windows asks "Windows protected your PC" each time a program marked as downloaded opens through the Start menu
    or a double-click, so AURA's shortcut asked every time. The person approved AURA when they first opened it; like
    an installed app, it then opens without asking. Only what Windows checks when opening AURA (its Python and Open
    AURA) loses the mark; every other file keeps it. AURA's own updates are never marked."""
    cleared = []
    if os.name != 'nt':return cleared
    for root in dict.fromkeys(Path(r).resolve() for r in roots):
        for name in LAUNCHERS:
            try:
                os.remove(str(root / name) + ':Zone.Identifier');cleared.append(name)
            except OSError:pass  # not marked, or a drive that doesn't keep marks
    return cleared


def gone(path):
    """A folder or file that was deleted or moved, as opposed to one on a drive that isn't connected right now: what
    pointed at it can never work again, so the AURA in use takes it over instead of leaving it to fail unseen."""
    try:
        target = Path(path)
        return target.is_absolute() and Path(target.anchor).exists() and not target.exists()
    except (OSError, ValueError, TypeError):return False


def takes_over(product, old):
    """Whether AURA opening from `product` takes over what was set up to open the AURA folder `old`. A Git checkout is
    someone working on AURA: opening it to try a change leaves another AURA folder that is still there as what the
    shortcut, sign-in and scheduled tasks open. It takes over only once that folder is gone (moved or deleted)."""
    product, old = Path(product).resolve(), Path(old).resolve()
    return old == product or not (product / '.git').exists() or not (old / 'scripts/open_aura.py').is_file()


def follow(product, launch_target=None, workspace=None):
    """When AURA opens from another folder (a new version unpacked beside the old one), "Start AURA when I sign in"
    follows it, so the old folder doesn't start at the next sign-in and its scheduled tasks don't move back to it.
    An automatic update keeps the original launcher, which already opens the current version. AURA's shortcut follows
    the same way. An entry whose workspace was deleted or moved would start nothing useful at sign-in, so it opens
    this AURA and the workspace it has open instead."""
    product = Path(product).resolve()
    # AURA's own update copies are cleared once unused, so what starts AURA moves off them to this folder.
    copies = (state_dir() / 'updates/versions').resolve()
    def opens_here(old):
        return old == product or (launch_target and launch_target(old) == product and not old.is_relative_to(copies))
    shortcut = shortcut_status()
    if shortcut.get('enabled') and shortcut.get('product'):
        old = Path(shortcut['product']).resolve()
        # Also remade when this version opens AURA a better way than the one it was made with.
        if (not opens_here(old) and takes_over(product, old)) or (old == product and shortcut.get('opener') != _opener(product)):
            try:configure_shortcut(False, old);configure_shortcut(True, product)
            except (OSError, ValueError, subprocess.SubprocessError):pass  # the old shortcut still opens the old folder
    current = status()
    if not current.get('enabled') or not current.get('product') or not current.get('workspace'):return False
    if workspace and gone(current['workspace']) and Path(workspace).is_dir():
        configure(True, product, workspace)
        return True
    if opens_here(Path(current['product']).resolve()) or not takes_over(product, current['product']):return False
    configure(True, product, current['workspace'])
    return True
