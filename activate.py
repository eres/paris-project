"""Replace only the existing launch agent. Restore the previous plist on failure."""
import os
import plistlib
import subprocess
import sys
import time
from pathlib import Path
from daily import atomic, digest

LABEL = 'com.eres.notreparis.watchdog'


def activate(dest, vault):
    domain = f'gui/{os.getuid()}'
    plist = Path.home()/'Library/LaunchAgents'/(LABEL+'.plist')
    old = plist.read_bytes()
    config = plistlib.loads(old)
    if config['Label'] != LABEL:
        raise RuntimeError('Unexpected service')
    atomic(dest/'previous.plist', old)
    ready = dest/'ready'
    config.update(ProgramArguments=[sys.executable,str(dest/'daily.py'),str(vault)],
                  WorkingDirectory=str(dest))
    config['EnvironmentVariables'].update(NOTRE_PARIS_PARENT=os.environ['NOTRE_PARIS_PARENT'],
                                         NP_READY=str(ready))
    state = dest.parent/digest(str(vault.resolve()).encode())[:16]

    def launch(*args, check=True):
        subprocess.run(['launchctl',*args], check=check)

    launch('bootout',domain+'/'+LABEL,check=False)
    try:
        atomic(plist,plistlib.dumps(config))
        launch('bootstrap',domain,str(plist))
        for _ in range(30):
            if ready.exists():
                print('Servicio iniciado. Registro:',state/'daily.log')
                print('Configuración anterior:',dest/'previous.plist')
                return
            time.sleep(1)
        raise RuntimeError('No se pudo leer la bóveda. Revisa permisos y registro.')
    except BaseException:
        launch('bootout',domain+'/'+LABEL,check=False)
        atomic(plist,old)
        launch('bootstrap',domain,str(plist))
        raise


if __name__ == '__main__':
    activate(*map(Path,sys.argv[1:]))
