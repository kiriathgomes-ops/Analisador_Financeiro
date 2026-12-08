import mss
from PIL import Image, ImageEnhance, ImageFilter
import pytesseract
import shutil
import os

# Configuração do Tesseract
tesseract_bin = shutil.which("tesseract")
if tesseract_bin:
    pytesseract.pytesseract.tesseract_cmd = tesseract_bin
else:
    caminhos_padrao = [
        r'C:\Program Files\Tesseract-OCR\tesseract.exe',
        r'C:\Program Files (x86)\Tesseract-OCR\tesseract.exe',
        os.path.expanduser(r'~\AppData\Local\Programs\Tesseract-OCR\tesseract.exe')
    ]
    for caminho in caminhos_padrao:
        if os.path.exists(caminho):
            pytesseract.pytesseract.tesseract_cmd = caminho
            break

# Suas coordenadas
REGIAO = {
    "top": 110,
    "left": 315,
    "width": 90,
    "height": 24
}

def melhorar_para_ocr(img_pil):
    img = img_pil.convert('L')
    img = ImageEnhance.Contrast(img).enhance(3.0)
    img = img.filter(ImageFilter.SHARPEN)
    w, h = img.size
    return img.resize((w * 4, h * 4), Image.LANCZOS)

print("Capturando a região...")
with mss.MSS() as sct:
    img = sct.grab(REGIAO)
    img_pil = Image.frombytes("RGB", img.size, img.bgra, "raw", "BGRX")

# Salva a imagem para você ver o que foi cortado
img_pil.save("recorte_teste.png")

# Processa e lê
img_proc = melhorar_para_ocr(img_pil)
config = r'--oem 3 --psm 8 -c tessedit_char_whitelist=0123456789.'
texto_bruto = pytesseract.image_to_string(img_proc, config=config).strip()

print(f"Recorte salvo em 'recorte_teste.png'. Abra para conferir!")
print(f"Texto bruto lido pelo Tesseract: '{texto_bruto}'")