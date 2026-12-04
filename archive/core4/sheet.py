import sys
from PIL import Image
r=sys.argv[1]; a=Image.open(f'rounds/{r}/side.png').convert('RGB'); b=Image.open(f'rounds/{r}/front34.png').convert('RGB')
o=Image.new('RGB',(1280,360)); o.paste(a,(0,0)); o.paste(b,(640,0)); o.save(f'rounds/{r}/pair.png')
