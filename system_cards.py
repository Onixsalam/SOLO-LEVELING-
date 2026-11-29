"""Solo Leveling inspired holographic UI cards for Telegram."""
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1000, 620

def _font(size, bold=False):
    candidates = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                  "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"]
    for p in candidates:
        try: return ImageFont.truetype(p, size)
        except OSError: pass
    return ImageFont.load_default()

def render_system_card(title, subtitle="SYSTEM NOTIFICATION", lines=None, accent=(65, 205, 255)):
    lines = lines or []
    im = Image.new("RGB", (W, H), (5, 12, 27))
    # subtle technical background
    bg = Image.new("RGBA", (W,H), (0,0,0,0)); bd = ImageDraw.Draw(bg)
    for x in range(0,W,40): bd.line((x,0,x,H), fill=(20,90,130,24), width=1)
    for y in range(0,H,40): bd.line((0,y,W,y), fill=(20,90,130,24), width=1)
    im = Image.alpha_composite(im.convert("RGBA"), bg)
    glow = Image.new("RGBA", (W,H), (0,0,0,0)); gd=ImageDraw.Draw(glow)
    gd.rounded_rectangle((54,48,946,572), radius=28, outline=(*accent,190), width=8)
    glow=glow.filter(ImageFilter.GaussianBlur(18)); im=Image.alpha_composite(im,glow)
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((54,48,946,572), radius=28, fill=(7,22,43,238), outline=(*accent,255), width=4)
    d.rounded_rectangle((90,82,910,160), radius=12, fill=(10,39,65,245), outline=(*accent,210), width=2)
    d.text((120,100), "✦  SYSTEM  /  SHADOW LEGACY", font=_font(28,True), fill=(190,239,255,255))
    d.text((100,190), title, font=_font(38,True), fill=(235,249,255,255))
    d.text((100,246), subtitle, font=_font(22,True), fill=(*accent,255))
    y=300
    for line in lines[:7]:
        d.rounded_rectangle((100,y+2,116,y+18), radius=5, fill=(*accent,255))
        d.text((140,y-5), str(line)[:72], font=_font(25), fill=(218,235,247,255))
        y += 42
    d.line((100,530,900,530), fill=(*accent,130), width=2)
    d.text((100,542), "HUNTER SYSTEM  •  CONNECTION ESTABLISHED", font=_font(17,True), fill=(120,190,220,255))
    out=BytesIO(); im.convert("RGB").save(out, format="PNG"); out.seek(0); out.name="system_card.png"
    return out
