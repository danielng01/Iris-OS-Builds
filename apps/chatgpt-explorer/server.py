"""Offline ChatGPT archive server. Python 3.9+, no dependencies."""
import argparse, hashlib, json, mimetypes, os, re, sys, webbrowser, zlib, heapq
from functools import lru_cache
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs, quote
from threading import Timer

APP = Path(__file__).resolve().parent
WEB = APP
SOURCE = re.compile(r'^conversations(?:-\d+)?\.json$', re.I)
SPECIAL = re.compile(r'["\\{}\[\]]')
MAX_PREVIEW = 256 * 1024

def conversations(path):
    """Frame one object at a time: never load a whole export part."""
    started = ended = inside = escaped = False
    depth = 0
    state = 'first'
    parts = []
    with path.open('r', encoding='utf-8-sig') as f:
        while True:
            chunk = f.read(256 * 1024)
            if not chunk: break
            pos = 0
            while pos < len(chunk):
                if depth:
                    start = pos
                    for match in SPECIAL.finditer(chunk, pos):
                        i = match.start()
                        ch = match.group()
                        if inside:
                            if escaped and i == pos:
                                escaped = False
                            else:
                                escaped = False
                                if ch == '\\': escaped = True
                                elif ch == '"': inside = False
                        elif ch == '"': inside = True
                        elif ch in '{[': depth += 1
                        elif ch in '}]': depth -= 1
                        pos = i + 1
                        if depth == 0:
                            parts.append(chunk[start:pos])
                            obj = json.loads(''.join(parts))
                            parts.clear()
                            if not isinstance(obj, dict): raise ValueError('Expected conversation object')
                            yield obj
                            state = 'after'
                            break
                    else:
                        # If the final backslash was followed by ordinary characters, it is no longer pending.
                        if pos < len(chunk): escaped = False
                        parts.append(chunk[start:])
                        pos = len(chunk)
                    continue
                ch = chunk[pos]; pos += 1
                if ch.isspace(): continue
                if ended: raise ValueError('Unexpected data after JSON array')
                if not started:
                    if ch != '[': raise ValueError('Expected top-level JSON array')
                    started = True
                elif state == 'after':
                    if ch == ',': state = 'next'
                    elif ch == ']': ended = True
                    else: raise ValueError('Expected comma or closing bracket')
                elif ch == ']' and state == 'first': ended = True
                elif ch == '{':
                    depth = 1; inside = escaped = False; parts = ['{']
                else: raise ValueError('Expected conversation object')
    if not started or not ended or depth: raise ValueError('Incomplete JSON array')

def version(p):
    s = p.stat()
    return f'{s.st_size}:{s.st_mtime_ns}'

def sniff_dat(p):
    with p.open('rb') as f: b=f.read(4096)
    t=b.lstrip().lower()
    if t.startswith((b'<!doctype html',b'<html')): return 'text/plain'
    if b.startswith(b'%PDF-'): return 'application/pdf'
    if b.startswith(b'\x89PNG\r\n\x1a\n'): return 'image/png'
    if b.startswith(b'\xff\xd8\xff'): return 'image/jpeg'
    if b.startswith((b'GIF87a',b'GIF89a')): return 'image/gif'
    if b.startswith(b'RIFF') and b[8:12]==b'WEBP': return 'image/webp'
    if b.startswith(b'RIFF') and b[8:12]==b'WAVE': return 'audio/wav'
    if b.startswith(b'ID3'): return 'audio/mpeg'
    if b[4:8]==b'ftyp': return 'video/mp4'
    if b.startswith(b'PK\x03\x04'): return 'application/zip'
    if b and not any(x<9 or 13<x<32 for x in b):
        try: b.decode('utf-8',errors='strict'); return 'text/plain'
        except UnicodeDecodeError: pass
    return 'application/octet-stream'

def metadata(p, root, directory=False):
    s = p.stat()
    return dict(path=p.relative_to(root).as_posix(), name=p.name, directory=directory,
                size=0 if directory else s.st_size, modified=s.st_mtime, version=version(p),
                mime='directory' if directory else sniff_dat(p) if p.suffix.lower()=='.dat' else mimetypes.guess_type(p.name)[0] or 'application/octet-stream')

MAX_COMPARE = 1024 * 1024
SKETCH_SIZE = 1024
TEXT_EXT = {'.html','.htm','.txt','.md','.js','.ts','.css','.py','.php','.json','.xml','.yaml','.yml','.sql','.csv','.java','.cpp','.c','.h','.cs','.sh','.bat','.vue','.jsx','.tsx','.svg','.ini','.toml','.log','.rb','.go','.rs'}
TOKEN = re.compile(r"[A-Za-z_\u0080-\uffff][\w]*|[0-9]+|[^\s]", re.UNICODE)

@lru_cache(maxsize=2048)
def content_sketch(path, file_version):
    """Bounded, whitespace-insensitive token-shingle sketch. Never executes archive data."""
    with open(path,'rb') as f: raw=f.read(MAX_COMPARE+1)
    truncated=len(raw)>MAX_COMPARE
    raw=raw[:MAX_COMPARE]
    if b'\x00' in raw[:4096] or any(x<9 or 13<x<32 for x in raw[:4096]): return None
    try: content=raw.decode('utf-8-sig',errors='strict' if not truncated else 'ignore')
    except UnicodeDecodeError: return None
    tokens=TOKEN.findall(content)
    if not tokens:return None
    shingles=set()
    if len(tokens)<5: shingles.add(zlib.crc32('\x1f'.join(tokens).encode()))
    else:
        for i in range(len(tokens)-4):
            shingles.add(zlib.crc32('\x1f'.join(tokens[i:i+5]).encode()))
    return frozenset(heapq.nsmallest(SKETCH_SIZE,shingles)),truncated

def similarity(a,b):
    if not a or not b:return None
    # Compare bottom-k sample of the union, not the two independent sample lengths.
    union=heapq.nsmallest(SKETCH_SIZE,a[0]|b[0])
    return round(100*sum(x in a[0] and x in b[0] for x in union)/len(union),1) if union else None

def make_handler(root, port):
    archive = hashlib.sha256(os.fsencode(str(root))).hexdigest()[:24]
    def safe(rel):
        if not rel or '\\' in rel or '\x00' in rel: raise ValueError('Invalid file path')
        p = root.joinpath(rel)
        if p.is_absolute() and not p.resolve().is_relative_to(root): raise ValueError('Outside archive')
        if any(x in ('.','..') or x.startswith('.') for x in Path(rel).parts): raise ValueError('Invalid path')
        p = p.resolve()
        excluded = {APP / name for name in ('server.py', 'index.html', 'start.bat', 'start.sh', 'README.md', 'index.php', '.gitignore')}
        if p in excluded or p == APP:
            raise ValueError('Application file excluded')
        if not p.is_file(): raise FileNotFoundError(rel)
        return p
    def inventory():
        files = []
        for base, dirs, names in os.walk(root, followlinks=False):
            b = Path(base)
            dirs[:] = sorted(d for d in dirs if not d.startswith('.') and not (b/d).is_symlink() and d != '__pycache__')
            for d in dirs:
                try: files.append(metadata(b/d,root,True))
                except OSError: pass
            for n in sorted(names):
                if n.startswith('.') or (b/n).is_symlink(): continue
                try:
                    p = safe((b/n).relative_to(root).as_posix())
                    files.append(metadata(p,root))
                except (OSError,ValueError): pass
        return files
    def mapped_names():
        try:
            value=json.loads(safe('conversation_asset_file_names.json').read_text(encoding='utf-8-sig'))
            return value if isinstance(value,dict) else {}
        except (OSError,ValueError): return {}
    def matching(name, wanted_size, ref_paths):
        names=mapped_names()
        expected_ext=Path(name).suffix.lower()
        refs=[]
        for rel in dict.fromkeys(ref_paths[:4]):
            try:
                p=safe(rel); sig=content_sketch(str(p),version(p))
                if sig: refs.append((rel,sig))
            except (OSError,ValueError): continue
        ranked=[]; scanned=0
        for f in inventory():
            if f['directory'] or f['path'] in ref_paths: continue
            path=f['path']; physical=f['name']; ext=Path(physical).suffix.lower()
            mapped=names.get(path,names.get(physical,physical))
            if not isinstance(mapped,str):mapped=physical
            named=mapped.casefold()==name.casefold()
            exact=bool(wanted_size and f['size']==wanted_size)
            if ext!='.dat' and not named and (ext!=expected_ext or SOURCE.match(physical)):continue
            compatible=Path(mapped).suffix.lower()==expected_ext or (expected_ext in TEXT_EXT and f['mime'].startswith('text/')) or (expected_ext and mimetypes.guess_type(name)[0]==f['mime'])
            if not (named or exact or compatible):continue
            scanned+=1; score=None; reference=None; partial=False
            if refs and (compatible or named) and (expected_ext in TEXT_EXT or f['mime'].startswith('text/')):
                try:
                    p=safe(path); sig=content_sketch(str(p),f['version'])
                    for ref,source in refs:
                        sim=similarity(source,sig)
                        if sim is not None and (score is None or sim>score):
                            score=sim; reference=ref; partial=source[1] or sig[1]
                except (OSError,ValueError):pass
            if score is not None or named or exact or compatible:
                rank=(1000 if exact else 0)+(score or 0)*5+(35 if named else 0)+(10 if compatible else 0)
                ranked.append((rank,path,dict(path=path,version=f['version'],similarity=score,reference=reference,partial=partial,exactSize=exact,nameMatch=named)))
        ranked.sort(key=lambda x:(-x[0],x[1]))
        return dict(matches=[x[2] for x in ranked[:30]],scanned=scanned,references=len(refs))
    class Handler(BaseHTTPRequestHandler):
        def respond_headers(self, status, mime, length=None, **extra):
            self.send_response(status)
            self.send_header('Content-Type', mime)
            if length is not None: self.send_header('Content-Length', str(length))
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Cross-Origin-Resource-Policy','same-origin')
            self.send_header('X-Frame-Options','DENY')
            self.send_header('Cache-Control','no-store')
            for k,v in extra.items(): self.send_header(k.replace('_','-'), str(v))
            self.end_headers()
        def out(self,obj,status=200):
            data=json.dumps(obj,ensure_ascii=True,separators=(',',':'),allow_nan=False).encode()
            self.respond_headers(status,'application/json; charset=utf-8',len(data))
            self.wfile.write(data)
        def do_GET(self):
            if self.headers_host_invalid():
                self.out({'error':'Only localhost requests are accepted'},403); return
            u=urlsplit(self.path); q=parse_qs(u.query)
            arg=lambda k,d='': q.get(k,[d])[0]
            sent=False
            try:
                if u.path in ('/','/index.html'):
                    p=WEB/('index.html' if u.path=='/' else u.path[1:])
                    data=p.read_bytes(); self.respond_headers(200,mimetypes.guess_type(p.name)[0] or 'text/plain',len(data)); self.wfile.write(data)
                elif u.path=='/api/manifest':
                    files=inventory()
                    fingerprint=hashlib.sha256(json.dumps([(f['path'],f['version']) for f in files],sort_keys=True).encode()).hexdigest()
                    self.out({'archive':archive,'root':str(root),'inventoryVersion':fingerprint,'files':files,'sources':[x for x in files if not x['directory'] and SOURCE.match(x['name'])]})
                elif u.path=='/api/matches':
                    self.out(matching(arg('name')[:512],max(0,int(arg('size','0'))),q.get('ref',[])[:4]))
                elif u.path=='/api/stream':
                    p=safe(arg('path'))
                    if not SOURCE.match(p.name): raise ValueError('Not a conversation source')
                    v=version(p)
                    if arg('version') != v: raise ValueError('Source changed; refresh files')
                    self.respond_headers(200,'application/x-ndjson; charset=utf-8'); sent=True
                    count=0
                    try:
                        for c in conversations(p):
                            self.wfile.write((json.dumps({'chat':c},ensure_ascii=True,separators=(',',':'),allow_nan=False)+'\n').encode()); count+=1
                        if version(p)!=v: raise ValueError('Source changed while indexing')
                        self.wfile.write((json.dumps({'done':True,'count':count})+'\n').encode())
                    except (BrokenPipeError,ConnectionResetError): return
                    except Exception as e:
                        self.wfile.write((json.dumps({'error':str(e)})+'\n').encode())
                elif u.path in ('/api/file','/api/preview'):
                    p=safe(arg('path')); sz=p.stat().st_size
                    if arg('version') and arg('version')!=version(p): raise ValueError('File changed; refresh files')
                    if u.path=='/api/preview':
                        offset=max(0,min(int(arg('offset','0')),max(0,sz-1)))
                        with p.open('rb') as f: f.seek(offset); data=f.read(MAX_PREVIEW)
                        self.respond_headers(200,'application/octet-stream',len(data)); self.wfile.write(data); return
                    # Raw archive bytes are always attachments; never render HTML/scripts on the archive origin.
                    self.respond_headers(200,'application/octet-stream',sz,Content_Disposition="attachment; filename*=UTF-8''"+quote(Path(arg('name',p.name).replace('\\','/')).name or p.name)); sent=True
                    with p.open('rb') as f:
                        while True:
                            chunk=f.read(256*1024)
                            if not chunk: break
                            self.wfile.write(chunk)
                else: self.out({'error':'Not found'},404)
            except (BrokenPipeError,ConnectionResetError): pass
            except FileNotFoundError as e:
                if not sent: self.out({'error':str(e)},404)
            except (ValueError,OSError) as e:
                if not sent: self.out({'error':str(e)},400)
        def headers_host_invalid(self):
            host=self.headers.get('Host','').lower()
            # Prevent DNS rebinding and cross-origin reads of private archive.
            return host not in {f'127.0.0.1:{port}',f'localhost:{port}','127.0.0.1','localhost'} or self.headers.get('Sec-Fetch-Site')=='cross-site'
    return Handler

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',nargs='?',default='.')
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--no-browser',action='store_true')
    a=parser.parse_args(); root=Path(a.folder).expanduser().resolve()
    if not root.is_dir(): parser.error('Export folder does not exist')
    with ThreadingHTTPServer(('127.0.0.1',a.port),make_handler(root,a.port)) as server:
        url=f'http://127.0.0.1:{a.port}/'
        print(f'Archive: {root}\nOpen: {url}\nStop with Ctrl+C',flush=True)
        if not a.no_browser: Timer(.4,lambda:webbrowser.open(url)).start()
        try: server.serve_forever()
        except KeyboardInterrupt: pass
if __name__=='__main__': main()
