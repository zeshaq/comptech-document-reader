"""Small, invented inputs shared by the offline format trial and tests."""
from io import BytesIO
import zlib


def pdf(*pages, title=b"Invented document"):
    """Small PDF with a classic xref table and independently compressed contents."""
    kids = b" ".join(b"%d 0 R" % (5 + 2 * i) for i in range(len(pages)))
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>",
               b"<< /Type /Pages /Count %d /Kids [" % len(pages) + kids + b"] >>",
               b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
               b"<< /Title (" + title + b") >>"]
    for index, (attrs, text) in enumerate(pages):
        objects.append(b"<< /Type /Page /Parent 2 0 R /Resources << /Font << /F1 3 0 R >> >> "
                       b"/Contents %d 0 R " % (6 + 2 * index) + attrs + b" >>")
        buf = zlib.compress(text)
        objects.append(b"<< /Filter /FlateDecode /Length %d >>\nstream\n" % len(buf)
                       + buf + b"\nendstream")
    doc = bytearray(b"%PDF-1.5\n%\xee\xee\xee\xee\n")
    xref = bytearray(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1))
    for index, obj in enumerate(objects, 1):
        xref.extend(b"%010d 00000 n \n" % len(doc))
        doc.extend(b"%d 0 obj\n" % index + obj + b"\nendobj\n")
    trailer = b"trailer\n<< /Size %d /Root 1 0 R /Info 4 0 R >>\n" % (len(objects) + 1)
    return bytes(doc + xref + trailer + b"startxref\n%d\n%%%%EOF\n" % len(doc))


def scan(width, height, pixels):
    """Inline greyscale image at two pixels per point. A hidden text layer is a decoy."""
    assert width % 2 == height % 2 == 0 and len(pixels) == width * height
    return (b"/MediaBox [0 0 %d %d]" % (width // 2, height // 2),
            b"q %d 0 0 %d 0 0 cm BI /W %d /H %d /BPC 8 /CS /G /F /AHx ID\n"
            % (width // 2, height // 2, width, height)
            + pixels.hex().encode("ascii") + b">\nEI Q\n"
            + b"BT /F1 13 Tf 3 Tr 6 4 Td (Never transcribe the hidden layer) Tj ET")


def save(image, kind, **options):
    stream = BytesIO()
    image.save(stream, kind, **options)
    return stream.getvalue()


def programme():
    """The first PDF page uses selectable text, the second uses a scan."""
    return (b"/MediaBox [0 0 420 240]", b"""
0.14 g
BT /F1 11 Tf 28 208 Td (SOUTH FIELD   /   SKY CLUB) Tj ET
BT /F1 35 Tf 27 150 Td (Evening programme) Tj ET
0.50 G 0.6 w 28 132 m 392 132 l S
BT /F1 14 Tf 28 97 Td (7 PM) Tj 106 0 Td (Moon watch) Tj 222 0 Td (007) Tj ET
BT /F1 14 Tf 28 67 Td (8 PM) Tj 106 0 Td (Star count) Tj 222 0 Td (008) Tj ET
0.35 g BT /F1 10 Tf 28 25 Td (Meet at the east gate. Bring a pencil and notebook.) Tj ET
""")


def poster(stars=False):
    """Return the synthetic notice and two reference rectangles from separate ink layers."""
    from PIL import Image, ImageDraw, ImageFont, features

    if not features.check("raqm"):
        raise RuntimeError("The format trial needs Pillow with RAQM for Bangla shaping.")
    fonts = "/usr/share/fonts/truetype/noto/"
    image = Image.new("RGB", (840, 480), "white")
    draw = ImageDraw.Draw(image)
    ink, accent = "#122f3b", "#076354"

    def label(x, y, text, size, *, bold=False, colour=ink):
        family = "NotoSans" if text.isascii() else "NotoSansBengali"
        face = ImageFont.truetype(fonts + family + ("-Bold.ttf" if bold else "-Regular.ttf"), size)
        mask = Image.new("L", image.size)
        ImageDraw.Draw(mask).text((x, y), text, font=face, fill=255, anchor="ls")
        image.paste(colour, mask=mask)
        return mask.getbbox()

    label(55, 65, "SOUTH FIELD    /    SKY CLUB", 22, bold=True, colour=accent)
    name = label(52, 196, "তারা গোনা" if stars else "চাঁদ দেখা", 80, bold=True)
    label(55, 262, "Star count" if stars else "Moon watch", 41)
    draw.line((56, 311, 784, 311), fill=accent, width=2)
    label(55, 402, "রাত ৮টা" if stars else "সন্ধ্যা ৭টা", 41)
    label(548, 402, "দল", 41)
    number = label(649, 402, "০০৮" if stars else "০০৭", 50, bold=True, colour=accent)

    def star(x, y, r):
        draw.polygon([(x, y-r), (x+r//4, y-r//4), (x+r, y), (x+r//4, y+r//4),
                      (x, y+r), (x-r//4, y+r//4), (x-r, y), (x-r//4, y-r//4)], fill=accent)

    if stars:
        star(677, 169, 78)
    else:
        draw.ellipse((589, 77, 752, 240), fill=ink)
        draw.ellipse((641, 45, 774, 185), fill="white")
    star(771, 91, 19)
    star(582, 245, 16)
    star(731, 76 if stars else 121, 28)
    return image, (name, number)


def sources():
    """Two PDF pages, a sideways photo with a turn tag, and two bilevel fax pages."""
    from PIL import Image

    moon, boxes = poster()
    stars, other = poster(stars=True)
    grey = moon.convert("L")
    text_pdf = pdf(programme(), scan(*grey.size, grey.tobytes()))
    exif = Image.Exif()
    exif[274] = 6
    photo = save(moon.transpose(Image.Transpose.ROTATE_90), "JPEG", exif=exif, quality=91)
    fax = [image.convert("1", dither=Image.Dither.NONE) for image in (moon, stars)]
    pages = save(fax[0], "TIFF", save_all=True, append_images=fax[1:], compression="group4")
    return [("application/pdf", text_pdf, [(), boxes]), ("image/jpeg", photo, [boxes]),
            ("image/tiff", pages, [boxes, other])]
