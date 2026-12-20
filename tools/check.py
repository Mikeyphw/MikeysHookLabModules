"""Standalone module development check; never signs production releases."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import struct
import zlib
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts/qa'))
from module_sources import ROSTER, UI_MODULES, manifest, project, strict, ui_project
from sdk_binary import dependency, canonical, reviewed_lock, UI_MEMBER


def run(*args, **kwargs):
    return subprocess.run([str(a) for a in args],check=True,timeout=180,**kwargs)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test(module=None):
    if module is not None and module not in ROSTER:raise ValueError('unreviewed module')
    pattern='test_*.py' if module is None else 'test_'+module+'_pack.py'
    run(sys.executable,'-B','-m','unittest','discover','-s','scripts/qa','-p',pattern,cwd=ROOT)


def source_identity():
    def git(*args):return run('git',*args,cwd=ROOT,capture_output=True,text=True).stdout.strip()
    source=git('rev-parse','HEAD');tree=git('rev-parse','HEAD^{tree}')
    if (os.getenv('GITHUB_REPOSITORY')!='Mikeyphw/MikeysHookLabModules' or source!=os.getenv('SOURCE_SHA')
            or not re.fullmatch('[a-f0-9]{40}',source) or not re.fullmatch('[a-f0-9]{40}',tree)
            or git('remote','get-url','origin') not in ('https://github.com/Mikeyphw/MikeysHookLabModules','https://github.com/Mikeyphw/MikeysHookLabModules.git')
            or git('status','--porcelain','--untracked-files=all')):
        raise ValueError('exact clean hosted module source required')
    return {'source_sha':source,'source_tree':tree}


def verify_dex(path,module='merlin',role='runtime'):
    if module not in ROSTER:raise ValueError('unreviewed module')
    if role not in ('runtime','ui') or (role=='ui' and module not in UI_MODULES):raise ValueError('unreviewed DEX role')
    prefix=b'Lcom/mikeyphw/hooklab/'+(b'modules/' if role=='runtime' else b'moduleui/')+module.encode()+b'/'
    if path.is_symlink() or not path.is_file() or not 112 < path.stat().st_size <= (1024*1024 if role=='ui' else 8*1024*1024):
        raise ValueError('DEX inventory refused')
    raw=path.read_bytes()
    if (not re.fullmatch(rb'dex\n0(?:35|37|38|39|40)\x00',raw[:8])
            or struct.unpack_from('<III',raw,32)!=(len(raw),112,0x12345678)
            or raw[12:32]!=hashlib.sha1(raw[32:]).digest()
            or struct.unpack_from('<I',raw,8)[0]!=zlib.adler32(raw[12:])):
        raise ValueError('DEX header or checksum refused')

    def table(header,width):
        count,offset=struct.unpack_from('<II',raw,header)
        if not 0<count<=65536 or offset<112 or offset%4 or offset+count*width>len(raw):
            raise ValueError('DEX table bounds')
        return count,offset

    strings,so=table(56,4);types,to=table(64,4);classes,co=table(96,32)
    names=set()
    for i in range(classes):
        typ=struct.unpack_from('<I',raw,co+i*32)[0]
        if typ>=types:raise ValueError('DEX class type bounds')
        index=struct.unpack_from('<I',raw,to+typ*4)[0]
        if index>=strings:raise ValueError('DEX descriptor index bounds')
        offset=struct.unpack_from('<I',raw,so+index*4)[0]
        if not 112<=offset<len(raw):raise ValueError('DEX descriptor bounds')
        length=0
        for shift in range(0,35,7):
            if offset>=len(raw):raise ValueError('truncated DEX descriptor')
            octet=raw[offset];offset+=1
            length|=(octet&127)<<shift
            if octet<128:break
        else:raise ValueError('DEX descriptor length refused')
        if not 0<length<=256 or offset+length>=len(raw) or raw[offset+length]!=0:
            raise ValueError('DEX descriptor length refused')
        name=raw[offset:offset+length]
        # Match the host Go and Java pack readers: D8 emits names such as
        # SourcePolicy-IA and companion -CC classes. The package remains exact.
        if not re.fullmatch(re.escape(prefix)+rb'[A-Za-z0-9_$-]+;',name) or name in names:
            # Bounded public class descriptor, never payload or arbitrary bytes.
            detail=name.decode('ascii') if re.fullmatch(rb'[A-Za-z0-9_$;/.-]{1,512}',name) else 'non-ASCII-or-invalid'
            raise ValueError('non-module or duplicate DEX class: '+detail)
        names.add(name)
    if prefix+(b'Entrypoint;' if role=='runtime' else b'Provider;') not in names:
        raise ValueError('missing module DEX entrypoint')


def payload_names(module):
    return ('classes.dex','manifest.json','ui.dex','ui-resources.json') if module in UI_MODULES else ('classes.dex','manifest.json')

def receipt(out,lock,identity,module='merlin'):
    return {'schema':'hooklab.modules.unsigned-build.v3' if module in UI_MODULES else 'hooklab.modules.unsigned-build.v2','status':'UNSIGNED_NOT_INSTALLABLE',
            'sdk_lock_sha256':hashlib.sha256(canonical(lock)).hexdigest(),
            'sdk_archive_sha256':lock['archive_sha256'],'sdk_distribution_version':lock['version'],
            'sdk_version':lock['sdk_version'],'api':lock['api'],'host_commit':lock['source_sha'],'host_tree':lock['source_tree'],
            **identity,'files':{name:digest(out/name) for name in payload_names(module)}}


def verify_materialized(out,binary,lock,identity,module='merlin'):
    if out.is_symlink() or not out.is_dir() or {p.name for p in out.iterdir()}!=set(payload_names(module))|{'receipt.json'}:
        raise ValueError('unsigned artifact inventory')
    if any(p.is_symlink() or not p.is_file() for p in out.iterdir()):
        raise ValueError('unsigned artifact member refused')
    verify_dex(out/'classes.dex',module)
    if module in UI_MODULES:
        verify_dex(out/'ui.dex',module,'ui')
        if (out/'ui-resources.json').read_bytes()!=ui_project(module)[1].read_bytes():raise ValueError('UI resources differ from source')
    if strict(out/'receipt.json')!=receipt(out,lock,identity,module) or strict(out/'manifest.json')!=manifest(module,binary):
        raise ValueError('unsigned artifact receipt mismatch')
    print('UNSIGNED_MODULE_ARTIFACT_VERIFIED_NOT_INSTALLABLE')


def verify(out,module='merlin'):
    identity=source_identity()
    with dependency() as (binary,lock):
        verify_materialized(out,binary,lock,identity,module)


def build(out,module='merlin'):
    # Hosted Android toolchain only, no Gradle. Outputs are explicitly unsigned.
    if os.getenv('GITHUB_ACTIONS')!='true' or os.getenv('RUNNER_OS')!='Linux':
        raise ValueError('hosted D8 build only')
    identity=source_identity()
    out=out.absolute()
    if out.exists() or out.is_symlink() or not out.parent.is_dir() or out.parent.resolve()!=out.parent or out.is_relative_to(ROOT):
        raise ValueError('fresh external output directory required')
    sdk=Path(os.environ.get('ANDROID_HOME',''))
    if not sdk.is_absolute():raise ValueError('absolute Android SDK root required')
    android=sdk/'platforms/android-37.0/android.jar'
    d8=sdk/'build-tools/36.0.0/d8'
    if not android.is_file() or not d8.is_file():raise ValueError('pinned Android SDK packages missing')
    sources=project(module)
    src=ROOT/'modules'/module/'src'
    with dependency() as (binary,lock), tempfile.TemporaryDirectory(prefix='hooklab-module-build-') as tmp:
        work=Path(tmp);classes=work/'classes';classes.mkdir();dex=work/'dex';dex.mkdir()
        sdkjar=binary/'hooklab-sdk.jar';payload=work/'payload.jar'
        # Only module sources enter the payload. The testkit is never a D8 input or classpath.
        run('javac','--release','17','-encoding','UTF-8','-proc:none','-sourcepath','','-classpath',
            os.pathsep.join(map(str,(android,sdkjar))),'-d',classes,*[src/p for p in sorted(sources)])
        run('jar','--create','--file',payload,'-C',classes,'.')
        run(d8,'--release','--min-api','29','--lib',android,'--classpath',sdkjar,'--output',dex,payload)
        if {p.name for p in dex.iterdir()}!={'classes.dex'}:raise ValueError('single DEX expected')
        verify_dex(dex/'classes.dex',module)
        if module in UI_MODULES:
            provider,resources=ui_project(module)
            api=work/'api';api.mkdir();api_jar=work/'api.jar';ui_classes=work/'ui-classes';ui_classes.mkdir();ui_jar=work/'ui.jar';ui_dex=work/'ui-dex';ui_dex.mkdir()
            run('javac','--release','17','-encoding','UTF-8','-proc:none','-sourcepath','','-classpath',os.pathsep.join(map(str,(android,sdkjar))),'-d',api,binary/UI_MEMBER)
            run('jar','--create','--file',api_jar,'-C',api,'.')
            run('javac','--release','17','-encoding','UTF-8','-proc:none','-sourcepath','','-classpath',os.pathsep.join(map(str,(android,sdkjar,api_jar))),'-d',ui_classes,provider)
            run('jar','--create','--file',ui_jar,'-C',ui_classes,'.')
            run(d8,'--release','--min-api','29','--lib',android,'--classpath',sdkjar,'--classpath',api_jar,'--output',ui_dex,ui_jar)
            if {p.name for p in ui_dex.iterdir()}!={'classes.dex'}:raise ValueError('single UI DEX expected')
            verify_dex(ui_dex/'classes.dex',module,'ui')
        if reviewed_lock()!=lock or source_identity()!=identity:raise ValueError('build input drift')
        out.mkdir()
        (out/'classes.dex').write_bytes((dex/'classes.dex').read_bytes())
        (out/'manifest.json').write_text(json.dumps(manifest(module,binary),sort_keys=True,separators=(',',':')))
        if module in UI_MODULES:
            (out/'ui.dex').write_bytes((ui_dex/'classes.dex').read_bytes());(out/'ui-resources.json').write_bytes(resources.read_bytes())
        (out/'receipt.json').write_text(json.dumps(receipt(out,lock,identity,module),sort_keys=True,indent=2)+'\n')
        verify_materialized(out,binary,lock,identity,module)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=('test','build','verify'));p.add_argument('--out',type=Path);p.add_argument('--module',choices=ROSTER);a=p.parse_args()
    try:
        if a.action=='test':test(a.module)
        else:
            if a.out is None:raise ValueError('--out required')
            if a.action=='build':build(a.out,a.module or 'merlin')
            else:verify(a.out,a.module or 'merlin')
        return 0
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as exc:
        print('MODULE_CHECK_REFUSED: '+str(exc),file=sys.stderr);return 2


if __name__=='__main__':raise SystemExit(main())
