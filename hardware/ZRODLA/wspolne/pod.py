import sys,subprocess,re,pcbnew,cairosvg
n,x0,y0,x1,y1,lay,out=sys.argv[1:8]; mi=len(sys.argv)>8
subprocess.run(["kicad-cli","pcb","export","svg","--layers",lay,"--page-size-mode","2","--exclude-drawing-sheet","-o","/tmp/p.svg","/home/claude/fin2/k/%s/%s.kicad_pcb"%(n,n)],check=True,capture_output=True)
b=pcbnew.LoadBoard("/home/claude/fin2/k/%s/%s.kicad_pcb"%(n,n)); bb=b.GetBoardEdgesBoundingBox()
t=open("/tmp/p.svg").read(); vb=[float(v) for v in re.search(r'viewBox="([^"]+)"',t)[1].split()]
ox,oy=vb[0]-bb.GetLeft()/1e6,vb[1]-bb.GetTop()/1e6
x0,y0,x1,y1=map(float,(x0,y0,x1,y1)); t=re.sub(r'viewBox="[^"]+"','viewBox="%g %g %g %g"'%(x0+ox,y0+oy,x1-x0,y1-y0),t,1); t=re.sub(r'(<svg[^>]*?)width="[^"]+" height="[^"]+"',r'\1width="%dpx" height="%dpx"'%(1100,1100*(y1-y0)/(x1-x0)),t,1,re.S)
cairosvg.svg2png(bytestring=t.encode(),write_to=out,background_color="white")
