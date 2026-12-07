"""Read-only GitHub monitor. Never publishes reports or changes the active pack."""
import argparse, gzip, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent

def load_pack(path):
    with gzip.open(path, 'rt', encoding='utf-8') as f: p = json.load(f)
    if p.get('pack_version') != 20 or p.get('partial') is not False or p.get('time_control') != '600+0' or not all(isinstance(p.get(c), dict) for c in ('white','black')):
        raise ValueError('Invalid active pack')
    return p

def run_private(script, *args):
    # Neither child stdout nor stderr is printed: both may contain account/game data.
    result = subprocess.run([sys.executable, str(script), *map(str,args)], capture_output=True, text=True, encoding='utf-8', timeout=900)
    if result.returncode: raise RuntimeError('Private analysis step failed')
    return result.stdout

def classify(gate):
    if gate.get('provisional_blitz_mapping') is None: return 'insufficient_rating_data'
    if type(gate.get('change')) is not bool: raise ValueError('Invalid gate result')
    return 'pending' if gate['change'] else 'unchanged'

def monitor(pack_path, username, runner=run_private):
    if not re.fullmatch(r'[a-zA-Z0-9_-]+',username): raise ValueError('Missing or invalid account secret')
    pack=load_pack(pack_path)
    with tempfile.TemporaryDirectory(prefix='chess-private-') as directory:
        work=Path(directory)
        for name in ('personal-game-study-v022.py','rating-gate-v030.py'):
            shutil.copyfile(HERE/name,work/name)
        p=work/'utility-v020-pack.json'; p.write_text(json.dumps(pack),encoding='utf-8')
        runner(work/'personal-game-study-v022.py','--username',username,'--pack',p)
        r=work/'personal-game-report-v022.json'
        report=json.loads(r.read_text(encoding='utf-8'))
        if report.get('complete') is not True or report.get('username') != username.lower() or report.get('time_control')!='600+0': raise ValueError('Invalid game report')
        gate=json.loads(runner(work/'rating-gate-v030.py','--report',r,'--pack',p))
        status=classify(gate)
        if gate.get('rapid_shadow_band') is not None and gate['rapid_shadow_band'] != gate['target_band']:
            print('Rapid shadow disagrees with existing gate; no automatic change from shadow.')
        return status

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--pack',type=Path,default=HERE.parent/'repertoires'/'0.json.gz'); parser.add_argument('--check-pack',action='store_true'); args=parser.parse_args()
    try:
        if args.check_pack: load_pack(args.pack); print('Active pack format OK'); return 0
        status=monitor(args.pack,os.environ.get('CHESS_USERNAME',''))
    except Exception:
        print('Monitor failed: check secret, active pack, dependencies and API connectivity. Private details suppressed.')
        return 1
    print('Daily monitor status: '+status)
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a',encoding='utf-8') as f: f.write('## Daily opening monitor\n\nStatus: `'+status+'`\n\nNo game report was retained or published.\n')
    if status!='unchanged' and os.environ.get('GITHUB_ACTIONS')=='true': print('::warning::Opening monitor requires attention; active pack unchanged.')
    return 0
if __name__=='__main__': sys.exit(main())
