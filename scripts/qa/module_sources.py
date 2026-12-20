"""Module-source API; policy metadata comes from the reviewed binary SDK."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ROSTER = ('merlin','obtainx','chatgpt')
UI_MODULES = ('chatgpt',)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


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


def manifest(module, binary):
    require(module in ROSTER,'unreviewed module')
    value=strict(ROOT/'modules'/module/'manifest.json')
    require(set(value)=={'schema','module_id','version','sdk_min','sdk_max','api','entrypoint','hooks'}
            and value['schema']=='hooklab.module.manifest.v1' and value['module_id']==module
            and value['sdk_min']==value['sdk_max']==1 and value['api']==102
            and value['entrypoint']==f'com.mikeyphw.hooklab.modules.{module}.Entrypoint'
            and re.fullmatch(r'(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})',value['version']),'manifest policy')
    host=strict(binary/'META-INF/hooklab/builtin-registry.json')
    hooks=[{k:h[k] for k in ('id','package','min_version','max_version')} for h in host['hooks'] if h['module']==module]
    require(value['hooks']==sorted(hooks,key=lambda h:h['id']),'hook scope changed')
    return value


def project(module):
    require(module in ROSTER,'unreviewed module')
    base=ROOT/'modules'/module/'src'
    require(base.is_dir() and base.resolve()==base,'pack source directory refused')
    files={}
    for p in sorted(base.iterdir()):
        require(p.is_file() and not p.is_symlink() and re.fullmatch(r'[A-Za-z_$][A-Za-z0-9_$]*\.java',p.name) and p.stat().st_size<=512*1024,'pack source refused')
        text=p.read_text(encoding='utf-8')
        require(re.findall(r'^\s*package\s+([^;]+);',text,re.MULTILINE)==[f'com.mikeyphw.hooklab.modules.{module}'] and 'io.github.libxposed' not in text and 'com.mikeyphw.hooklab.core.' not in text,'pack namespace refused')
        require(all(imp.startswith(('java.','javax.crypto.','android.','com.mikeyphw.hooklab.sdk.',f'com.mikeyphw.hooklab.modules.{module}.')) for imp in re.findall(r'^\s*import\s+(?:static\s+)?([^;]+);',text,re.MULTILINE)),'unreviewed pack dependency')
        files[p.name]=text
    require('Entrypoint.java' in files and len(files)<=128,'missing entrypoint or excessive inventory')
    return files


def ui_project(module):
    require(module in UI_MODULES,'unreviewed UI module')
    base=ROOT/'modules'/module/'ui'
    require(base.is_dir() and base.resolve()==base and {p.name for p in base.iterdir()}=={'Provider.java','resources.json'},'UI source inventory')
    provider=base/'Provider.java';resources=base/'resources.json'
    require(all(p.is_file() and not p.is_symlink() and 0<p.stat().st_size<=512*1024 for p in (provider,resources)),'UI source refused')
    text=provider.read_text(encoding='utf-8')
    namespace='com.mikeyphw.hooklab.moduleui.'+module
    require(re.findall(r'^\s*package\s+([^;]+);',text,re.MULTILINE)==[namespace],'UI namespace refused')
    require(all(imp.startswith(('java.','android.','com.mikeyphw.hooklab.sdk.',namespace+'.')) or imp=='com.mikeyphw.hooklab.packs.ModuleUiProvider' for imp in re.findall(r'^\s*import\s+(?:static\s+)?([^;]+);',text,re.MULTILINE)),'UI dependency refused')
    data=strict(resources)
    require(data.get('schema')=='hooklab.module.ui-resources.v1' and data.get('module_id')==module,'UI resource identity')
    return provider,resources
