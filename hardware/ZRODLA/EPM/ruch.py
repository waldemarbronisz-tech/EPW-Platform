import sys,pcbnew
b=pcbnew.LoadBoard(sys.argv[1])
for r,a in (("F201",float(sys.argv[3])),("D202",float(sys.argv[4]))):
    f=b.FindFootprintByReference(r); f.SetOrientationDegrees(a); f.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(105.25),pcbnew.FromMM(15.95 if r=="F201" else 19.55)))
    print(r,[(p.GetNumber(),p.GetNetname().split('/')[-1],round(p.GetPosition().x/1e6,1)) for p in f.Pads()])
b.Save(sys.argv[2])
