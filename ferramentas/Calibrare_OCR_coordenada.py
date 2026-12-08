import pyautogui
import time
import os

os.system('cls' if os.name == 'nt' else 'clear')
print("=== CALIBRADOR DE COORDENADAS ===")
print("1. Posicione o mouse no CANTO SUPERIOR ESQUERDO do número 169.975 e aperte ENTER.")
input()

x1, y1 = pyautogui.position()
print(f"Ponto 1 capturado: X={x1}, Y={y1}")

print("\n2. Agora posicione o mouse no CANTO INFERIOR DIREITO do número e aperte ENTER.")
input()

x2, y2 = pyautogui.position()
print(f"Ponto 2 capturado: X={x2}, Y={y2}")

# Calcula a área
top = y1
left = x1
width = x2 - x1
height = y2 - y1

print("\n=== COPIE O JSON ABAIXO PARA O SEU config_regiao.json ===")
print(f'{{\n    "top": {top},\n    "left": {left},\n    "width": {width},\n    "height": {height}\n}}')