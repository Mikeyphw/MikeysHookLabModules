"""Module-repository test source API; host checkout is a pinned dependency."""
import hashlib
import json
import os
import re
import stat
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HOST_ROOT = Path(os.environ.get('HOOKLAB_SDK_ROOT', str(ROOT.parent/'MikeysHookLab-sdk'))).resolve()
LOCK = ROOT/'host-lock.json'
PREFIXES = ('sdk/src/main/java/', 'runtime/src/main/java/', 'runtime/src/main/resources/')
EXPLICIT = {'scripts/qa/sdk_cache.py'}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def git(*args):
    return subprocess.check_output(['git','-C',str(HOST_ROOT),*args],timeout=30)


def verify_host():
    lock = strict(LOCK)
    require(lock['schema']=='hooklab.modules.host-lock.v1' and lock['repository']=='Mikeyphw/MikeysHookLab'
            and lock['sdk_version']==1 and lock['api']==102,'host lock identity')
    require(git('rev-parse','HEAD').decode().strip()==lock['commit'] and git('rev-parse','HEAD^{tree}').decode().strip()==lock['tree'],'host commit/tree mismatch')
    origin=git('remote','get-url','origin').decode().strip()
    require(origin in ('https://github.com/Mikeyphw/MikeysHookLab','https://github.com/Mikeyphw/MikeysHookLab.git','git@github.com:Mikeyphw/MikeysHookLab.git'),'host origin refused')
    expected={}
    for row in git('ls-tree','-r','-z',lock['commit']).split(b'\0'):
        if not row:continue
        meta,raw=row.split(b'\t',1)
        mode,kind,blob=meta.decode('ascii').split()
        name=raw.decode('utf-8')
        if name in EXPLICIT or name.startswith(PREFIXES):
            require(mode=='100644' and kind=='blob','host object mode refused')
            expected[name]=sha(git('cat-file','blob',blob))
    require(expected==lock['host_files'],'host Git objects or lock digest mismatch')
    actual={}
    for prefix in PREFIXES:
        base=HOST_ROOT/prefix
        require(base.is_dir() and base.resolve()==base,'host directory refused')
        for p in base.rglob('*'):
            mode=p.lstat().st_mode
            require(stat.S_ISREG(mode) or stat.S_ISDIR(mode),'host nonregular input refused')
            if stat.S_ISREG(mode):
                require(p.stat().st_size<=2*1024*1024,'host input too large')
                actual[p.relative_to(HOST_ROOT).as_posix()]=sha(p.read_bytes())
    for name in EXPLICIT:
        p=HOST_ROOT/name
        require(p.is_file() and not p.is_symlink() and p.resolve()==p,'host explicit input refused')
        actual[name]=sha(p.read_bytes())
    require(actual==lock['host_files'],'host dependency inventory or digest mismatch')
    return lock


def strict(path):
    def pairs(rows):
        result={}
        for key,value in rows:
            require(key not in result,'duplicate JSON key')
            result[key]=value
        return result
    def invalid(value):
        raise ValueError('nonfinite JSON '+value)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size<=1024*1024,'JSON input refused')
    return json.loads(path.read_text(encoding='utf-8'),object_pairs_hook=pairs,parse_constant=invalid)


def manifest(module):
    require(module=='merlin','unreviewed module')
    value=strict(ROOT/'modules'/module/'manifest.json')
    require(set(value)=={'schema','module_id','version','sdk_min','sdk_max','api','entrypoint','hooks'}
            and value['schema']=='hooklab.module.manifest.v1' and value['module_id']==module
            and value['sdk_min']==value['sdk_max']==1 and value['api']==102
            and value['entrypoint']=='com.mikeyphw.hooklab.modules.merlin.Entrypoint'
            and re.fullmatch(r'(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})',value['version']),'manifest policy')
    host=strict(HOST_ROOT/'runtime/src/main/resources/META-INF/hooklab/builtin-registry.json')
    hooks=[{k:h[k] for k in ('id','package','min_version','max_version')} for h in host['hooks'] if h['module']==module]
    require(value['hooks']==hooks,'hook scope changed')
    return value


def project(module):
    require(module=='merlin','unreviewed module')
    base=ROOT/'modules'/module/'src'
    require(base.is_dir() and base.resolve()==base,'pack source directory refused')
    files={}
    for p in sorted(base.iterdir()):
        require(p.is_file() and not p.is_symlink() and re.fullmatch(r'[A-Za-z_$][A-Za-z0-9_$]*\.java',p.name) and p.stat().st_size<=512*1024,'pack source refused')
        text=p.read_text(encoding='utf-8')
        require(re.findall(r'^\s*package\s+([^;]+);',text,re.MULTILINE)==['com.mikeyphw.hooklab.modules.merlin'] and 'io.github.libxposed' not in text and 'com.mikeyphw.hooklab.core.' not in text,'pack namespace refused')
        require(all(imp.startswith(('java.','javax.crypto.','android.','com.mikeyphw.hooklab.sdk.','com.mikeyphw.hooklab.modules.merlin.')) for imp in re.findall(r'^\s*import\s+(?:static\s+)?([^;]+);',text,re.MULTILINE)),'unreviewed pack dependency')
        files[p.name]=text
    require('Entrypoint.java' in files and len(files)<=128,'missing entrypoint or excessive inventory')
    return files
