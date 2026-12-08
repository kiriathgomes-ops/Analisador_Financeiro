import mss
from PIL import Image, ImageEnhance, ImageFilter
import pytesseract
import json
import os
import shutil

# Pega o caminho do Tesseract
tesseract_bin = shutil.which("tesseract")
if tesseract_bin:
    pytesseract.pytesseract.tesseract_cmd = tesseract_bin
else:
    pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

# Carrega a sua coordenada
with open("Coletas/config_regiao.json", "r") as f:
    regiao = json.load(f)

print(f"Lendo a região: {regiao}")

# Captura a tela
with mss.MSS() as sct:
    img = sct.grab(regiao)
    img_pil = Image.frombytes("RGB", img.size, img.bgra, "raw", "BGRX")

# Salva o recorte para você conferir
img_pil.save("veja_o_recorte.png")
print("\n[!] Abra a imagem 'veja_o_recorte.png' que acabou de ser criada nesta pasta.")
print("[!] Se o número NÃO estiver aparecendo perfeitamente nela, as coordenadas ainda estão erradas.\n")

# Tenta o OCR
img_proc = img_pil.convert('L')
img_proc = ImageEnhance.Contrast(img_proc).enhance(3.0)
img_proc = img_proc.filter(ImageFilter.SHARPEN)
w, h = img_proc.size
img_proc = img_proc.resize((w * 4, h * 4), Image.LANCZOS)

config_ocr = r'--oem 3 --psm 8 -c tessedit_char_whitelist=0123456789.'
texto = pytesseract.image_to_string(img_proc, config=config_ocr).strip()

print(f"Texto bruto que o Tesseract leu: '{texto}'")