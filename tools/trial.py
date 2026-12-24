#!/usr/bin/env python3
"""Local Apple Silicon lab. Never inherit real Core selectors, shell config or credentials."""
import argparse, ctypes, json, os, pathlib, subprocess as sp, tempfile, time
from contextlib import contextmanager
Path = pathlib.Path
BASE = Path(__file__).resolve().parents[1]
BIN = BASE / 'out/bin'
APP = BIN / 'herdr-app'
CORE = BIN / 'herdr-core'
ORIGINAL = Path.home() / '.local/bin/hc'
TMP = Path.home() / '.hermes/cache/scratch'


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def wait_for(check, label, timeout=25):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        result = check()
        if result:
            return result
        time.sleep(.08)
    raise TimeoutError(label)


def image(pid):
    buf = ctypes.create_string_buffer(4096)
    size = ctypes.CDLL('/usr/lib/libproc.dylib').proc_pidpath(int(pid), buf, len(buf))
    return Path(os.fsdecode(buf.value)) if size > 0 else None


class Trial:
    def __init__(self, root, model_port=None, core=CORE):
        self.root, self.core = root, core
        self.sock = root/'c.sock'
        self.ui = root/'app/herdr-app.sock'
        for name in ('run','state','config','app','tmp'):
            (root/name).mkdir(mode=0o700)
        # Each run has a new profile; the upstream welcome covers the demo.
        with (root/'app/shared.json').open('x') as shared:
            json.dump({'frame.welcomed':'skipped'},shared)
        # A fresh profile without onboarding would otherwise announce an
        # update, even though this local fork never upgrades the installed App.
        with (root/'app/update-notes.json').open('x') as notes:
            json.dump({'last_run':'0.1.21'},notes)
        self.env = dict(HOME=str(root), TMPDIR=str(root/'tmp'), SHELL='/bin/sh',
            LANG='en_US.UTF-8', TERM='xterm-256color',
            PATH=f'{BIN}:/usr/bin:/bin:/usr/sbin:/sbin', HC_SOCKET=str(self.sock),
            XDG_RUNTIME_DIR=str(root/'run'), XDG_CONFIG_HOME=str(root/'config'),
            XDG_STATE_HOME=str(root/'state'), HC_SESSION='test-rattle',
            HERDR_APP_HOME=str(root/'app'), HERDR_APP_ID='herdr-rattle-native',
            HERDR_CORE_DIRS=str(BIN), HERDR_APP_NO_SOUND='1', HERDR_APP_NO_UPDATE='1',
            HERDR_TELEMETRY='0', HC_SETTLE_MS='0')
        if model_port:
            url = f'http://127.0.0.1:{int(model_port)}'
            self.env.update(OLLAMA_HOST=url, OLLAMA_BASE_URL=url, OLLAMA_API_BASE=url)
        self.pid = None
        self.window = None
        self.identity = None
        self.log = open(root/'session.log','ab')

    def call(self, exe, *args, timeout=35):
        ret = sp.run([exe,*args],env=self.env,cwd=self.root,stdin=sp.DEVNULL,
                     capture_output=True,text=True,timeout=timeout)
        if ret.returncode:
            raise RuntimeError((exe.name,args[:2],ret.returncode,ret.stderr[-440:],ret.stdout[-280:]))
        data = json.loads(ret.stdout or 'null')
        if isinstance(data,dict) and data.get('error'):
            raise RuntimeError(data['error'])
        return data

    def launch(self, exe, *args):
        return sp.Popen([exe,*args], env=self.env,cwd=self.root,stdin=sp.DEVNULL,
                        stdout=self.log,stderr=self.log,start_new_session=True)

    def verify(self):
        require(self.sock.is_socket(), 'Missing private socket')
        status = self.call(self.core,'server','status')
        require(image(status['pid']) == self.core.resolve(), 'Not the private build')
        if self.identity is None:
            self.identity = status['core']['id']
        require(status['core']['id']==self.identity,'Core identity changed')
        return status

    def start(self):
        require(not self.sock.exists(),'unexpected socket')
        launched=self.call(self.core,'server','start')
        self.pid=launched['pid']
        require(self.verify()['pid']==self.pid,'foreign daemon')

    def hc(self,*args):
        v=self.verify()
        require(self.call(ORIGINAL,'server','status')['pid']==v['pid'],'hc did not reach candidate')
        return self.call(ORIGINAL,"--json",*args)

    def gui(self):
        self.verify()
        window=self.window=self.launch(APP)
        wait_for(lambda: self.ui.is_socket() or window.poll() is not None,'app socket',45)
        require(self.window.poll() is None and image(self.window.pid)==APP.resolve(),'app failed')
        return self.call(APP,'status')

    def close(self):
        if self.window and self.window.poll() is None:
            try:
                if self.ui.is_socket(): self.call(APP,'do','app.quit',timeout=5)
                self.window.wait(timeout=5)
            except Exception:
                self.window.terminate(); self.window.wait(timeout=8)
        if self.sock.is_socket() and self.pid is not None:
            last = self.verify()['pid']
            self.call(self.core,'server','stop')
            wait_for(lambda: image(last)!=self.core.resolve(), 'cleanup')
        self.log.close()


@contextmanager
def trial(port=None,core=CORE):
    require(core.is_file() and APP.is_file(),'Build both programs first')
    with tempfile.TemporaryDirectory(prefix='hr-',dir=TMP) as tmp:
        t=Trial(Path(tmp),port,core)
        try:
            t.start()
            yield t
        except Exception:
            print((t.root/'session.log').read_text(errors='replace')[-820:])
            raise
        finally:
            t.close()


def crash(t):
    # On macOS launchd owns this daemon. Verify its private socket, unique
    # instance, original startup PID and executable before fault injection.
    import signal
    pid=t.pid
    require(t.verify()['pid']==pid and pid>1 and image(pid)==CORE.resolve(),'unexpected server')
    os.kill(pid,signal.SIGKILL)
    wait_for(lambda: image(pid)!=CORE.resolve(),'stopped server')
    t.call(t.core,'server','start')
    require(t.verify()['pid']!=pid,'server did not restart')


def smoke(t):
    program=r'''r(){ printf '\033]7501;%s\033\\' "$1"; }; r state=working:app=trial; r state=blocked:id=a; r state=done:id=a/b; r state=clear:id=a; read x; r state=done:msg=UkVBRFk=; read y; r state=working; read z; r state=blocked; sleep 90'''
    addr=t.hc('run','--bg','--name','probe','--','/bin/sh','-c',program)['address']
    def at(word):
        def get():
            row=t.hc('get',addr)
            return row if (row.get('status') or {}).get('state')==word else None
        return wait_for(get,word)
    first=at('working'); require(first['turn']==0 and not first.get('records'),'child changed root')
    t.hc('send',addr,'done'); done=at('done')
    require(done['turn']==1 and done['status']['msg']=='READY','completion')
    crash(t); replay=at('done')
    for key in ('turn','status_ms','status','pid','address'):
        require(replay[key]==done[key],f'crash changed {key}')
    t.hc('send',addr,'again'); at('working'); t.call(t.core,'server','restart')
    require(at('working')['pid']==done['pid'],'PTY changed')
    t.hc('send',addr,'blocked'); final=at('blocked');require(final['turn']==2,'turn after restart')
    t.hc('kill',addr)
    print('hc: PTY, child clear, done, SIGKILL replay, handover, blocked OK; turns 0,1,1,2')


def workspace(t, port=None):
    # Real commands, not synthesized model responses. The shell supplies
    # OSC status for OMP print mode, which doesn't send OSC 7501 itself.
    state=t.gui()
    require(state.get('errors')==[], 'GUI startup errors')
    argv=['/usr/bin/printf','READY']
    if port:
        omp=Path.home()/'.bun/bin/omp'
        chosen='ollama/qwen3:0.6b'
        available=t.call(omp,'models','ollama','--json')['models']
        require(any(m['selector']==chosen for m in available),'local model unavailable')
        argv=[str(omp),'--no-session','--offline','--no-tools','--no-prewalk',
              '--no-spotlight','--no-judge','--model',chosen,
              '--system-prompt','Reply exactly as requested without other words.',
              '-p','Reply with only the word READY. /no_think']
    worker=r"""r(){ printf '\033]7501;state=%s:app=trial\033\\' "$1"; }
    r working; read start || exit 1
    "$@"; code=$?; printf '\nexit-%s\n' "$code"
    if [ "$code" = 0 ]; then r done; else r error; fi
    read end; exit "$code"
    """
    def command(key,**values):
        return t.call(APP,'do',key,json.dumps(values))
    one=command('space.new',name='Rattle',folder=str(t.root),argv=['/bin/sh','-c',worker,'trial',*argv])
    addr=one['terminal']
    def status():
        spaces=t.call(APP,'ls')['spaces']
        return next((q['status'] for s in spaces for tab in s['tabs'] for q in tab['terminals'] if q['terminal']==addr),None)
    wait_for(lambda:status()=='working','UI working')
    two=command('space.new',name='Viewer',folder=str(t.root),argv=['/bin/sh','-c','sleep 160'])
    command('space.move',id=two['space'],index=1)
    order=t.call(APP,'ls')['spaces']
    require(order[0]['id']==two['space'] and order[0]['active'],'space move')
    t.hc('send',addr,'go')
    def completed():
        row=t.hc('get',addr)
        return row if (row.get('status') or {}).get('state') in ('done','error') else None
    row=wait_for(completed,'worker completion',100)
    text=t.hc('read',addr,'--lines','30')['text']
    require('exit-0' in text and 'READY' in text and row['turn']==1, (row.get('status'),repr(text[-340:])))
    wait_for(lambda:status()=='done','UI done while away')
    command('space.select',id=one['space'])
    wait_for(lambda:status()=='idle','UI seen')
    require(t.call(APP,'status')['errors']==[], 'UI error')
    print('GPUI + hc:', 'OMP local' if port else 'printf', repr(text[-100:]), 'working -> done -> idle; space move OK')


def demo(t):
    # A real local PTY; the shell emits the same status channel as an agent.
    script=r'''state(){ printf '\033]7501;state=%s:app=trial\007' "$1"; }
    printf '\n  \033[1;36mHerdr-Rattle\033[0m   /   Apple Silicon\n\n'
    printf '  這是暫存試用區。結束 App 後，這裡的檔案與終端會清除。\n'
    printf '  這段示範只用本機腳本，不會呼叫 AI。\n\n'
    while :; do
        state working
        printf '  \033[36m●\033[0m  工作中　按 Enter，模擬需要你確認的工作。\n'
        read -r x || exit
        state blocked
        printf '  \033[33m●\033[0m  等你確認　看左側狀態，再按 Enter 繼續。\n'
        read -r x || exit
        state working
        printf '  \033[36m●\033[0m  已繼續　按 Enter 完成這一回合。\n'
        read -r x || exit
        state done
        printf '  \033[32m●\033[0m  已完成　正在看的工作會回到閒置。按 Enter 再試一次。\n\n'
        read -r x || exit
    done'''
    spec=dict(name='Herdr-Rattle',tab='狀態示範',folder=str(t.root),argv=['/bin/sh','-c',script])
    return t.call(APP,'do','space.new',json.dumps(spec))['terminal']


if __name__=='__main__':
    opts=argparse.ArgumentParser()
    opts.add_argument('mode',choices=['smoke','ui','open'])
    opts.add_argument('--ollama-port',type=int)
    args=opts.parse_args()
    with trial(args.ollama_port) as session:
        if args.mode=='smoke': smoke(session)
        elif args.mode=='ui': workspace(session,args.ollama_port)
        else:
            print('暫用視窗：結束 App 會停止這次的終端，並刪除暫用家目錄。請勿在這裡存放工作。',flush=True)
            require(not session.gui()['errors'], 'GUI startup errors')
            demo(session)
            session.window.wait()
