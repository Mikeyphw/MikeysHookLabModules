"""Binary-only consumer verifier derived from HookLab SDK distribution 329bb5f.
No host checkout, producer, Java source, or runtime admission authority.
"""
from __future__ import annotations
import hashlib, io, json, re, stat, zipfile, os, tempfile, urllib.request, urllib.parse
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

REPO = 'Mikeyphw/MikeysHookLab'

RESOURCES = 'runtime/src/main/resources/'

POLICY_FILES = ('META-INF/hooklab/builtin-registry.json', 'META-INF/hooklab/pack-catalog.json')

JARS = ('hooklab-sdk.jar', 'hooklab-jvm-testkit.jar')

MANIFEST = 'sdk-manifest.json'

UI_SOURCE = "app/src/main/java/com/mikeyphw/hooklab/packs/ModuleUiProvider.java"
UI_MEMBER = "ui-api/ModuleUiProvider.java"
LEGACY_MEMBERS = {*JARS, MANIFEST, *POLICY_FILES}
MEMBERS = LEGACY_MEMBERS | {UI_MEMBER}

MAX_MEMBER = 8 * 1024 * 1024

MAX_ARCHIVE = 8 * 1024 * 1024

SHA = r'[0-9a-f]{64}'

GIT_SHA = r'[0-9a-f]{40}'

SEMVER = r'(?:0|[1-9][0-9]{0,8})(?:\.(?:0|[1-9][0-9]{0,8})){2}'

def require(ok, message):
    if not ok:
        raise ValueError(message)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def canonical(data):
    return (json.dumps(data, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False) + '\n').encode('ascii')

def strict(raw):
    def pairs(rows):
        result = {}
        for key, value in rows:
            require(key not in result, 'duplicate JSON member')
            result[key] = value
        return result

    def nonfinite(value):
        raise ValueError('invalid JSON number')

    require(len(raw) <= MAX_MEMBER, 'metadata size refused')
    return json.loads(raw.decode('utf-8'), object_pairs_hook=pairs, parse_constant=nonfinite)

def matches(pattern, value):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None

def has_ui_api(version):
    require(matches(SEMVER,version), "invalid SDK version")
    return tuple(map(int,version.split("."))) >= (1,1,0)

def member_inventory(version):
    return MEMBERS if has_ui_api(version) else LEGACY_MEMBERS

def members(raw, expected=None, prefix=None):
    require(0 < len(raw) <= MAX_ARCHIVE, 'archive size refused')
    result = {}
    total = 0
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        require(0 < len(z.infolist()) <= 2048, 'archive member count refused')
        for info in z.infolist():
            name = info.filename
            mode = stat.S_IFMT(info.external_attr >> 16)
            require(name not in result and not info.is_dir() and mode in (0, stat.S_IFREG)
                    and info.flag_bits & 1 == 0 and 0 < info.file_size <= MAX_MEMBER, 'archive member refused')
            if expected is not None:
                require(name in expected, 'unexpected archive member')
            else:
                require(prefix is not None and matches(re.escape(prefix)+r'(?:[A-Za-z0-9_$]+/)*[A-Za-z0-9_$]+\.class', name), 'unexpected JAR class')
            total += info.file_size
            require(total <= MAX_ARCHIVE, 'archive expansion refused')
            result[name] = z.read(info)
        if expected is not None:
            require(set(result) == set(expected), 'incomplete archive inventory')
    return result

def jar_classes(raw, prefix):
    classes = members(raw, prefix=prefix)
    for name, data in classes.items():
        require(len(data) >= 8 and data[:4] == b'\xca\xfe\xba\xbe' and int.from_bytes(data[6:8], 'big') == 61, 'Java 17 class contract refused')
    return classes

def lock_for(raw, manifest):
    return {'schema':'hooklab.sdk.lock.v1', 'repository':REPO, 'version':manifest['version'], 'sdk_version':manifest['sdk_version'],
            'api':manifest['api'], 'source_sha':manifest['source_sha'], 'source_tree':manifest['source_tree'],
            'inputs_sha256':manifest['inputs_sha256'], 'archive_sha256':digest(raw), 'archive_size':len(raw)}

def verify_bytes(raw, lock):
    require(set(lock) == {'schema','repository','version','sdk_version','api','source_sha','source_tree','inputs_sha256','archive_sha256','archive_size'}
            and lock['schema'] == 'hooklab.sdk.lock.v1' and lock['repository'] == REPO
            and matches(SEMVER,lock['version']) and type(lock['sdk_version']) is int and lock['sdk_version'] == 1
            and type(lock['api']) is int and lock['api'] == 102
            and matches(GIT_SHA,lock['source_sha']) and matches(GIT_SHA,lock['source_tree'])
            and matches(SHA,lock['inputs_sha256']) and matches(SHA,lock['archive_sha256'])
            and type(lock['archive_size']) is int and 0 < lock['archive_size'] <= MAX_ARCHIVE, 'invalid independent SDK lock')
    require(len(raw) == lock['archive_size'] and digest(raw) == lock['archive_sha256'], 'SDK archive digest mismatch')
    data = members(raw, member_inventory(lock['version']))
    manifest = strict(data[MANIFEST])
    require(set(manifest) == {'schema','repository','version','sdk_version','api','java_release','compiler','source_sha','source_tree','inputs_sha256','source_files','files'}
            and manifest['schema'] == 'hooklab.sdk.distribution.v1' and manifest['repository'] == REPO and manifest['java_release'] == 17
            and type(manifest['sdk_version']) is int and type(manifest['api']) is int
            and matches(r'javac 21(?:\.[0-9]+){0,3}(?:[+\-][A-Za-z0-9.\-]+)?',manifest['compiler']), 'SDK manifest contract')
    require(lock_for(raw, manifest) == lock, 'SDK source/compatibility lock mismatch')
    files = manifest['source_files']
    require(isinstance(files,dict) and 0 < len(files) <= 1024 and all(matches(SHA,v) for v in files.values())
            and digest(canonical(files)) == lock['inputs_sha256']
            and all(matches(r'(?:sdk|runtime)/src/main/java/(?:[A-Za-z0-9_$]+/)*[A-Za-z0-9_$]+\.java', n) or n in {RESOURCES+p for p in POLICY_FILES} or (has_ui_api(lock['version']) and n==UI_SOURCE) for n in files), 'SDK input inventory mismatch')
    require(manifest['files'] == {n:{'sha256':digest(b),'size':len(b)} for n,b in data.items() if n != MANIFEST}, 'SDK member digest mismatch')
    sdk = jar_classes(data[JARS[0]], 'com/mikeyphw/hooklab/sdk/')
    testkit = jar_classes(data[JARS[1]], 'com/mikeyphw/hooklab/runtime/')
    require('com/mikeyphw/hooklab/sdk/HookSdk.class' in sdk and 'com/mikeyphw/hooklab/sdk/PackHookApi.class' in sdk
            and 'com/mikeyphw/hooklab/runtime/pack/PackHookTransaction.class' in testkit, 'missing SDK binary contract')
    for name in POLICY_FILES:
        require(files.get(RESOURCES+name) == digest(data[name]), 'reviewed policy digest mismatch')
    if has_ui_api(lock['version']):
        require(files.get(UI_SOURCE)==digest(data[UI_MEMBER]), 'UI ABI source digest mismatch')
    registry = strict(data[POLICY_FILES[0]])
    require(registry['sdk_min'] <= lock['sdk_version'] <= registry['sdk_max'], 'SDK compatibility mismatch')
    return data

def read_regular(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= MAX_ARCHIVE, 'SDK input file refused')
    return path.read_bytes()

LOCK = ROOT/'sdk-lock.json'


class ReleaseRedirect(urllib.request.HTTPRedirectHandler):
    max_redirections = 3

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        url = urllib.parse.urlsplit(newurl)
        require(url.scheme == 'https' and url.hostname in
                ('github.com', 'release-assets.githubusercontent.com', 'objects.githubusercontent.com')
                and url.port in (None,443) and not url.username and not url.password and not url.fragment,
                'SDK release redirect refused')
        return super().redirect_request(req,fp,code,msg,headers,newurl)


def reviewed_lock():
    raw = read_regular(LOCK)
    lock = strict(raw)
    require(raw == canonical(lock), 'noncanonical reviewed SDK lock')
    require(lock.get('repository') == REPO and matches(SEMVER,lock.get('version'))
            and type(lock.get('archive_size')) is int and 0 < lock['archive_size'] <= MAX_ARCHIVE,
            'invalid SDK acquisition identity')
    return lock


def acquire(lock, archive=None):
    """Fetch the archive only; the reviewed lock is never downloaded on demand."""
    if archive is None:
        archive = os.getenv('HOOKLAB_SDK_ARCHIVE')
    if archive is not None:
        return read_regular(Path(archive))
    url = 'https://github.com/'+REPO+'/releases/download/hooklab-sdk-v'+lock['version']+'/hooklab-sdk-v'+lock['version']+'.zip'
    opener = urllib.request.build_opener(ReleaseRedirect())
    request = urllib.request.Request(url, headers={'User-Agent':'HookLabModules-SDK','Accept':'application/octet-stream'})
    with opener.open(request,timeout=30) as response:
        require(response.status == 200, 'SDK download refused')
        return response.read(lock['archive_size']+1)


@contextmanager
def dependency(archive=None):
    """Materialize verified bytes in an isolated private directory for one operation."""
    lock = reviewed_lock()
    data = verify_bytes(acquire(lock,archive),lock)
    with tempfile.TemporaryDirectory(prefix='hooklab-sdk-binary-') as tmp:
        root = Path(tmp)
        for name, raw in data.items():
            target=root/name
            target.parent.mkdir(parents=True,exist_ok=True)
            with target.open('xb') as stream:
                stream.write(raw)
        yield root,lock
