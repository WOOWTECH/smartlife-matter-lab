"""One owned Android Node runtime shared by diagnostics in a single CI run."""
import json
import os
from pathlib import Path
from android_node_runtime import prepare, GUEST_ROOT

CACHE=Path(os.environ.get('SMARTLIFE_ANDROID_RUNTIME_CACHE', 'runtime/android-controller/android-runtime.json'))

def get_runtime():
    owner=os.environ.get('GITHUB_RUN_ID','local')
    if CACHE.exists():
        saved=json.loads(CACHE.read_text())
        assert saved['owner_run']==owner
        result=saved['runtime']
        assert result['privateguestroot']==GUEST_ROOT
        return result
    result=prepare()
    CACHE.parent.mkdir(parents=True,exist_ok=True)
    CACHE.write_text(json.dumps({'owner_run':owner,'runtime':result}))
    CACHE.chmod(0o600)
    return result
