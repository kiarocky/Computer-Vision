from pathlib import Path
from PIL import Image, ImageDraw

root = Path(__file__).resolve().parents[1]
files = sorted((root / 'images').glob('*.jpg'))
cols, tile_w, tile_h, label_h = 8, 160, 160, 22
rows = (len(files) + cols - 1) // cols
canvas = Image.new('RGB', (cols * tile_w, rows * (tile_h + label_h)), 'white')
draw = ImageDraw.Draw(canvas)
for i, path in enumerate(files):
    image = Image.open(path).convert('RGB')
    image.thumbnail((tile_w - 8, tile_h - 8), Image.Resampling.LANCZOS)
    x = (i % cols) * tile_w + (tile_w - image.width) // 2
    y = (i // cols) * (tile_h + label_h)
    canvas.paste(image, (x, y))
    draw.text(((i % cols) * tile_w + 6, y + tile_h), path.name, fill='black')
out = root / 'results' / 'shoe_views_contact.png'
out.parent.mkdir(parents=True, exist_ok=True)
canvas.save(out, optimize=True)
print(out)
