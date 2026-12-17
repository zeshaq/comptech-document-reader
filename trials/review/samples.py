"""Four invented documents, printed independently of the scripted replies."""
import base64
from dataclasses import dataclass, field

from reader import png
from trials.formats.samples import pdf, save
from .paper import Paper, Print as P, label


def invoice():
    p = Paper("invoice")
    p.heading("SALES  /  DHAKA", "Sales invoice", "বিক্রয় চালান")
    p.line(190, P(658, "INVOICE NO.", 20, True, 77))
    p.line(252, P(656, "০০৪৭২", 44, True, tag="changed"))
    p.field("invoice", "id", label("Invoice number", "চালান নম্বর"),
            bounds=[643, 204, 940, 273], digits=5, required=True)
    p.rule(301)
    p.line(363, P(60, "নাম:", 30, True), P(172, "পদ্মা পাঠাগার", 32))
    p.line(424, P(60, "ঠিকানা:", 30, True), P(172, "বকুল সরণি, ঢাকা", 30))
    p.line(363, P(615, "Date:", 27, True), P(727, "2026-12-17", 29))
    p.field("buyer", "name", label("Customer", "ক্রেতা"), labels=["নাম", "Name"])
    p.field("address", "address", label("Address", "ঠিকানা"), labels=["ঠিকানা", "Address"])
    p.field("date", "date", label("Invoice date", "চালানের তারিখ"), labels=["Date"])
    p.grid("items", label("Invoice items", "চালানের পণ্য"),
           [60, 418, 551, 730, 938], [493, 563, 645, 727, 809, 884],
           ["text", "number", "amount", "amount"],
           [["Description", "Qty", "Rate", "BDT"],
            ["হার্ডকভার খাতা", "২৫", "৮০.০০", "২,০০০.০০"],
            ["Drawing pad", "12", "120.00", "1,440.00"],
            ["জলরং", "৬", "২৫০.০০", "১,৫০০.০০"],
            ["Subtotal", None, None, "4,940.00"]], [(4, 0, 1, 3)], size=29)
    p.line(958, P(60, "মোট:", 34, True), P(918, "৳ ৪,৯৪০.০০", 38, True, right=True))
    p.field("total", "amount", label("Total due", "মোট মূল্য"), labels=["মোট"])
    p.rule(1007)
    p.line(1068, P(60, "Payment by bank transfer", 26, True))
    p.line(1113, P(60, "Include the invoice number with your payment.", 23, tone=74))
    p.foot("শালুক প্রেস", "SAMPLE   /   INVOICE")
    return p


def dispatch():
    p = Paper("dispatch", language="en")
    p.heading("SALES  /  DHAKA", "Delivery note", "Copy for receiving desk")
    p.rule(304)
    p.line(369, P(60, "Invoice:", 29, True), P(245, "00472", 32))
    p.line(432, P(60, "Consignee:", 29, True), P(245, "Padma Library", 32))
    p.line(495, P(60, "Address:", 29, True), P(245, "Bakul Avenue, Dhaka"))
    p.field("invoice", "id", label("Invoice number", "চালান নম্বর"),
            labels=["Invoice"], digits=5, required=True)
    p.field("buyer", "name", label("Consignee", "প্রাপক"), labels=["Consignee"])
    p.field("address", "address", label("Address", "ঠিকানা"), labels=["Address"])
    p.grid("boxes", label("Packing list", "পণ্যের তালিকা"),
           [60, 285, 707, 938], [570, 643, 724, 805, 886], ["text", "text", "number"],
           [["Package", "Contents", "Units"], ["Carton A", "Notebooks", "25"],
            [None, "Drawing pads", "12"], ["Carton B", "Watercolours", "6"]],
           [(1, 0, 2, 1)], size=28)
    p.line(997, P(60, "Delivery details", 30, True))
    p.line(1050, P(60, "Please check all cartons on arrival.", 26, tone=71))
    p.foot("Shaluk Press", "SAMPLE   /   DELIVERY")
    return p


def application():
    p = Paper("bank-form")
    p.heading("CUSTOMER SERVICE", "হিসাবের আবেদন", "Account request form",
              name="KASH", subtitle="COOPERATIVE")
    p.rule(302)
    p.line(386, P(60, "নাম:", 31, True), P(252, "রূপা করিম", 34))
    p.line(465, P(60, "ঠিকানা:", 31, True), P(252, "ছায়া সড়ক, খুলনা", 34))
    p.line(544, P(60, "তারিখ:", 31, True), P(252, "১৭ ডিসেম্বর ২০২৬", 34))
    p.field("name", "name", label("Applicant", "আবেদনকারী"), labels=["নাম"])
    p.field("address", "address", label("Address", "ঠিকানা"), labels=["ঠিকানা"])
    p.field("date", "date", label("Application date", "আবেদনের তারিখ"), labels=["তারিখ"])
    p.rule(605)
    p.line(689, P(60, "ACCOUNT NUMBER", 23, True, 65), P(552, "BRANCH CODE", 23, True, 65))
    p.line(762, P(60, "০০১৭২৩৮৪", 38, tag="split"), P(552, "0071", 38, tag="omitted"))
    p.field("account", "id", label("Account number", "হিসাব নম্বর"),
            bounds=[56, 711, 465, 790], digits=8, required=True)
    p.field("branch", "id", label("Branch code", "শাখা কোড"),
            bounds=[540, 711, 927, 790], digits=4, required=True)
    p.rule(822)
    p.line(910, P(60, "INITIAL DEPOSIT", 23, True, 65))
    p.line(983, P(60, "৳ ১,২৫,৪০০.৫০", 39, True))
    p.field("deposit", "amount", label("Initial deposit", "প্রাথমিক জমা"),
            bounds=[56, 926, 465, 1014], required=True)
    p.foot("কাশ সমবায়", "SAMPLE   /   APPLICATION")
    return p


def receipt():
    p = Paper("receipt", width=720, height=1080)
    p.heading("CASH DESK", "রসিদ", "Payment receipt", name="SHISHIR", subtitle="STATIONERY")
    p.rule(310)
    p.line(382, P(60, "Receipt:", 29, True), P(260, "00913", 35))
    p.line(445, P(60, "Date:", 29, True), P(260, "১৭/১২/২০২৬", 32))
    p.field("receipt", "id", label("Receipt number", "রসিদ নম্বর"),
            labels=["Receipt"], digits=5, required=True)
    p.field("date", "date", label("Payment date", "জমার তারিখ"), labels=["Date"])
    p.rule(501)
    p.line(576, P(60, "কলম", 31), P(657, "১৫০.০০", 33, right=True))
    p.line(640, P(60, "রঙিন কাগজ", 31), P(657, "৮০.০০", 33, right=True))
    p.rule(696, 55, 3)
    p.line(779, P(60, "Paid:", 35, True), P(657, "২৩০.০০", 41, True, tag="plausible", right=True))
    p.field("paid", "amount", label("Amount paid", "পরিশোধিত মূল্য"), labels=["Paid"])
    p.line(918, P(60, "ধন্যবাদ", 31, True, 58))
    p.foot("শিশির", "SAMPLE   /   RECEIPT")
    return p


def transactions():
    p = Paper("statement")
    p.heading("SAVINGS", "Account statement", "লেনদেনের বিবরণ",
              name="KASH", subtitle="COOPERATIVE")
    p.rule(305)
    p.line(379, P(60, "Account:", 29, True), P(278, "০০১৭২৩৮৪", 33))
    p.line(444, P(60, "Name:", 29, True), P(278, "রূপা করিম", 33))
    p.field("account", "id", label("Account number", "হিসাব নম্বর"),
            labels=["Account:"], bounds=[56, 321, 940, 404], digits=8, required=True)
    p.field("name", "name", label("Account holder", "হিসাবধারী"), labels=["Name"])
    p.grid("entries", label("Transactions", "লেনদেন"),
           [60, 273, 500, 704, 938], [515, 581, 653, 725, 797],
           ["date", "text", "amount", "amount"],
           [["Date", "Type", "Debit", "Credit"], ["2026-12-15", "Deposit", "", "6,000.00"],
            ["2026-12-16", "Transfer", "১,৫০০.০০", ""],
            ["2026-12-17", "Fee", "50.00", ""]], size=27)
    p.line(876, P(60, "Balances", 30, True))
    p.grid("balances", label("Balances", "স্থিতি"),
           [60, 485, 938], [913, 988, 1063], ["amount", "amount"],
           [["Opening", "Closing"], ["2,000.00", "6,450.00"]], size=29)
    p.foot("কাশ সমবায়", "SAMPLE   /   STATEMENT")
    return p


def transfers():
    p = Paper("transfers", language="en")
    p.heading("SAVINGS", "Transfer details", "Posting instructions",
              name="KASH", subtitle="COOPERATIVE")
    p.rule(304)
    p.line(387, P(60, "Account:", 29, True), P(278, "00172384", 33))
    p.field("account", "id", label("Account number", "হিসাব নম্বর"),
            labels=["Account"], digits=8, required=True)
    p.line(508, P(60, "ORIGIN CODE", 23, True, 65), P(548, "DESTINATION CODE", 23, True, 65))
    p.line(580, P(60, "0471", 38, tag="left"), P(548, "0632", 38, tag="right"))
    p.field("origin", "id", label("Origin code", "উৎস কোড"),
            bounds=[57, 530, 472, 607], digits=4, required=True)
    p.field("destination", "id", label("Destination code", "গন্তব্য কোড"),
            bounds=[539, 530, 938, 607], digits=4, required=True)
    p.rule(645)
    p.line(762, P(60, "BRANCH", 23, True, 65), P(322, "BATCH", 23, True, 65))
    p.line(838, P(60, "0081", 37, tag="start"), P(322, "0986", 37, tag="end"))
    p.field("branch", "id", label("Branch", "শাখা"),
            bounds=[57, 789, 294, 868], digits=4, required=True)
    p.field("batch", "id", label("Batch", "ব্যাচ"),
            bounds=[310, 789, 539, 868], digits=4, required=True)
    p.rule(939)
    p.line(1030, P(60, "Amount:", 31, True), P(260, "BDT 1,500.00", 33))
    p.field("amount", "amount", label("Transfer amount", "লেনদেনের পরিমাণ"), labels=["Amount"])
    p.foot("Kash Cooperative", "SAMPLE   /   TRANSFER")
    return p


@dataclass
class Document:
    id: str
    title: dict
    caller: str
    media: str
    pages: list
    data: bytes = field(repr=False)


def _scan(paper):
    # The lab rasterizer paints both endpoints. Span the first through
    # last pixel at two pixels per point, preserving the printed masks.
    w, h = paper.image.size
    attrs = f"/MediaBox [0 0 {w/2:g} {h/2:g}]"
    matrix = f"q {(w-1)/2:g} 0 0 {(h-1)/2:g} 0 0.5 cm"
    data = f"{matrix} BI /W {w} /H {h} /BPC 8 /CS /G /F /AHx ID\n"
    return attrs.encode(), data.encode() + paper.image.tobytes().hex().encode() + b">\nEI Q\n"


def documents():
    from PIL import Image

    bills = [invoice(), dispatch()]
    yield Document("press", label("Sales invoice", "বিক্রয় চালান"), "lab-a",
                   "application/pdf", bills,
                   pdf(*map(_scan, bills)))
    form = application()
    yield Document("bank", label("Bank application", "ব্যাংকের আবেদন"), "lab-b",
                   "image/png", [form],
                   base64.b64decode(png.encode(*form.image.size, form.image.tobytes())))
    slip = receipt()
    exif = Image.Exif()
    exif[274] = 6
    yield Document("shop", label("Payment receipt", "পরিশোধের রসিদ"), "lab-a",
                   "image/jpeg", [slip],
                   save(slip.image.transpose(Image.Transpose.ROTATE_90), "JPEG", quality=94, exif=exif))
    account = [transactions(), transfers()]
    yield Document("savings", label("Account statement", "হিসাব বিবরণী"), "lab-b",
                   "image/tiff", account,
                   save(account[0].image, "TIFF", save_all=True, append_images=[account[1].image]))
