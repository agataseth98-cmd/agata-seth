# Tira do morno as entradas byte-identicas as dos blocos frios 12-07 (ja congeladas). Uso: tirar_congeladas.py [--aplicar]
import glob,re,sys
from pathlib import Path
sys.path.insert(0,'scripts'); from migrar_periodo import PADRAO_ENTRADA as P
def blocos(t):
    i=[m.start() for m in P.finditer(t)]
    return t[:i[0]], [t[a:b] for a,b in zip(i,i[1:]+[len(t)])]
norm=lambda b:b.strip().rstrip('-').strip()
frias={norm(b) for f in [f'memoria/frio/MEMORIAS-FRIO-2026-12-07{s}.md' for s in ('','-3','-4','-5')] for b in blocos(Path(f).read_text(encoding='utf-8'))[1]}
m=Path('MEMORIAS-MORNO.md'); cab,bs=blocos(m.read_text(encoding='utf-8'))
fica=[b for b in bs if norm(b) not in frias]
novo=cab+''.join(fica)
assert len(bs)-len(fica)==len(frias)==120, (len(bs),len(fica),len(frias))
print('morno',len(bs),'->',len(fica),'bytes',len(novo.encode()))
if '--aplicar' in sys.argv: m.write_text(novo,encoding='utf-8')
