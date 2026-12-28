"""Reject unreviewed file types, images, and common secrets in the complete main history."""
from pathlib import Path
import hashlib
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
approved = {(name,digest) for digest, name in (line.split('  ', 1) for line in
            (ROOT/'tools/images.sha256').read_text(encoding='ascii').splitlines())}
allow = re.compile(r'(?:\.gitignore|\.gitattributes|(?:README|AGENTS|CHANGELOG|CONTRIBUTING)\.md|'
                   r'classic/(?:bridge/)?(?:DTK-(?:LICENSE|NOTICE)|[\w.-]+\.(?:py|cjs|js|json|css|html|ico|png|md))|'
                   r'tests/[\w.-]+\.(?:py|cjs)|docs/screenshots/[\w-]+\.png|'
                   r'tools/[\w.-]+\.(?:nsi|ps1|py|sha256|md))')
secret = re.compile(r'(?i)-----BEGIN (?:OPENSSH |RSA |EC )?PRIVATE KEY|'
                    r'(?:gh[pousr]_|github_pat_|sk-)[\w-]{18,}|AKIA[A-Z0-9]{16}|'
                    r'Bearer\s+[\w=.+/-]{18,}|'
                    r'(?:password|cookie|secret|access_token|api[-_]?key)[\s"\x27]*[:=]\s*["\x27][^"\x27\r\n]{12,}["\x27]|'
                    r'\b\d{17,21}\b|[a-z]:[\\/]+Users[\\/]+[^\\/]+[\\/]|'
                    r'[\w.-]+@[\w.-]+\.(?:com|net|org|jp|cn)\b')
def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)

def main():
    seen = set()
    commits = git('rev-list','main').decode().splitlines()
    for commit in commits:
        message = git('show','-s','--format=%B',commit).decode('utf8')
        if secret.search(message):
            raise ValueError(f'Review commit message {commit[:8]}')
        for row in git('ls-tree','-rz',commit).decode('utf8').split('\0'):
            if not row:
                continue
            meta, name = row.split('\t',1)
            mode, kind, obj = meta.split()
            if mode not in ('100644','100755') or kind != 'blob' or not allow.fullmatch(name):
                raise ValueError(f'Unapproved path {name}')
            if (obj,name) in seen:
                continue
            seen.add((obj,name))
            data = git('cat-file','blob',obj)
            if name.endswith(('.ico','.png')):
                if (name,hashlib.sha256(data).hexdigest()) not in approved:
                    raise ValueError(f'Image needs manual review {name}')
                continue
            text=data.decode('utf-8-sig')
            if '\0' in text or len(data)>1_000_000:
                raise ValueError(f'Review file type {name}')
            if name=='classic/bridge/worker.js' and "'X-Bridge':'PAIR_ON_INSTALL'" not in text:
                raise ValueError('Unpaired bridge required')
            for line, value in enumerate(text.splitlines(),1):
                if name=='tests/model_dom.cjs':
                    # Literal negative fixture for rejecting URLs with a userinfo field.
                    value=value.replace('https://user:private'+'@ads.tiktok.com/', '')
                if secret.search(value):
                    raise ValueError(f'Review potential private data {commit[:8]} {name} line {line}')
    print(f'Public check passed: {len(commits)} commits, {len(seen)} file versions')
if __name__=='__main__':
    main()
