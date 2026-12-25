# 시작 순서 점검 — 앱이 켜질 때 `let store = loadStore();` 줄에서 저장된 기록을 읽는다.
# 그때 불리는 코드가 그 줄보다 '뒤에서' 만들어지는 const/let/class를 건드리면 앱이 아예 켜지지 않는다(2026-12 실제 사고).
# 이름으로 따라가는 어림 점검이라 실제로는 시작 때 불리지 않는 것도 잡힐 수 있다 — 확인한 것은 ALLOW에 이유와 함께 적는다.
# 사용: python3 tools/tests/load_order_check.py   (문제가 있으면 1로 끝남)
import re,sys
ALLOW={'audioCtx': 'sfx()는 시작 때 불리지 않고, 접근도 try 안에 있다'}
src=open(sys.argv[1] if len(sys.argv)>1 else 'language-teacher/index.html',encoding='utf-8').read().split('\n')
start=next(i for i,l in enumerate(src) if l.startswith('let store = loadStore();'))
decl=re.compile(r'^(?:async\s+)?(function\*?|const|let|var|class)\s+([A-Za-z_$][\w$]*)')
units=[]  # (line, kind, name)
for i,l in enumerate(src):
    m=decl.match(l)
    if m: units.append((i,m.group(1).replace('*',''),m.group(2)))
    # 같은 줄에 여러 개 선언(const A = 1, B = 2)은 드물어 넘어간다
byname={}
for k,(i,kind,name) in enumerate(units):
    end=units[k+1][0] if k+1<len(units) else len(src)
    byname.setdefault(name,[]).append((i,kind,'\n'.join(src[i:end])))
ident=re.compile(r'[A-Za-z_$][\w$]*')
def strip(code):  # 문자열·주석을 대충 지운다
    code=re.sub(r'//[^\n]*','',code); code=re.sub(r"'(?:\\.|[^'\\\n])*'","''",code); code=re.sub(r'"(?:\\.|[^"\\\n])*"','""',code); return code
seen=set(); queue=['loadStore']; flagged={}
while queue:
    n=queue.pop()
    if n in seen or n not in byname: continue
    seen.add(n)
    for (i,kind,body) in byname[n]:
        for t in set(ident.findall(strip(body))):
            if t==n or t not in byname: continue
            for (j,k2,_) in byname[t]:
                if k2 in('const','let','class') and j>start: flagged.setdefault(t,set()).add(n)
            queue.append(t)
bad=[t for t in flagged if t not in ALLOW]
print('시작 줄', start+1, '· 따라간 선언', len(seen), '개')
for t,users in sorted(flagged.items(), key=lambda x: byname[x[0]][0][0]):
    print(('  ✗ ' if t not in ALLOW else '  (확인함) ')+f'{t} ({byname[t][0][0]+1}행) ← {", ".join(sorted(users))[:160]}'+(' — '+ALLOW[t] if t in ALLOW else ''))
print('RESULT: '+(str(len(bad))+'건 — 시작할 때 읽는 코드가 아직 만들어지지 않은 값을 씁니다' if bad else 'ALL PASS'))
sys.exit(1 if bad else 0)
