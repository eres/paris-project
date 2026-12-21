"""Replace only the existing launch agent. Restore the previous plist on failure."""
import os
import re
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
    running = subprocess.check_output(['launchctl','print',domain+'/'+LABEL],text=True)
    if 'state = running' not in running:
        raise RuntimeError('Verify existing LaunchAgent before replacement')
    pid = re.search(r'(?m)^\s*pid = (\d+)', running)
    if not pid or str(vault) not in subprocess.check_output(
            ['ps','-p',pid[1],'-o','command='],text=True):
        raise RuntimeError('Active watcher does not match the chosen vault')
    config = plistlib.loads(old)
    if config['Label'] != LABEL:
        raise RuntimeError('Unexpected service')
    atomic(dest/'previous.plist', old)
    ready = dest/'ready'
    config.update(ProgramArguments=[sys.executable,str(dest/'daily.py'),str(vault)],
                  WorkingDirectory=str(dest))
    config.pop('Program', None)
    config.update(RunAtLoad=True, KeepAlive=True)
    config.setdefault('EnvironmentVariables', {}).update(NOTRE_PARIS_PARENT=os.environ['NOTRE_PARIS_PARENT'],
                                         NP_READY=str(ready))
    state = dest.parent/digest(str(vault.resolve()).encode())[:16]

    def launch(*args, check=True):
        subprocess.run(['launchctl',*args], check=check)

    def stop():
        launch('bootout',domain+'/'+LABEL)
        for _ in range(100):
            result = subprocess.run(['pgrep','-f',r'(watch_vault|daily)\.py .*'+
                                     re.escape(str(vault))], capture_output=True)
            if result.returncode == 1:
                return
            time.sleep(.2)
        raise RuntimeError('Previous watcher still running')

    if ready.exists():
        raise RuntimeError('Release already used')
    stop()
    try:
        atomic(plist,plistlib.dumps(config))
        launch('bootstrap',domain,str(plist))
        for _ in range(30):
            if ready.exists() and subprocess.run(['launchctl','print',domain+'/'+LABEL],
                    capture_output=True).stdout.find(b'state = running') >= 0:
                print('Servicio iniciado. Registro:',state/'daily.log')
                print('Configuración anterior:',dest/'previous.plist')
                return
            time.sleep(1)
        raise RuntimeError('No se pudo leer la bóveda. Revisa permisos y registro.')
    except BaseException:
        if subprocess.run(['launchctl','print',domain+'/'+LABEL],capture_output=True).returncode == 0:
            stop()
        atomic(plist,old)
        launch('bootstrap',domain,str(plist))
        raise


if __name__ == '__main__':
    activate(*map(Path,sys.argv[1:]))
