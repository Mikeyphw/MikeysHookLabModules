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
from module_sources import HOST_ROOT, manifest, project, strict, verify_host


def run(*args, **kwargs):
    return subprocess.run([str(a) for a in args],check=True,timeout=180,**kwargs)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test():
    verify_host()
    run(sys.executable,'-B','-m','unittest','discover','-s','scripts/qa','-p','test_merlin_pack.py',cwd=ROOT)


def source_identity():
    def git(*args):return run('git',*args,cwd=ROOT,capture_output=True,text=True).stdout.strip()
    source=git('rev-parse','HEAD');tree=git('rev-parse','HEAD^{tree}')
    if (os.getenv('GITHUB_REPOSITORY')!='Mikeyphw/MikeysHookLabModules' or source!=os.getenv('SOURCE_SHA')
            or not re.fullmatch('[a-f0-9]{40}',source) or not re.fullmatch('[a-f0-9]{40}',tree)
            or git('remote','get-url','origin') not in ('https://github.com/Mikeyphw/MikeysHookLabModules','https://github.com/Mikeyphw/MikeysHookLabModules.git')
            or git('status','--porcelain','--untracked-files=all')):
        raise ValueError('exact clean hosted module source required')
    return {'source_sha':source,'source_tree':tree}


def verify_dex(path):
    if path.is_symlink() or not path.is_file() or not 112 < path.stat().st_size <= 16*1024*1024:
        raise ValueError('DEX inventory refused')
    raw=path.read_bytes()
    if (not re.fullmatch(rb'dex\n0(?:35|37|38|39|40)\x00',raw[:8])
            or struct.unpack_from('<III',raw,32)!=(len(raw),112,0x12345678)
            or raw[12:32]!=hashlib.sha1(raw[32:]).digest()
            or struct.unpack_from('<I',raw,8)[0]!=zlib.adler32(raw[12:])):
        raise ValueError('DEX header or checksum refused')


def verify(out):
    lock=verify_host();identity=source_identity()
    if out.is_symlink() or not out.is_dir() or {p.name for p in out.iterdir()}!={'classes.dex','manifest.json','receipt.json'}:
        raise ValueError('unsigned artifact inventory')
    verify_dex(out/'classes.dex')
    files={name:digest(out/name) for name in ('classes.dex','manifest.json') if (out/name).is_file() and not (out/name).is_symlink()}
    expected={'schema':'hooklab.modules.unsigned-build.v1','status':'UNSIGNED_NOT_INSTALLABLE','host_commit':lock['commit'],'host_tree':lock['tree'],**identity,'files':files}
    if set(files)!={'classes.dex','manifest.json'} or strict(out/'receipt.json')!=expected or strict(out/'manifest.json')!=manifest('merlin'):
        raise ValueError('unsigned artifact receipt mismatch')
    print('UNSIGNED_MODULE_ARTIFACT_VERIFIED_NOT_INSTALLABLE')


def build(out):
    # Hosted Android toolchain only, no Gradle. Outputs are explicitly unsigned.
    lock=verify_host()
    if os.getenv('GITHUB_ACTIONS')!='true' or os.getenv('RUNNER_OS')!='Linux':
        raise ValueError('hosted D8 build only')
    identity=source_identity()
    out=out.absolute()
    if out.exists() or out.is_symlink() or not out.parent.is_dir() or out.parent.resolve()!=out.parent or out.is_relative_to(ROOT):raise ValueError('fresh external output directory required')
    sdk=Path(os.environ.get('ANDROID_HOME',''))
    if not sdk.is_absolute():raise ValueError('absolute Android SDK root required')
    android=sdk/'platforms/android-37.0/android.jar'
    d8=sdk/'build-tools/36.0.0/d8'
    if not android.is_file() or not d8.is_file():raise ValueError('pinned Android SDK packages missing')
    src=ROOT/'modules/merlin/src'
    sources=project('merlin')
    with tempfile.TemporaryDirectory(prefix='hooklab-module-build-') as tmp:
        work=Path(tmp);sdkclasses=work/'sdk';sdkclasses.mkdir();classes=work/'classes';classes.mkdir();dex=work/'dex';dex.mkdir()
        sdkjar=work/'sdk.jar';payload=work/'payload.jar'
        run('javac','--release','17','-Xlint:all','-Werror','-d',sdkclasses,*sorted(HOST_ROOT.glob('sdk/src/main/java/**/*.java')))
        run('jar','--create','--file',sdkjar,'-C',sdkclasses,'.')
        run('javac','--release','17','-encoding','UTF-8','-classpath',f'{android}:{sdkjar}','-d',classes,*[src/p for p in sorted(sources)])
        run('jar','--create','--file',payload,'-C',classes,'.')
        run(d8,'--release','--min-api','29','--lib',android,'--classpath',sdkjar,'--output',dex,payload)
        if {p.name for p in dex.iterdir()}!={'classes.dex'}:raise ValueError('single DEX expected')
        verify_dex(dex/'classes.dex')
        if verify_host()!=lock or source_identity()!=identity:raise ValueError('build input drift')
        out.mkdir()
        (out/'classes.dex').write_bytes((dex/'classes.dex').read_bytes())
        (out/'manifest.json').write_text(json.dumps(manifest('merlin'),sort_keys=True,separators=(',',':')))
        (out/'receipt.json').write_text(json.dumps({'schema':'hooklab.modules.unsigned-build.v1','status':'UNSIGNED_NOT_INSTALLABLE','host_commit':lock['commit'],'host_tree':lock['tree'],**identity,'files':{p.name:digest(p) for p in out.iterdir()}},sort_keys=True,indent=2)+'\n')
        verify(out)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=('test','build','verify'));p.add_argument('--out',type=Path);a=p.parse_args()
    try:
        if a.action=='test':test()
        else:
            if a.out is None:raise ValueError('--out required')
            if a.action=='build':build(a.out)
            else:verify(a.out)
        return 0
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as exc:
        print('MODULE_CHECK_REFUSED: '+str(exc),file=sys.stderr);return 2


if __name__=='__main__':raise SystemExit(main())
