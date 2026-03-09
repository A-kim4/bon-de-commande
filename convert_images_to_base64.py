import base64
import os

images_dir = 'images'
images = ['avenir.png', 'higg.png', 'nlm.png', 'sedex.png']

for img in images:
    path = os.path.join(images_dir, img)
    with open(path, 'rb') as f:
        data = base64.b64encode(f.read()).decode('utf-8')
        print(f'{img}:')
        print(f'data:image/png;base64,{data}')
        print()

