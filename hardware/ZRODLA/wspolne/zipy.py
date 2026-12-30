"""Suma kontrolna każdego pliku, ZIP całości i ZIP-y urządzeń, sprawdzenie po rozpakowaniu."""
import hashlib,os,zipfile,shutil,subprocess,tempfile
P='/home/claude/fin2/EPW_RODZINA'; O='/mnt/user-data/outputs'
os.makedirs(P+'/PODGLAD',exist_ok=True)
from PIL import Image
for f in os.listdir('/home/claude/fin2/rend'):
    im=Image.open('/home/claude/fin2/rend/'+f).convert('RGB'); im.save(P+'/PODGLAD/'+f[:-4]+'.jpg',quality=88)
pl=sorted(os.path.relpath(os.path.join(d,f),P) for d,_,ff in os.walk(P) for f in ff if f!='SUMY_SHA256.txt')
H=lambda p:hashlib.sha256(open(p,'rb').read()).hexdigest()
open(P+'/SUMY_SHA256.txt','w').write(''.join('%s  %s\n'%(H(P+'/'+f),f) for f in pl))
def zipuj(n,lista,kor):
    z=zipfile.ZipFile('%s/%s.zip'%(O,n),'w',zipfile.ZIP_DEFLATED,compresslevel=9)
    for f in lista: z.write(P+'/'+f,kor+'/'+f)
    z.close()
    t=tempfile.mkdtemp(); zipfile.ZipFile('%s/%s.zip'%(O,n)).extractall(t); S=dict((l[66:].rstrip('\n'),l[:64]) for l in open(P+'/SUMY_SHA256.txt'))
    zle=[f for f in lista if f in S and H(t+'/'+kor+'/'+f)!=S[f]]; print(n,len(lista),'plików, niezgodnych',len(zle),'%.1f MB'%(os.path.getsize('%s/%s.zip'%(O,n))/1e6)); return t+'/'+kor
c=pl+['SUMY_SHA256.txt']; t=zipuj('EPW_RODZINA_KOMPLET',c,'EPW_RODZINA')
for n,k,b in (('EPW_CORE','01_CORE',('CORE01','FRONT01')),('EPW_ADA','02_ADA',('ADA01','FRONT02')),('EPW_KARIS-8','03_KARIS',('KARIS01','FRONT03')),('EPW_ADA_SECURE','04_ADA_SECURE',('SEC01','FRONT04')),('EPW_EPM','05_EPM',('EPM01','FRONT05'))):
    zipuj(n,[f for f in pl if f.startswith((k+'/','00_DOKUMENTACJA/')) or any(q in f and f.startswith(('RAPORTY/','PODGLAD/')) for q in b) or f=='README.md'],n)
# projekty z rozpakowanej paczki otwierają się w innym miejscu
for r,_,ff in os.walk(t):
    for f in ff:
        if f.endswith('.kicad_pcb'):
            q=subprocess.run(['kicad-cli','sch','export','netlist','-o','/tmp/q.net',r+'/'+f.replace('_pcb','_sch')],capture_output=True); import pcbnew; b=pcbnew.LoadBoard(r+'/'+f); print(f,'schemat',q.returncode,'elementów',len(b.GetFootprints()))
