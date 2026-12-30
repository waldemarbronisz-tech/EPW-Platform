import subprocess,re,cairosvg,sys
W='/home/claude/work/revln/'
def L(p,l,c,op):
    subprocess.run(['kicad-cli','pcb','export','svg','--layers',l,'--black-and-white','--page-size-mode','2','--exclude-drawing-sheet','-o','/tmp/l.svg',W+f'{p}/{p}.kicad_pcb'],check=True,stdout=subprocess.DEVNULL)
    t=open('/tmp/l.svg').read();vb=re.search(r'viewBox="([^"]+)"',t)[1];b=t[t.index('>',t.index('<svg'))+1:t.rindex('</svg>')]
    return vb,'<g opacity="%s">%s</g>'%(op,b.replace('#000000',c))
def R(p,ls,out,w=1900,bg='#0d3b24',mir=False):
    o=''
    for l,c,op in ls: vb,g=L(p,l,c,op);o+=g
    x,y,a,h=map(float,vb.split())
    if mir:o='<g transform="translate(%g,0) scale(-1,1)">%s</g>'%(a,o)
    cairosvg.svg2png(('<svg xmlns="http://www.w3.org/2000/svg" viewBox="%s"><rect width="%g" height="%g" fill="%s"/>%s</svg>'%(vb,a,h,bg,o)).encode(),write_to=out,output_width=w)
for p in('KARIS01','FRONT03'):
    R(p,[('F.Cu,Edge.Cuts','#d9822b',.75),('F.Mask','#f3e3b0',.55),('F.Silkscreen','#ffffff',1)],W+f'r/L-{p}-gora.png')
    R(p,[('B.Cu,Edge.Cuts','#3b86d1',.8),('B.Mask','#f3e3b0',.55),('B.Silkscreen','#ffffff',1)],W+f'r/L-{p}-dol.png',mir=True)
