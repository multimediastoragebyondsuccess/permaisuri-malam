import sys;from PIL import Image
o=sys.argv[1];K=sys.argv[3:];im=Image.new('RGB',(1920,400*len(K)))
for j,k in enumerate(K):
  for i,n in enumerate('fbs'): im.paste(Image.open(f'{o}/{k}_{n}.png').convert('RGB'),(640*i,400*j))
im.resize((1440,300*len(K))).save(sys.argv[2],quality=90)
