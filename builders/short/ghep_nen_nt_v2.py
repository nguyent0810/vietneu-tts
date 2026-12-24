"""Ghép lại tranh nền bài 18-20: đưa trăng / mái ngói / cổng xuống làm 'mái' ngay trên tờ lịch, giữ dải đáy; phần giữa là nền trơn của chính tranh."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ART = Path(__file__).resolve().parents[2] / "output/cl_staging/fs/art_nt_t3t4"


def mo(name):
    im = Image.open(ART / name).convert("RGB")
    k = max(1080 / im.width, 1920 / im.height)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    return im.crop(((im.width - 1080) // 2, 0, (im.width - 1080) // 2 + 1080, 1920))


def dan(z, im, box, y, mem=36, tren=True, duoi=True):
    """Dán im.crop(box) vào z tại y, mép trên/dưới tan dần để không lộ đường nối."""
    c = im.crop(box)
    m = Image.new("L", c.size, 255)
    d = ImageDraw.Draw(m)
    for i in range(mem):
        v = int(255 * i / mem)
        if tren:
            d.line((0, i, c.width, i), fill=v)
        if duoi:
            d.line((0, c.height - 1 - i, c.width, c.height - 1 - i), fill=v)
    z.paste(c, (box[0], y), m)


def nen_tron(im, y0, y1):
    return im.crop((250, y0, 830, y1)).resize((1080, 1920), Image.LANCZOS).filter(ImageFilter.GaussianBlur(1))


def main():
    a = mo("lich_batquai_trang_916.png")
    z = nen_tron(a, 620, 1150)
    dan(z, a, (0, 0, 1080, 130), 0, tren=False)
    dan(z, a, (0, 120, 1080, 1010), 318)
    dan(z, a, (0, 1180, 1080, 1920), 1180, duoi=False)
    z.save(ART / "nen_18.png")
    a = mo("lamnha_maingoi_laban_916.png")
    z = nen_tron(a, 800, 1300)
    dan(z, a, (0, 0, 1080, 150), 0, tren=False)
    dan(z, a, (0, 425, 1080, 1260), 330)
    dan(z, a, (0, 1180, 1080, 1920), 1180, duoi=False)
    z.save(ART / "nen_19.png")
    a = mo("khaitruong_cong_denlong_916.png")
    z = a.crop((420, 1060, 760, 1330)).resize((1080, 1920), Image.LANCZOS).filter(ImageFilter.GaussianBlur(6))
    for x0, x1 in ((0, 235), (845, 1080)):
        dan(z, a, (x0, 0, x1, 118), 0, mem=14, tren=False)
    c = a.copy()                                # xoá hai cụm mây góc trên trong dải cổng để khỏi lặp mây
    for x0, x1 in ((0, 240), (840, 1080)):
        c.paste(z.crop((x0, 400, x1, 518)), (x0, 0))
    dan(z, c, (0, 52, 1080, 960), 335, mem=20)
    dan(z, a, (0, 1300, 1080, 1920), 1300, duoi=False)
    z.save(ART / "nen_20.png")


if __name__ == "__main__":
    main()
