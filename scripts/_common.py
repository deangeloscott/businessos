from pathlib import Path
import json, re, yaml, hashlib, datetime, os, sys, tempfile, stat
import functools, inspect, threading, time
from contextlib import contextmanager
from contextvars import ContextVar

# AURA files and CLI text use UTF-8, including redirected Windows output.
for _stream in (sys.stdout,sys.stderr):
    if hasattr(_stream,'reconfigure'):_stream.reconfigure(encoding='utf-8')

PRODUCT_ROOT=Path(__file__).resolve().parents[1]


def helper_python():
    """The Python an AI app runs AURA's helpers with: the one AURA runs on, or, when AURA runs windowless on Windows
    (pythonw.exe, from the Start menu or at sign-in), the ordinary python.exe beside it, which prints what it does."""
    running=Path(sys.executable)
    console=running.with_name('python.exe')
    return console if running.name.lower()=='pythonw.exe' and console.is_file() else running
_WORKSPACE_ENV='BUSINESSOS_WORKSPACE'
_WORKSPACE_CONFIG_ENV='BUSINESSOS_WORKSPACE_CONFIG'
_STATE_NAMESPACES={'instances','runtime','knowledge','attachments'}
_WORKSPACE_SCOPE=ContextVar('aura_workspace_scope',default=None)
_TRANSACTION_LOCKS={}
_TRANSACTION_GUARD=threading.Lock()
_TRANSACTION_LOCAL=threading.local()


# What kind of knowledge a finding is, kept beside its headline: the current state is the default and needs no label.
FINDING_KINDS={'basics':'Basics','current':'Current','open_question':'Open question'}


def finding_kind(value,label='kind'):
    if value in (None,'','current'):return None
    if value not in FINDING_KINDS:raise ValueError(f'{label} must be one of: '+', '.join(FINDING_KINDS)+'.')
    return value


def new_id(nbytes=12):
    """A random URL-safe ID that never starts with "-", so it can follow a command-line flag."""
    import secrets
    while True:
        ident=secrets.token_urlsafe(nbytes)
        if not ident.startswith('-'):return ident


def parse_args_with_ids(parser, argv=None, flags=('--chat','--id')):
    """Parse arguments while accepting IDs that start with "-".

    Chats made before IDs avoided a leading "-" still exist; argparse would read `--chat -Ab3`
    as two options. Such a value is joined as `--chat=-Ab3` unless it is one of this tool's own
    options (including subcommand options), so a missing value still reports the usual error.
    """
    import argparse
    known=set();parsers=[parser]
    while parsers:
        current=parsers.pop()
        for action in current._actions:
            known.update(action.option_strings)
            if isinstance(action,argparse._SubParsersAction):parsers.extend(action.choices.values())
    argv=list(sys.argv[1:] if argv is None else argv);joined=[];i=0
    while i<len(argv):
        value=argv[i+1] if i+1<len(argv) else ''
        if argv[i] in flags and value.startswith('-') and value!='-' and value not in known:
            joined.append(f'{argv[i]}={value}');i+=2
        else:
            joined.append(argv[i]);i+=1
    return parser.parse_args(joined)


def read_json_input(value):
    """Read a CLI JSON argument: a file path, `-` for stdin, or inline JSON.

    Tolerates a UTF-8 byte-order mark, which Windows PowerShell 5.1 writes by default.
    """
    text=str(value).strip()
    if text=='-':
        raw=sys.stdin.buffer.read().decode('utf-8-sig')
        # Some AI apps run commands with nothing attached to stdin; say so instead of a bare JSON parse error.
        if not raw.strip():raise ValueError('Nothing arrived on stdin for --input -. Pass a JSON file path or the JSON itself instead.')
    elif text[:1] in '{[' and not Path(text).is_file():raw=text
    else:raw=Path(text).read_text(encoding='utf-8-sig')
    return json.loads(raw)


def path_link(path):
    """Recognize symlinks and Windows junctions, including older Python hosts."""
    try:info=Path(path).lstat()
    except FileNotFoundError:return False
    return stat.S_ISLNK(info.st_mode) or getattr(info,'st_reparse_tag',None)==0xA0000003


@contextmanager
def business_transaction(business_id):
    """Serialize supported organization mutations, including validation and rollback.

    An OS-owned lock covers CLI processes; an RLock covers threads and nested helpers.
    Locks live outside canonical records and release automatically on process exit.
    """
    if not isinstance(business_id,str) or not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,63}',business_id):
        raise ValueError('Choose a valid organization before saving changes.')
    root=Path(workspace_root()).resolve()
    path=root/'.businessos/locks'/f'{business_id}.lock'
    for candidate in (path,path.parent,path.parent.parent):
        if path_link(candidate):
            raise ValueError('The workspace lock folder is linked elsewhere. Choose its original workspace folder.')
    key=os.path.normcase(str(path))
    with _TRANSACTION_GUARD:
        lock=_TRANSACTION_LOCKS.setdefault(key,threading.RLock())
    if not lock.acquire(timeout=30):
        raise ValueError('Another save is still using this organization. Wait a moment and try again.')
    try:
        held=getattr(_TRANSACTION_LOCAL,'held',set())
        if key in held:
            yield
            return
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('a+b') as handle:
            handle.seek(0,2)
            if not handle.tell():handle.write(b'0');handle.flush()
            deadline=time.monotonic()+30
            while True:
                try:
                    handle.seek(0)
                    if os.name=='nt':
                        import msvcrt
                        msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
                    else:
                        import fcntl
                        fcntl.flock(handle.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
                    break
                except OSError:
                    if time.monotonic()>=deadline:
                        raise ValueError('Another save is still using this organization. Wait a moment and try again.') from None
                    time.sleep(.05)
            _TRANSACTION_LOCAL.held=held|{key}
            try:yield
            finally:
                _TRANSACTION_LOCAL.held=held
                handle.seek(0)
                if os.name=='nt':msvcrt.locking(handle.fileno(),msvcrt.LK_UNLCK,1)
                else:fcntl.flock(handle.fileno(),fcntl.LOCK_UN)
    finally:lock.release()


def organization_transaction(fn):
    """Guard a mutation whose first argument is its organization ID."""
    signature=inspect.signature(fn)
    @functools.wraps(fn)
    def guarded(*args,**kwargs):
        bound=signature.bind(*args,**kwargs);bound.apply_defaults()
        bid=next(iter(bound.arguments.values()))
        with business_transaction(bid):return fn(*args,**kwargs)
    return guarded


@contextmanager
def workspace_scope(root):
    """Pin helper resolution for one request without changing CLI selection."""
    token=_WORKSPACE_SCOPE.set(str(Path(root).resolve()))
    try:yield
    finally:_WORKSPACE_SCOPE.reset(token)


def workspace_config_path():
    override=os.environ.get(_WORKSPACE_CONFIG_ENV)
    if override:
        p=Path(os.path.expanduser(os.path.expandvars(override)))
        return p if p.is_absolute() else (PRODUCT_ROOT/p).resolve()
    return PRODUCT_ROOT/'.businessos/workspace.json'


def workspace_selection_source():
    if os.environ.get(_WORKSPACE_ENV): return 'environment'
    if workspace_config_path().exists(): return 'local_link'
    return 'default_product_root'


def workspace_selection_problem():
    """When BUSINESSOS_WORKSPACE names a folder that doesn't exist (often a setting left over from another task),
    helpers would otherwise list no organizations, or start an empty workspace there, as if that were the real state.
    Returns what to say about it, naming this AURA's own saved workspace when there is one, or None."""
    if workspace_selection_source()!='environment' or _WORKSPACE_SCOPE.get():return None
    root=Path(_raw_workspace_root())
    if root.is_dir():return None
    try:saved=str(_read_workspace_link().get('workspace_root') or '')
    except ValueError:saved=''
    return (f'BUSINESSOS_WORKSPACE points at {root}, which does not exist. Unset it to use '
            +(f"this AURA's saved workspace ({saved})" if saved else "this AURA's own workspace")+', or set it to the workspace you mean.')


def saved_workspace_organizations():
    """The organizations ({id, name}) in the workspace this AURA saved as its own, ignoring BUSINESSOS_WORKSPACE."""
    try:saved=_read_workspace_link().get('workspace_root')
    except ValueError:return []
    if not saved:return []
    p=Path(os.path.expanduser(os.path.expandvars(str(saved))))
    instances=(p if p.is_absolute() else PRODUCT_ROOT/p)/'instances'
    rows=[]
    for meta in (instances.glob('*/instance.json') if instances.is_dir() else []):
        try:data=json.loads(meta.read_text(encoding='utf-8'))
        except (OSError,ValueError):continue
        if isinstance(data,dict):rows.append({'id':str(data.get('business_id') or meta.parent.name),'name':str(data.get('name') or '')})
    return rows


_LINK_CACHE={}


def _read_workspace_link():
    p=workspace_config_path()
    try:stamp=p.stat();key=(str(p),stamp.st_mtime_ns,stamp.st_size)
    except OSError:return {}
    if key in _LINK_CACHE:return dict(_LINK_CACHE[key])
    try:
        data=json.loads(p.read_text(encoding='utf-8'))
    except Exception as e:
        raise ValueError(f'Invalid BusinessOS workspace config {p}: {e}')
    data=data if isinstance(data,dict) else {}
    _LINK_CACHE.clear();_LINK_CACHE[key]=data
    return dict(data)


@functools.lru_cache(maxsize=256)
def _real(path):
    """A folder's real location, worked out once. Windows makes this a comparatively slow system call;
    AURA asks it for the same few roots constantly, so the answer is kept for the life of the process."""
    return Path(path).resolve()


_AROUND={}


def _workspace_around(folder):
    """The AURA workspace a command runs inside, if any. An AI app works in the workspace folder, and its guidance names
    "the project folder that holds this file"; when a model then runs a helper without saying which workspace, it
    means that one, not AURA's own folder or another workspace selected elsewhere."""
    key=str(folder)
    if key in _AROUND:return _AROUND[key]
    try:
        product=_real(str(PRODUCT_ROOT))
        for candidate in [folder,*folder.parents][:8]:
            if (candidate/'.businessos/workspace.json').is_file() and _real(str(candidate))!=product:
                _AROUND[key]=found=_real(str(candidate));return found
    except OSError:pass
    return None  # not remembered: a workspace made here later is still found


def _raw_workspace_root():
    scoped=_WORKSPACE_SCOPE.get()
    if scoped:return Path(scoped)
    raw=os.environ.get(_WORKSPACE_ENV)
    if not raw:
        try:here=_workspace_around(Path.cwd())
        except OSError:here=None
        if here:return here
        raw=_read_workspace_link().get('workspace_root')
    if not raw: return PRODUCT_ROOT
    p=Path(os.path.expanduser(os.path.expandvars(str(raw))))
    return _real(str(p)) if p.is_absolute() else _real(str(PRODUCT_ROOT/p))


_BasePath=type(Path())


class WorkspacePath(_BasePath):
    """Workspace path that keeps portable logical refs relative to the AURA workspace.

    When organization state is external, callers may still need stable refs such as
    `instances/acme/...` and `runtime/runs/acme/...` rather than host-specific paths.
    """
    def relative_to(self, other, *args, **kwargs):
        try:
            product=_real(str(PRODUCT_ROOT))
            if _real(str(other))==product:
                ws=_real(str(_raw_workspace_root()))
                me=_location(self)
                if ws!=product and me.is_relative_to(ws):return me.relative_to(ws)
        except Exception:
            pass
        return super().relative_to(other,*args,**kwargs)


class BusinessOSRoot(_BasePath):
    """Product root with transparent routing only for organization-owned state namespaces.

    Product files (`core/`, `systems/`, `scripts/`, schemas, tests, distribution metadata)
    resolve under PRODUCT_ROOT. Organization-owned state namespaces may resolve to an
    explicitly configured external workspace so local-first state stays separate from
    immutable product source while retaining portable logical references.
    """
    def __truediv__(self, key):
        try:
            kp=Path(key)
            if _real(str(self))==_real(str(PRODUCT_ROOT)) and not kp.is_absolute() and kp.parts:
                first=kp.parts[0]
                # The packaged business template is product source, not active workspace state.
                template_ref=(first=='instances' and len(kp.parts)>1 and kp.parts[1]=='_template')
                if first in _STATE_NAMESPACES and not template_ref:
                    return WorkspacePath(_raw_workspace_root()).joinpath(*kp.parts)
        except Exception:
            pass
        return super().__truediv__(key)


ROOT=BusinessOSRoot(PRODUCT_ROOT)


def workspace_root(): return WorkspacePath(_raw_workspace_root())
def workspace_is_external(): return _real(str(_raw_workspace_root()))!=_real(str(PRODUCT_ROOT))


def workspace_relative(value):
    """A saved file's location as AURA keeps it: relative to the workspace when the file is inside it, so the workspace
    can move to another folder or computer and still find its files. Anything else (a web address, a file elsewhere)
    is kept as given."""
    if not isinstance(value,str) or not value or re.match(r'^[a-zA-Z][\w+.-]*://',value):return value
    path=Path(os.path.expanduser(value))
    if not path.is_absolute():return value
    try:
        relative=_location(path).relative_to(_real(str(_raw_workspace_root())))
    except (ValueError,OSError):return value
    return relative.as_posix() if relative.parts and '..' not in relative.parts else value
def instances_root(): return workspace_root()/'instances'
def runtime_root(): return workspace_root()/'runtime'
def knowledge_root(): return workspace_root()/'knowledge'
def attachments_root(): return workspace_root()/'attachments'
def instance_dir(business_id): return instances_root()/business_id
def run_dir_path(business_id,run_id): return runtime_root()/'runs'/business_id/run_id
def product_instance_template(): return PRODUCT_ROOT/'instances/_template'


def workspace_profile():
    root=workspace_root(); p=root/'.businessos/workspace.json'
    if p.exists():
        try:
            d=json.loads(p.read_text(encoding='utf-8'))
            if isinstance(d,dict): return d
        except Exception: pass
    link={} if workspace_selection_source()=='environment' else _read_workspace_link()
    return {'profile':link.get('profile','simple'),'workspace_root':str(root),'knowledge_enabled':link.get('knowledge_enabled',True)}


def business_ids():
    root=instances_root()
    if not root.exists(): return []
    return sorted(p.name for p in root.iterdir() if p.is_dir() and p.name!='_template')


def business_directory():
    """Return the smallest useful organization directory for model-side resolution.

    AURA exposes stable identity; the active model/harness interprets natural-language
    references and chooses a business_id. No fuzzy/semantic matching belongs here.
    """
    rows=[]
    for business_id in business_ids():
        base=instance_dir(business_id);name=None
        bp=base/'context/business.json'
        if bp.exists():
            try:
                value=json.loads(bp.read_text(encoding='utf-8')).get('name')
                if isinstance(value,str) and value.strip():name=value.strip()
            except Exception:pass
        if not name:
            ip=base/'instance.json'
            if ip.exists():
                try:
                    value=json.loads(ip.read_text(encoding='utf-8')).get('name')
                    if isinstance(value,str) and value.strip():name=value.strip()
                except Exception:pass
        rows.append({'id':business_id,'name':name or business_id})
    return rows


def resolve_business(explicit=None):
    """Resolve exactly one active business without guessing across workspace instances."""
    explicit=explicit or os.environ.get('BUSINESSOS_BUSINESS_ID')
    ids=business_ids()
    if explicit and explicit in ids:return {'status':'resolved','business_id':explicit,'resolution':'explicit'}
    if explicit:
        directory=business_directory()
        return {'status':'needs_input','missing':['active_business'],'reason':f'Unknown business: {explicit}','available_business_ids':ids,'available_businesses':directory}
    if len(ids)==1:return {'status':'resolved','business_id':ids[0],'resolution':'single_workspace_business'}
    directory=business_directory()
    if not ids:return {'status':'needs_input','missing':['active_business'],'reason':'No initialized business exists in the active organization workspace.','available_business_ids':[],'available_businesses':[]}
    return {'status':'needs_input','missing':['active_business'],'reason':'Multiple businesses exist in the active organization workspace; the active business is ambiguous.','available_business_ids':ids,'available_businesses':directory}


def write_json_atomic(path,data):
    p=Path(path);root=Path(workspace_root()).resolve()
    relative=p.absolute().relative_to(root) if p.absolute().is_relative_to(root) else None
    if relative and len(relative.parts)>2 and relative.parts[0]=='instances' and relative.parts[1]!='_template':
        with business_transaction(relative.parts[1]):return _write_json_atomic(p,data)
    return _write_json_atomic(p,data)


def _write_json_atomic(path,data):
    """Write JSON atomically in the destination directory."""
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True);tmp=None
    try:
        fd,tmp=tempfile.mkstemp(prefix=f'.{p.name}.',suffix='.tmp',dir=str(p.parent))
        with os.fdopen(fd,'w',encoding='utf-8') as handle:
            json.dump(data,handle,indent=2,ensure_ascii=False);handle.write('\n');handle.flush();os.fsync(handle.fileno())
        root=workspace_root().resolve()
        relative=p.absolute().relative_to(root) if p.absolute().is_relative_to(root) else None
        if relative and len(relative.parts)>2 and relative.parts[0]=='instances' and p.is_file():
            import workspace_history
            try:workspace_history.managed(p,relative.parts[1])
            except ValueError:pass
            else:workspace_history.capture(p,relative.parts[1],'Before business record change')
        os.replace(tmp,p);tmp=None
    finally:
        if tmp:
            try:Path(tmp).unlink()
            except FileNotFoundError:pass
    return p


def _under(text,root):
    """The part of a normalized absolute path below a root, or None. Plain string work; no system call."""
    t,r=os.path.normcase(text),os.path.normcase(root.rstrip('\\/'))
    if t==r:return ''
    return text[len(r)+1:] if t.startswith(r+os.sep) else None


def _location(path):
    """An absolute path inside a known root, without a system call; anything else is resolved properly."""
    text=os.path.normpath(str(path))
    if os.path.isabs(text):
        for root in (_real(str(_raw_workspace_root())),_real(str(PRODUCT_ROOT))):
            if _under(text,str(root)) is not None:return Path(text)
    return Path(path).resolve()


_BARE_AMOUNT=re.compile(r'(?<![\w$£€¥.,])\d{1,3}(?:,\d{3})+(?:\.\d+)?(?![\d,])|(?<![\w$£€¥.,])\d+\.\d{2}(?![\d.])')


def as_saved(**texts):
    """Text a helper saved, shown as it arrived. A shell expands `$` plus a digit inside double quotes before AURA sees
    the text ("$412,000" arrives as "12,000"), so the caller sees what was kept and can correct it."""
    shown={name:value for name,value in texts.items() if value}
    if not shown:return {}
    result={'saved_text':shown}
    # Any $-and-digit left means the shell did not expand them (it expands every one in the same string).
    if any(_BARE_AMOUNT.search(v) and not re.search(r'\$\d',v) for v in shown.values()):
        result['check']=('An amount here has no currency sign. If it had one, your shell removed it with the digit after '
                         'it, so "$412,000" was saved as "12,000". Run the helper again with that text in single quotes.')
    return result


def storage_ref(path):
    text=os.path.normpath(str(path))
    if os.path.isabs(text):
        rel=_under(text,str(_real(str(_raw_workspace_root()))))
        if rel is not None:return rel.replace(os.sep,'/') or '.'
        rel=_under(text,str(_real(str(PRODUCT_ROOT))))
        if rel is not None:return 'product:'+(rel.replace(os.sep,'/') or '.')
    p=_location(path); ws=_real(str(_raw_workspace_root())); prod=_real(str(PRODUCT_ROOT))
    if p.is_relative_to(ws): return p.relative_to(ws).as_posix()
    if p.is_relative_to(prod): return 'product:'+p.relative_to(prod).as_posix()
    return str(p)


def resolve_storage_ref(ref):
    s=str(ref)
    if s.startswith('product:'): return PRODUCT_ROOT/s[len('product:'):]
    p=Path(s)
    if p.is_absolute(): return p
    if p.parts and p.parts[0] in _STATE_NAMESPACES: return workspace_root()/p
    candidate=workspace_root()/p
    if candidate.exists(): return candidate
    return PRODUCT_ROOT/p


def read_frontmatter(path):
    text=Path(path).read_text(encoding='utf-8')
    if not text.startswith('---\n'):
        return {}, text
    end=text.find('\n---\n',4)
    if end<0: raise ValueError(f'Unclosed frontmatter: {path}')
    meta=yaml.safe_load(text[4:end]) or {}
    return meta,text[end+5:]
@functools.lru_cache(maxsize=1)
def _workflow_files():
    return tuple(sorted([p for p in PRODUCT_ROOT.rglob('CONTEXT.md') if '/workflows/' in p.as_posix()]))


def workflow_files():
    """Product workflow files; finding them walks the product folder, so it happens once per process."""
    return list(_workflow_files())
@functools.lru_cache(maxsize=1)
def _schema_files():
    return tuple(sorted(PRODUCT_ROOT.rglob('*.schema.json')))


def schemas():
    """Product schema files. Finding them walks the whole product folder, so it happens once per process."""
    return list(_schema_files())
def load_registry():
    p=PRODUCT_ROOT/'generated/workflow-registry.json'
    if not p.exists(): raise SystemExit('Run scripts/generate_registry.py first')
    return json.loads(p.read_text(encoding='utf-8'))
def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat()

def slug(s): return re.sub(r'[^a-z0-9]+','-',s.lower()).strip('-')


def os_version():
    p=PRODUCT_ROOT/'VERSION'
    return p.read_text(encoding='utf-8').strip() if p.exists() else '0.0.0'
def installation():
    p=PRODUCT_ROOT/'INSTALLATION.json'
    if p.exists():
        return json.loads(p.read_text(encoding='utf-8'))
    installed=['core']+[p.name for p in sorted((PRODUCT_ROOT/'systems').iterdir()) if p.is_dir()] if (PRODUCT_ROOT/'systems').exists() else ['core']
    return {'format_version':'1.0','source_version':os_version(),'edition':'unmanaged','display_name':'ViralTrac AURA','public_name':'ViralTrac AURA','name_expansion':'Agentic Understanding and Reinforcement Architecture','descriptor':'organization-owned memory and operating knowledge for capable AI','installed_modules':installed,'standalone_distribution':False}
def installed_modules():
    return set(installation().get('installed_modules',[]))
def publisher_metadata():
    p=PRODUCT_ROOT/'PUBLISHER.json'
    if not p.exists(): return {}
    return json.loads(p.read_text(encoding='utf-8'))
def module_catalog():
    p=PRODUCT_ROOT/'distribution/module-catalog.json'
    if not p.exists(): return {}
    d=json.loads(p.read_text(encoding='utf-8'))
    return {m['id']:m for m in d.get('modules',[])}


SYSTEMS={'core','customer-intelligence','competitor-intelligence','industry-intelligence','seo-aeo','content-synthesis','marketing-synthesis','customer-optimization','funding-impact'}
CONTEXT_TYPES={'Business','Brand','ProductService','Offer','AudienceSegment','Market','Objective','EconomicContext','BusinessClaim','PreferenceProfile'}

def selector_type(sel):
    return sel.get('type') if isinstance(sel,dict) else sel
def normalize_selector(sel):
    if isinstance(sel,dict): return sel
    return {'type':sel}
_TEXT_CACHE={}
_LINKED=set()


def walk_files(base):
    """Files under a folder with sizes and times from the directory listing itself (no extra system call per file
    on Windows). Like rglob, symlinked folders are not entered; junctions are. Anything reached through a link is
    remembered so callers can still check where it really lives."""
    out=[];stack=[(str(base),False)]
    while stack:
        folder,linked=stack.pop()
        try:
            with os.scandir(folder) as it:entries=list(it)
        except OSError:continue
        for entry in entries:
            try:
                link=entry.is_symlink() or (hasattr(entry,'is_junction') and entry.is_junction())
                if entry.is_dir(follow_symlinks=False):stack.append((entry.path,linked or link))
                elif entry.is_file():
                    if linked or link:_LINKED.add(os.path.normcase(entry.path))
                    out.append((entry.path,entry.stat(),linked or link))
            except OSError:continue
    out.sort(key=lambda row:row[0])
    return out


def is_linked(path):
    """Whether a walked file was reached through a symlink or junction, so its real location needs checking."""
    return os.path.normcase(str(path)) in _LINKED


def read_text_cached(path,stat_result=None):
    """A record file's text, cached by file identity and metadata. Callers parse it themselves,
    so no one can change another caller's objects."""
    key=str(path);st=stat_result or os.stat(key)
    if not st.st_ino:st=os.stat(key)  # Windows directory listings can omit file identity.
    signature=(st.st_dev,st.st_ino,st.st_mtime_ns,st.st_ctime_ns,st.st_size)
    hit=_TEXT_CACHE.get(key)
    if hit and hit[0]==signature:return hit[1]
    with open(key,encoding='utf-8') as stream:text=stream.read()
    if len(_TEXT_CACHE)>60000:_TEXT_CACHE.clear()
    _TEXT_CACHE[key]=(signature,text)
    return text


def iter_instance_objects(business_id,diagnostics=None):
    """Read usable canonical objects; report unreadable canonical locations."""
    from canonical_store import INSTANCE_PATHS
    base=instance_dir(business_id)
    if not base.exists():return []
    locations=set(INSTANCE_PATHS.values());out=[]
    def report(path,reason,line=None):
        row={'path':storage_ref(path),'reason':str(reason)}
        if line is not None:row['line']=line
        if diagnostics is not None:diagnostics.append(row)
        else:print(f'WARNING unreadable canonical record: {row}',file=sys.stderr)
    if base.resolve() != workspace_root().resolve() / 'instances' / business_id:
        report(base, 'Linked record folder is outside this business.')
        return []
    def consume(data,path,expected,line=None):
        vals=data if isinstance(data,list) else [data]
        for obj in vals:
            if isinstance(obj,dict) and obj.get('id') and obj.get('object_type'):
                if not expected and obj['object_type'] not in INSTANCE_PATHS:continue
                if obj.get('business_id')==business_id:out.append((obj,path))
                else:report(path,'canonical business_id does not match this organization',line)
            elif expected:report(path,'expected canonical object with id, object_type and business_id',line)
    base_text=str(base)
    for raw,stat_result,_ in walk_files(base):
        if not raw.endswith(('.json','.jsonl')):continue
        path=WorkspacePath(raw);suffix='.jsonl' if raw.endswith('.jsonl') else '.json'
        rel=Path(os.path.relpath(raw,base_text))
        expected=rel.as_posix() in locations or rel.parent.as_posix() in locations
        expected=expected or (len(rel.parts)==3 and rel.parts[0]=='history' and rel.parts[1] in INSTANCE_PATHS)
        try:text=read_text_cached(raw,stat_result)
        except (OSError,UnicodeError) as exc:
            if expected:report(path,exc)
            continue
        if suffix=='.jsonl':
            for number,line in enumerate(text.splitlines(),1):
                if not line.strip():continue
                try:consume(json.loads(line),path,expected,number)
                except json.JSONDecodeError as exc:
                    if expected:report(path,exc,number)
        else:
            try:consume(json.loads(text),path,expected)
            except json.JSONDecodeError as exc:
                if expected:report(path,exc)
    return out
_INDEX_SNAPSHOT=ContextVar('aura_index_snapshot',default=None)


@contextmanager
def index_snapshot():
    """Within one read-only pass (such as a save's checks), every object_index call for a business shares one read.
    Callers inside must not change the objects they receive."""
    token=_INDEX_SNAPSHOT.set({})
    try:yield
    finally:_INDEX_SNAPSHOT.reset(token)


def object_index(business_id,diagnostics=None):
    shared=_INDEX_SNAPSHOT.get()
    key=(str(_raw_workspace_root()),business_id)
    if shared is not None and key in shared:
        index,notes=shared[key]
        if diagnostics is not None:diagnostics.extend(notes)
        return index
    notes=[]
    index=_object_index(business_id,notes)
    if diagnostics is not None:diagnostics.extend(notes)
    elif notes:
        for row in notes:print(f'WARNING {row}',file=sys.stderr)
    if shared is not None:shared[key]=(index,notes)
    return index


def _object_index(business_id,diagnostics):
    index={}
    for obj,path in iter_instance_objects(business_id,diagnostics):
        oid=obj['id']
        if oid in index:
            # A record's own file is named after its ID. Another file with the same ID is almost always a copy a sync
            # service (OneDrive, Dropbox, Google Drive, iCloud) made when two computers changed it at once: the record's
            # own file is used, whichever was read first, and the copy is reported so the two can be compared and merged.
            kept=index[oid][1]
            if Path(str(path)).stem==oid and Path(str(kept)).stem!=oid:index[oid],copy=(obj,path),kept
            else:copy=path
            own=Path(str(index[oid][1])).stem==oid
            row={'path':storage_ref(copy),'id':oid,'sync_copy':own,
                 'reason':(f'sync conflict copy of {oid} (AURA uses {storage_ref(index[oid][1])}); compare and merge with scripts/sync_conflicts.py'
                           if own else f'duplicate canonical id {oid}; resolve ambiguity before relying on it')}
            if diagnostics is not None:diagnostics.append(row)
            else:print(f'WARNING {row}',file=sys.stderr)
        else:index[oid]=(obj,path)
    return index

def object_title(obj):
    headline=((obj.get('extensions') or {}).get('businessos') or {}).get('title') if obj.get('object_type')=='Insight' and isinstance(obj.get('extensions'),dict) else None
    if isinstance(headline,str) and headline.strip():return headline.strip()
    return next((obj.get(key) for key in ('title','name','subject_name','statement','decision','summary','business_role','purpose','description','conclusion','task','display_name','asset_type') if isinstance(obj.get(key),str) and obj[key].strip()),obj.get('id') or obj.get('object_type','Object'))

def describe_object(obj,path):
    """Small, readable lookup result; the original record remains authoritative."""
    title=object_title(obj)
    result={'object_ref':obj['id'],'object_type':obj.get('object_type'),'path':storage_ref(path),'title':title[:240],'status':obj.get('status'),'updated_at':obj.get('updated_at')}
    if obj.get('location_reference'):result['artifact_reference']=obj['location_reference']
    if obj.get('version'):result['version']=obj['version']
    # Records without a title of their own take it from these fields; repeating the same words adds nothing.
    if obj.get('business_role'):
        if obj['business_role']!=title:result['purpose']=obj['business_role']
    elif isinstance(obj.get('description'),str) and obj['description'].strip() and obj['description']!=title:result['summary']=obj['description'].strip()[:240]
    return result

def resolve_focus(index,focus,diagnostics=None):
    selected={};unresolved=[]
    for ref in dict.fromkeys(focus or []):
        if ref in index:selected[ref]=index[ref]
        else:unresolved.append({'object_ref':ref,'reason':'requested record not resolved; unreadable canonical files may contain it' if diagnostics else 'requested record not found in this organization'})
    return selected,unresolved

def object_matches(obj,selector):
    s=normalize_selector(selector)
    if obj.get('object_type')!=s.get('type'): return False
    for k,v in s.items():
        if k=='type': continue
        if obj.get(k)!=v: return False
    return True
def refs_in_object(obj):
    """Relationships live in reference fields, never in arbitrary prose or filenames."""
    from validate_references import references_in
    return references_in(obj)
