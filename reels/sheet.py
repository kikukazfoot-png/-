import sys
from PIL import Image
out=sys.argv[1]; fs=sys.argv[2:]
ims=[Image.open(f).resize((360,640)) for f in fs]
W=Image.new('RGB',(360*len(ims),640),'white')
for i,im in enumerate(ims): W.paste(im,(i*360,0))
W.save(out)
