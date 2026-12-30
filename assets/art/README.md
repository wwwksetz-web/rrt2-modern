# Enhanced map artwork

Place transparent WebP pictures here before building. Use the bank stem alone, for example
`treoak_.webp` or `housa.webp`. A picture of about 3.5 times the native size works well. Each side
must be at most 1024 pixels. Light from upper right, with no cast shadow.

Add `.v1`, `.v2`, etc. for variants. Add `.r0` through `.r3` for camera views.
For example, `housa.v1.r2.webp` overrides `housa.v1.webp` at rotation 2.
Without a matching image the game keeps its regular artwork.

By default the image fits the original sprite box. To set the anchor, put
three space-separated numbers in a matching text file. For example, a
`treoak_.txt` containing `128 240 72` places source pixel (128, 240) at
the tree base and draws the whole image 72 native pixels tall. Coordinates
start at the upper left. Keep the same footprint and base across variants.

Vehicles use screen-space direction suffixes `.d0` through `.d7` (clockwise
from up, matching `dir8` in `build_live`), or a packed `<stem>.strip.png` with
a `<stem>.strip.txt` listing `d<0..7> x y w h anchor_x anchor_y native_h` per
line. Subfolders such as `trains/` are also picked up. Missing directions fall
back to the original sprite.
